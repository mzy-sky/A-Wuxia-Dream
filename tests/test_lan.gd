extends SceneTree
## 局域网联机双进程自测（headless）。
## 由 tests/run_lan_test.ps1 编排：
##   --role=host     房主：建房→等客人→房间同步→准备→两局对战→断线→回房→重开
##   --role=client   客人：UDP 发现→加入→同步→准备→对战→请求回房→第二局→断线→再次发现
##   --role=reject   第三人：房间已满应被 rpc_rejected("房间已满")
##   --role=busyhost 端口被占：host_room() 返回 {ok:false,error}
##   --role=timeout  房主退出后连接：约 5 秒超时并清理，error_occurred
## 进程间用 --run-dir 下的 marker 文件同步，避免依赖固定 sleep。
## 退出码：0 全部通过；1 有失败；2 环境错误。

const PORT := 28777
const ROOM_NAME := "小镜湖·论剑"
const HOST_NAME := "墨无涯"
const GUEST_NAME := "苏青鸾"
const BAD_CONNECT_MSG := "无法连接房主，请确认 IP、端口与防火墙。"
const HOST_LOADOUT := {"level": 3, "bonuses": {"max_hp": 4, "start_block": 1}, "pills": [{"uid": "h_load_1", "id": "huichun", "quality": 1}]}
const GUEST_LOADOUT := {"level": 2, "bonuses": {"draw_bonus": 1}, "pills": [{"uid": "g_load_1", "id": "ningshen", "quality": 2}]}

var _net: Node
var _role := "host"
var _run_dir := ""
var _checks := 0
var _failures: Array[String] = []
var _t0 := 0
var _hard_deadline_ms := 0
var _done := false

# 信号记录
var _room_events: Array = []
var _phase_events: Array = []
var _battle_started_events: Array = []
var _remote_action_events: Array = []
var _battle_state_events: Array = []
var _battle_ended_events: Array = []
var _battle_returned_count := 0
var _peer_left_events: Array = []
var _discovery_events: Array = []
var _status_events: Array = []
var _error_events: Array = []


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--role="):
			_role = a.substr(7)
		elif a.begins_with("--run-dir="):
			_run_dir = a.substr(10)
	_t0 = Time.get_ticks_msec()
	_hard_deadline_ms = _t0 + 110000
	print("[%s] START run_dir=%s godot=%s" % [_role, _run_dir, Engine.get_version_info().get("string", "?")])
	_boot.call_deferred()


func _process(_delta: float) -> bool:
	if not _done and _hard_deadline_ms > 0 and Time.get_ticks_msec() > _hard_deadline_ms:
		print("[%s] FAIL watchdog: hard deadline exceeded" % _role)
		_failures.append("watchdog hard deadline")
		_finish()
	return false


func _boot() -> void:
	await process_frame
	await process_frame
	_net = root.get_node_or_null("Net")
	if _net == null:
		print("[%s] FAIL Net autoload missing" % _role)
		quit(2)
		return
	for i in 8:
		if _net.multiplayer != null:
			break
		await process_frame
	if _net.multiplayer == null:
		print("[%s] FAIL Net.multiplayer is null" % _role)
		quit(2)
		return
	_wire_signals()
	match _role:
		"host":
			await _run_host()
		"client":
			await _run_client()
		"reject":
			await _run_reject()
		"busyhost":
			await _run_busyhost()
		"timeout":
			await _run_timeout()
		_:
			_check(false, "unknown role: " + _role)
	_finish()


func _wire_signals() -> void:
	_net.room_changed.connect(func(r: Dictionary) -> void: _room_events.append(r))
	_net.phase_changed.connect(func(p: String) -> void: _phase_events.append(p))
	_net.battle_started.connect(func(c: Dictionary) -> void: _battle_started_events.append(c))
	_net.remote_battle_action.connect(func(a: Dictionary) -> void: _remote_action_events.append(a))
	_net.battle_state.connect(func(d: Dictionary) -> void: _battle_state_events.append(d))
	_net.battle_ended.connect(func(r: Dictionary) -> void: _battle_ended_events.append(r))
	_net.battle_returned.connect(func() -> void: _battle_returned_count += 1)
	_net.peer_left.connect(func(reason: String) -> void: _peer_left_events.append(reason))
	_net.discovery_changed.connect(func(rooms: Array) -> void: _discovery_events.append(rooms.duplicate(true)))
	_net.status_changed.connect(func(text: String) -> void: _status_events.append(text))
	_net.error_occurred.connect(func(text: String) -> void: _error_events.append(text))


# ================================================================ 断言 / 等待


func _check(cond: bool, label: String) -> bool:
	_checks += 1
	if cond:
		print("[%s] PASS %s" % [_role, label])
		return true
	_failures.append(label)
	print("[%s] FAIL %s" % [_role, label])
	return false


func _wait_until(cond: Callable, timeout_ms: int) -> bool:
	var start := Time.get_ticks_msec()
	while true:
		if cond.call():
			return true
		if Time.get_ticks_msec() - start >= timeout_ms:
			return false
		await process_frame
	return false


