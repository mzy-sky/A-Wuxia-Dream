> **v2.0.0 增补**：Net 新增三骰与 loadout 协议（`host_dice`/`guest_dice`/`first_side`、`host_loadout`/`guest_loadout`、`rpc_set_loadout`、等级限制）。最新 `tests/run_lan_test.ps1` 结果为 **222 PASS / 0 FAIL**（v1.1 为 204）。下文第 1 节接口列表是 v1.1 版本说明；v2 完整增量见 `docs/V2.0_NOTES.md` / `docs/NET_CONTRACT.md`。

# 局域网联机 Net — 实现与自测记录

日期：2026-12-15  
引擎：Godot 4.8.stable.steam.6b1d9928d  
可执行文件：`godot`（Godot 4.8）  
交付：`scripts/autoload/net.gd`（autoload 名 `Net`）、`tests/test_lan.gd`、`tests/run_lan_test.ps1`、`docs/NET_NOTES.md`。未改 `project.godot` 或其它人的文件。

---

## 1. 接口完成度（对照 docs/NET_CONTRACT.md）

- 常量：`GAME_PORT := 28777`、`DISCOVERY_PORT := 28778`。
- 状态：`phase`（idle | connecting | in_room | in_battle）、`is_host`、`room: Dictionary`、`my_name`、`my_hero := "mo"`、`discovered_rooms: Array`，名字/默认值均与契约一致。
  - 额外提供 `var local_ips: Array[String]`，并且 `room["local_ips"]` 附带本机 IPv4 列表（契约允许 room_changed 附带 local_ips）。其余 room 字段与契约完全一致：
    `room_name, port, host_name, host_hero, host_ready, guest_name, guest_hero, guest_ready, has_guest, status`。
- 信号：11 个，名字与参数类型完全按契约
  （room_changed、phase_changed、battle_started、remote_battle_action、battle_state、battle_ended、battle_returned、peer_left、discovery_changed、status_changed、error_occurred）。
- 公共方法：15 个，签名与契约一致
  （host_room、join_room、set_my_hero、set_my_ready、start_battle、leave_room、get_local_ips、start_discovery、stop_discovery、is_discovering、send_battle_action、send_battle_state、send_battle_end、request_return_room、host_return_room）。
- RPC 方法（全部 `@rpc("any_peer", "call_remote", "reliable")`，均不以 `_` 开头）：
  `rpc_hello`、`rpc_rejected`、`rpc_sync_room`、`rpc_set_hero`、`rpc_set_ready`、`rpc_start_battle`、
  `rpc_battle_action`、`rpc_battle_state`、`rpc_battle_end`、`rpc_return_room_request`、`rpc_return_room`。
  每个 RPC 都先校验 `multiplayer.is_server()` / `multiplayer.get_remote_sender_id()` / `is_host` / `phase` / 参数类型，非法调用直接 return。
- 契约行为 1–9 全部实现，并由下面 5 个 headless 进程实测通过（部分实现细节见第 3 节）。

---

## 2. 自测：命令与实测结果

### 2.1 运行

在工程根目录：

```powershell
cd a-wuxia-dream
powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1
# 可选：显式 Godot 路径 / 保留本次日志目录（%TEMP%\wuxia_lan_test_<guid>）
powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1 `
  -Godot godot -KeepLogs
```

`run_lan_test.ps1` 用 `System.Diagnostics.Process` 起 5 个 headless Godot 进程（`--headless --path <工程> --script res://tests/test_lan.gd -- --role=... --run-dir=<临时目录>`），
进程之间用 `--run-dir` 下的 marker 文件（host_ready / host_seen_guest / guest_joined / reject_done / host_ck_return / client_ck_return / action3_received / host_after_disconnect / client_done / host_rehosted / client_rejoined / host_final_leave / client_saw_host_left）同步，不靠固定 sleep。
脚本按每个进程的 `exit code == 0` 且输出包含 `RESULT: PASS` 判定通过；有 orchestrator 错误、进程超时或缺失都算 FAIL 并退出 1。

单角色也可手动跑（正常由脚本编排，不要单独跑）：

```powershell
& godot --headless `
  --path . --script res://tests/test_lan.gd `
  -- --role=host --run-dir="$env:TEMP\wuxia_manual"
