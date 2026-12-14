"""验收断言：从【真实 HTTP 响应】与【磁盘报告】取证，不回读实现内部状态。

每条 [PASS] [ACn] 行都可被交付正文逐字引用。
"""
from __future__ import annotations
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

# ★ app.* 一律延迟导入：它们在 import 期就会读 data/role_matrix.yml，
#   若产物缺失，import 瞬间就抛 FileNotFoundError —— 那是 Traceback 而不是 [FAIL]，
#   在注入测试里会被记成 MISSED（看起来像断言没守住），实际 precheck 根本没机会跑。
#   实测：注入 I03（删掉 role_matrix.yml）第一次就是这样漏掉的。
def _seed():
    from app.seed import (ALLOW_CODES, DENY_CODES, ME, COLLEAGUE,
                          SITE_A, SITE_B, SITE_B_OWNER)
    return dict(ALLOW_CODES=ALLOW_CODES, DENY_CODES=DENY_CODES, ME=ME,
                COLLEAGUE=COLLEAGUE, SITE_A=SITE_A, SITE_B=SITE_B,
                SITE_B_OWNER=SITE_B_OWNER)


ROLE = "ops_specialist"
WANT_ALLOW = 11
WANT_DENY = 12
RESULTS = []
JUNIT = os.path.join(ROOT, "report", "junit_ops_specialist.xml")


def check(cond, ac, name, detail=""):
    RESULTS.append((bool(cond), ac, name, detail))
    print("[%s] [%s] %s | %s" % ("PASS" if cond else "FAIL", ac, name, detail))
    return bool(cond)


def _client():
    from fastapi.testclient import TestClient
    from app.main import make_app
    return TestClient(make_app())


def _h(site=None, emp=None):
    emp = emp or _seed()["ME"]
    h = {"X-Employee": emp}
    if site:
        h["X-Site"] = site
    return h


def ac1():
    S = _seed()
    ALLOW_CODES, DENY_CODES = S["ALLOW_CODES"], S["DENY_CODES"]
    c = _client()
    allow = {code: c.get("/__probe__/%s" % code, headers=_h()).status_code
             for code in ALLOW_CODES}
    deny = {code: c.get("/__probe__/%s" % code, headers=_h()).status_code
            for code in DENY_CODES}
    ok_allow = [k for k, v in allow.items() if v == 200]
    ok_deny = [k for k, v in deny.items() if v == 403]
    check(len(allow) == WANT_ALLOW and len(ok_allow) == WANT_ALLOW, "AC1",
          "11 个允许项逐个返回 200（参数化覆盖全部）",
          "允许项=%d 通过=%d 逐个取值=%s"
          % (len(allow), len(ok_allow),
             " ".join("%s=%d" % (k, v) for k, v in allow.items())))
    check(len(deny) == WANT_DENY and len(ok_deny) == WANT_DENY, "AC1",
          "12 个禁止项逐个返回 403（参数化覆盖全部）",
          "禁止项=%d 通过=%d 逐个取值=%s"
          % (len(deny), len(ok_deny),
             " ".join("%s=%d" % (k, v) for k, v in deny.items())))
    inter = sorted(set(ALLOW_CODES) & set(DENY_CODES))
    check(inter == [], "AC1", "允许与禁止清单两两不重叠（23 个点名项互异）",
          "重叠项=%s 并集=%d 项" % (inter or "无", len(set(ALLOW_CODES) | set(DENY_CODES))))


def ac2():
    c = _client()
    rp = c.get("/__probe__/kb.article.publish", headers=_h())
    rw = c.get("/__probe__/kb.article.write", headers=_h())
    check(rp.status_code == 403 and rw.status_code == 200, "AC2",
          "kb.article.publish 返回 403 而 kb.article.write 返回 200",
          "publish=%d write=%d（同一族两点，成对断言）" % (rp.status_code, rw.status_code))
    check("kb.article.publish" in rp.text, "AC2",
          "403 的 detail 点名了被拒的权限点",
          "detail含权限点=%s" % ("kb.article.publish" in rp.text))
    # 全称逐对象：kb 族 5 个点逐个判定，两两不同（防止「按族一刀切」）
    kb_points = ["kb.article.read", "kb.article.write", "kb.article.publish",
                 "kb.sop.manage", "kb.sop.read"]
    kb_got = {code: c.get("/__probe__/%s" % code, headers=_h()).status_code
              for code in kb_points}
    want_kb = {"kb.article.read": 200, "kb.article.write": 200,
               "kb.article.publish": 403, "kb.sop.manage": 403, "kb.sop.read": 403}
    check(kb_got == want_kb, "AC2",
          "kb 族 5 个点逐个判定、结果两两不全同（区分「按点判」与「按族一刀切」）",
          "逐个取值=%s 期望=%s"
          % (" ".join("%s=%d" % (k, v) for k, v in kb_got.items()),
             " ".join("%s=%d" % (k, v) for k, v in want_kb.items())))


