> **v2.0.0 增补**：
> - `room` 额外包含 `host_loadout` / `guest_loadout`。
> - `battle_started(config)` 额外包含 `host_loadout`、`guest_loadout`、`host_dice`、`guest_dice`、`first_side`。
> - `host_room(player_name, hero_id="mo", room_name="", loadout={})`、`join_room(ip, player_name, hero_id="mo", loadout={})`、`set_my_loadout(loadout)`。
> - `rpc_hello(guest_name, guest_hero, guest_loadout={})`；新增 `rpc_set_loadout(loadout)`；`rpc_start_battle` 校验 loadout 与三骰并重算 `first_side`。
> - 新规则：三骰定先手（双方各 3 枚 d6，累计大者先手，平手重掷）；双方携带 loadout；等级限制 `abs(host_level - guest_level) <= 1`。
> 完整增量见 `docs/V2.0_NOTES.md` 与文末「v2.0.0 协议增量」。

# 局域网联机模块接口契约（Autoload `Net`）

`scripts/autoload/net.gd` 注册为 autoload 名 `Net`（lead 负责 project.godot）。它只负责传输、房间状态与发现，不含 UI。ENet 端口 28777，UDP 局域网发现端口 28778。无外部依赖。

## 常量 / 属性
```gdscript
extends Node
const GAME_PORT := 28777
const DISCOVERY_PORT := 28778
var phase := "idle"      # idle | connecting | in_room | in_battle
var is_host := false
var room: Dictionary = {}    # 见下
var my_name := ""
var my_hero := "mo"
var discovered_rooms: Array = []
```
`room` 字段：`room_name`, `port`, `host_name`, `host_hero`, `host_ready:bool`, `guest_name:String` (无客人时 ""), `guest_hero:String`, `guest_ready:bool`, `has_guest:bool`, `status:"waiting"|"battle"`。

## 信号（UI 连接这些）
```gdscript
signal room_changed(room: Dictionary)
signal phase_changed(phase: String)
signal battle_started(config: Dictionary)      # {host_name, host_hero, guest_name, guest_hero}
signal remote_battle_action(action: Dictionary)
signal battle_state(data: Dictionary)
signal battle_ended(result: Dictionary)
signal battle_returned()
signal peer_left(reason: String)
signal discovery_changed(rooms: Array)
signal status_changed(text: String)
signal error_occurred(text: String)
```

## 公共方法（UI 调用）
```gdscript
func host_room(player_name: String, hero_id: String = "mo", room_name: String = "") -> Dictionary  # {ok:bool,error:String}
func join_room(ip: String, player_name: String, hero_id: String = "mo") -> Dictionary       # {ok:bool,error:String}
func set_my_hero(hero_id: String) -> void
func set_my_ready(ready: bool) -> void
func start_battle() -> void         # host only; 需要 has_guest & host_ready & guest_ready
func leave_room() -> void           # 任何状态都可调用，清理连接/发现/房间
func get_local_ips() -> Array[String]  # IPv4，去掉 127.*，若无则 ["127.0.0.1"]
func start_discovery(duration: float = 1.4) -> void
func stop_discovery() -> void
func is_discovering() -> bool

# 对战传输（由 BattleScreen 调用）
func send_battle_action(action: Dictionary) -> void   # 客人 → 房主；房主收到 emit remote_battle_action(action)
func send_battle_state(data: Dictionary) -> void      # 房主 → 客人；客人收到 emit battle_state(data)；不要在房主本地再 emit
func send_battle_end(result: Dictionary) -> void      # 房主 → 客人；客人 emit battle_ended(result)
func request_return_room() -> void                    # 客人 → 房主：请求回房间
func host_return_room() -> void                       # 房主调用：重置双方 ready、phase=in_room、通知双方回房间
```