```

> 前置：工程需有 Godot 的全局类缓存（`.godot/global_script_class_cache.cfg`），否则 headless 下 `GameData` 会报未声明。
> 本机执行过一次 `godot --headless --path . --import` 生成了 `.godot/`。这是自动缓存目录，不属交付源文件。

### 2.2 五个进程各自验证什么

| 角色 | 验证内容 | 断言数 |
|---|---|---:|
| host | 建房/初始 room→hello→房间双向同步→未 ready 拦截→准备→两局对战→动作/状态/结束转发→请求回房→再来一局→客人断线清理→leave_room→立刻重开→再让客人入房→房主主动离开→收尾 | 84 |
| client | UDP 发现(1.4s)→加入→connecting→in_room→改命格/准备→两局对战→动作→状态→结束→request_return_room→battle_returned→再来一局→对战中 leave_room→再次发现→再入房→server_disconnected 清理 | 88 |
| reject | 房间已有客人时第三人 join → rpc_rejected("房间已满") → error_occurred → 清理；房主房间不受影响 | 11 |
| busyhost | 端口 28777 被占时 host_room() 返回 `{ok:false,error}` 且状态清理、无信号 | 6 |
| timeout | 空 IP 同步失败；连接中 leave_room 可取消且无迟到错误；房主退出后 join 约 5s 超时 → error_occurred、清理、phase_changed | 15 |

### 2.3 最近一次实际结果

命令：`powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1`（2026-12-15，Godot 4.8.stable.steam.6b1d9928d）

```text
=== WUXIA LAN TEST ===
project: .
run dir: $env:TEMP\wuxia_lan_test_<guid>
godot:   godot

[host] RESULT checks=84 failures=0 elapsed_ms=3890
[host] RESULT: PASS
[busyhost] RESULT checks=6 failures=0 elapsed_ms=2
[busyhost] RESULT: PASS
[client] RESULT checks=88 failures=0 elapsed_ms=3268
[client] RESULT: PASS
[reject] RESULT checks=11 failures=0 elapsed_ms=22
[reject] RESULT: PASS
[timeout] RESULT checks=15 failures=0 elapsed_ms=5621
[timeout] RESULT: PASS

=== SUMMARY ===
  host      exit=0 OK
  client    exit=0 OK
  reject    exit=0 OK
  busyhost  exit=0 OK
  timeout   exit=0 OK
LAN TEST: PASS

EXIT=0  WALL_SEC=11.51
```

合计 **204 条 PASS 断言，0 条 FAIL**，整轮约 **11.5 秒**。最终版本（含全部新增断言）连续 2 次运行均为 `LAN TEST: PASS`；此前版本也多次连续通过。

> 唯一会出现在 stderr 的 `ERROR: Couldn't create an ENet host.` 来自 busyhost 用例（Godot ENet 内部对端口被占的报错，`net.gd` 捕获到 create_server 返回非 OK 后正确返回 `{ok:false,error}`，不是失败）。
> 超时用例实测 5010ms 触发（约 5s 契约），走的是 net.gd 的计时器分支（该环境 ENet 没有先发 connection_failed）。

### 2.4 关键断言摘录（来自实际日志）