func _wait_report(cond: Callable, timeout_ms: int, label: String) -> bool:
	var got: bool = await _wait_until(cond, timeout_ms)
	if got:
		_check(true, label)
	else:
		_check(false, label + " [timeout %dms]" % timeout_ms)
	return got


func _marker_path(name: String) -> String:
	if _run_dir == "":
		return ""
	return _run_dir.path_join(name)


func _marker_exists(name: String) -> bool:
	var p := _marker_path(name)
	return p != "" and FileAccess.file_exists(p)


func _write_marker(name: String) -> void:
	var p := _marker_path(name)
	if p == "":
		return
	var f := FileAccess.open(p, FileAccess.WRITE)
	if f == null:
		print("[%s] WARN cannot write marker %s" % [_role, p])
		return
	f.store_string("1")
	f.close()


func _wait_report_file(name: String, timeout_ms: int, label: String) -> bool:
	var start := Time.get_ticks_msec()
	while not _marker_exists(name):
		if Time.get_ticks_msec() - start >= timeout_ms:
			_check(false, label + " [timeout %dms]" % timeout_ms)
			return false
		await process_frame
	_check(true, label)
	return true


func _sleep_ms(ms: int) -> void:
	var start := Time.get_ticks_msec()
	while Time.get_ticks_msec() - start < ms:
		await process_frame


func _has_room_event(pred: Callable) -> bool:
	for ev in _room_events:
		if pred.call(ev):
			return true
	return false


func _find_in_list(list: Array, room_name: String) -> Dictionary:
	for item in list:
		if typeof(item) == TYPE_DICTIONARY and str(item.get("room_name", "")) == room_name:
			return item
	return {}


func _pick_room(list: Array, room_name: String) -> Dictionary:
	# 同机测试可能同时收到 127.0.0.1 与局域网 IP 的响应；优先 loopback，连接最稳。
	var fallback := {}
	for item in list:
		if typeof(item) == TYPE_DICTIONARY and str(item.get("room_name", "")) == room_name:
			if str(item.get("host_ip", "")) == "127.0.0.1":
				return item
			if fallback.is_empty():
				fallback = item
	return fallback


func _finish() -> void:
	if _done:
		return
	_done = true
	var elapsed := Time.get_ticks_msec() - _t0
	print("[%s] RESULT checks=%d failures=%d elapsed_ms=%d" % [_role, _checks, _failures.size(), elapsed])
	if _failures.is_empty():
		print("[%s] RESULT: PASS" % _role)
		quit(0)
	else:
		print("[%s] RESULT: FAIL => %s" % [_role, "; ".join(_failures)])
		quit(1)


# ================================================================ 房主


