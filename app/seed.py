"""虚构种子数据：1 个集团、会所 A 与 B、被测员工与同事、探针记录。

全部为虚构，不含任何真实个人信息或企业信息（工单《数据与保密》要求）。
"""
from __future__ import annotations

ORG = "org-fict-001"
SITE_A = "site-fict-a"
SITE_B = "site-fict-b"

# 被测员工：只在会所 A 拥有 ops_specialist
ME = "emp-fict-ops-001"
COLLEAGUE = "emp-fict-ops-002"
SITE_B_OWNER = "emp-fict-ops-003"

PRINCIPALS = {
    ME: {"employee_id": ME, "org_id": ORG, "site_ids": (SITE_A,),
         "role": "ops_specialist", "label": "运营测试员"},
    COLLEAGUE: {"employee_id": COLLEAGUE, "org_id": ORG, "site_ids": (SITE_A,),
                "role": "ops_specialist", "label": "同会所同事"},
    SITE_B_OWNER: {"employee_id": SITE_B_OWNER, "org_id": ORG, "site_ids": (SITE_B,),
                   "role": "ops_specialist", "label": "会所 B 运营"},
}


def _rec(i, site, owner, kind):
    return {"id": "%s-%02d" % (kind, i), "org_id": ORG, "site_id": site,
            "created_by": owner, "kind": kind,
            "title": "虚构%s草稿 %d" % (kind, i)}


def kb_drafts():
    """知识草稿：会所 A 本人 3 条、同会所同事 3 条、会所 B 3 条（共 9 条）。"""
    out = []
    for i in range(1, 4):
        out.append(_rec(i, SITE_A, ME, "kb"))
    for i in range(4, 7):
        out.append(_rec(i, SITE_A, COLLEAGUE, "kb"))
    for i in range(7, 10):
        out.append(_rec(i, SITE_B, SITE_B_OWNER, "kb"))
    return out


def events():
    """活动：会所 A 6 条（本人 3 + 同事 3）、会所 B 3 条。"""
    out = []
    for i in range(1, 4):
        out.append(_rec(i, SITE_A, ME, "event"))
    for i in range(4, 7):
        out.append(_rec(i, SITE_A, COLLEAGUE, "event"))
    for i in range(7, 10):
        out.append(_rec(i, SITE_B, SITE_B_OWNER, "event"))
    return out


ALLOW_CODES = [
    "event.read", "event.manage", "space.booking.read", "space.booking.write",
    "space.resource.manage", "content.publish", "front.visitor.read",
    "crm.member.read", "kb.article.read", "kb.article.write", "ai.assistant.use",
]
DENY_CODES = [
    "crm.member.write", "crm.contact.read_sensitive", "crm.export",
    "kb.article.publish", "kb.sop.manage", "opp.assign", "lead.prospect.read",
    "lead.assign", "dash.exec.read", "iam.user.manage", "iam.role.assign",
    "sys.config.manage",
]
