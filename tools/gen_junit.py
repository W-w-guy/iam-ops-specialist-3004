"""跑 pytest 并生成 JUnit XML 报告（工单交付物之一）。

★ 报告必须是【真跑出来的】：不能手写一份 XML，也不能把 report 目录的旧文件凑数。
  本脚本先删旧文件再跑，pprint 出用例数，最后由 verify.py 交叉核对用例数与 pytest 汇总一致。
"""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
OUT = os.path.join(ROOT, "report", "junit_ops_specialist.xml")


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    cmd = [sys.executable, "-m", "pytest", "-v", "--no-header",
           "-p", "no:cacheprovider", "-o", "addopts=",
           "--junitxml=" + OUT]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="ignore", timeout=900)
    out = (r.stdout or "") + (r.stderr or "")
    if not os.path.exists(OUT):
        print("FAILED: 未生成 JUnit XML\n" + out[-800:])
        return 1
    root = ET.parse(OUT).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    ncase = sum(int(s.get("tests", 0)) for s in suites)
    nfail = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    print("junit = %s" % os.path.relpath(OUT, ROOT))
    print("cases = %d  failures+errors = %d  bytes = %d"
          % (ncase, nfail, os.path.getsize(OUT)))
    print("pytest rc = %d" % r.returncode)
    return 0 if (r.returncode == 0 and nfail == 0 and ncase > 0) else 1


if __name__ == "__main__":
    sys.exit(main())
