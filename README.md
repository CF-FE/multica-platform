# Multica Platform

本仓维护 Multica 接入、授权、回程和运维组件。项目交付与协作规则统一在 [Workflow by Multica](https://github.com/CF-FE/workflow-by-multica) 维护。[V3 岗位与契约](https://github.com/CF-FE/workflow-by-multica/tree/main/docs/v3) · [平台升级清单](docs/multica-upgrade-checklist.md) · [来源、配置与回退](docs/platform-handover.md)

| 工作 | 维护入口 |
|---|---|
| MCP、原卡、鉴权与发布 | [服务端](mcp/README.md) · [发布与回退](deployment/multica-backend/README.md) · [云端插件](plugin/README.md) |
| 执行授权与权限核验 | [Guard](authorization/README.md) · [内部签认](authorization/docs/delegation.md) · [运行手册](authorization/docs/operations.md) |
| 决策、T5 与接续 | [决策回程](docs/decision-recall-loop.md) · [恢复制品](deployment/decision-loop/build-recovery.sh) · [T5](deployment/t5-handoff/README.md) · [接续引擎](deployment/production_cycle/README.md) |
| 接入与排障 | [项目解阻](docs/unblock-operations.md) · [补报](docs/tencent-run-reporter.md) · [项目记忆](deployment/hindsight/README.md) · [签名](deployment/workspace-signing/README.md) |
| 运维与恢复 | [JP 备份](deployment/jp-backup/README.md) · [Multica 升级](docs/tencent-upgrade.md) · [候选验证](scripts/check_multica_candidate.py) |

## 在本地复核

从同一父目录检出本仓、[decision-service](https://github.com/CF-FE/decision-service)、[task-mailbox-mcp](https://github.com/CF-FE/task-mailbox-mcp) 和需要业务联调时的 [fanren-work](https://github.com/CF-FE/fanren-work)。在本仓根使用已配好 MCP 测试及 Decision Service 依赖的 Python 3.11 环境。T5 的测试子进程按相邻目录查找测试组件。

```sh
py=../decision-service/.venv/bin/python
PYTHONPATH="$PWD/mcp" "$py" -B -m unittest discover -s mcp/tests -q
PYTHONPATH="$PWD/mcp:$PWD/authorization:$PWD" "$py" -B -m unittest discover -s tests -q
PYTHONPATH="$PWD/authorization:$PWD" "$py" -B -m unittest discover -s authorization -q
"$py" -B -m unittest discover -s deployment/jp-backup -q
"$py" -B ../decision-service/tests/integration/verify_v2_handoff.py --multica-root "$PWD"
```

数据库用例按 [Guard 隔离演练](authorization/README.md) 单独运行。离线测试不使用生产凭据。运行中服务、宿主配置、台账、在途授权与验收均应单独读回。