func _run_host() -> void:
	var res: Dictionary = _net.host_room(HOST_NAME, "mo", ROOM_NAME, HOST_LOADOUT)
	if not _check(bool(res.get("ok", false)), "host: host_room() returns ok"):
		return
	_check(str(res.get("error", "")) == "", "host: host_room error empty on success")
	_check(_net.phase == "in_room" and _net.is_host == true, "host: phase in_room, is_host true")
	_check(_net.my_name == HOST_NAME and _net.my_hero == "mo", "host: my_name/my_hero set")
	var r: Dictionary = _net.room
	_check(r.get("room_name") == ROOM_NAME and int(r.get("port", 0)) == PORT, "host: room_name/port")
	_check(r.get("host_name") == HOST_NAME and r.get("host_hero") == "mo", "host: room host_name/host_hero")
	_check(int((r.get("host_loadout", {}) as Dictionary).get("level", 0)) == 3, "host: room host_loadout level 3")
	_check((r.get("host_loadout", {}) as Dictionary).get("pill_bags", null) == null, "host: loadout has no nested pill_bags")
	_check((r.get("host_loadout", {}) as Dictionary).get("pills", []).size() == 1, "host: room host_loadout pills 1")
	_check(r.get("host_ready") == false and r.get("guest_ready") == false, "host: initial ready flags false")
	_check(r.get("guest_name") == "" and r.get("guest_hero") == "", "host: initial guest fields empty")
	_check(r.get("has_guest") == false and r.get("status") == "waiting", "host: has_guest false, status waiting")
	_check(r.has("local_ips") and typeof(r["local_ips"]) == TYPE_ARRAY, "host: room.local_ips attached")
	_check(_room_events.size() == 1, "host: room_changed emitted by host_room")
	_check(_phase_events == ["in_room"], "host: phase_changed(in_room) emitted")
	var ips: Array = _net.get_local_ips()
	_check(ips.size() >= 1, "host: get_local_ips non-empty")
	var only_loopback_ok := true
	for ip in ips:
		if str(ip).begins_with("127.") and ips.size() > 1:
			only_loopback_ok = false
	_check(only_loopback_ok, "host: get_local_ips excludes 127.* when other IPv4 exist")
	_check(_net.is_discovering() == false, "host: is_discovering false (host is responder only)")
	_net.start_discovery(0.2)
	_check(_net.is_discovering() == false, "host: start_discovery is a no-op while hosting")
	_check(_discovery_events.size() == 0, "host: no discovery_changed emitted while hosting")
	# v2.0.0：三骰 helper 与等级限制 helper
	var dice_ok := true
	for i in range(30):
		var dd: Dictionary = _net.roll_lan_dice()
		var hd: Array = dd.get("host_dice", [])
		var gd: Array = dd.get("guest_dice", [])
		if hd.size() != 3 or gd.size() != 3:
			dice_ok = false
			break
		var hs := 0
		var gs := 0
		for v in hd:
			if int(v) < 1 or int(v) > 6:
				dice_ok = false
			hs += int(v)
		for v in gd:
			if int(v) < 1 or int(v) > 6:
				dice_ok = false
			gs += int(v)
		if hs == gs or int(dd.get("first_side", -1)) != (0 if hs > gs else 1):
			dice_ok = false
			break
		if int(dd.get("host_total", -1)) != hs or int(dd.get("guest_total", -1)) != gs:
			dice_ok = false
			break
	_check(dice_ok, "host: roll_lan_dice 30x：双方各 3 枚 d6，无平手，总点大者先手")
	_check(_net.level_limit_error(3, 2) == "", "host: level_limit_error 3 vs 2 allowed (diff 1)")
	_check(_net.level_limit_error(3, 5).find("等级限制") >= 0, "host: level_limit_error 3 vs 5 blocked (diff 2)")
	var sl: Dictionary = _net._sanitize_loadout({"level": 99, "bonuses": {"max_hp": 9999}, "pills": [{"uid": "x", "id": "huichun", "quality": 99}]})
	_check(int(sl.get("level", 0)) == 12 and int((sl.get("bonuses", {}) as Dictionary).get("max_hp", 0)) == 999 and int(((sl.get("pills", []) as Array)[0] as Dictionary).get("quality", -1)) == 3, "host: _sanitize_loadout clamps level/bonus/quality")
	_write_marker("host_ready")

	# ---- 客人 hello → room sync
	if not await _wait_report(func() -> bool: return _net.room.get("has_guest", false) == true and _net.room.get("guest_name", "") == GUEST_NAME, 30000, "host: guest joined via rpc_hello"):
		return
	_check(_net.room.get("guest_hero") == "su", "host: guest_hero su from hello")
	_check(int((_net.room.get("guest_loadout", {}) as Dictionary).get("level", 0)) == 2, "host: guest_loadout level 2 from hello")
	_check((_net.room.get("guest_loadout", {}) as Dictionary).get("pills", []).size() == 1, "host: guest_loadout pills 1 from hello")
	_check(_net.room.get("guest_ready") == false, "host: guest_ready false initially")
	_check(_net.room.get("status") == "waiting", "host: status waiting after guest joined")

	_net.set_my_hero("qing")
	_check(_net.room.get("host_hero") == "qing", "host: set_my_hero(qing) applied locally")
	_check(_has_room_event(func(ev: Dictionary) -> bool: return ev.get("host_hero", "") == "qing"), "host: room_changed emitted after set_my_hero")
	_write_marker("host_seen_guest")

	if not await _wait_report(func() -> bool: return _net.room.get("guest_hero", "") == "mo", 8000, "host: guest set_my_hero(mo) synced via rpc"):
		return
	_write_marker("guest_joined")

	if not await _wait_report_file("reject_done", 30000, "host: reject probe done (reject_done marker)"):
		return
	_check(_net.room.get("has_guest") == true and _net.room.get("guest_name") == GUEST_NAME, "host: room intact after rejected full-room attempt")
	_check(_net.room.get("guest_hero") == "mo" and _net.room.get("host_hero") == "qing", "host: heroes intact after rejected attempt")
	_check(_net.phase == "in_room", "host: still in_room after rejected attempt")

	# ---- 未 ready 不能开始
	var started_before := _battle_started_events.size()
	var errors_before := _error_events.size()
	_net.start_battle()
	_check(_net.phase == "in_room", "host: start_battle blocked when host not ready (phase in_room)")
	_check(_battle_started_events.size() == started_before, "host: start_battle blocked when host not ready (no battle_started)")
	_check(_error_events.size() == errors_before + 1, "host: start_battle blocked → error_occurred")

	if not await _wait_report(func() -> bool: return _net.room.get("guest_ready", false) == true, 5000, "host: guest_ready true"):
		return
	_check(_net.room.get("host_ready") == false, "host: host_ready still false before set")
	_net.set_my_ready(true)
	_check(_net.room.get("host_ready") == true, "host: set_my_ready(true) applied locally")
	if not await _wait_report(func() -> bool: return _net.room.get("host_ready", false) == true and _net.room.get("guest_ready", false) == true, 3000, "host: both ready"):
		return

	# ---- 第 1 局
	_net.start_battle()
	_check(_net.phase == "in_battle", "host: phase in_battle after start_battle")
	_check(_net.room.get("status") == "battle", "host: room.status battle")
	_check(_battle_started_events.size() == 1, "host: battle_started emitted locally (once)")
	var cfg: Dictionary = _battle_started_events[0]
	_check(str(cfg.get("host_name", "")) == HOST_NAME and str(cfg.get("host_hero", "")) == "qing" and str(cfg.get("guest_name", "")) == GUEST_NAME and str(cfg.get("guest_hero", "")) == "mo", "host: battle config base fields")
	var hdice: Array = cfg.get("host_dice", [])
	var gdice: Array = cfg.get("guest_dice", [])
	var hsum := 0
	var gsum := 0
	for v in hdice:
		hsum += int(v)
	for v in gdice:
		gsum += int(v)
	_check(hdice.size() == 3 and gdice.size() == 3, "host: battle config has 3+3 dice")
	_check(hsum != gsum and int(cfg.get("first_side", -1)) == (0 if hsum > gsum else 1), "host: first_side determined by 3-dice total")
	_check(int((cfg.get("host_loadout", {}) as Dictionary).get("level", 0)) == 3, "host: battle config host_loadout level 3")
	_check(int((cfg.get("guest_loadout", {}) as Dictionary).get("level", 0)) == 2, "host: battle config guest_loadout level 2")
	_check((cfg.get("host_loadout", {}) as Dictionary).get("pills", []).size() == 1 and (cfg.get("guest_loadout", {}) as Dictionary).get("pills", []).size() == 1, "host: battle config carries both pill bags")
	_check(_phase_events[-1] == "in_battle", "host: phase_changed(in_battle) emitted")
	_check(_has_room_event(func(ev: Dictionary) -> bool: return ev.get("status", "") == "battle"), "host: room_changed(status=battle) emitted")

	if not await _wait_report(func() -> bool: return _remote_action_events.size() >= 1, 5000, "host: remote_battle_action #1 received"):
		return
	_check(_remote_action_events[0] == {"kind": "play_card", "card": "crescent_slash", "seq": 1}, "host: action #1 payload")
	_net.send_battle_state({"seq": 1, "turn": 1, "host_hp": 80, "guest_hp": 72, "hand": [1, 2, 3]})
	_check(_battle_state_events.size() == 0, "host: send_battle_state does not emit battle_state locally")

	if not await _wait_report(func() -> bool: return _remote_action_events.size() >= 2, 5000, "host: remote_battle_action #2 received"):
		return
	_check(_remote_action_events[1] == {"kind": "end_turn", "seq": 2}, "host: action #2 payload")
	_net.send_battle_state({"seq": 2, "turn": 2, "host_hp": 80, "guest_hp": 72, "hand": []})
	_net.send_battle_end({"winner": "host", "turns": 2, "reason": "test_end"})
	_check(_battle_ended_events.size() == 0, "host: send_battle_end does not emit battle_ended locally")

	if not await _wait_report(func() -> bool: return _battle_returned_count >= 1, 5000, "host: rpc_return_room_request → host_return_room → battle_returned"):
		return
	_check(_net.phase == "in_room", "host: phase in_room after return")
	_check(_net.room.get("status") == "waiting", "host: status waiting after return")
	_check(_net.room.get("host_ready") == false and _net.room.get("guest_ready") == false, "host: both ready reset after return")
	_check(_net.room.get("has_guest") == true and _net.room.get("guest_name") == GUEST_NAME, "host: guest retained after return")
	_check(_phase_events[-1] == "in_room", "host: phase_changed(in_room) after return")
	# 等客人确认“回房后 ready 已重置”再进入第 2 局，避免测试竞态。
	_write_marker("host_ck_return")
	if not await _wait_report_file("client_ck_return", 5000, "host: client checked returned room (client_ck_return)"):
		return

	# ---- 第 2 局（再来一局）
	_net.set_my_ready(true)
	if not await _wait_report(func() -> bool: return _net.room.get("host_ready", false) == true and _net.room.get("guest_ready", false) == true, 5000, "host: both ready for round 2"):
		return
	_net.start_battle()
	_check(_net.phase == "in_battle" and _battle_started_events.size() == 2, "host: round 2 in_battle, 2nd battle_started")
	if not await _wait_report(func() -> bool: return _remote_action_events.size() >= 3, 5000, "host: round-2 remote action received"):
		return
	_check(_remote_action_events[2] == {"kind": "play_card", "card": "moon_guard", "seq": 3}, "host: action #3 payload")
	_write_marker("action3_received")

	# ---- 客人对战中离开 → 房主侧断线清理
	if not await _wait_report(func() -> bool: return _peer_left_events.size() >= 1, 5000, "host: peer_left after guest leave_room mid-battle"):
		return
	_check(_peer_left_events[0] == "对方已断开连接", "host: peer_left reason text")
	_check(_net.phase == "in_room", "host: phase in_room after guest left mid-battle")
	_check(_net.is_host == true, "host: still host after guest left")
	_check(_net.room.get("has_guest") == false, "host: has_guest false after guest left")
	_check(_net.room.get("guest_name") == "" and _net.room.get("guest_hero") == "" and _net.room.get("guest_ready") == false, "host: guest info cleared after disconnect")
	_check(_net.room.get("status") == "waiting", "host: status waiting after disconnect")
	_check(_phase_events[-1] == "in_room", "host: phase_changed(in_room) after disconnect")
	_check(_has_room_event(func(ev: Dictionary) -> bool: return ev.get("has_guest", true) == false and ev.get("guest_name", "x") == ""), "host: room_changed with cleared guest emitted")
	errors_before = _error_events.size()
	_net.start_battle()
	_check(_net.phase == "in_room" and _error_events.size() == errors_before + 1, "host: start_battle blocked without guest")
	_write_marker("host_after_disconnect")

	# ---- 客人第二轮 UDP 发现完毕 → 房主收尾
	if not await _wait_report_file("client_done", 30000, "host: client second discovery done (client_done marker)"):
		return
	var peer_left_before := _peer_left_events.size()
	var room_events_before := _room_events.size()
	_net.leave_room()
	_check(_net.phase == "idle" and _net.is_host == false and _net.room.is_empty(), "host: leave_room resets to idle")
	_check(_peer_left_events.size() == peer_left_before, "host: leave_room does not emit peer_left for self")
	_check(_room_events.size() == room_events_before + 1 and _room_events[-1].is_empty(), "host: leave_room emits room_changed({})")
	_check(_phase_events[-1] == "idle", "host: leave_room emits phase_changed(idle)")
	var res2: Dictionary = _net.host_room(HOST_NAME, "mo", "二次开房", HOST_LOADOUT)
	_check(bool(res2.get("ok", false)) == true and _net.phase == "in_room", "host: can host again immediately after leave_room (port reused)")
	if bool(res2.get("ok", false)):
		_write_marker("host_rehosted")
		if not await _wait_report(func() -> bool: return _net.room.get("has_guest", false) == true and _net.room.get("guest_name", "") == GUEST_NAME, 15000, "host: guest rejoined the re-hosted room"):
			return
		_check(_net.room.get("room_name") == "二次开房", "host: re-hosted room has new room_name")
		_check(_net.room.get("host_ready") == false and _net.room.get("guest_ready") == false, "host: re-hosted room ready flags false")
		_check(_net.room.get("host_hero") == "mo", "host: re-hosted room host_hero default mo")
		# 等客人确认收到再次入房的 sync 后，房主再主动离开（否则 client 可能错过 in_room 状态）。
		if not await _wait_report_file("client_rejoined", 5000, "host: client confirmed rejoin (client_rejoined)"):
			return
		# 房主在客人留在房间时主动离开 → 客人侧应走 server_disconnected 清理
		_net.leave_room()
		_check(_net.phase == "idle" and _net.room.is_empty() and _net.is_host == false, "host: leave_room while guest connected resets host to idle")
		_check(_peer_left_events.size() == 1, "host: leave_room while guest connected does not emit peer_left for host")
		_write_marker("host_final_leave")
		await _wait_report_file("client_saw_host_left", 8000, "host: client saw host disconnect (client_saw_host_left marker)")
	_check(_error_events.size() == 2, "host: exactly 2 guard error_occurred events (got %d: %s)" % [_error_events.size(), str(_error_events)])
	_check(_phase_events == ["in_room", "in_battle", "in_room", "in_battle", "in_room", "idle", "in_room", "idle"], "host: full phase_changed sequence: %s" % str(_phase_events))


