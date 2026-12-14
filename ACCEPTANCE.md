# 验收说明（ACCEPTANCE）

本文件由 `tools/build_docs.py` 从 `tools/verify.py` 的真实输出生成，
下面每条「实际输出原文」都是那次运行的逐字输出，没有手工改写。

复跑：`python -m pytest -v && python tools/verify.py`

【验收证据（四元组）】

AC1 原文：参数化用例覆盖本单列出的 11 个允许项与 12 个禁止项，全部通过
判定方式：参数化用例覆盖本单列出的 11 个允许项与 12 个禁止项，全部通过——路径一：用 pytest 参数化把 11 个允许项与 12 个禁止项各自展开成独立用例，逐项断言 HTTP 200 / 403，失败信息打印角色、权限点、期望与实际状态码；路径二（不同源）：verify.py 不 import 测试模块，独立起一个 TestClient 重新打一遍全部 23 个点，并额外断言矩阵与种子的权限清单逐项相同（防两处各写一份漂移）。压边界：并集恰为 23 项且允许与禁止两栏两两不重叠——若某个点同时出现在两栏，该条立刻变红；11 项的作用域逐个对照工单字面量（8 个 site、1 个 org、2 个 self）。反证：把 kb.sop.manage 从 deny 挪进 allow，则该项从 403 变 200，「12 个禁止项逐个返回 403」必须变红（变异 M02 实测变红）。
复核命令：python -m pytest -v -k ac1   （或 python tools/verify.py 看 [AC1] 行）
实际输出原文：
[PASS] [AC1] 11 个允许项逐个返回 200（参数化覆盖全部） | 允许项=11 通过=11 逐个取值=event.read=200 event.manage=200 space.booking.read=200 space.booking.write=200 space.resource.manage=200 content.publish=200 front.visitor.read=200 crm.member.read=200 kb.article.read=200 kb.article.write=200 ai.assistant.use=200
[PASS] [AC1] 12 个禁止项逐个返回 403（参数化覆盖全部） | 禁止项=12 通过=12 逐个取值=crm.member.write=403 crm.contact.read_sensitive=403 crm.export=403 kb.article.publish=403 kb.sop.manage=403 opp.assign=403 lead.prospect.read=403 lead.assign=403 dash.exec.read=403 iam.user.manage=403 iam.role.assign=403 sys.config.manage=403
[PASS] [AC1] 允许与禁止清单两两不重叠（23 个点名项互异） | 重叠项=无 并集=23 项

AC2 原文：kb.article.publish 返回 403，而 kb.article.write 返回 200（测试断言）
判定方式：kb.article.publish 返回 403，而 kb.article.write 返回 200（测试断言）——路径一：同一个请求头、同一时刻连续打这两个点，断言状态码恰为 (403, 200)；路径二（不同源）：assert 403 的 detail 文本里逐字包含 kb.article.publish，证明拒绝原因是「该点未授予」而不是别的兜底分支拦下。压边界：这两个点同属 kb.article 族、只差一个后缀，能区分「按权限点精确判定」与「按族一刀切」；反向对照：只断言 publish 403 是不够的——若实现写成「kb 族一律 403」，publish 照样 403 而 write 变 403，本条必须变红。反证：把 kb.article.write 也从 allow 里删掉（变异 M03），本条必须变红。
复核命令：python -m pytest -v -k ac2   （或 python tools/verify.py 看 [AC2] 行）
实际输出原文：
[PASS] [AC2] kb.article.publish 返回 403 而 kb.article.write 返回 200 | publish=403 write=200（同一族两点，成对断言）
[PASS] [AC2] 403 的 detail 点名了被拒的权限点 | detail含权限点=True
[PASS] [AC2] kb 族 5 个点逐个判定、结果两两不全同（区分「按点判」与「按族一刀切」） | 逐个取值=kb.article.read=200 kb.article.write=200 kb.article.publish=403 kb.sop.manage=403 kb.sop.read=403 期望=kb.article.read=200 kb.article.write=200 kb.article.publish=403 kb.sop.manage=403 kb.sop.read=403

