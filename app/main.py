"""被测服务：只暴露工单点名的两个探针路由。

/__probe__/{code}           —— 只做权限判定，返回 200 或 403
/__probe__/{code}/records   —— 返回该权限点作用域内可见的记录
PATCH /__probe__/kb.article.write/drafts/{id} —— 改草稿，越权返回 404

★ 用真实 FastAPI 路由而不是纯函数单测：工单要求「使用 require_permission 依赖」，
  依赖注入链（请求头 -> Principal -> 依赖 -> 403）必须被真跑一遍，否则测的只是函数。
"""
from __future__ import annotations
import os
import sys

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))

from app.core import Principal, decide, load_matrix, visible_records  # noqa: E402
from app.seed import PRINCIPALS, events, kb_drafts  # noqa: E402

MATRIX = load_matrix()
DB = {"kb": kb_drafts(), "event": events()}
# 权限点 -> 记录集合的映射（只有这几类有 records 探针）
RECORD_KIND = {
    "kb.article.write": "kb",
    "kb.article.read": "kb",
    "event.manage": "event",
    "event.read": "event",
}


def current_principal(x_employee: str = Header(default=""),
                      x_site: str = Header(default="")) -> Principal:
    """从请求头解析调用者。

    ★ X-Site 是【本次请求的目标会所】，不是「他归属的会所」。
      第一版把它当成归属覆盖，于是「切到会所 B」时员工的归属也变成了 B，
      允许项照样 200 —— 跨会所那条 AC 直接测不出来（实测抓到并修正）。
      正确语义：归属恒定（只有 A），X-Site 只是当前上下文的目标值。
    """
    row = PRINCIPALS.get(x_employee)
    if not row:
        raise HTTPException(401, "unknown employee %r" % x_employee)
    return Principal(employee_id=row["employee_id"], org_id=row["org_id"],
                     site_ids=tuple(row["site_ids"]), role=row["role"])


def target_site_of(x_site: str = Header(default="")) -> str | None:
    """请求显式声明的目标会所；不传则按「不限定」处理（由调用点决定）。"""
    return x_site or None


def require_permission(code: str):
    """工厂式依赖：返回一个校验指定权限点的依赖函数。"""
    def _dep(p: Principal = Depends(current_principal)) -> Principal:
        ok, reason = decide(MATRIX, p, code)
        if not ok:
            raise HTTPException(403, reason)
        return p
    return _dep


def make_app() -> FastAPI:
    app = FastAPI(title="IAM probe (fictional)", version="1.0.0")

    @app.get("/__probe__/{code}")
    def probe(code: str, p: Principal = Depends(current_principal),
              x_site: str = Header(default="")):
        ok, reason = decide(MATRIX, p, code, target_site=(x_site or None))
        if not ok:
            return JSONResponse(status_code=403,
                                content={"detail": reason, "code": code})
        return {"ok": True, "code": code, "scope": (MATRIX["roles"][p.role]
                                                    .get("allow") or {}).get(code)}

    @app.get("/__probe__/{code}/records")
    def probe_records(code: str, p: Principal = Depends(current_principal),
                      x_site: str = Header(default="")):
        ok, reason = decide(MATRIX, p, code, target_site=(x_site or None))
        if not ok:
            return JSONResponse(status_code=403, content={"detail": reason, "code": code})
        kind = RECORD_KIND.get(code)
        if not kind:
            return {"code": code, "records": [], "count": 0}
        rows = visible_records(MATRIX, p, code, DB[kind], target_site=(x_site or None))
        return {"code": code, "count": len(rows),
                "records": [{"id": r["id"], "site_id": r["site_id"],
                             "created_by": r["created_by"]} for r in rows]}

    @app.patch("/__probe__/kb.article.write/drafts/{draft_id}")
    def patch_draft(draft_id: str, p: Principal = Depends(require_permission("kb.article.write"))):
        row = next((r for r in DB["kb"] if r["id"] == draft_id), None)
        # 越权与不存在统一 404：不给「存在但你没权限」这种可探测信息
        if row is None or row["created_by"] != p.employee_id \
                or row["site_id"] not in p.site_ids:
            raise HTTPException(404, "draft not found")
        row["title"] = row["title"] + " (edited)"
        return {"ok": True, "id": draft_id, "title": row["title"]}

    return app


app = make_app()