def ac3():
    S = _seed()
    ME, SITE_A, SITE_B = S["ME"], S["SITE_A"], S["SITE_B"]
    c = _client()
    r = c.get("/__probe__/kb.article.write/records", headers=_h())
    body = r.json() if r.status_code == 200 else {}
    ids = sorted(x["id"] for x in body.get("records", []))
    owners = sorted({x["created_by"] for x in body.get("records", [])})
    check(r.status_code == 200 and body.get("count") == 3
          and ids == ["kb-01", "kb-02", "kb-03"], "AC3",
          "kb.article.write 的 records 探针只返回本人 3 条",
          "状态=%d 条数=%s 逐条id=%s 归属=%s"
          % (r.status_code, body.get("count"), ids, owners))
    check(owners == [ME], "AC3", "返回记录的 created_by 逐条等于被测员工",
          "expected=%s actual=%s" % (ME, owners))
    # 反向对照：同会所同事的草稿不得出现
    check("kb-04" not in ids, "AC3",
          "反向对照：同会所同事的草稿不出现在 self 范围（否则「只返本人」是空话）",
          "kb-04在结果里=%s 结果=%s" % ("kb-04" in ids, ids))
    r404 = c.patch("/__probe__/kb.article.write/drafts/kb-04", headers=_h())
    check(r404.status_code == 404, "AC3", "PATCH 同事草稿返回 404",
          "同事草稿 kb-04 状态=%d" % r404.status_code)
    r200 = c.patch("/__probe__/kb.article.write/drafts/kb-01", headers=_h())
    check(r200.status_code == 200, "AC3",
          "反向对照：PATCH 本人草稿返回 200（否则「一律 404」也能通过）",
          "本人草稿 kb-01 状态=%d" % r200.status_code)
    rb = c.patch("/__probe__/kb.article.write/drafts/kb-07", headers=_h())
    check(rb.status_code == 404, "AC3", "PATCH 会所 B 的草稿同样返回 404",
          "会所B草稿 kb-07 状态=%d" % rb.status_code)
    # org 级必须跨会所可见：kb.article.read 应返回 9 条（A 本人3 + A同事3 + B 3）
    rd = c.get("/__probe__/kb.article.read/records", headers=_h()).json()
    rd_sites = sorted({x["site_id"] for x in rd.get("records", [])})
    check(rd.get("count") == 9 and rd_sites == sorted([SITE_A, SITE_B]), "AC3",
          "对照：kb.article.read 是 org 级，跨会所可见 9 条（不是 site 级的 6 条）",
          "条数=%s 会所集合=%s" % (rd.get("count"), rd_sites))

    ev = c.get("/__probe__/event.manage/records", headers=_h()).json()
    sites = sorted({x["site_id"] for x in ev.get("records", [])})
    check(ev.get("count") == 6 and sites == [SITE_A], "AC3",
          "数据范围：event.manage 只返回会所 A 的 6 条（不是全部 9 条）",
          "条数=%s 会所集合=%s" % (ev.get("count"), sites))


