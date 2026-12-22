extends Node
## 《一个武侠梦》局域网联机 Autoload（注册名 Net）。
## 接口契约见 docs/NET_CONTRACT.md。本脚本只负责 ENet 传输、房间状态、UDP 房间发现，不含任何 UI。
## 备注：Godot 4.8 的客户端 peer id 是随机整数（不再是旧版的 2），
## 所以"peer 2"类的校验一律用记录下来的 _guest_peer_id / get_remote_sender_id()。

const GAME_PORT := 28777
const DISCOVERY_PORT := 28778
const DISCOVERY_MAGIC := "WUXIA_DISCOVER"
const ROOM_MAGIC := "WUXIA_ROOM"
const CONNECT_TIMEOUT_MS := 5000
const DISCOVERY_PROBE_INTERVAL_MS := 250
const HELLO_TIMEOUT_MS := 3000
## 契约字面写的是 create_server(28777, 1)。但 Godot 4.8 的 ENet 只有在还有空余连接槽时
## 新连接才能完成握手；max_clients=1 时第二位客人根本连不上（只会 5 秒超时），
## 无法走到契约要求的"已有客人则 rpc_rejected(房间已满)"分支。
## 因此留 2 个连接槽：业务上仍只接受 1 位客人（_guest_peer_id 唯一），
## 第二个连接在 rpc_hello 阶段被拒绝并在 0.3s 后断开；连上但一直不 hello 的连接 3s 后回收。
const MAX_CLIENT_SLOTS := 2

# ---------------------------------------------------------------- 信号（UI 连接这些）
signal room_changed(room: Dictionary)
signal phase_changed(phase: String)
signal battle_started(config: Dictionary)
signal remote_battle_action(action: Dictionary)
signal battle_state(data: Dictionary)
signal battle_ended(result: Dictionary)
signal battle_returned()
signal peer_left(reason: String)
signal discovery_changed(rooms: Array)
signal status_changed(text: String)
signal error_occurred(text: String)

# ---------------------------------------------------------------- 公开状态
var phase := "idle"                 # idle | connecting | in_room | in_battle
var is_host := false
var room: Dictionary = {}
var my_name := ""
var my_hero := "mo"
var discovered_rooms: Array = []
var local_ips: Array[String] = []

# ---------------------------------------------------------------- 内部状态
var _guest_peer_id := 0
var _connect_deadline_ms := 0
var _pending_peers: Dictionary = {}     # peer_id -> 等待 rpc_hello 的截止时间（ms）

var _discovery_udp: PacketPeerUDP = null
var _discovery_active := false
var _discovery_deadline_ms := 0
var _discovery_next_probe_ms := 0
var _discovery_probe_targets: Array[String] = []
var _discovery_map: Dictionary = {}     # "host_ip:port" -> room dict

var _discovery_responder: PacketPeerUDP = null


func _ready() -> void:
	multiplayer.peer_connected.connect(_on_peer_connected)
	multiplayer.peer_disconnected.connect(_on_peer_disconnected)
	multiplayer.connected_to_server.connect(_on_connected_to_server)
	multiplayer.connection_failed.connect(_on_connection_failed)
	multiplayer.server_disconnected.connect(_on_server_disconnected)


func _process(_delta: float) -> void:
	# 客户端连接总超时（约 5 秒）
	if not is_host and phase == "connecting" and _connect_deadline_ms > 0:
		if Time.get_ticks_msec() >= _connect_deadline_ms:
			_connect_deadline_ms = 0
			_fail_client_connect("无法连接房主，请确认 IP、端口与防火墙。")
	if is_host and not _pending_peers.is_empty():
		_expire_pending_peers()
	if _discovery_responder != null:
		_poll_discovery_responder()
	if _discovery_active and _discovery_udp != null:
		_poll_discovery()


# ================================================================ 公共 API


