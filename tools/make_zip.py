"""打包：先铺明文目录，再打 zip，并就地生成 SHA256SUMS。

★ 三条固定规则（都踩过坑）：
  1. 排除规则用「下划线开头一律排除 + 白名单例外」，不要列举前缀——
     列举法必漏，会把 _proposal.txt 这类投标私有件打进公开包。
  2. 哪些文件进 SHA256SUMS，判据只有一条：**这个文件在跑一遍 gen/verify 之后
     字节会不会变**。会变的一律不进（xlsx 容器带时间戳、运行日志、由运行输出
     派生的 ACCEPTANCE.md）。
  3. zip 条目固定 date_time 与权限位，同一目录连打两次 sha256 必须相同。
"""
from __future__ import annotations
import hashlib
import os
import sys
import zipfile

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)  # 让 `from pkg.paths import ...` 可用

from app.paths import SKIP_DIRS, KEEP_NAMES, is_private  # 单一来源

# 进 zip 但不进 SHA256SUMS 的文件（原因见下方注释）
SUMS_SKIP_REL = {
    "SHA256SUMS": "校验和清单不列自身，否则 sha256sum -c 恒有 1 条 FAILED",
        "docs/verify_win.log": "运行快照，随重新运行而变",
    "docs/verify_ubuntu.log": "运行快照，随重新运行而变",
    "ACCEPTANCE.md": "由 verify 输出派生，其中的计数读数会随文件数变化",
}
ZIP_NAME = "iam_ops_specialist_3004.zip"




def walk_files():
    out = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not is_private(d))
        for fn in sorted(files):
            if is_private(fn):
                continue
            p = os.path.join(base, fn)
            out.append(os.path.relpath(p, ROOT).replace("\\", "/"))
    return sorted(out)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_sums(files):
    lines = ["# SHA256SUMS —— 本清单不列自身。",
             "#",
             "# 下列文件按字节校验，用法：sha256sum -c SHA256SUMS",
             "#",
             "# 有意排除（会被打进 zip，但字节不保证跨平台/跨运行稳定）："]
    for rel, why in sorted(SUMS_SKIP_REL.items()):
        lines.append("#   - %-28s %s" % (rel, why))
    lines.append("#")
    n = 0
    for rel in files:
        if rel in SUMS_SKIP_REL or rel == ZIP_NAME:
            continue
        lines.append("%s  %s" % (sha256_of(os.path.join(ROOT, rel)), rel))
        n += 1
    with open(os.path.join(ROOT, "SHA256SUMS"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return n


def make_zip(files):
    out = os.path.join(ROOT, "dist", ZIP_NAME)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            if rel == ZIP_NAME:
                continue
            zi = zipfile.ZipInfo(rel, date_time=(2026, 12, 14, 0, 0, 0))
            zi.external_attr = 0o644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, open(os.path.join(ROOT, rel), "rb").read())
    return out


def main():
    files = walk_files()
    n = write_sums(files)
    files = walk_files()          # SHA256SUMS 自己也要进 zip
    out = make_zip(files)
    size = os.path.getsize(out)
    print("zip      = dist/%s" % ZIP_NAME)
    print("entries  = %d" % len([f for f in files if f != ZIP_NAME]))
    print("size     = %d 字节" % size)
    print("sha256   = %s" % sha256_of(out))
    print("SUMS     = %d 条" % n)

    # 自洽断言：zip 条目数 == SUMS 条数 + 排除项 + 1（清单自身）
    with zipfile.ZipFile(out) as zf:
        names = set(zf.namelist())
    sums = set()
    with open(os.path.join(ROOT, "SHA256SUMS"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            sums.add(line.split("  ", 1)[1].strip())
    excluded = {k for k in SUMS_SKIP_REL if k in names}
    ok1 = names == sums | excluded | {"SHA256SUMS"}
    print("zip 条目 == SUMS 条 + 排除项 + 清单自身 : %s" % ("通过" if ok1 else "不一致"))
    print("  zip 多出: %s" % (sorted(names - sums - excluded - {"SHA256SUMS"}) or "无"))
    print("  SUMS 多出: %s" % (sorted(sums - names) or "无"))
    print("  排除项命中: %s" % sorted(excluded))
    # __init__.py 必须都在：按源树实际个数比对，而不是写死某个数字
    # （写死 2 在本包会误判：app/ tests/ tools/ 三个包各有一个）
    src_inits = sorted(
        os.path.relpath(os.path.join(b, f), ROOT).replace("\\", "/")
        for b, ds, fs in os.walk(ROOT)
        for f in fs
        if f == "__init__.py"
        and not any(x in b for x in ("__pycache__", ".pytest_cache", "dist")))
    zip_inits = sorted(n for n in names if n.endswith("__init__.py"))
    print("  __init__.py 源树 %d 个 / 包内 %d 个 %s"
          % (len(src_inits), len(zip_inits), zip_inits))
    print("  缺失: %s" % (sorted(set(src_inits) - set(zip_inits)) or "无"))
    return 0 if ok1 and src_inits == zip_inits else 1


if __name__ == "__main__":
    sys.exit(main())