```text
[host] PASS host: host_room() returns ok
[host] PASS host: room_changed emitted by host_room
[host] PASS host: guest joined via rpc_hello
[host] PASS host: guest set_my_hero(mo) synced via rpc
[host] PASS host: start_battle blocked when host not ready (phase in_room)
[host] PASS host: battle_started emitted locally (once)
[host] PASS host: battle config fields
[host] PASS host: remote_battle_action #1 received
[host] PASS host: action #1 payload
[host] PASS host: send_battle_state does not emit battle_state locally
[host] PASS host: send_battle_end does not emit battle_ended locally
[host] PASS host: rpc_return_room_request → host_return_room → battle_returned
[host] PASS host: both ready reset after return
[host] PASS host: round 2 in_battle, 2nd battle_started
[host] PASS host: peer_left after guest leave_room mid-battle
[host] PASS host: peer_left reason text
[host] PASS host: phase in_room after guest left mid-battle
[host] PASS host: guest info cleared after disconnect
[host] PASS host: leave_room does not emit peer_left for self
[host] PASS host: can host again immediately after leave_room (port reused)
[host] PASS host: guest rejoined the re-hosted room
[host] PASS host: full phase_changed sequence: ["in_room", "in_battle", "in_room", "in_battle", "in_room", "idle", "in_room", "idle"]

[client] PASS client: UDP discovery found the room
[client] PASS client: discovery stops by its deadline
[client] PASS client: discovery entry has all contract fields
[client] PASS client: discovery host_ip non-empty (127.0.0.1)
[client] PASS client: room sync → phase in_room
[client] PASS client: battle_state #1 payload
[client] PASS client: battle_ended payload
[client] PASS client: request_return_room → battle_returned
[client] PASS client: ready flags reset after return
[client] PASS client: 2nd discovery shows has_guest false / waiting
[client] PASS client: peer_left reason 房主已断开连接 (got ["房主已断开连接"])
[client] PASS client: phase idle after server_disconnected
[client] PASS client: full phase_changed sequence: ["connecting", "in_room", "in_battle", "in_room", "in_battle", "idle", "connecting", "in_room", "idle"]

[reject] PASS reject: error text 房间已满 (got ["房间已满"])
[reject] PASS reject: phase_changed connecting→idle: ["connecting", "idle"]
[busyhost] PASS busyhost: host_room fails when port 28777 is in use
[timeout] PASS timeout: elapsed 5010 ms within budget
```

### 2.5 覆盖矩阵（契约行为 → 实测）

| 契约要求 | 实测断言 |
|---|---|
| 创建房间 ENet 28777、初始化 room、emit signals | host_room ok；phase in_room；room 全字段；room_changed/phase_changed 各 1 次；local_ips；端口被占 → busyhost |
| 加入 → hello（已有客人则拒绝）→ 填 guest → 广播 → 客人 in_room | client connecting → in_room；host 看到 guest_name/hero；reject 进程收到 `房间已满`；host 房间未被破坏 |
| 房主权威 + set_my_hero/set_my_ready 双方向同步 | host set hero qing→guest；guest set hero mo→host；guest ready→host；host ready→guest；room_changed 字段逐步核对 |
| 双 ready + start_battle → config、双方 in_battle、battle_started 不重复 | host 一次 + guest 一次 battle_started；config == {host_name, host_hero, guest_name, guest_hero}；status battle |
| battle_action 客人→房主（仅服务端、仅当前客人） | action #1/#2/#3 payload 完全一致；guest 本地不 emit remote_battle_action；host send 不本地 emit |
| battle_state 房主→客人；battle_end 房主→客人 | state #1/#2 payload 完整一致；host 不本地 emit；battle_ended payload 一致 |
| request_return_room：客人请求 → 房主 host_return_room → 双方回 in_room、ready 重置、battle_returned | 双方 phase in_room、status waiting、host_ready/guest_ready false、guest 信息保留、双方 battle_returned |
| 再来一局 | 第 2 次双方 ready → start_battle → battle_started 第 2 次 → 第 2 局 action #3 送达 |
| 房主断线清理（peer_disconnected） | 客人对战中 leave_room → host peer_left("对方已断开连接")、in_room、status waiting、guest 信息清空、phase_changed |
| 客人断线清理（server_disconnected） | 房主在房内时 leave_room → guest peer_left("房主已断开连接")、idle、room {}、room_changed({})、phase_changed(idle)；之后可 join |
| 超时 ~5s / 清理 / error_occurred | 5010ms；error_occurred 精确文案；phase_changed connecting→idle；room {}；之后再次 join 正常发起 |
| leave_room 任何状态、清理、不给自己 peer_left | 连接中 / 对战中 / 房间内 / 已 idle 调用；idle 时 no-op 无信号；重开端口复用；不给自身 peer_left |
| UDP 发现（1.4s、去重、最后列表、不发现自己） | 收到 WUXIA_DISCOVER 应答 → discovered_rooms 六字段；按 host_ip+port 去重；discovery_changed 首/中/末；is_discovering 到时变 false；host 调 start_discovery 被禁用 |
| 未 ready 不能开始 / 无客人不能开始 | host 未 ready 时 start_battle → 不产生 battle_started、phase 不变、error_occurred；无客人同理；host 调 start_discovery 无效 |

---

## 3. 实现说明与与契约字面的差异（重要）

以下 3 点是实测 Godot 4.8 后主动做的调整，**公共接口/信号/状态名没有改**；都已由上面测试验证。

