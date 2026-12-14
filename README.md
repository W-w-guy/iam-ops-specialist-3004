# ops_specialist 权限回归测试（S2-IAM-023）

内置角色 `ops_specialist`（运营专员，site 级）的权限回归测试。
**11 个允许项必须放行、12 个禁止项必须 403、切到未任职会所後全部 403。**

## 一眼看懂

| 项 | 数值 |
|---|---|
| 允许项 | 11（期望 200） |
| 禁止项 | 12（期望 403） |
| 参数化用例 | 48 个（pytest 逐项展开） |
| JUnit XML 用例数 | 48，失败 0 |
| 角色作用域 | site（会所级） |
| 依赖 | fastapi / httpx / pyyaml / pytest（均为标准工程依赖） |

## 目录

```
conftest.py                     角色矩阵 fixture（role_matrix / seed_ctx）
data/role_matrix.yml            角色权限矩阵种子（唯一真源）
app/core.py                     权限判定：角色成立性 -> 权限点 -> 数据范围
app/seed.py                     虚构种子：1 集团 / 会所 A·B / 3 员工 / 探针记录
app/main.py                     被测服务：/__probe__/{code}、/__probe__/{code}/records、PATCH 草稿
tests/test_role_ops_specialist.py   参数化回归测试（48 例）
tools/gen_junit.py              跑 pytest 并生成 JUnit XML
tools/verify.py                 验收断言（可复跑）
tools/mutate.py                 变异测试
tools/inject.py                 注入测试
report/junit_ops_specialist.xml JUnit XML 测试报告
```

## 运行与测试

```bash
python -m pytest -v -p no:cacheprovider -o addopts=    # 48 例
python tools/gen_junit.py                              # 重新生成 JUnit XML
python tools/verify.py                                 # 验收断言
python tools/mutate.py                                 # 变异测试
python tools/inject.py                                 # 注入测试
```

## 用例清单（按 AC 分组）

### AC1 · 11 个允许项 + 12 个禁止项（27 例）

| 用例 | 覆盖 |
|---|---|
| `test_ac1_allow_returns_200[event.read]` 等 11 例 | 逐项断言 200，参数化展开 |
| `test_ac1_deny_returns_403[crm.member.write]` 等 12 例 | 逐项断言 403，参数化展开 |
| `test_ac1_counts_match_work_order` | 允许恰 11 条、禁止恰 12 条、并集 23 项互异 |
| `test_ac1_allow_and_deny_disjoint` | 同一权限点不得同时在两栏 |
| `test_matrix_seed_agree` | 矩阵与种子逐项相同（防两处漂移） |
| `test_matrix_scopes_match_work_order` | 11 项作用域逐个对照工单字面量 |

### AC2 · publish 403 与 write 200 成对（2 例）

| 用例 | 覆盖 |
|---|---|
| `test_ac2_publish_403_but_write_200` | 同族两点一拒一允（防「一律 403」通过） |
| `test_ac2_publish_reason_mentions_permission` | 403 detail 必须点名权限点 |

### AC3 · records 与越权 PATCH（6 例）

| 用例 | 覆盖 |
|---|---|
| `test_ac3_write_records_only_own_three` | self 范围只返本人 3 条，且不得含同事 kb-04 |
| `test_ac3_patch_own_draft_200` | 本人草稿 200（反向对照） |
| `test_ac3_patch_others_returns_404[colleague]` | 同事草稿 404 |
| `test_ac3_patch_others_returns_404[site-b]` | 会所 B 草稿 404 |
| `test_ac3_patch_others_returns_404[missing]` | 不存在同样 404（不泄露存在性） |
| `test_ac3_event_manage_records_site_a_six` | site 范围只返会所 A 6 条（非 9 条） |

### AC4 · 切到会所 B（13 例）

| 用例 | 覆盖 |
|---|---|
| `test_ac4_all_allow_403_in_site_b[event.read]` 等 11 例 | 逐项断言 403 |
| `test_ac4_records_empty_in_site_b` | records 探针同样 403 |
| `test_ac4_site_b_owner_still_works` | 反向对照：真在 B 任职的员工 200、切到 A 403 |

## 关键设计

**判定顺序不能换**：① 角色在该会所是否成立 → ② 权限点是否在 allow 里 → ③ 资源是否落在作用域内。

第 ① 步是工单 AC4 的直接要求。`ops_specialist` 是 site 级角色，意味着「在某会所任职」；
切到未任职的会所时，**连 org / self 级的权限点也一并失效**。
第一版漏了这一步，`kb.article.read`(org) 与 `ai.assistant.use`(self) 在会所 B 仍返回 200，
是跨会所那条 AC 抓出来的。

**越权与不存在统一 404**：不给「存在但你没权限」这种可探测信息。

## 数据与保密

全部数据虚构：1 个虚构集团 `org-fict-001`、会所 `site-fict-a` / `site-fict-b`、
三个虚构员工 `emp-fict-ops-001~003`、9 条虚构知识草稿与 9 条虚构活动。
不含任何真实个人信息或企业信息；交付物中不出现客户名称。