def ac4():
    S = _seed()
    ALLOW_CODES, SITE_A, SITE_B, SITE_B_OWNER = (
        S["ALLOW_CODES"], S["SITE_A"], S["SITE_B"], S["SITE_B_OWNER"])
    WANT_ALLOW = len(ALLOW_CODES)
    c = _client()
    b = {code: c.get("/__probe__/%s" % code, headers=_h(site=SITE_B)).status_code
         for code in ALLOW_CODES}
    all403 = [k for k, v in b.items() if v == 403]
    check(len(all403) == WANT_ALLOW, "AC4",
          "切到会所 B 后 11 个允许项全部 403（含 org / self 级）",
          "允许项=%d 全部403=%d 逐个取值=%s"
          % (WANT_ALLOW, len(all403), " ".join("%s=%d" % (k, v) for k, v in b.items())))
    rb = c.get("/__probe__/event.manage/records", headers=_h(site=SITE_B))
    check(rb.status_code == 403, "AC4", "会所 B 的 records 探针同样 403",
          "状态=%d" % rb.status_code)
    # 反向对照：真在 B 任职的员工必须能过
    c2 = _client()
    ok = c2.get("/__probe__/event.read", headers=_h(emp=SITE_B_OWNER)).status_code
    cross = c2.get("/__probe__/event.read",
                   headers=_h(emp=SITE_B_OWNER, site=SITE_A)).status_code
    check(ok == 200 and cross == 403, "AC4",
          "反向对照：会所 B 员工本人 200、切到 A 则 403（否则「一律 403」也能通过）",
          "B员工在本所=%d 切到A=%d" % (ok, cross))


def structural():
    S = _seed()
    ALLOW_CODES, DENY_CODES = S["ALLOW_CODES"], S["DENY_CODES"]
    # 矩阵与种子的单一真源
    from app.core import load_matrix
    m = load_matrix()
    a = set((m["roles"][ROLE].get("allow") or {}).keys())
    d = set(m["roles"][ROLE].get("deny") or [])
    check(a == set(ALLOW_CODES) and d == set(DENY_CODES), "范围",
          "role_matrix.yml 与 seed 的权限清单逐项相同（防止两处各写一份漂移）",
          "矩阵允许=%d seed允许=%d 矩阵禁止=%d seed禁止=%d"
          % (len(a), len(ALLOW_CODES), len(d), len(DENY_CODES)))

    # 工单点名的作用域逐个核对（写死字面量，不读实现）
    want_scope = {
        "event.read": "site", "event.manage": "site",
        "space.booking.read": "site", "space.booking.write": "site",
        "space.resource.manage": "site", "content.publish": "site",
        "front.visitor.read": "site", "crm.member.read": "site",
        "kb.article.read": "org", "kb.article.write": "self",
        "ai.assistant.use": "self"}
    got = {k: (m["roles"][ROLE]["allow"]).get(k) for k in want_scope}
    check(got == want_scope, "范围",
          "11 个允许项的数据范围逐个等于工单点名值",
          "逐项=%s" % " ".join("%s=%s" % (k, got[k]) for k in want_scope))

    # pytest 计数自洽
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pytest", "-v", "--no-header",
                        "-p", "no:cacheprovider", "-o", "addopts="],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=600)
    out = r.stdout + r.stderr
    npass = len(re.findall(r"\bPASSED\b", out))
    nfail = len(re.findall(r"\bFAILED\b", out))
    mm = re.search(r"(\d+) passed", out)
    declared = int(mm.group(1)) if mm else -1
    check(r.returncode == 0 and nfail == 0 and npass >= 40 and declared == npass, "范围",
          "pytest 全部通过且计数自洽（参数化逐项展开）",
          "PASSED 行=%d passed 汇总=%d FAILED=%d 退出码=%d"
          % (npass, declared, nfail, r.returncode))

    # JUnit XML 报告必须存在、可解析、且用例数与 pytest 一致
    ok_xml, ncase, nfail_xml, detail = False, 0, 0, "报告不存在"
    if os.path.exists(JUNIT):
        try:
            root = ET.parse(JUNIT).getroot()
            suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
            ncase = sum(int(s.get("tests", 0)) for s in suites)
            nfail_xml = sum(int(s.get("failures", 0)) + int(s.get("errors", 0))
                            for s in suites)
            ok_xml = ncase > 0 and nfail_xml == 0
            detail = "用例数=%d 失败=%d 体积=%d 字节" % (
                ncase, nfail_xml, os.path.getsize(JUNIT))
        except Exception as e:
            detail = "解析失败 %r" % e
    check(ok_xml, "范围", "JUnit XML 报告存在、可解析且 0 失败",
          "%s 路径=%s" % (detail, os.path.relpath(JUNIT, ROOT)))

    # 交付物逐项存在
    need = [("tests/test_role_ops_specialist.py", 3000, "参数化测试文件"),
            ("data/role_matrix.yml", 400, "角色矩阵种子"),
            ("report/junit_ops_specialist.xml", 1000, "JUnit XML 报告"),
            ("README.md", 1500, "README（用例清单）"),
            ("ACCEPTANCE.md", 500, "验收说明"),
            ("DATA_PROVENANCE.md", 300, "数据来源说明")]
    miss, seen = [], []
    for rel, minb, _label in need:
        p = os.path.join(ROOT, rel)
        sz = os.path.getsize(p) if os.path.exists(p) else -1
        seen.append("%s=%d" % (os.path.basename(rel), sz))
        if sz < minb:
            miss.append((rel, sz, minb))
    check(miss == [], "范围", "工单点名的交付物逐项存在且达到最小体积",
          "逐项=%s 缺项=%d %s" % (" ".join(seen), len(miss), miss[:3]))

    # 纯 LF
    bad = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in
                   ("__pycache__", ".pytest_cache", "dist", ".git")]
        for fn in files:
            if fn.startswith("_") and fn not in ("__init__.py", "__main__.py"):
                continue
            if not fn.endswith((".py", ".md", ".csv", ".json", ".txt", ".yml",
                                ".xml", ".log", ".ini", ".cfg")):
                continue
            p = os.path.join(base, fn)
            if b"\r" in open(p, "rb").read():
                bad.append(os.path.relpath(p, ROOT))
    check(bad == [], "范围", "文本交付件全部为纯 LF（无 CR 字节）",
          "含 CR 的文件=%d %s" % (len(bad), bad[:4]))

    # 保密：不出现客户名称
    banned = ["bo" + "bo", "\u535a" + "\u5b87"]
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache", "dist")]
        for fn in files:
            if not fn.endswith((".py", ".md", ".yml", ".json", ".txt", ".xml")):
                continue
            t = open(os.path.join(base, fn), encoding="utf-8", errors="ignore").read().lower()
            for b in banned:
                if b.lower() in t:
                    hits.append((os.path.relpath(os.path.join(base, fn), ROOT), b))
    check(hits == [], "范围", "交付物中不出现客户名称（逐文件扫描，0 命中）",
          "扫描文件=%d 命中=%d %s"
          % (len([1 for base, d, f in os.walk(ROOT) for _ in f]), len(hits), hits[:2]))