# ================================================================ 客人


func _run_client() -> void:
	if not await _wait_report_file("host_ready", 30000, "client: host_ready marker seen"):
		return
	_check(_net.phase == "idle", "client: starts idle")
	var idle_room_events := _room_events.size()
	var idle_phase_events := _phase_events.size()
	_net.leave_room()
	_check(_net.phase == "idle" and _net.room.is_empty(), "client: leave_room works when already idle")
	_check(_room_events.size() == idle_room_events and _phase_events.size() == idle_phase_events, "client: leave_room while idle is a no-op (no signals)")
	_check(_net.is_discovering() == false, "client: is_discovering false before start")
	_net.start_discovery(1.4)
	_check(_net.is_discovering() == true, "client: is_discovering true after start_discovery")
	if not await _wait_report(func() -> bool: return not _find_in_list(_net.discovered_rooms, ROOM_NAME).is_empty(), 5000, "client: UDP discovery found the room"):
		return
	if not await _wait_report(func() -> bool: return _net.is_discovering() == false, 5000, "client: discovery stops by its deadline"):
		return
	_check(_discovery_events.size() >= 2, "client: discovery_changed emitted (start + results + final)")
	var final_list: Array = _discovery_events[_discovery_events.size() - 1]
	_check(not _find_in_list(final_list, ROOM_NAME).is_empty(), "client: final discovery_changed list contains room")
	_check(_net.discovered_rooms.size() >= 1, "client: discovered_rooms populated")
	print("[client] INFO discovered_rooms=%s" % str(_net.discovered_rooms))

	var entry := _pick_room(_net.discovered_rooms, ROOM_NAME)
	if not _check(not entry.is_empty(), "client: picked a discovered room entry"):
		return
	var req_keys := ["room_name", "host_name", "host_ip", "port", "has_guest", "status"]
	var keys_ok := true
	for k in req_keys:
		if not entry.has(k):
			keys_ok = false
	_check(keys_ok, "client: discovery entry has all contract fields")
	_check(entry.get("host_name") == HOST_NAME, "client: discovery host_name 墨无涯")
	_check(str(entry.get("host_ip", "")) != "", "client: discovery host_ip non-empty (%s)" % str(entry.get("host_ip", "")))
	_check(int(entry.get("port", 0)) == PORT, "client: discovery port 28777")
	_check(entry.get("has_guest") == false and entry.get("status") == "waiting", "client: discovery has_guest false / waiting")
	# 按 host_ip+port 去重
	var seen := {}
	var dedup_ok := true
	for it in _net.discovered_rooms:
		var key := "%s:%d" % [str(it.get("host_ip", "")), int(it.get("port", 0))]
		if seen.has(key):
			dedup_ok = false
		seen[key] = true
	_check(dedup_ok, "client: discovered_rooms deduped by host_ip+port")
	_net.stop_discovery()
	_check(_net.is_discovering() == false, "client: stop_discovery idempotent when already stopped")

	# ---- 加入房间
	var jr: Dictionary = _net.join_room(str(entry.get("host_ip", "127.0.0.1")), GUEST_NAME, "su", GUEST_LOADOUT)
	if not _check(bool(jr.get("ok", false)), "client: join_room returns ok"):
		return
	_check(_net.phase == "connecting", "client: phase connecting right after join_room")
	_check(_phase_events[-1] == "connecting", "client: phase_changed(connecting) emitted")
	if not await _wait_report(func() -> bool: return _net.phase == "in_room" and _net.room.get("has_guest", false) == true, 6000, "client: room sync → phase in_room"):
		return
	var r: Dictionary = _net.room
	_check(r.get("room_name") == ROOM_NAME, "client: synced room_name")
	_check(r.get("host_name") == HOST_NAME and (r.get("host_hero") == "mo" or r.get("host_hero") == "qing"), "client: synced host_name/host_hero (host may already have changed hero)")
	_check(r.get("guest_name") == GUEST_NAME and r.get("guest_hero") == "su", "client: synced guest_name/guest_hero")
	_check(r.get("has_guest") == true and r.get("status") == "waiting", "client: synced has_guest true/status waiting")
	_check(r.get("host_ready") == false and r.get("guest_ready") == false, "client: synced ready flags false")
	_check(_phase_events[-1] == "in_room", "client: phase_changed(in_room) emitted on first sync")

	if not await _wait_report_file("host_seen_guest", 15000, "client: host_seen_guest marker"):
		return
	if not await _wait_report(func() -> bool: return _net.room.get("host_hero", "") == "qing", 5000, "client: host set_my_hero(qing) synced"):
		return
	_check(_net.room.get("guest_hero") == "su", "client: guest_hero still su before local change")
	_net.set_my_hero("mo")
	if not await _wait_report(func() -> bool: return _net.room.get("guest_hero", "") == "mo", 5000, "client: set_my_hero(mo) → sync guest_hero mo"):
		return
	_net.set_my_ready(true)
	if not await _wait_report(func() -> bool: return _net.room.get("guest_ready", false) == true, 5000, "client: set_my_ready(true) → sync guest_ready true"):
		return

	# ---- 第 1 局
	if not await _wait_report(func() -> bool: return _net.room.get("host_ready", false) == true, 15000, "client: host_ready true (after reject probe)"):
		return
	if not await _wait_report(func() -> bool: return _battle_started_events.size() >= 1, 5000, "client: battle_started received"):
		return
	_check(_net.phase == "in_battle", "client: phase in_battle after battle_started")
	_check(_net.room.get("status") == "battle", "client: room.status battle")
	var ccfg: Dictionary = _battle_started_events[0]
	_check(str(ccfg.get("host_name", "")) == HOST_NAME and str(ccfg.get("host_hero", "")) == "qing" and str(ccfg.get("guest_name", "")) == GUEST_NAME and str(ccfg.get("guest_hero", "")) == "mo", "client: battle config base fields")
	var chdice: Array = ccfg.get("host_dice", [])
	var cgdice: Array = ccfg.get("guest_dice", [])
	var chsum := 0
	var cgsum := 0
	for v in chdice:
		chsum += int(v)
	for v in cgdice:
		cgsum += int(v)
	_check(chdice.size() == 3 and cgdice.size() == 3, "client: received 3+3 dice")
	_check(chsum != cgsum and int(ccfg.get("first_side", -1)) == (0 if chsum > cgsum else 1), "client: first_side matches 3-dice total")
	_check(int((ccfg.get("host_loadout", {}) as Dictionary).get("level", 0)) == 3 and int((ccfg.get("guest_loadout", {}) as Dictionary).get("level", 0)) == 2, "client: battle config carries both loadout levels")
	_check((ccfg.get("host_loadout", {}) as Dictionary).get("pills", []).size() == 1 and (ccfg.get("guest_loadout", {}) as Dictionary).get("pills", []).size() == 1, "client: battle config carries both pill bags")
	_check(_phase_events[-1] == "in_battle", "client: phase_changed(in_battle) emitted")

	_net.send_battle_action({"kind": "play_card", "card": "crescent_slash", "seq": 1})
	_check(_remote_action_events.size() == 0, "client: send_battle_action does not emit remote_battle_action locally")
	if not await _wait_report(func() -> bool: return _battle_state_events.size() >= 1, 5000, "client: battle_state #1 received"):
		return
	_check(_battle_state_events[0] == {"seq": 1, "turn": 1, "host_hp": 80, "guest_hp": 72, "hand": [1, 2, 3]}, "client: battle_state #1 payload")
	_net.send_battle_action({"kind": "end_turn", "seq": 2})
	if not await _wait_report(func() -> bool: return _battle_state_events.size() >= 2, 5000, "client: battle_state #2 received"):
		return
	_check(_battle_state_events[1] == {"seq": 2, "turn": 2, "host_hp": 80, "guest_hp": 72, "hand": []}, "client: battle_state #2 payload")
	if not await _wait_report(func() -> bool: return _battle_ended_events.size() >= 1, 5000, "client: battle_ended received"):
		return
	_check(_battle_ended_events[0] == {"winner": "host", "turns": 2, "reason": "test_end"}, "client: battle_ended payload")
	_check(_net.phase == "in_battle", "client: phase stays in_battle after battle_ended")

	_net.request_return_room()
	if not await _wait_report(func() -> bool: return _battle_returned_count >= 1, 5000, "client: request_return_room → battle_returned"):
		return
	_check(_net.phase == "in_room", "client: phase in_room after battle_returned")
	_check(_net.room.get("status") == "waiting", "client: room.status waiting after return")
	_check(_net.room.get("host_ready") == false and _net.room.get("guest_ready") == false, "client: ready flags reset after return")
	_check(_net.room.get("has_guest") == true, "client: has_guest retained after return")
	_check(_phase_events[-1] == "in_room", "client: phase_changed(in_room) after return")
	_write_marker("client_ck_return")

	# ---- 第 2 局（再来一局）
	_net.set_my_ready(true)
	if not await _wait_report(func() -> bool: return _net.room.get("guest_ready", false) == true, 5000, "client: round 2 guest_ready true"):
		return
	if not await _wait_report(func() -> bool: return _net.room.get("host_ready", false) == true, 5000, "client: round 2 host_ready true"):
		return
	if not await _wait_report(func() -> bool: return _battle_started_events.size() >= 2, 5000, "client: 2nd battle_started received"):
		return
	_check(_net.phase == "in_battle", "client: round 2 in_battle")
	_net.send_battle_action({"kind": "play_card", "card": "moon_guard", "seq": 3})
	if not await _wait_report_file("action3_received", 5000, "client: host received round-2 action"):
		return

	# ---- 对战中主动离开
	_net.leave_room()
	_check(_net.phase == "idle", "client: phase idle after leave_room")
	_check(_net.room.is_empty(), "client: room cleared after leave_room")
	_check(_net.is_host == false, "client: is_host false after leave_room")
	_check(_peer_left_events.size() == 0, "client: leave_room does not emit peer_left for self")
	_check(_battle_returned_count == 1, "client: no extra battle_returned on leave_room")
	_check(_room_events.size() >= 1 and _room_events[-1].is_empty(), "client: leave_room emits room_changed({})")
	_check(_phase_events[-1] == "idle", "client: phase_changed(idle) after leave_room")

	# ---- 第二轮 UDP 发现：宿主机回到等待房状态
	if not await _wait_report_file("host_after_disconnect", 15000, "client: host_after_disconnect marker"):
		return
	_net.start_discovery(1.4)
	_check(_net.is_discovering() == true, "client: 2nd discovery started")
	if not await _wait_report(func() -> bool: return not _find_in_list(_net.discovered_rooms, ROOM_NAME).is_empty(), 5000, "client: 2nd discovery finds host room again"):
		return
	if not await _wait_report(func() -> bool: return _net.is_discovering() == false, 5000, "client: 2nd discovery stops by deadline"):
		return
	var list2: Array = _discovery_events[_discovery_events.size() - 1]
	var e2 := _pick_room(list2, ROOM_NAME)
	_check(not e2.is_empty(), "client: 2nd discovery final list contains room")
	_check(e2.get("has_guest") == false and e2.get("status") == "waiting", "client: 2nd discovery shows has_guest false / waiting")
	_check(e2.get("host_name") == HOST_NAME and int(e2.get("port", 0)) == PORT, "client: 2nd discovery host_name/port")
	print("[client] INFO discovered_rooms_2=%s" % str(list2))
	_write_marker("client_done")

	# ---- 房主 leave_room → 重新开房 → 客人再入房 → 房主主动离开 → 客人 server_disconnected
	if not await _wait_report_file("host_rehosted", 15000, "client: host_rehosted marker"):
		return
	var jr2: Dictionary = _net.join_room("127.0.0.1", GUEST_NAME, "su", GUEST_LOADOUT)
	if not _check(bool(jr2.get("ok", false)), "client: rejoin after re-host accepted"):
		return
	if not await _wait_report(func() -> bool: return _net.phase == "in_room" and _net.room.get("room_name", "") == "二次开房", 6000, "client: joined re-hosted room (sync)"):
		return
	_check(_net.room.get("host_name") == HOST_NAME and _net.room.get("guest_name") == GUEST_NAME, "client: re-hosted room names")
	_check(_net.room.get("host_ready") == false and _net.room.get("guest_ready") == false, "client: re-hosted room ready flags false")
	_write_marker("client_rejoined")
	if not await _wait_report(func() -> bool: return _peer_left_events.size() >= 1, 8000, "client: peer_left after host leave_room (server_disconnected)"):
		return
	_check(_peer_left_events[0] == "房主已断开连接", "client: peer_left reason 房主已断开连接 (got %s)" % str(_peer_left_events))
	_check(_net.phase == "idle", "client: phase idle after server_disconnected")
	_check(_net.room.is_empty(), "client: room cleared after server_disconnected")
	_check(_net.is_host == false, "client: is_host false after server_disconnected")
	_check(_room_events[-1].is_empty(), "client: room_changed({}) emitted after server_disconnected")
	_check(_phase_events[-1] == "idle", "client: phase_changed(idle) after server_disconnected")
	_write_marker("client_saw_host_left")

	_check(_error_events.size() == 0, "client: no error_occurred during whole run (got %s)" % str(_error_events))
	_check(_battle_returned_count == 1, "client: battle_returned count still 1 after host disconnect")
	_check(_phase_events == ["connecting", "in_room", "in_battle", "in_room", "in_battle", "idle", "connecting", "in_room", "idle"], "client: full phase_changed sequence: %s" % str(_phase_events))