### 3.1 Godot 4.8 客户端 peer id 是随机数，不能写死 peer 2
实测（探针 + 测试）：第一个客人连接后，房主 `peer_connected` 收到的 id 是随机 32 位整数（如 `1452640007`），不是 2；客户端看到的服务端仍是 `1`，`rpc_id(1, ...)` 正常。
因此契约里 "发送者应为 peer 2" 实现为：`rpc_hello` 时记录 `_guest_peer_id = multiplayer.get_remote_sender_id()`，
之后 `rpc_battle_action` / `rpc_set_hero` / `rpc_set_ready` / `rpc_return_room_request` 一律校验 `sender == _guest_peer_id`。
不要在任何 UI/测试里假设 peer id == 2。

### 3.2 `create_server(GAME_PORT, 2)` 而不是字面的 1
契约字面是 `ENetMultiplayerPeer.create_server(28777, 1)`。但 Godot 4.8 的 ENet 只在还有空余连接槽时才完成新连接握手；
`max_clients=1` 时，房间已满的第二位客人根本连不上（只会 5 秒超时），永远到不了契约要求的 `rpc_rejected("房间已满")`。
所以写成 **2 个连接槽 + 业务层仍只接受 1 位客人**：
- `_guest_peer_id` 唯一；已有客人/战斗中再收到 `rpc_hello` → `rpc_id(sender, "rpc_rejected", "房间已满")`，并 0.3s 后断开该连接；
- 连上却一直不 hello 的连接 3 秒后回收；`get_peers()` 里非当前客人的 peer 不能送 action（sender 校验）；
- 实测：reject 进程 → error_occurred("房间已满")、phase idle、room {}；房主房间完全不受影响；正常双人流程通过。
如果坚持字面 max_clients=1，`reject` 用例会变成 5s 超时而不是 "房间已满"。若 lead 决定接受没有"房间已满"提示的体验，可把 `MAX_CLIENT_SLOTS` 改回 1（其余逻辑不变）。

### 3.3 房主 → 客人用 `rpc_id(_guest_peer_id, ...)` 定向，不广播 `rpc(...)`
契约文字是"广播 rpc_sync_room / rpc_start_battle"。由于 2 个连接槽临时可能出现"未通过 hello 的连接"，
若用 `rpc()` 会把 room / 对局 state 发给非客人。单客人下定向与广播等价，且更安全。
涉及：`rpc_sync_room`、`rpc_start_battle`、`rpc_battle_state`、`rpc_battle_end`、`rpc_return_room`、`rpc_rejected` 的发送端。
客人 → 房主仍按契约 `rpc_id(1, ...)`。