## 创建房间（ENet 服务端 + UDP 发现应答）。返回 {ok, error}。
func host_room(player_name: String, hero_id: String = "mo", room_name: String = "") -> Dictionary:
	if phase != "idle" or is_host or not room.is_empty():
		leave_room()
	var pname := str(player_name).strip_edges()
	if pname == "":
		pname = "无名侠客"
	if pname.length() > 24:
		pname = pname.substr(0, 24)
	var hname := str(hero_id).strip_edges()
	if hname == "":
		hname = "mo"
	if hname.length() > 24:
		hname = hname.substr(0, 24)
	var peer := ENetMultiplayerPeer.new()
	var err := peer.create_server(GAME_PORT, MAX_CLIENT_SLOTS)
	if err != OK:
		return {"ok": false, "error": "无法创建房间：端口 %d 已被占用或不可用（%s）。" % [GAME_PORT, error_string(err)]}
	var rname := str(room_name).strip_edges()
	if rname == "":
		rname = "%s 的房间" % pname

	is_host = true
	my_name = pname
	my_hero = hname
	_guest_peer_id = 0
	_connect_deadline_ms = 0
	_pending_peers.clear()
	local_ips = get_local_ips()
	room = {
		"room_name": rname,
		"port": GAME_PORT,
		"host_name": pname,
		"host_hero": hname,
		"host_ready": false,
		"guest_name": "",
		"guest_hero": "",
		"guest_ready": false,
		"has_guest": false,
		"status": "waiting",
		"local_ips": local_ips.duplicate(),
	}
	multiplayer.multiplayer_peer = peer
	phase = "in_room"
	_start_discovery_responder()
	room_changed.emit(room.duplicate(true))
	phase_changed.emit(phase)
	status_changed.emit("房间已创建，等待对方加入")
	return {"ok": true, "error": ""}


## 加入房间。返回 {ok, error}；异步失败通过 error_occurred 广播。
func join_room(ip: String, player_name: String, hero_id: String = "mo") -> Dictionary:
	if phase != "idle" or is_host or not room.is_empty():
		leave_room()
	var host_ip := str(ip).strip_edges()
	if host_ip == "":
		return {"ok": false, "error": "请输入房主 IP 地址。"}
	var pname := str(player_name).strip_edges()
	if pname == "":
		pname = "无名侠客"
	if pname.length() > 24:
		pname = pname.substr(0, 24)
	var hname := str(hero_id).strip_edges()
	if hname == "":
		hname = "mo"
	if hname.length() > 24:
		hname = hname.substr(0, 24)
	var peer := ENetMultiplayerPeer.new()
	var err := peer.create_client(host_ip, GAME_PORT)
	if err != OK:
		return {"ok": false, "error": "无法连接房主，请确认 IP、端口与防火墙。"}

	my_name = pname
	my_hero = hname
	is_host = false
	room = {}
	_guest_peer_id = 0
	_pending_peers.clear()
	phase = "connecting"
	_connect_deadline_ms = Time.get_ticks_msec() + CONNECT_TIMEOUT_MS
	multiplayer.multiplayer_peer = peer
	phase_changed.emit("connecting")
	status_changed.emit("正在连接房主…")
	return {"ok": true, "error": ""}


## 修改自己的命格。房主直接改 room 并同步；客人 rpc 给房主，改完由 rpc_sync_room 回来。
func set_my_hero(hero_id: String) -> void:
	var hid := str(hero_id).strip_edges()
	if hid == "":
		return
	my_hero = hid
	if phase != "in_room":
		return
	if is_host:
		if str(room.get("host_hero", "")) == hid:
			return
		room["host_hero"] = hid
		_push_room_to_guest()
	elif multiplayer.has_multiplayer_peer():
		rpc_id(1, "rpc_set_hero", hid)


## 设置自己的准备状态（仅房间内有效）。
func set_my_ready(ready: bool) -> void:
	var val := bool(ready)
	if phase != "in_room":
		return
	if is_host:
		if bool(room.get("host_ready", false)) == val:
			return
		room["host_ready"] = val
		_push_room_to_guest()
	elif multiplayer.has_multiplayer_peer():
		rpc_id(1, "rpc_set_ready", val)


## 房主开始对局：需要 has_guest 且 host_ready 且 guest_ready。
func start_battle() -> void:
	if not is_host or phase != "in_room":
		return
	if not bool(room.get("has_guest", false)) or _guest_peer_id == 0:
		error_occurred.emit("还没有对方加入房间。")
		return
	if not bool(room.get("host_ready", false)):
		error_occurred.emit("请先准备。")
		return
	if not bool(room.get("guest_ready", false)):
		error_occurred.emit("对方尚未准备。")
		return
	var config := {
		"host_name": str(room.get("host_name", "")),
		"host_hero": str(room.get("host_hero", my_hero)),
		"guest_name": str(room.get("guest_name", "")),
		"guest_hero": str(room.get("guest_hero", "")),
	}
	room["status"] = "battle"
	phase = "in_battle"
	rpc_id(_guest_peer_id, "rpc_start_battle", config)
	room_changed.emit(room.duplicate(true))
	phase_changed.emit("in_battle")
	battle_started.emit(config.duplicate(true))
	status_changed.emit("对局开始")