# ================================================================ 第三人（满房被拒）


func _run_reject() -> void:
	var jr: Dictionary = _net.join_room("127.0.0.1", "第三人", "qing")
	_check(bool(jr.get("ok", false)), "reject: join_room accepted the attempt")
	_check(_net.phase == "connecting", "reject: phase connecting")
	if not await _wait_report(func() -> bool: return _error_events.size() >= 1, 6000, "reject: error_occurred received for full room"):
		return
	_check(_error_events[0] == "房间已满", "reject: error text 房间已满 (got %s)" % str(_error_events))
	_check(_net.phase == "idle", "reject: phase idle after rejection")
	_check(_net.room.is_empty(), "reject: room cleared after rejection")
	_check(_net.is_host == false, "reject: is_host false")
	_check(_phase_events == ["connecting", "idle"], "reject: phase_changed connecting→idle: %s" % str(_phase_events))
	_check(_peer_left_events.size() == 0, "reject: no peer_left signal for rejection")
	_check(_room_events.size() >= 1 and _room_events[-1].is_empty(), "reject: room_changed({}) emitted on rejection")
	_check(_net.is_discovering() == false, "reject: not discovering")


# ================================================================ 端口被占


func _run_busyhost() -> void:
	var res: Dictionary = _net.host_room("抢房者", "mo", "不该存在")
	_check(res.get("ok", false) == false, "busyhost: host_room fails when port 28777 is in use")
	_check(str(res.get("error", "")) != "", "busyhost: error message non-empty (%s)" % str(res.get("error", "")))
	_check(_net.phase == "idle", "busyhost: phase stays idle after failed host_room")
	_check(_net.is_host == false and _net.room.is_empty(), "busyhost: state cleaned after failure")
	_check(_error_events.size() == 0, "busyhost: synchronous failure returned in dict (no error_occurred)")
	_check(_room_events.size() == 0 and _phase_events.size() == 0, "busyhost: no room/phase signals on failed host_room")