AC3 原文：kb.article.write 的 records 探针只返回本人 3 条，修改同事草稿返回 404
判定方式：kb.article.write 的 records 探针只返回本人 3 条，修改同事草稿返回 404——路径一：调 /__probe__/kb.article.write/records 读返回 JSON，断言 count==3、id 逐个等于 kb-01/kb-02/kb-03、created_by 全等于被测员工；路径二（不同源）：直接对草稿发 PATCH 看状态码——本人 kb-01 必须 200，同事 kb-04 与会所 B 的 kb-07 必须 404，不存在的 kb-99 也必须 404。压边界：种子是 9 条草稿（A 本人 3 / A 同事 3 / B 3），self 范围必须恰好切出 3 条；同会所同事的 kb-04 必须不在结果里——只断言「有 3 条」抓不到「返回了同事的 3 条」。反向对照：若 PATCH 一律返回 404（把实现写成全部拒绝），「本人草稿 kb-01 返回 200」这条必须变红。反证：把 visible_records 的 self 分支改成返回同会所全部记录（变异 M04），本条必须变红。
复核命令：python -m pytest -v -k ac3   （或 python tools/verify.py 看 [AC3] 行）
实际输出原文：
[PASS] [AC3] kb.article.write 的 records 探针只返回本人 3 条 | 状态=200 条数=3 逐条id=['kb-01', 'kb-02', 'kb-03'] 归属=['emp-fict-ops-001']
[PASS] [AC3] 返回记录的 created_by 逐条等于被测员工 | expected=emp-fict-ops-001 actual=['emp-fict-ops-001']
[PASS] [AC3] 反向对照：同会所同事的草稿不出现在 self 范围（否则「只返本人」是空话） | kb-04在结果里=False 结果=['kb-01', 'kb-02', 'kb-03']
[PASS] [AC3] PATCH 同事草稿返回 404 | 同事草稿 kb-04 状态=404
[PASS] [AC3] 反向对照：PATCH 本人草稿返回 200（否则「一律 404」也能通过） | 本人草稿 kb-01 状态=200
[PASS] [AC3] PATCH 会所 B 的草稿同样返回 404 | 会所B草稿 kb-07 状态=404
[PASS] [AC3] 对照：kb.article.read 是 org 级，跨会所可见 9 条（不是 site 级的 6 条） | 条数=9 会所集合=['site-fict-a', 'site-fict-b']
[PASS] [AC3] 数据范围：event.manage 只返回会所 A 的 6 条（不是全部 9 条） | 条数=6 会所集合=['site-fict-a']

AC4 原文：切到会所 B 后全部允许项返回 403（测试断言）
判定方式：切到会所 B 后全部允许项返回 403（测试断言）——路径一：请求头加 X-Site: site-fict-b，把 11 个允许项逐个再打一遍，断言全部 403；路径二（不同源）：records 探针同样断言 403，证明不是只有状态码探针在做表面判断。压边界：被测员工归属恒为会所 A（X-Site 只表示本次请求的目标会所），因此连 kb.article.read(org) 与 ai.assistant.use(self) 也必须 403——角色按会所授予，未任职的会所内任何作用域都失效。反向对照：若实现写成「一律 403」，则真在会所 B 任职的员工也会被拒；所以另断言 emp-fict-ops-003 在 B 是 200、切到 A 是 403，这条专抓一刀切。反证：把 role 的 scope_level 从 site 改成 org（变异 M05），则 org/self 级的三项在会所 B 会变 200，本条必须变红。
复核命令：python -m pytest -v -k ac4   （或 python tools/verify.py 看 [AC4] 行）
实际输出原文：
[PASS] [AC4] 切到会所 B 后 11 个允许项全部 403（含 org / self 级） | 允许项=11 全部403=11 逐个取值=event.read=403 event.manage=403 space.booking.read=403 space.booking.write=403 space.resource.manage=403 content.publish=403 front.visitor.read=403 crm.member.read=403 kb.article.read=403 kb.article.write=403 ai.assistant.use=403
[PASS] [AC4] 会所 B 的 records 探针同样 403 | 状态=403
[PASS] [AC4] 反向对照：会所 B 员工本人 200、切到 A 则 403（否则「一律 403」也能通过） | B员工在本所=200 切到A=403

## 范围类证据（非 AC，属交付物完整性）

复核命令：python tools/verify.py   （看 [范围] 行）
实际输出原文：
[PASS] [范围] role_matrix.yml 与 seed 的权限清单逐项相同（防止两处各写一份漂移） | 矩阵允许=11 seed允许=11 矩阵禁止=12 seed禁止=12
[PASS] [范围] 11 个允许项的数据范围逐个等于工单点名值 | 逐项=event.read=site event.manage=site space.booking.read=site space.booking.write=site space.resource.manage=site content.publish=site front.visitor.read=site crm.member.read=site kb.article.read=org kb.article.write=self ai.assistant.use=self
[PASS] [范围] pytest 全部通过且计数自洽（参数化逐项展开） | PASSED 行=50 passed 汇总=50 FAILED=0 退出码=0
[PASS] [范围] JUnit XML 报告存在、可解析且 0 失败 | 用例数=50 失败=0 体积=6157 字节 路径=report\junit_ops_specialist.xml
[PASS] [范围] 工单点名的交付物逐项存在且达到最小体积 | 逐项=test_role_ops_specialist.py=10050 role_matrix.yml=805 junit_ops_specialist.xml=6157 README.md=4490 ACCEPTANCE.md=8725 DATA_PROVENANCE.md=2310 缺项=0 []
[PASS] [范围] 文本交付件全部为纯 LF（无 CR 字节） | 含 CR 的文件=0 []
[PASS] [范围] 交付物中不出现客户名称（逐文件扫描，0 命中） | 扫描文件=43 命中=0 []

## 附录：JUnit XML 报告

复核命令：python tools/gen_junit.py
报告路径：report/junit_ops_specialist.xml（48 例 / 0 失败，可被 CI 直接解析）
