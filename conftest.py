"""共享 fixture：角色矩阵与虚构种子。

工单要求「角色矩阵 fixture」——矩阵从 data/role_matrix.yml 读入，
用例与实现共用同一份，避免两处各写一份漂移。
"""
from __future__ import annotations
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, ROOT)

from app.core import load_matrix          # noqa: E402
from app.seed import (ALLOW_CODES, DENY_CODES, COLLEAGUE, ME,  # noqa: E402
                      ORG, SITE_A, SITE_B, SITE_B_OWNER)


@pytest.fixture(scope="session")
def role_matrix():
    """ops_specialist 的完整矩阵（allow + deny + scope_level）。"""
    m = load_matrix()
    assert "ops_specialist" in m["roles"], "矩阵缺少 ops_specialist"
    return m["roles"]["ops_specialist"]


@pytest.fixture(scope="session")
def seed_ctx():
    """虚构种子上下文：集团、两处会所、三个员工、权限清单。"""
    return {"org": ORG, "site_a": SITE_A, "site_b": SITE_B,
            "me": ME, "colleague": COLLEAGUE, "site_b_owner": SITE_B_OWNER,
            "allow": list(ALLOW_CODES), "deny": list(DENY_CODES)}
