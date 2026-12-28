# 通用生产任务接续引擎

本仓维护接续引擎。[工程验收 CLOU-166](http://10.207.56.3:3000/cloud-work/issues/CLOU-166)保留原范围。凡人新件按[项目分工](https://github.com/CF-FE/fanren-work/blob/main/deployment/workspace-prompts/fanren-project.txt)与原卡指定版本执行，已有绑定不自动换版。

## 当前运行边界

旧 Mac 音频生产接续已退役。原登记器仍按原号处理登记和反馈，音频回调不再派工。封面继续使用原封面适配器及独立授权。原有停令、已消费额度、未决结果不变。当前 V3 配音由[项目音频岗](https://github.com/CF-FE/fanren-work/blob/main/deployment/fanren-audio/host416.md)独立负责，不能使用本文的历史发行制作音频。

- [旧音频退役和只读对账](retired-audio.md)记录原号核查方法与实际验证。
- 平台仓根目录执行 `../decision-service/.venv/bin/python -IB deployment/production_cycle/install.py compare` 校验当前发行。执行 `../decision-service/.venv/bin/python -IB deployment/production_cycle/rehearse.py` 做离线拒绝与封面分流测试。
- 不再支持旧音频整包装配、启用、旧决策重放或从备份重启。出现异常只核原件，保留账本。

- 封面沿 cover-cycle propose、resume、claim、finish、inspect。同版独审确认为未达标并核到有效提案、额度后才续派。设计师原 Run 领用，按[封面指引](https://github.com/CF-FE/fanren-work/blob/main/docs/references/15-series-cover-consistency.md#生产与核收入口)交三张同版 PNG。额度约束到派发和领用，实际生成调用次数另核工具记录。

## 历史验收记录

[旧生产接续手册](https://github.com/CF-FE/multica-platform/blob/7b7dbc3adc1b9e658c185c03398b2d87a645a13a/deployment/production_cycle/README.md)仅供追溯，原命令已失效。

### CLOU-125 同号恢复实测（2026-12-11）

原负责人 Run 01a2649e-5b01-7466-b60d-85c9ab8899f7 启动一次恢复。原登记 eb6515e9-6c85-5dc2-8074-0f50d591d18e、原决策 b2e218be-1612-4afa-826a-085c307ee7a9 均未更换。建议、采用按 r3、r4 写回，执行目标保持 r2。原负责人在 [CLOU-120](http://10.207.56.3:3000/cloud-work/issues/CLOU-120#comment-01a264a1-c63d-7858-b490-b5f477eedfdc) 领到 GPU0 窗后，由受管入口继续。Win 实际动作键为 eb6515e9-6c85-5dc2-8074-0f50d591d18e/r2/T028_000_026/generate_custom_voice/1。PID 27292，调用一次，退出 0，[归窗](http://10.207.56.3:3000/cloud-work/issues/CLOU-120#comment-01a264a4-7fef-7c3f-80a2-43b1c3e8dc6e)。

[原卡执行附件](http://10.207.56.3:3000/cloud-work/issues/CLOU-125#comment-01a264a4-853f-7d19-b5b1-fc601e3aa083) 与 Win 文件均为 372524 字节，SHA-256 为 48728bf9dbedd2929f97ac8b7f12665e849f20d08b9772e4cf0f8d7c7287c004。总长 7.76 秒，有效 7.50 秒，语速 68.3404%，低于 80%。r6 记首个实际动作，result 首次 ConnectTimeout，原事件补送成功，r7 已读回，无待送。验证范围为显式同号恢复、原负责人领窗、原票单次执行和回账。质量另验，不因语速不合格自动放宽标准或复用已耗额度。

## CLOU-166 工程验收收尾（2026-12-11）

[工程卡](http://10.207.56.3:3000/cloud-work/issues/CLOU-166) 验收共用引擎、原账连续性和受管入口。Decision Service 提交 28762cd5d6abe2ee10e29b6f478429d066b55b43。mac-work 读回活动引擎 173e226a92246b035d8ec26fd2a67816b2a83f7181be8d6b421a98ff1d9e80b5，原账共 14 笔音频、1 笔封面，两处待送均为 0，未见占用槽。Win 独审并发实测见 [DSH 记录](https://github.com/CF-FE/workflow-by-multica/blob/main/deployment/dsh-ops/review-workspace.md)。

- [125 独审及回账](http://10.207.56.3:3000/cloud-work/issues/CLOU-125#comment-01a264ac-6fec-7919-bfdf-248a99b8b77f) 已核登记 r7、当前观测 r1、not_met。独审核实测量，未听核。按暂停重录安排停用单次 renew 唤醒 01a264ab-864d-73c7-9b4f-19bfea3c9105，触发 0 次。
- [122 封面回账](http://10.207.56.3:3000/cloud-work/issues/CLOU-122#comment-01a26493-f33b-7bb2-b565-0f921617a1bb) 已核 r13 沿原登记补证至 r5、当前观测 r1、not_met。160px JPEG 首读未达标，无损 PNG 首读待核，内部仍用 r12。
- 服务测试 254 项、接续及适配器测试 7+14+21 项、审核工具测试 4 项通过。同号恢复四组回放、切换及回退演练通过。上述业务退件保留原结论。

## 从现有项目迁移与新项目接入

见[分期规划](https://github.com/CF-FE/multica-4-dot/blob/ddda1ca4d5828893203d5039815db302144d711f/docs/archive/%E5%B7%A5%E4%BD%9C%E6%B5%81%E4%B8%8E%E6%8E%A5%E7%BB%AD/production-continuation-plan.md)与[凡人原件验收](https://github.com/CF-FE/multica-4-dot/blob/ddda1ca4d5828893203d5039815db302144d711f/docs/archive/%E5%B7%A5%E4%BD%9C%E6%B5%81%E4%B8%8E%E6%8E%A5%E7%BB%AD/production-continuation-acceptance.md)。通用包使用 Python 3.11+ 标准库，安装到本项目自己的发行目录，避免改变旧进程和其他项目的 Python 模块解析。Mac 上仍沿用原登记器和适配器。导出不携带任何项目的场景表、凭据、模型、生产入口、数据库或媒体。

```sh
py=../decision-service/.venv/bin/python
dst=$(mktemp -d)
"$py" -IB deployment/production_cycle/export_core.py "$dst/core.zip"
"$py" -IB -m zipfile -e "$dst/core.zip" "$dst"
"$py" -IB "$dst/production_cycle/project_probe.py" "$workspace_id" "$project_id" "$other_project_id"
```

导出时在临时目录对解包文件运行契约测试，文件已存在时拒绝覆盖。目标宿主独立比对归档摘要。目录探针只读目标项目和现任主责，模拟双向错投。它只能证明目录可见和路由隔离，不会修改权限。生产接入按以下模板逐项核对，优先使用项目既有来源。

| 接入项 | 项目提供 | 通用入口和验收 |
| --- | --- | --- |
| 项目与场景 | 受信启动器给出 workspace_id、project_id 和允许的场景映射。角色从原生目录读取 | engine.route_snapshot 只匹配同域自然样本。归档、禁用、撤权、角色变化须由宿主在写前重核 |
| 历史与原件 | 版本、原登记、唯一后继、冻结范围、附件下载限制、当前规则和实测方法 | engine.unique_successor、history.scan_history、evidence。歧义、变化或缺件停在核账；命中后按项目规则交验 |
| 审核与回账 | 完整线程、原始触发、目标岗位、按项目限定的 Run、登记回执和待送数 | handoff_trace.trace 与 outcome.summarize。回复、结果、观察、签认分别读回。禁止把回帖自动解释为通过 |
| 签认与采用 | 负责人原生签认、原包下的独审回件、项目授予的审核身份、目标索引及原子写入入口 | selection.derivative_review 核独审来源。selection.continue_signed 先查同一签认和选版，缺项只提交一次，丢回执只读原索引。适配器必须核对版本、变换、实物与写前权限，提交返回值来自正式读回。详见[凡人验证](../fanren-audio/role-scopes.md#发布回退与证据) |
| 执行与恢复 | 沿唯一写者实现 Adapter 的 lookup、authorize、reserve、submit、receipt。使用工作区、项目、原登记和动作等限定原子认领键 | engine.dispatch_once。先核原受理，认领竞争只有一个胜者，响应丢失或异常只按原号对账。重复提交不得新增效果 |
| 上线 | 先用隔离账回放，确认原写者、存量和在途，再选择原入口切换。旧账可读、已领可交、未知不重放 | 用本目录 test_project_contract.py 替换为目标真实适配器的隔离实现，再验旧领新交、回退、角色换任、额度耗尽。保留原命令、旧版及摘要 |

凡人原卡获权后，以下入口只返回本地登记和观察，不向线上补送。若已回退到旧发行，勿调用新版子命令。

```sh
root=$HOME/.config/decision-service/fanren-cover
IFS= read -r selected < "$root/production/active" &&
  "$py" -IB "$root/production/$selected/production_cycle/entry.py" inspect-result "$registration_id"
```

原接续包的 handoff_trace.py 随发行冻结。新件交接核验沿[协作仓接口](https://github.com/CF-FE/workflow-by-multica/blob/main/deployment/production_cycle/handoff_trace.py)和[项目仓回程程序](https://github.com/CF-FE/fanren-work/blob/main/deployment/dsh-ops/review_return.py)的原卡定版。复盘禁用 --recover、--apply 及任何生产子命令。