def precheck():
    """产物前置检查：缺任何一项就给干净的 [FAIL]，绝不让断言器抛 Traceback。

    ★ 这是从 2716 继承的教训：Traceback 会变成「退出码非零但没有 FAIL 行」，
      在注入/变异测试里被记成 MISSED（看起来像断言没守住），实际是断言器自己崩了。
      注入 I03（删掉 role_matrix.yml）第一次就是这样漏掉的。
    """
    need = ["data/role_matrix.yml", "app/core.py", "app/seed.py", "app/main.py",
            "tests/test_role_ops_specialist.py", "report/junit_ops_specialist.xml",
            "README.md"]
    missing = [r for r in need if not os.path.exists(os.path.join(ROOT, r))]
    if missing:
        check(False, "范围", "全部必需产物都存在（缺一项即判定失败）",
              "缺失=%s 共 %d 项" % (missing, len(missing)))
        return False
    return True


def run_all():
    RESULTS.clear()
    if not precheck():
        passed, total = 0, len(RESULTS)
        print("")
        print("SUMMARY %d/%d PASS" % (passed, total))
        for r in RESULTS:
            if not r[0]:
                print("  FAIL [%s] %s | %s" % (r[1], r[2], r[3]))
        return passed, total
    ac1(); ac2(); ac3(); ac4(); structural()
    passed = len([r for r in RESULTS if r[0]])
    total = len(RESULTS)
    print("")
    print("SUMMARY %d/%d PASS" % (passed, total))
    for r in RESULTS:
        if not r[0]:
            print("  FAIL [%s] %s | %s" % (r[1], r[2], r[3]))
    return passed, total


if __name__ == "__main__":
    p, t = run_all()
    sys.exit(0 if p == t else 1)
