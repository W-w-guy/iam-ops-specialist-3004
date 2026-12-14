"""ops_specialist 权限回归测试（工单 S2-IAM-023）。

四条 AC 对应四个测试组：
  AC1  11 个允许项 200 + 12 个禁止项 403，参数化覆盖全部
  AC2  kb.article.publish 403 且 kb.article.write 200（同一族、不同点，成对断言）
  AC3  kb.article.write 的 records 只返回本人 3 条；PATCH 同事草稿 404
  AC4  切到会所 B 后全部允许项 403

★ 失败信息必须打印角色 / 权限点 / 期望 / 实际（工单要求），
  否则一条参数化用例失败时说不清是哪一项、期望什么——那样的测试不可维护。
"""
from __future__ import annotations
import os
import sys

import pytest
from fastapi.testclient import TestClient

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from app.main import make_app                      # noqa: E402
from app.seed import (ALLOW_CODES, COLLEAGUE, DENY_CODES, ME,  # noqa: E402
                      SITE_A, SITE_B)

ROLE = "ops_specialist"

ALLOW_SITE = [c for c in ALLOW_CODES if c not in ("kb.article.read",
                                                   "kb.article.write",
                                                   "ai.assistant.use")]
ALLOW_OTHER = ["kb.article.read", "kb.article.write", "ai.assistant.use"]


@pytest.fixture(scope="module")
def client():
    return TestClient(make_app())


def hdr(emp=ME, site=None):
    h = {"X-Employee": emp}
    if site:
        h["X-Site"] = site
    return h


def _fail_msg(code, want, got, extra=""):
    return ("role=%s permission=%s expected=%d actual=%d%s"
            % (ROLE, code, want, got, (" " + extra) if extra else ""))


# ---------------- AC1：允许项 11 条、禁止项 12 条 ----------------
@pytest.mark.parametrize("code", ALLOW_CODES, ids=ALLOW_CODES)
def test_ac1_allow_returns_200(client, code):
    r = client.get("/__probe__/%s" % code, headers=hdr())
    assert r.status_code == 200, _fail_msg(code, 200, r.status_code, r.text)


@pytest.mark.parametrize("code", DENY_CODES, ids=DENY_CODES)
def test_ac1_deny_returns_403(client, code):
    r = client.get("/__probe__/%s" % code, headers=hdr())
    assert r.status_code == 403, _fail_msg(code, 403, r.status_code, r.text)


def test_ac1_counts_match_work_order():
    """工单点名 11 项允许 + 12 项禁止，逐项核对数量而不是只看总数。"""
    assert len(ALLOW_CODES) == 11, "允许项应为 11 条，实际 %d" % len(ALLOW_CODES)
    assert len(DENY_CODES) == 12, "禁止项应为 12 条，实际 %d" % len(DENY_CODES)
    assert len(set(ALLOW_CODES) | set(DENY_CODES)) == 23, "允许与禁止不得重叠"


def test_ac1_allow_and_deny_disjoint():
    """同一个权限点不可能同时在允许与禁止里——矩阵写错时这条先红。"""
    both = sorted(set(ALLOW_CODES) & set(DENY_CODES))
    assert both == [], "同时出现在允许与禁止：%s" % both


# ---------------- AC2：publish 与 write 成对 ----------------
def test_ac2_publish_403_but_write_200(client):
    """同一族两个点必须一拒一允：只测其中一个，写成「一律 403」也能通过。"""
    rp = client.get("/__probe__/kb.article.publish", headers=hdr())
    rw = client.get("/__probe__/kb.article.write", headers=hdr())
    assert (rp.status_code, rw.status_code) == (403, 200), (
        "role=%s kb.article.publish expected=403 actual=%d | "
        "kb.article.write expected=200 actual=%d"
        % (ROLE, rp.status_code, rw.status_code))


def test_ac2_kb_family_all_five_points(client):
    """kb 族 5 个点逐个判定：2 允 3 拒，结果不全同——抓「按族一刀切」。"""
    kb_points = ["kb.article.read", "kb.article.write", "kb.article.publish",
                 "kb.sop.manage", "kb.sop.read"]
    got = {code: client.get("/__probe__/%s" % code, headers=hdr()).status_code
           for code in kb_points}
    want = {"kb.article.read": 200, "kb.article.write": 200,
            "kb.article.publish": 403, "kb.sop.manage": 403, "kb.sop.read": 403}
    assert got == want, "role=%s kb族逐点 expected=%s actual=%s" % (ROLE, want, got)


def test_ac2_publish_reason_mentions_permission(client):
    """403 的原因必须点名是哪个权限点，不能只给一个空 detail。"""
    r = client.get("/__probe__/kb.article.publish", headers=hdr())
    assert "kb.article.publish" in r.text, "403 detail 未指明权限点：%s" % r.text


# ---------------- AC3：records 与越权 PATCH ----------------
def test_ac3_write_records_only_own_three(client):
    r = client.get("/__probe__/kb.article.write/records", headers=hdr())
    assert r.status_code == 200, _fail_msg("kb.article.write/records", 200, r.status_code)
    body = r.json()
    ids = sorted(x["id"] for x in body["records"])
    owners = {x["created_by"] for x in body["records"]}
    assert body["count"] == 3 and ids == ["kb-01", "kb-02", "kb-03"], (
        "role=%s scope=self expected=3 条 kb-01..03 actual=%d 条 %s"
        % (ROLE, body["count"], ids))
    assert owners == {ME}, "返回了非本人记录：owners=%s" % owners
    # 反向对照：同会所同事的 3 条必须看不到（否则「只返本人」是空话）
    assert "kb-04" not in ids, "同会所同事的草稿不该出现在 self 范围里"