## 行为要求
1. 创建房间：`ENetMultiplayerPeer.create_server(28777, 1)`，设置 `multiplayer.multiplayer_peer`。成功后 `is_host=true`, `phase="in_room"`, `my_name`, `my_hero`, `room={... host... no guest}`，emit `room_changed(room)` 与 `phase_changed`。同时启动 UDP 发现应答（bind 28778；对应 `set_broadcast_enabled` 不需要，能收即可）。同时存储本地 IP 列表供 UI 展示；`room_changed` 的 room 可附带 `local_ips` 字段。若端口被占用，返回 error 并清理。
2. 加入房间：`ENetMultiplayerPeer.create_client(ip, 28777)`，`phase="connecting"`。连接成功 → `rpc_id(1, "rpc_hello", my_name, my_hero)`；房主校验（已有客人或战斗中则 `rpc_id(peer, "rpc_rejected", "房间已满")`）→ 填 guest → 广播房间。客人收到房间后 `phase="in_room"`，emit `room_changed` 与 `phase_changed`。`connection_failed`/超时（约 5s）/拒绝 → 清理，`error_occurred("无法连接房主，请确认 IP、端口与防火墙。")` 或拒绝原因。
3. 房间同步：房主是权威。`set_my_hero`/`set_my_ready`（客人调用时 rpc 到房主）→ 房主改 room → 广播 `rpc_sync_room(room)` 给客人；房主本地 emit `room_changed`。客人只通过 sync 更新 room。当双方都 ready 且 `start_battle` 被房主调用：`phase="in_battle"`，room.status="battle"，生成 config（双方 name/hero），`rpc("rpc_start_battle", config)` 并本地 `battle_started.emit(config)`；双方都会收到（本地不重复）。
4. 对战消息转发（`@rpc("any_peer", "call_remote", "reliable")` 方法名不要以下划线开头！）：
   - `rpc_battle_action(action)`：仅服务端接受且发送者应为 peer 2 → emit `remote_battle_action(action)`。
   - `rpc_battle_state(data)`：仅客户端接受 → emit `battle_state(data)`。
   - `rpc_battle_end(result)`：仅客户端接受 → emit `battle_ended(result)`。
   - `rpc_return_room_request()`：仅服务端接受 → 调 `host_return_room()`。
   - `rpc_return_room()`：客户端收到 → 把 phase 设为 in_room（room 由随后 sync 或附带数据更新），emit `battle_returned()`。房主 `host_return_room()` 本地把 phase=in_room，重置 ready，广播 sync 与 return，emit `battle_returned()`。
5. 再来一局：回房间后双方 ready 重置 false；房主再次 `start_battle` 即可。房主不能在自己未 ready 时开始。
6. 断线：房主侧 `peer_disconnected`：移除客人信息，若正在战斗中则 phase 回 in_room、room.status waiting；emit `peer_left("对方已断开连接")`，并 emit 更新后的 room/phase。客人侧 `server_disconnected` 或 connection_failed：关闭连接，`phase="idle"`, room={}, 清空 discovered? 保留；emit `peer_left("房主已断开连接")`、room_changed({})、phase_changed。`leave_room()` 应尽量不触发 peer_left 给自己；主动离开后 UI 自己切换。
7. UDP 发现：房主在 hosting 期间在 `_process` 轮询 28778；收到文本 `WUXIA_DISCOVER` 的包时用 `get_packet_ip()/get_packet_port()` 回 JSON：`{"magic":"WUXIA_ROOM","room_name":..., "host_name":..., "port":28777, "has_guest":..., "status":...}`。客人 `start_discovery(duration)`：bind(0)、`set_broadcast_enabled(true)`、向 `255.255.255.255:28778` 和 `127.0.0.1:28778`、以及本地各 IPv4:28778 发送 `WUXIA_DISCOVER`（可每 0.25s 重复）；`_process` 收集 `WUXIA_ROOM` 响应，按 host_ip+port 去重，更新 `discovered_rooms`（项：`room_name, host_name, host_ip, port, has_guest, status`）并 emit `discovery_changed`；到时停止并 emit 最后列表。不要发现自己的房间（可忽略 host_ip 或 is_host 时禁用）。若 UDP 绑定失败要静默降级，不能崩溃。
8. 所有 RPC 方法必须做安全校验（`multiplayer.get_remote_sender_id()`、`multiplayer.is_server()`），非法调用直接 return，不可崩。用 `rpc_id(1, ...)`。测试时注意 `multiplayer.multiplayer_peer` 为 null 时不要调用 rpc。
9. 清理：`leave_room()` close peer、`multiplayer.multiplayer_peer = null`、stop discovery、UDP close、重置状态并 emit。