### 3.4 其它行为细节（契约未写明，供 UI 对接）
- **同步顺序**：host 发起开始：`room_changed → phase_changed("in_battle") → battle_started`；guest 同序（先收到 sync/start RPC）。`host_return_room`：host 本地 `room_changed → phase_changed("in_room") → battle_returned`；guest 先 `room_changed`（sync）再 `phase_changed("in_room") → battle_returned`。
- 客人第一次 `rpc_sync_room` 时设 `phase = "in_room"` 并 emit `room_changed` + `phase_changed`；之后只更新 room（`room_changed`）。
- **同步失败语义**：`host_room` / `join_room` 的同步失败（端口被占、IP 为空、create 失败）只放在返回的 `{ok:false,error}` 里，**不额外 emit error_occurred**（避免返回+signal 双 toast）；异步失败（connection_failed、5s 超时、rpc_rejected）才 emit `error_occurred`。`join_room` 返回 ok=true 不代表已连上，要等 `in_room` 或 error。
- **start_battle 守卫**：不是 host / phase 不是 in_room 时静默 return；无客人 → error_occurred("还没有对方加入房间。")；host 未 ready → "请先准备。"；客人未 ready → "对方尚未准备。"（main.gd 把 error_occurred 接 toast，所以按钮该 disable 时最好别调用）。
- **断线清理**：房主侧只处理 `_guest_peer_id` 的断开（其它 peer 断开忽略）。客人对战中离开 → host `phase=in_room, room.status=waiting`、清空 guest_name/guest_hero/guest_ready/has_guest、emit `peer_left("对方已断开连接")` → `room_changed` → `phase_changed`。**host_ready 不会被断线清掉**（重新来客后保持原值）；`host_return_room` 才把双方 ready 清 false。
- **客人 server_disconnected**：清回 idle/room {}，emit `peer_left("房主已断开连接")` → `room_changed({})` → `phase_changed("idle")`；`discovered_rooms` 保留。`leave_room()` 不 emit peer_left，清回 idle/room {}，保留 my_name/my_hero/discovered_rooms；若当时在 discovery 中会先 stop_discovery（emit 最后列表）。
- **room 快照**：`room_changed` 传的是 `room.duplicate(true)` 副本，可随意读不要原地改。`room` 额外带 `local_ips`（host 与同步到 guest 的都带）。
- **room 缺省值**：空 player_name → "无名侠客"；空 hero → "mo"；空 room_name → "<玩家名> 的房间"；名字/hero 截断到 24 字符（保证 host 配置与 guest 校验一致）。
- **discovery**：`start_discovery` 会先清空 `discovered_rooms` 并 emit `discovery_changed([])`；到时自动 stop 并 emit 最后列表；`stop_discovery` 幂等；`is_host` 时 `start_discovery` 直接 return（不发现自己的房间）。UDP bind 失败 → 不崩溃、不 emit error_occurred，只 emit `status_changed("无法搜索局域网，请手动输入房主 IP")`。每次 start 发送目标：255.255.255.255、127.0.0.1、get_local_ips() 的各 IPv4，每 250ms 一轮。
- **同机测试的双条目**：因按契约以 `host_ip+port` 去重，而在同一台机上同时收到局域网 IP 和 127.0.0.1 两种响应，实测 `discovered_rooms` 会有两条（`10.81.168.23:28777` 与 `127.0.0.1:28777`，同 room）。上游 UI 若想一台机只出一张卡，可再按 `room_name+host_name+port` 合并；不要改我们的去重键（契约写的 host_ip+port）。真局域网跨机通常只会有一条。
- **local_ips**：`get_local_ips()` 返回 IPv4、去掉 127.* 和 0.0.0.0，按 192.168.* → 10.* → 172.* → 其它 → 169.254.* 顺序；若没有其它 IPv4 才返回 ["127.0.0.1"]。
- **status_changed** 文案（仅提示用，UI 可自行覆盖）：房间已创建，等待对方加入 / 正在连接房主… / 已连接房主，正在进入房间… / 已加入房间 / 对局开始 / 已回到房间，请重新准备 / 对方已断开连接 / 房主已断开连接 / 已离开房间 / 正在搜索局域网房间… / 搜索结束，共发现 N 个房间。
- **安全校验**：`rpc_hello`（is_host、is_server、sender>1、名字 hero 清洗）、`rpc_set_hero/rpc_set_ready`（is_host、is_server、sender==guest、in_room、类型）、`rpc_start_battle/rpc_sync_room/rpc_rejected/rpc_battle_state/rpc_battle_end/rpc_return_room`（非 server、sender==1）、`rpc_battle_action/rpc_return_room_request`（is_host、is_server、sender==guest、in_battle）、`rpc_sync_room` 重建干净字段不直接信任原字典。非法/畸形 payload 直接 return，不会崩。

---

## 4. 已知限制 / 未验证

- 真双窗口 UI 流程（LAN 界面、BattleScreen 调 Net）由 lead 验收；本脚本用 headless 双进程 + 同一 autoload 真 ENet/UDP，未点 UI。
- 真跨机局域网（多网卡、Windows 防火墙弹窗、广播被路由器/AP 隔离）未在本机验证。可手动输入房主 IP 走 ENet（端口 28777）；UDP 发现需放行 UDP 28778（广播）。同机自测的发现只证明了 loopback + 本机局域网 IP 的往返。
- ENet 的 `connection_failed` 信号分支没有单独触发到（本环境对空端口是走 net.gd 的 5s 计时器）；两条路径代码共用同一个 `_fail_client_connect`。
- 恶意第三方 RPC 的对抗性发送未做专门进程测试（防护代码是手写校验，已 code review；正常客户端/被拒客户端流程已验证）。
- 不支持 >1 位客人、重连/掉线续局、版本校验、加密；契约本身也没要求。
- 同机自测时 `discovered_rooms` 有两条同房条目（见 3.4），UI 可选择再合并。
