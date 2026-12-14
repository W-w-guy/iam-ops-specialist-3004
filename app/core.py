"""权限判定的唯一实现：角色矩阵 + 数据范围。

三层判定，顺序不能换：
  1) 权限点是否在角色的 allow 里 —— 不在（含明确 deny）直接 403
  2) 该权限的作用域（org / site / self）—— 决定资源可见范围
  3) 资源自身的 org_id / site_id / created_by 是否落在范围内 —— 不落在也 403

★ 为什么把矩阵放 YAML 而不是写死在 dict 里：
  工单明确要求 role_matrix.yml 作为种子；而且测试要「按本单矩阵用 fixture 构造」，
  矩阵一变，用例的期望应随之变化，不能两处各写一份（否则改一处必然漂移）。
"""
from __future__ import annotations
import os
from dataclasses import dataclass
from typing import Dict, Optional

import yaml

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
MATRIX_PATH = os.path.join(ROOT, "data", "role_matrix.yml")

SCOPES = ("org", "site", "self")


@dataclass(frozen=True)
class Principal:
    """当前调用者。site_ids 是他真正归属的会所（可多个）。"""
    employee_id: str
    org_id: str
    site_ids: tuple
    role: str


def load_matrix(path: Optional[str] = None) -> Dict:
    with open(path or MATRIX_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def permissions_of(matrix: Dict, role: str) -> Dict[str, str]:
    """返回 {code: scope}；deny 里的点不在结果里。"""
    spec = matrix["roles"][role]
    return dict(spec.get("allow") or {})


def denied_of(matrix: Dict, role: str):
    return list(matrix["roles"][role].get("deny") or [])


def scope_of(matrix: Dict, role: str, code: str) -> Optional[str]:
    return permissions_of(matrix, role).get(code)


def decide(matrix: Dict, principal: Principal, code: str,
           target_org: Optional[str] = None,
           target_site: Optional[str] = None,
           target_owner: Optional[str] = None) -> tuple:
    """target_site 是「本次请求要操作的会所」；None 表示未指定（按归属判定）。"""

    """返回 (allowed: bool, reason: str)。reason 会写进 403 的 detail，便于排障。"""
    # ★ 先判「角色在该会所是否成立」，再判权限点自身的作用域。
    #   依据工单原文：「跨会所：切到会所 B 后全部允许项返回 403」。
    #   ops_specialist 是 site 级角色（scope_level=site），意味着「在某会所任职」；
    #   切到未任职的会所时，org / self 级的权限点也一并失效——
    #   第一版漏了这一步，于是 kb.article.read(org)、ai.assistant.use(self) 在会所 B 仍 200。
    level = matrix["roles"][principal.role].get("scope_level")
    if level == "site" and target_site is not None \
            and target_site not in principal.site_ids:
        return False, ("role %s is not held in site %s (holds: %s)"
                       % (principal.role, target_site, list(principal.site_ids)))

    scope = scope_of(matrix, principal.role, code)
    if scope is None:
        return False, "permission %s not granted to role %s" % (code, principal.role)
    if scope == "org":
        if target_org is not None and target_org != principal.org_id:
            return False, "org scope mismatch: %s != %s" % (target_org, principal.org_id)
        return True, "org scope ok"
    if scope == "site":
        if target_site is not None and target_site not in principal.site_ids:
            return False, "site scope mismatch: %s not in %s" % (
                target_site, list(principal.site_ids))
        return True, "site scope ok"
    if scope == "self":
        if target_owner is not None and target_owner != principal.employee_id:
            return False, "self scope mismatch: %s != %s" % (
                target_owner, principal.employee_id)
        return True, "self scope ok"
    return False, "unknown scope %r" % scope


def visible_records(matrix: Dict, principal: Principal, code: str,
                    records: list, target_site: Optional[str] = None) -> list:
    """按该权限点的作用域过滤记录。records 每项含 org_id / site_id / created_by。

    target_site 指定时，只在该会所内可见（跨会所请求不会看到自己会所的记录）。
    """
    level = matrix["roles"][principal.role].get("scope_level")
    if level == "site" and target_site is not None \
            and target_site not in principal.site_ids:
        return []          # 该会所没有这个角色，任何记录都不可见
    scope = scope_of(matrix, principal.role, code)
    if scope is None:
        return []
    def _site_ok(r):
        if target_site is not None:
            return r["site_id"] == target_site
        return r["site_id"] in principal.site_ids
    if scope == "org":
        return [r for r in records if r["org_id"] == principal.org_id]
    if scope == "site":
        return [r for r in records
                if r["org_id"] == principal.org_id and _site_ok(r)]
    return [r for r in records
            if r["org_id"] == principal.org_id and _site_ok(r)
            and r["created_by"] == principal.employee_id]