## 其它约定
- project.godot 由 lead 创建，autoload 路径固定为 `*res://scripts/autoload/net.gd`，名字 `Net`。若 project.godot 尚未出现，可先写好脚本并稍等后再测；不要修改 project.godot。
- 测试：写 `tests/test_lan.gd` 以及运行脚本（如 `tests/run_lan_test.ps1`），起两个 headless Godot 进程（host/client 角色参数）验证：连接→房间同步→准备→开始→动作转发→状态转发→结束→回房间→断线清理→UDP 发现（如可）。无法自动化时至少写可运行的自测并确保核心场景验证；输出结果写 `docs/NET_NOTES.md`。真实双窗口 UI 流程由 lead 验收。
- 交付文件：`scripts/autoload/net.gd`、`tests/test_lan*`、`docs/NET_NOTES.md`、`tests/run_lan_test.ps1`。不要改其它脚本。

## 给 UI 的补充说明（lead 自己实现 LAN 界面）
- 进入 LAN 界面时 `Net.phase` 可能为 idle 或 in_room（从对战返回）；LAN 界面应读 Net.room 并显示房间。
- 客人开始对局后由其 `battle_started` 处理；发现列表来自 `discovery_changed`。
- 对战界面要调用 `Net.send_battle_action` 等。


## v2.0.0 协议增量

### loadout 形状
```gdscript
{"level": 3,
 "bonuses": {"max_hp": 4, "start_block": 1, "start_regen": 0,
             "attack_bonus": 0, "first_attack_bonus": 0, "start_strength": 0,
             "pill_heal": 0, "enemy_start_poison": 0, "draw_bonus": 0},
 "pills": [{"uid": "p000001", "id": "huichun", "quality": 1}]}
```
- `level` 限 1–12；9 项 bonuses 限 -99..999；pills 最多 60 枚、quality 0–3。
- 房间同步与 start_battle 都会再次 sanitize。

### 三骰
- `Net.roll_lan_dice()` 返回 `{host_dice:[3], guest_dice:[3], host_total, guest_total, first_side}`，每个骰 1–6，平手整组重掷（不会返回 total 相等）。
- `start_battle()` 将其附加进 config；`rpc_start_battle` 重新校验骰面并重新计算 `first_side`（0 或 1）。
- QA 可将 `Net.lan_dice_override` 设为同形字典以固定结果；正常游玩留空。

### 等级限制
- `Net.LAN_LEVEL_SPREAD_LIMIT := 1`；`Net.level_limit_error(host_level, guest_level)` 返回空串或用户可读中文错误。
- 客人加入（`rpc_hello`）与房主开局（`start_battle`）两次校验；失败：拒绝加入 / `error_occurred`。
- 同一个 `rpc_set_loadout` 可在房间内刷新，但下一次 `start_battle` 会再次检查等级。

### 其它
- `BattleModel` 状态新增：`metas`（双方）、`pill_bags`（双方）、`pill_used_this_turn_sides`、`lan_start_bonus_pending`、`first_side`（已有）。
- `use_pill(uid, id, quality, side=0)`：LAN 按 uid 从 `pill_bags[side]` 取丹；每回合限一枚；成功后从 snapshot 移除。
- 联机双方丹囊消耗分别由房主权威结算；客人本地 `GameState.consume_pill` 在收到状态后同步扣除。
