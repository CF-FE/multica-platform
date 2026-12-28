# Mac 旧音频接续退役与原号对账

2026-12-28。工作区原卡 CLOU-120、121、122、123、125 均已完成。核查时项目无活动 Run，旧命令无启用中的定时委派，未发现相关在途进程，Guard 无有效未耗票，两个待送队列均为零。四条旧登记仍待观察，保留原状态。退役不签发授权、不更改原卡、账本或停令。

## 可用查询

在 mac-work 原维护账号下，用本机原登记 UUID 查冻结回执。结果按原件解释，缺观察、失败或未知不重试。该查询只打开本地原库，不取凭据或访问 Windows。

```sh
"$HOME/.config/decision-service/fanren-cover/audio-cycle" inspect "$REGISTRATION_ID"
```

在 win-work 原维护账号下使用[受限只读索引](../fanren-audio/release/win/retired-audio-audit.py)。按原登记、Run、授权或 Job 核所有匹配，Job 可能对应多次 Run。匹配失败、文件变更、终态不完整时停查原件，不补录。此工具只覆盖下述 37 件。先核全部终态摘要及来源、Job、Run、授权、登记号配对，再按指定原号筛选。终态基线 f674d83e 在退役前后核对一致，映射基线 9cc58b5e 取自退役复核现场，只用于发现后续变化。

```powershell
$reader = 'D:/fanren-workspace/audio-speed-runtime/retired-audio-audit.py'
& "$HOME/.local/bin/python3.11.exe" -IBS $reader --summary
& "$HOME/.local/bin/python3.11.exe" -IBS $reader --id $originalId
```

## 退役实证

- 原 Mac 活动发行 a3988dd8 含 37 件。role_record 通过 role_window 开窗，role_package 向 Windows 分发，win_role 通过 role_cast 调用 managed_voice。原 role-check 也依赖整包，不能再作核账入口。候选 5d8249ea 未启用。
- 现行 cc877677 共 14 件，保留通用接续、登记回执和封面分流。旧版音频 after 无派发，显式派录、签认、恢复、旧单票转发及重装均拒绝。登记器和封面仍按原权限办事。26 套旧发行移至原账号下 fanren-cover/retired-audio-a3988dd83d503757/releases，旧脚本仅作历史核证。不可把旧目录放回运行路径。
- Mac 原库 18 条登记和 16 条授权使用记录。切换前后逐条比较结果，14 条观察已回执，4 条 awaiting_result 未改写。切换时数据库 SHA-256 为 `10bdf9524bf8d4821044616224ef4dc17ba0a1d241d2a75aefc3fd507f65b0c5`。后续正常登记可能改变总数和摘要。
- Windows 唯一旧角色包 b83b3331 与旧单票桥各四个入口改为拒绝标记，八项拒绝均已验证。只读封存 retired-mac-audio-20261228.zip 摘要 `df1a67f8b6fbd4b7e4f0fb8d229726a6f431d0b058fe7163d48aa3b2ab02407f`。只读索引核 11 个单票、17 个 122 角色件、9 个 123 角色件，36 件进程退出码为零、1 件非零，不代表内容质量或业务验收。12 组原号查询通过，未知号拒绝。
- [V3 项目音频岗](https://github.com/CF-FE/fanren-work/blob/main/deployment/fanren-audio/host416.md)使用不同的受管副本，未动其程序、停令或未决记录。平台仓同名旧实现留作兼容核证，禁止用原桥重建生产。

## 复验

平台仓执行 `../decision-service/.venv/bin/python -IB deployment/production_cycle/install.py compare` 复核现行文件、封存原件和可查回执。隔离验证使用 `../decision-service/.venv/bin/python -IB deployment/production_cycle/rehearse.py`。故障时停相关写入，先保留原账和现场，按原号核对。只修复只读发行或单独获准的现行入口，禁止自动恢复旧写者、重放旧任务或重置次数。
