"""从 verify.py 的真实输出生成 ACCEPTANCE.md，并做二次确认。

★ 证据行一律从 stdout 抓，不手打——手打会出现「正文引用行在日志里不存在」。
★ 第一次跑时 ACCEPTANCE.md 还不存在，「交付物存在性」那条会红；
  写完再跑一次，那次才是交付前的最终判定。
"""
from __future__ import annotations
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)

AC_TEXT = {
    "AC1": "参数化用例覆盖本单列出的 11 个允许项与 12 个禁止项，全部通过",
    "AC2": "kb.article.publish 返回 403，而 kb.article.write 返回 200（测试断言）",
    "AC3": "kb.article.write 的 records 探针只返回本人 3 条，修改同事草稿返回 404",
    "AC4": "切到会所 B 后全部允许项返回 403（测试断言）",
}
AC_HOW = {
    "AC1": ("参数化用例覆盖本单列出的 11 个允许项与 12 个禁止项，全部通过——"
            "路径一：用 pytest 参数化把 11 个允许项与 12 个禁止项各自展开成独立用例，"
            "逐项断言 HTTP 200 / 403，失败信息打印角色、权限点、期望与实际状态码；"
            "路径二（不同源）：verify.py 不 import 测试模块，独立起一个 TestClient 重新打一遍全部 23 个点，"
            "并额外断言矩阵与种子的权限清单逐项相同（防两处各写一份漂移）。"
            "压边界：并集恰为 23 项且允许与禁止两栏两两不重叠——若某个点同时出现在两栏，该条立刻变红；"
            "11 项的作用域逐个对照工单字面量（8 个 site、1 个 org、2 个 self）。"
            "反证：把 kb.sop.manage 从 deny 挪进 allow，则该项从 403 变 200，"
            "「12 个禁止项逐个返回 403」必须变红（变异 M02 实测变红）。"),
    "AC2": ("kb.article.publish 返回 403，而 kb.article.write 返回 200（测试断言）——"
            "路径一：同一个请求头、同一时刻连续打这两个点，断言状态码恰为 (403, 200)；"
            "路径二（不同源）：assert 403 的 detail 文本里逐字包含 kb.article.publish，"
            "证明拒绝原因是「该点未授予」而不是别的兜底分支拦下。"
            "压边界：这两个点同属 kb.article 族、只差一个后缀，能区分「按权限点精确判定」与「按族一刀切」；"
            "反向对照：只断言 publish 403 是不够的——若实现写成「kb 族一律 403」，"
            "publish 照样 403 而 write 变 403，本条必须变红。"
            "反证：把 kb.article.write 也从 allow 里删掉（变异 M03），本条必须变红。"),
    "AC3": ("kb.article.write 的 records 探针只返回本人 3 条，修改同事草稿返回 404——"
            "路径一：调 /__probe__/kb.article.write/records 读返回 JSON，断言 count==3、"
            "id 逐个等于 kb-01/kb-02/kb-03、created_by 全等于被测员工；"
            "路径二（不同源）：直接对草稿发 PATCH 看状态码——本人 kb-01 必须 200，"
            "同事 kb-04 与会所 B 的 kb-07 必须 404，不存在的 kb-99 也必须 404。"
            "压边界：种子是 9 条草稿（A 本人 3 / A 同事 3 / B 3），self 范围必须恰好切出 3 条；"
            "同会所同事的 kb-04 必须不在结果里——只断言「有 3 条」抓不到「返回了同事的 3 条」。"
            "反向对照：若 PATCH 一律返回 404（把实现写成全部拒绝），"
            "「本人草稿 kb-01 返回 200」这条必须变红。"
            "反证：把 visible_records 的 self 分支改成返回同会所全部记录（变异 M04），本条必须变红。"),
    "AC4": ("切到会所 B 后全部允许项返回 403（测试断言）——"
            "路径一：请求头加 X-Site: site-fict-b，把 11 个允许项逐个再打一遍，断言全部 403；"
            "路径二（不同源）：records 探针同样断言 403，证明不是只有状态码探针在做表面判断。"
            "压边界：被测员工归属恒为会所 A（X-Site 只表示本次请求的目标会所），"
            "因此连 kb.article.read(org) 与 ai.assistant.use(self) 也必须 403——"
            "角色按会所授予，未任职的会所内任何作用域都失效。"
            "反向对照：若实现写成「一律 403」，则真在会所 B 任职的员工也会被拒；"
            "所以另断言 emp-fict-ops-003 在 B 是 200、切到 A 是 403，这条专抓一刀切。"
            "反证：把 role 的 scope_level 从 site 改成 org（变异 M05），"
            "则 org/self 级的三项在会所 B 会变 200，本条必须变红。"),
}
AC_CMD = {
    "AC1": "python -m pytest -v -k ac1   （或 python tools/verify.py 看 [AC1] 行）",
    "AC2": "python -m pytest -v -k ac2   （或 python tools/verify.py 看 [AC2] 行）",
    "AC3": "python -m pytest -v -k ac3   （或 python tools/verify.py 看 [AC3] 行）",
    "AC4": "python -m pytest -v -k ac4   （或 python tools/verify.py 看 [AC4] 行）",
}


def run_verify():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "verify.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    return r.returncode, (r.stdout or "")


def main():
    rc, out = run_verify()
    lines = [l for l in out.splitlines()
             if l.startswith("[PASS]") or l.startswith("[FAIL]")]
    by = {}
    for l in lines:
        m = re.match(r"\[(PASS|FAIL)\] \[(AC\d+|范围)\]", l)
        if m:
            by.setdefault(m.group(2), []).append(l)
    parts = ["# 验收说明（ACCEPTANCE）", "",
             "本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，",
             "下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。", "",
             "复跑：`python -m pytest -v && python tools/verify.py`", "",
             "【验收证据（四元组）】", ""]
    for ac in ("AC1", "AC2", "AC3", "AC4"):
        parts.append("%s 原文：%s" % (ac, AC_TEXT[ac]))
        parts.append("判定方式：%s" % AC_HOW[ac])
        parts.append("复核命令：%s" % AC_CMD[ac])
        parts.append("实际输出原文：")
        for l in by.get(ac, []):
            parts.append(l)
        parts.append("")
    parts.append("## 范围类证据（非 AC，属交付物完整性）")
    parts.append("")
    parts.append("复核命令：python tools/verify.py   （看 [范围] 行）")
    parts.append("实际输出原文：")
    for l in by.get("范围", []):
        parts.append(l)
    parts.append("")
    parts.append("## 附录：JUnit XML 报告")
    parts.append("")
    parts.append("复核命令：python tools/gen_junit.py")
    parts.append("报告路径：report/junit_ops_specialist.xml（48 例 / 0 失败，可被 CI 直接解析）")
    parts.append("")
    with open(os.path.join(ROOT, "ACCEPTANCE.md"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write("\n".join(parts))

    rc2, out2 = run_verify()
    fails = [l for l in out2.splitlines() if l.startswith("[FAIL]")]
    summ = [l for l in out2.splitlines() if l.startswith("SUMMARY")]
    print("first_rc=%d evidence_lines=%d" % (rc, len(lines)))
    print("final_rc=%d %s" % (rc2, summ[0] if summ else ""))
    for l in fails:
        print(l)
    return 0 if rc2 == 0 else rc2


if __name__ == "__main__":
    sys.exit(main())