## 任何状态都可调用：关闭连接、停止发现、清理房间与状态；不给自己发 peer_left。
func leave_room() -> void:
	var old_phase := phase
	var was_active := old_phase != "idle" or is_host or not room.is_empty()
	if _discovery_active:
		stop_discovery()
	_close_discovery_socket()
	_stop_discovery_responder()
	_discovery_map.clear()
	_discovery_deadline_ms = 0
	_connect_deadline_ms = 0
	_pending_peers.clear()
	_guest_peer_id = 0
	is_host = false
	phase = "idle"
	room = {}
	_destroy_peer()
	if was_active:
		room_changed.emit({})
	if old_phase != "idle":
		phase_changed.emit("idle")
	if was_active:
		status_changed.emit("已离开房间")


## 本机 IPv4 地址（去掉 127.* / IPv6；无可用则 ["127.0.0.1"]）。
func get_local_ips() -> Array[String]:
	var out: Array[String] = []
	for addr in IP.get_local_addresses():
		var a := str(addr)
		if a.contains(":"):
			continue
		if a.begins_with("127.") or a == "0.0.0.0":
			continue
		if not out.has(a):
			out.append(a)
	out.sort_custom(func(a: String, b: String) -> bool: return _ip_priority(a) < _ip_priority(b))
	if out.is_empty():
		out.append("127.0.0.1")
	return out


## 开始搜索局域网房间（客人用）。默认 1.4 秒，期间每 0.25 秒发一轮探测。
func start_discovery(duration: float = 1.4) -> void:
	if is_host:
		return
	if _discovery_active:
		_close_discovery_socket()
	discovered_rooms.clear()
	_discovery_map.clear()
	discovery_changed.emit(discovered_rooms.duplicate(true))

	var udp := PacketPeerUDP.new()
	var err := udp.bind(0)
	if err != OK:
		# 静默降级：不崩溃、不抛 error_occurred，提示手动输入 IP 即可。
		_discovery_active = false
		_discovery_udp = null
		status_changed.emit("无法搜索局域网，请手动输入房主 IP")
		return
	udp.set_broadcast_enabled(true)
	_discovery_udp = udp
	_discovery_active = true
	_discovery_deadline_ms = Time.get_ticks_msec() + int(maxf(duration, 0.05) * 1000.0)
	_discovery_next_probe_ms = 0
	_discovery_probe_targets = _build_probe_targets()
	status_changed.emit("正在搜索局域网房间…")


func stop_discovery() -> void:
	if not _discovery_active and _discovery_udp == null:
		return
	_close_discovery_socket()
	discovery_changed.emit(discovered_rooms.duplicate(true))
	status_changed.emit("搜索结束，共发现 %d 个房间" % discovered_rooms.size())


func is_discovering() -> bool:
	return _discovery_active


## 客人 → 房主：发送对战动作。
func send_battle_action(action: Dictionary) -> void:
	if is_host or phase != "in_battle":
		return
	if not multiplayer.has_multiplayer_peer():
		return
	rpc_id(1, "rpc_battle_action", action.duplicate(true))


## 房主 → 客人：发送对战状态（不在房主本地 emit battle_state）。
func send_battle_state(data: Dictionary) -> void:
	if not is_host or phase != "in_battle" or _guest_peer_id == 0:
		return
	rpc_id(_guest_peer_id, "rpc_battle_state", data.duplicate(true))


## 房主 → 客人：发送对局结果（不在房主本地 emit battle_ended）。
func send_battle_end(result: Dictionary) -> void:
	if not is_host or phase != "in_battle" or _guest_peer_id == 0:
		return
	rpc_id(_guest_peer_id, "rpc_battle_end", result.duplicate(true))


## 客人 → 房主：请求回到房间（房主处理后会调用 host_return_room）。
func request_return_room() -> void:
	if is_host or phase != "in_battle":
		return
	if not multiplayer.has_multiplayer_peer():
		return
	rpc_id(1, "rpc_return_room_request")