def test_ac3_patch_own_draft_200(client):
    r = client.patch("/__probe__/kb.article.write/drafts/kb-01", headers=hdr())
    assert r.status_code == 200, _fail_msg("PATCH kb-01", 200, r.status_code, r.text)


@pytest.mark.parametrize("draft_id,why", [
    ("kb-04", "同会所同事的草稿"),
    ("kb-07", "会所 B 的草稿"),
    ("kb-99", "不存在的草稿"),
], ids=["colleague", "site-b", "missing"])
def test_ac3_patch_others_returns_404(client, draft_id, why):
    """越权与不存在统一 404：不给「存在但你没权限」这种可探测信息。"""
    r = client.patch("/__probe__/kb.article.write/drafts/%s" % draft_id, headers=hdr())
    assert r.status_code == 404, (
        "role=%s patch %s（%s）expected=404 actual=%d"
        % (ROLE, draft_id, why, r.status_code))


def test_ac3_kb_article_read_is_org_scope(client):
    """org 级跨会所可见：9 条（A 本人3 + A同事3 + B 3），与 site 级的 6 条区分开。"""
    r = client.get("/__probe__/kb.article.read/records", headers=hdr())
    body = r.json()
    sites = sorted({x["site_id"] for x in body["records"]})
    assert body["count"] == 9 and sites == sorted([SITE_A, SITE_B]), (
        "role=%s scope=org expected=9 条且跨 %s/%s actual=%d 条 sites=%s"
        % (ROLE, SITE_A, SITE_B, body["count"], sites))


def test_ac3_event_manage_records_site_a_six(client):
    """数据范围：event.manage 是 site 级，应只返回会所 A 的 6 条（非 9 条）。"""
    r = client.get("/__probe__/event.manage/records", headers=hdr())
    body = r.json()
    sites = {x["site_id"] for x in body["records"]}
    assert body["count"] == 6 and sites == {SITE_A}, (
        "role=%s scope=site expected=6 条且只含 %s actual=%d 条 sites=%s"
        % (ROLE, SITE_A, body["count"], sites))


# ---------------- AC4：切到会所 B ----------------
@pytest.mark.parametrize("code", ALLOW_CODES, ids=ALLOW_CODES)
def test_ac4_all_allow_403_in_site_b(client, code):
    """切到会所 B：连 org / self 级也一并 403（角色按会所授予）。"""
    r = client.get("/__probe__/%s" % code, headers=hdr(site=SITE_B))
    assert r.status_code == 403, _fail_msg(
        code, 403, r.status_code, "（切到会所 B 后）")


def test_ac4_records_empty_in_site_b(client):
    r = client.get("/__probe__/event.manage/records", headers=hdr(site=SITE_B))
    assert r.status_code == 403, "会所 B 的 records 必须 403，实际 %d" % r.status_code


def test_ac4_site_b_owner_still_works():
    """反向对照：真正在会所 B 任职的员工必须能过，否则「一律 403」也能通过。"""
    from app.seed import SITE_B_OWNER
    c = TestClient(make_app())
    r = c.get("/__probe__/event.read", headers=hdr(emp=SITE_B_OWNER))
    assert r.status_code == 200, "会所 B 本人 event.read expected=200 actual=%d" % r.status_code
    r2 = c.get("/__probe__/event.read", headers=hdr(emp=SITE_B_OWNER, site=SITE_A))
    assert r2.status_code == 403, "会所 B 员工切到 A 应 403，实际 %d" % r2.status_code


# ---------------- 矩阵与种子的一致性 ----------------
def test_matrix_seed_agree():
    """role_matrix.yml 与 seed 的权限清单必须逐项相同，防两处各写一份漂移。"""
    from app.core import load_matrix
    m = load_matrix()
    allow_in_matrix = set((m["roles"][ROLE].get("allow") or {}).keys())
    deny_in_matrix = set(m["roles"][ROLE].get("deny") or [])
    assert allow_in_matrix == set(ALLOW_CODES), (
        "矩阵允许项与 seed 不一致：仅矩阵有 %s / 仅 seed 有 %s"
        % (sorted(allow_in_matrix - set(ALLOW_CODES)),
           sorted(set(ALLOW_CODES) - allow_in_matrix)))
    assert deny_in_matrix == set(DENY_CODES), (
        "矩阵禁止项与 seed 不一致：仅矩阵有 %s / 仅 seed 有 %s"
        % (sorted(deny_in_matrix - set(DENY_CODES)),
           sorted(set(DENY_CODES) - deny_in_matrix)))


def test_matrix_scopes_match_work_order():
    """工单逐个点名了作用域，逐条核对（写死字面量，不读实现）。"""
    from app.core import load_matrix
    m = load_matrix()
    allow = m["roles"][ROLE]["allow"]
    want = {
        "event.read": "site", "event.manage": "site",
        "space.booking.read": "site", "space.booking.write": "site",
        "space.resource.manage": "site", "content.publish": "site",
        "front.visitor.read": "site", "crm.member.read": "site",
        "kb.article.read": "org", "kb.article.write": "self",
        "ai.assistant.use": "self",
    }
    got = {k: allow[k] for k in want}
    assert got == want, "作用域与工单不符：%s" % {
        k: (got.get(k), want[k]) for k in want if got.get(k) != want[k]}
    assert m["roles"][ROLE]["scope_level"] == "site", "角色本身应为 site 级"