# ================================================================ 超时（房主已退出）


func _run_timeout() -> void:
	var empty_res: Dictionary = _net.join_room("   ", "迟到者", "su")
	_check(empty_res.get("ok", false) == false and str(empty_res.get("error", "")) != "", "timeout: join_room with empty IP fails synchronously")
	_check(_net.phase == "idle" and _net.room.is_empty(), "timeout: state stays idle after empty-IP join")
	_check(_error_events.size() == 0, "timeout: synchronous join error does not emit error_occurred")
	var jr: Dictionary = _net.join_room("127.0.0.1", "迟到者", "su")
	_check(bool(jr.get("ok", false)), "timeout: join_room accepted the connect attempt")
	_check(_net.phase == "connecting", "timeout: phase connecting")
	await _sleep_ms(300)
	_net.leave_room()
	_check(_net.phase == "idle" and _net.room.is_empty() and _net.is_host == false, "timeout: leave_room during connecting resets to idle")
	await _sleep_ms(300)
	_check(_error_events.size() == 0, "timeout: no late error after leave_room during connecting")
	_check(_phase_events == ["connecting", "idle"], "timeout: phase_changed after aborted connect: %s" % str(_phase_events))
	var t0 := Time.get_ticks_msec()
	var jr2: Dictionary = _net.join_room("127.0.0.1", "迟到者", "su")
	_check(bool(jr2.get("ok", false)), "timeout: 2nd join_room accepted the connect attempt")
	if not await _wait_report(func() -> bool: return _net.phase == "idle" and _error_events.size() >= 1, 9000, "timeout: connect timeout → cleanup + error_occurred"):
		return
	var elapsed := Time.get_ticks_msec() - t0
	_check(_error_events[0] == BAD_CONNECT_MSG, "timeout: error text exact (got %s)" % str(_error_events))
	_check(_net.phase == "idle" and _net.room.is_empty() and _net.is_host == false, "timeout: state cleaned up after timeout")
	_check(_peer_left_events.size() == 0, "timeout: no peer_left for failed connect")
	_check(_phase_events == ["connecting", "idle", "connecting", "idle"], "timeout: phase_changed sequence: %s" % str(_phase_events))
	_check(elapsed >= 500 and elapsed <= 8500, "timeout: elapsed %d ms within budget" % elapsed)
	print("[%s] INFO timeout elapsed_ms=%d" % [_role, elapsed])