## 房主：重置双方 ready、回 in_room、同步 room 并通知双方回到房间。
func host_return_room() -> void:
	if not is_host or phase != "in_battle" or _guest_peer_id == 0:
		return
	room["host_ready"] = false
	room["guest_ready"] = false
	room["status"] = "waiting"
	phase = "in_room"
	rpc_id(_guest_peer_id, "rpc_sync_room", room.duplicate(true))
	rpc_id(_guest_peer_id, "rpc_return_room")
	room_changed.emit(room.duplicate(true))
	phase_changed.emit("in_room")
	battle_returned.emit()
	status_changed.emit("已回到房间，请重新准备")


# ================================================================ RPC（全部 any_peer + 手工校验）
# 注意：Godot 4.8 的 @rpc 方法名不能以下划线开头；所有方法都校验 is_server / sender。


@rpc("any_peer", "call_remote", "reliable")
func rpc_hello(guest_name, guest_hero) -> void:
	if not is_host or not multiplayer.is_server() or phase == "idle":
		return
	var sender := multiplayer.get_remote_sender_id()
	if sender <= 1:
		return
	var gname := _clean_text(guest_name, "无名侠客", 24)
	var ghero := _clean_text(guest_hero, "mo", 24)

	if _guest_peer_id != 0 and sender == _guest_peer_id:
		# 当前客人重发 hello：仅房间阶段按最新资料重新同步。
		if phase == "in_room":
			room["guest_name"] = gname
			room["guest_hero"] = ghero
			_push_room_to_guest()
		return

	if bool(room.get("has_guest", false)) or phase == "in_battle" or _guest_peer_id != 0:
		rpc_id(sender, "rpc_rejected", "房间已满")
		# 给它 0.3 秒收 rpc_rejected 的机会，然后断开（由 _expire_pending_peers 处理）。
		_pending_peers[sender] = Time.get_ticks_msec() + 300
		return

	_pending_peers.erase(sender)
	_guest_peer_id = sender
	room["guest_name"] = gname
	room["guest_hero"] = ghero
	room["guest_ready"] = false
	room["has_guest"] = true
	room["status"] = "waiting"
	_push_room_to_guest()
	status_changed.emit("对方已加入房间")


@rpc("any_peer", "call_remote", "reliable")
func rpc_rejected(reason) -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if phase != "connecting":
		return
	var msg := "房间已满"
	if typeof(reason) == TYPE_STRING and str(reason) != "":
		msg = str(reason)
	_connect_deadline_ms = 0
	_destroy_peer()
	room = {}
	is_host = false
	phase = "idle"
	_guest_peer_id = 0
	_pending_peers.clear()
	room_changed.emit({})
	phase_changed.emit("idle")
	error_occurred.emit(msg)
	status_changed.emit(msg)


@rpc("any_peer", "call_remote", "reliable")
func rpc_sync_room(room_data) -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if phase == "idle":
		return
	if typeof(room_data) != TYPE_DICTIONARY:
		return
	var normalized := _normalize_room(room_data)
	if normalized.is_empty():
		return
	room = normalized
	if phase == "connecting":
		_connect_deadline_ms = 0
		phase = "in_room"
		room_changed.emit(room.duplicate(true))
		phase_changed.emit("in_room")
		status_changed.emit("已加入房间")
	else:
		room_changed.emit(room.duplicate(true))


@rpc("any_peer", "call_remote", "reliable")
func rpc_set_hero(hero_id) -> void:
	if not is_host or not multiplayer.is_server() or phase != "in_room":
		return
	var sender := multiplayer.get_remote_sender_id()
	if _guest_peer_id == 0 or sender != _guest_peer_id:
		return
	var hid := _clean_text(hero_id, "", 24)
	if hid == "" or str(room.get("guest_hero", "")) == hid:
		return
	room["guest_hero"] = hid
	_push_room_to_guest()


@rpc("any_peer", "call_remote", "reliable")
func rpc_set_ready(ready) -> void:
	if not is_host or not multiplayer.is_server() or phase != "in_room":
		return
	var sender := multiplayer.get_remote_sender_id()
	if _guest_peer_id == 0 or sender != _guest_peer_id:
		return
	if typeof(ready) != TYPE_BOOL:
		return
	if bool(room.get("guest_ready", false)) == bool(ready):
		return
	room["guest_ready"] = bool(ready)
	_push_room_to_guest()


