# 数据来源与可复现性说明（DATA_PROVENANCE）

## 一句话

本交付的**全部测试数据都是代码构造的虚构数据**（`app/seed.py`），没有一条来自真实系统；
权限期望值来自工单原文的 11 + 12 项清单，逐项抄进 `data/role_matrix.yml` 与 `app/seed.py`。

## 可复核链条

| 项 | 值 |
|---|---|
| 真源 | `data/role_matrix.yml`（权限矩阵）+ `app/seed.py`（虚构种子） |
| 生成脚本 | 无生成步骤；测试直接读上述两份文件 |
| 随机数 | **不使用随机数**，产物完全确定 |
| 重跑命令 | `python -m pytest -v` 与 `python tools/verify.py` |
| 产出规模 | 48 个 pytest 用例、15 条验收断言、JUnit XML 1 份（48 例 / 0 失败） |
| PII 扫描 | 逐文件扫描，命中 **0** 处 |

## 虚构数据清单

| 对象 | 标识 | 说明 |
|---|---|---|
| 集团 | `org-fict-001` | 唯一集团 |
| 会所 A | `site-fict-a` | 被测员工在此任职 |
| 会所 B | `site-fict-b` | 被测员工**不**在此任职 |
| 被测员工 | `emp-fict-ops-001` | 「运营测试员」，只在会所 A 有 ops_specialist |
| 同会所同事 | `emp-fict-ops-002` | 也在会所 A，用于验证 self 范围隔离 |
| 会所 B 运营 | `emp-fict-ops-003` | 只在会所 B，用于反向对照 |
| 知识草稿 | `kb-01`~`kb-09` | A 本人 3 / A 同事 3 / B 3 |
| 活动 | `event-01`~`event-09` | 同上分布 |

标识一律带 `fict` 字样，避免与真实标识混淆；没有手机号、邮箱、身份证等字段。

## 权限清单出处

11 个允许项与 12 个禁止项**逐字抄自工单【本单范围】**，作用域（site / org / self）也照抄工单：

- site：event.read、event.manage、space.booking.read、space.booking.write、
  space.resource.manage、content.publish、front.visitor.read、crm.member.read
- org：kb.article.read
- self：kb.article.write、ai.assistant.use

`tools/verify.py` 里有一份**写死的字面量副本**（`want_scope` 字典），
与矩阵对不上就判失败——这样「矩阵写错」不会因为「期望值也跟着改」而静默通过。

## 与客户真实数据的隔离

- 没有连接任何真实数据库、接口或账号。
- 交付物中不出现客户名称：逐文件扫描 0 命中。
- 本单信息仅用于完成本单。
