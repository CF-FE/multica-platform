# 平台维护与迁入边界

2026-12-27 从 CF-FE/multica-4-dot 的公开提交 `ddda1ca4d5828893203d5039815db302144d711f` 选择平台源码、契约测试和发布手册，以全新历史接管。旧提交仅用于查证。平台发行锁定本仓完整提交；历史手册中旧仓的 SHA 不属于本仓历史。

## 维护来源

- [workflow-by-multica](https://github.com/CF-FE/workflow-by-multica) 维护岗位、项目规范、协作与后端 Skill、Guard 使用说明、项目五包、契约发布、工作目录安全和 416 受管安装包。旧单集看护、业务素材和现场授权不随本仓分发。
- 平台以自包含的构建和测试为目标。MCP 的清单解析器沿用仓内相对软链，发布脚本会解引用。清单解析器、授权 Skill 和插件 Skill 作为固定兼容输入保留，来源见[输入摘要](platform-inputs.tsv)。规则变更先在工作流仓定版，再按需核合同、版本与摘要更新平台副本。禁止把固定副本直接当作线上最新挂载。
- 保留决策回程、封面和原单票受管语音桥依赖的适配器。Win 单票桥与 416 岗位安装包是不同制品，不能交叉使用授权或启动路径。旧单票桥的历史对账输入与登记样本由原受管环境提供。使用 test_managed_approval_id.py 时依次传入已装配的脚本目录和经批准的隔离夹具目录。生产接续、Guard 和 Hindsight 的业务地址、项目授权范围按部署时的原登记核对。
- 保留 Hindsight bank ID `multica-4-dot`，切换 Git 来源时不新建同名镜像、不重写原案例。三队更新入口见[工作流仓小队维护](https://github.com/CF-FE/workflow-by-multica/blob/main/deployment/hindsight/squad-index.md)。

## 运行配置与放行

本仓不含 .env、有效授权表、私钥、令牌、运行库、业务策略快照或真实终态回件。Guard 的 bindings、readers、coverage 只含空表，**不得用空表覆盖现场**。在受保护的独立发行目录装配并核实以下输入，缺项只暂停相应发行。

| 组件 | 外部输入及验证 |
|---|---|
| Guard | bindings.json、readers.json、coverage.json、endpoint.json、semantic.json、reference.json 和必要的网络规则。核对当前有效授权、原号、撤销状态、读取范围与摘要。测试用的合成授权不写入发行目录。 |
| 生产接续与封面 | fanren-audio/role_scopes.json、assembly/binding.json、fanren-cover/policy.json、已核原件和外部节奏配置。test-policy.json 只用于测试。 |
| 单票语音桥 | 保留原号的 speed_evidence.json、原传输模块、Guard 适配、签名与现场策略。仅维护人按原单批准范围装配。 |
| 服务与备份 | 沿原实例取回配置和密钥，按组件手册逐个验证备份、恢复、就绪、原账和回退。仅发布仓库不会更新任何主机。 |

## 发布检查与恢复

仓内保留 [定时上游版本核对](../.github/workflows/check-multica-release.yml) 和 [手动隔离候选检查](../.github/workflows/check-multica-candidate.yml)。核对新仓工作流可见性、启用状态与运行结果后再停旧定时器。候选检查不会发布服务。使用原主机最后核准的制品与配置回退，不跨版补发、不重建在途授权。2026-12-28 已核旧仓归档、旧工作流禁用及本仓工作流启用。工作流启用与实际运行结果分别核验。本机历史目录保留。