@rpc("any_peer", "call_remote", "reliable")
func rpc_start_battle(config) -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if phase != "in_room":
		return
	if typeof(config) != TYPE_DICTIONARY:
		return
	var cfg := {
		"host_name": _clean_text(config.get("host_name", ""), "", 24),
		"host_hero": _clean_text(config.get("host_hero", "mo"), "mo", 24),
		"guest_name": _clean_text(config.get("guest_name", ""), "", 24),
		"guest_hero": _clean_text(config.get("guest_hero", "mo"), "mo", 24),
	}
	room["host_name"] = cfg["host_name"]
	room["host_hero"] = cfg["host_hero"]
	room["guest_name"] = cfg["guest_name"]
	room["guest_hero"] = cfg["guest_hero"]
	room["status"] = "battle"
	phase = "in_battle"
	room_changed.emit(room.duplicate(true))
	phase_changed.emit("in_battle")
	battle_started.emit(cfg)
	status_changed.emit("对局开始")


@rpc("any_peer", "call_remote", "reliable")
func rpc_battle_action(action) -> void:
	if not multiplayer.is_server() or not is_host:
		return
	if phase != "in_battle":
		return
	var sender := multiplayer.get_remote_sender_id()
	if _guest_peer_id == 0 or sender != _guest_peer_id:
		return
	if typeof(action) != TYPE_DICTIONARY:
		return
	remote_battle_action.emit(action.duplicate(true))


@rpc("any_peer", "call_remote", "reliable")
func rpc_battle_state(data) -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if typeof(data) != TYPE_DICTIONARY:
		return
	battle_state.emit(data.duplicate(true))


@rpc("any_peer", "call_remote", "reliable")
func rpc_battle_end(result) -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if typeof(result) != TYPE_DICTIONARY:
		return
	battle_ended.emit(result.duplicate(true))


@rpc("any_peer", "call_remote", "reliable")
func rpc_return_room_request() -> void:
	if not is_host or not multiplayer.is_server():
		return
	if phase != "in_battle":
		return
	var sender := multiplayer.get_remote_sender_id()
	if _guest_peer_id == 0 or sender != _guest_peer_id:
		return
	host_return_room()


@rpc("any_peer", "call_remote", "reliable")
func rpc_return_room() -> void:
	if multiplayer.is_server():
		return
	if multiplayer.get_remote_sender_id() != 1:
		return
	if phase == "idle" or phase == "connecting":
		return
	var changed := phase != "in_room"
	phase = "in_room"
	# rpc_sync_room 可靠有序，一般先到；这里做一次兜底，避免残留 battle 状态。
	if not room.is_empty() and (str(room.get("status", "")) == "battle" or bool(room.get("host_ready", false)) or bool(room.get("guest_ready", false))):
		room["host_ready"] = false
		room["guest_ready"] = false
		room["status"] = "waiting"
		room_changed.emit(room.duplicate(true))
	if changed:
		phase_changed.emit("in_room")
	battle_returned.emit()
	status_changed.emit("已回到房间，请重新准备")


# ================================================================ Multiplayer 信号


func _on_peer_connected(peer_id: int) -> void:
	if not is_host:
		return
	if phase == "idle":
		return
	_pending_peers[peer_id] = Time.get_ticks_msec() + HELLO_TIMEOUT_MS


func _on_peer_disconnected(peer_id: int) -> void:
	_pending_peers.erase(peer_id)
	if not is_host or phase == "idle":
		return
	if _guest_peer_id == 0 or peer_id != _guest_peer_id:
		return
	var old_phase := phase
	_guest_peer_id = 0
	room["guest_name"] = ""
	room["guest_hero"] = ""
	room["guest_ready"] = false
	room["has_guest"] = false
	room["status"] = "waiting"
	if phase == "in_battle":
		phase = "in_room"
	peer_left.emit("对方已断开连接")
	room_changed.emit(room.duplicate(true))
	if phase != old_phase:
		phase_changed.emit(phase)
	status_changed.emit("对方已断开连接")


func _on_connected_to_server() -> void:
	if is_host or phase != "connecting":
		return
	if not multiplayer.has_multiplayer_peer():
		return
	rpc_id(1, "rpc_hello", my_name, my_hero)
	status_changed.emit("已连接房主，正在进入房间…")


func _on_connection_failed() -> void:
	if is_host or phase != "connecting":
		return
	_fail_client_connect("无法连接房主，请确认 IP、端口与防火墙。")


func _on_server_disconnected() -> void:
	if is_host:
		return
	if phase == "idle":
		return
	_connect_deadline_ms = 0
	_destroy_peer()
	room = {}
	is_host = false
	phase = "idle"
	_guest_peer_id = 0
	_pending_peers.clear()
	peer_left.emit("房主已断开连接")
	room_changed.emit({})
	phase_changed.emit("idle")
	status_changed.emit("房主已断开连接")


# ================================================================ 内部工具


func _fail_client_connect(message: String) -> void:
	_connect_deadline_ms = 0
	_destroy_peer()
	room = {}
	is_host = false
	phase = "idle"
	_guest_peer_id = 0
	_pending_peers.clear()
	room_changed.emit({})
	phase_changed.emit("idle")
	error_occurred.emit(message)


## 房主 → 当前客人：推送 room 并本地 emit room_changed（房主是权威）。
func _push_room_to_guest() -> void:
	if is_host and _guest_peer_id != 0 and multiplayer.has_multiplayer_peer():
		rpc_id(_guest_peer_id, "rpc_sync_room", room.duplicate(true))
	room_changed.emit(room.duplicate(true))


func _destroy_peer() -> void:
	if not multiplayer.has_multiplayer_peer():
		multiplayer.multiplayer_peer = null
		return
	var peer = multiplayer.multiplayer_peer
	if peer is ENetMultiplayerPeer:
		peer.close()
	multiplayer.multiplayer_peer = null


func _expire_pending_peers() -> void:
	var now := Time.get_ticks_msec()
	var expired: Array = []
	for pid in _pending_peers.keys():
		if now >= int(_pending_peers[pid]):
			expired.append(int(pid))
	for pid in expired:
		_pending_peers.erase(pid)
		_disconnect_non_guest(pid)


func _disconnect_non_guest(peer_id: int) -> void:
	if not is_host or not multiplayer.has_multiplayer_peer():
		return
	if peer_id == _guest_peer_id:
		return
	if not multiplayer.get_peers().has(peer_id):
		return
	var peer = multiplayer.multiplayer_peer
	if peer != null:
		peer.disconnect_peer(peer_id)


func _clean_text(value, fallback: String, max_len: int) -> String:
	var s := ""
	if typeof(value) == TYPE_STRING or typeof(value) == TYPE_STRING_NAME:
		s = str(value).strip_edges()
	if s == "":
		return fallback
	if s.length() > max_len:
		s = s.substr(0, max_len)
	return s


func _normalize_room(data: Dictionary) -> Dictionary:
	if not data.has("host_name") or not data.has("has_guest") or not data.has("status") or not data.has("host_ready") or not data.has("guest_ready"):
		return {}
	var out := {
		"room_name": str(data.get("room_name", "")),
		"port": int(data.get("port", GAME_PORT)),
		"host_name": str(data.get("host_name", "")),
		"host_hero": str(data.get("host_hero", "mo")),
		"host_ready": bool(data.get("host_ready", false)),
		"guest_name": str(data.get("guest_name", "")),
		"guest_hero": str(data.get("guest_hero", "")),
		"guest_ready": bool(data.get("guest_ready", false)),
		"has_guest": bool(data.get("has_guest", false)),
		"status": str(data.get("status", "waiting")),
	}
	if data.has("local_ips") and typeof(data["local_ips"]) == TYPE_ARRAY:
		out["local_ips"] = (data["local_ips"] as Array).duplicate(true)
	return out


func _ip_priority(a: String) -> int:
	if a.begins_with("192.168."):
		return 0
	if a.begins_with("10."):
		return 1
	if a.begins_with("172."):
		return 2
	if a.begins_with("169.254."):
		return 8
	return 5


# ================================================================ UDP 发现


func _build_probe_targets() -> Array[String]:
	var targets: Array[String] = ["255.255.255.255", "127.0.0.1"]
	for ip in get_local_ips():
		if ip != "127.0.0.1" and not targets.has(ip):
			targets.append(ip)
	return targets


func _send_discovery_probe() -> void:
	if _discovery_udp == null:
		return
	var payload := DISCOVERY_MAGIC.to_utf8_buffer()
	for target in _discovery_probe_targets:
		var err := _discovery_udp.set_dest_address(target, DISCOVERY_PORT)
		if err != OK:
			continue
		_discovery_udp.put_packet(payload)


func _poll_discovery() -> void:
	var udp := _discovery_udp
	if udp == null:
		return
	while udp.get_available_packet_count() > 0:
		var packet := udp.get_packet()
		if udp.get_packet_error() != OK:
			continue
		var from_ip := udp.get_packet_ip()
		var text := packet.get_string_from_utf8().strip_edges()
		if text == "":
			continue
		var parsed = JSON.parse_string(text)
		if typeof(parsed) != TYPE_DICTIONARY:
			continue
		var d: Dictionary = parsed
		if str(d.get("magic", "")) != ROOM_MAGIC:
			continue
		var port := int(d.get("port", GAME_PORT))
		if port <= 0 or port > 65535:
			port = GAME_PORT
		var item := {
			"room_name": str(d.get("room_name", "")),
			"host_name": str(d.get("host_name", "")),
			"host_ip": from_ip,
			"port": port,
			"has_guest": bool(d.get("has_guest", false)),
			"status": str(d.get("status", "waiting")),
		}
		if from_ip == "" or from_ip == "0.0.0.0":
			continue
		var key := "%s:%d" % [from_ip, port]
		var changed := false
		if not _discovery_map.has(key):
			changed = true
		else:
			var old: Dictionary = _discovery_map[key]
			for field in ["room_name", "host_name", "host_ip", "port", "has_guest", "status"]:
				if old.get(field) != item.get(field):
					changed = true
					break
		if changed:
			_discovery_map[key] = item
			_rebuild_discovered_rooms()
			discovery_changed.emit(discovered_rooms.duplicate(true))
	var now := Time.get_ticks_msec()
	if now >= _discovery_deadline_ms:
		stop_discovery()
	elif now >= _discovery_next_probe_ms:
		_send_discovery_probe()
		_discovery_next_probe_ms = now + DISCOVERY_PROBE_INTERVAL_MS


func _rebuild_discovered_rooms() -> void:
	var keys := _discovery_map.keys()
	keys.sort()
	discovered_rooms.clear()
	for k in keys:
		discovered_rooms.append((_discovery_map[k] as Dictionary).duplicate(true))


func _close_discovery_socket() -> void:
	_discovery_active = false
	_discovery_deadline_ms = 0
	if _discovery_udp != null:
		_discovery_udp.close()
		_discovery_udp = null


func _start_discovery_responder() -> void:
	_stop_discovery_responder()
	var udp := PacketPeerUDP.new()
	var err := udp.bind(DISCOVERY_PORT)
	if err != OK:
		# 端口被占（例如同一台机器已经开了一个房）或不可用：静默降级，不影响 ENet 房间。
		push_warning("Net: UDP 发现应答端口 %d 绑定失败（%s），已跳过 UDP 发现。" % [DISCOVERY_PORT, error_string(err)])
		return
	_discovery_responder = udp


func _stop_discovery_responder() -> void:
	if _discovery_responder != null:
		_discovery_responder.close()
		_discovery_responder = null


func _poll_discovery_responder() -> void:
	var udp := _discovery_responder
	if udp == null or not is_host:
		return
	while udp.get_available_packet_count() > 0:
		var packet := udp.get_packet()
		if udp.get_packet_error() != OK:
			continue
		var from_ip := udp.get_packet_ip()
		var from_port := udp.get_packet_port()
		if from_ip == "":
			continue
		var text := packet.get_string_from_utf8().strip_edges()
		if text != DISCOVERY_MAGIC:
			continue
		if room.is_empty():
			continue
		var reply := {
			"magic": ROOM_MAGIC,
			"room_name": str(room.get("room_name", "")),
			"host_name": str(room.get("host_name", "")),
			"port": GAME_PORT,
			"has_guest": bool(room.get("has_guest", false)),
			"status": str(room.get("status", "waiting")),
		}
		if udp.set_dest_address(from_ip, from_port) != OK:
			continue
		udp.put_packet(JSON.stringify(reply).to_utf8_buffer())
