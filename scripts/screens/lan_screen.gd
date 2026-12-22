extends Control

var app: Control
var screen_params: Dictionary = {}
var _mode: String = "entry"
var _nickname: String = ""
var _hero_choice: String = "mo"
var _nick_edit: LineEdit
var _ip_edit: LineEdit
var _disc_list_vb: VBoxContainer
var _disc_status_l: Label
var _disc_panel: PanelContainer
var _disc_scroll: ScrollContainer
var _rebuild_queued: bool = false
var _room: Dictionary = {}
const BG := "res://assets/art/backgrounds/lan.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _nickname = Net.my_name if Net.my_name != "" else GameState.get_player_name()
    if _nickname.strip_edges() == "":
        _nickname = GameData.STARTING_PLAYER_NAME
    var profile_hero := GameState.get_hero_id()
    if Net.phase == "idle" and GameData.HEROES.has(profile_hero):
        _hero_choice = profile_hero
    elif GameData.HEROES.has(Net.my_hero):
        _hero_choice = Net.my_hero
    elif GameData.HEROES.has(profile_hero):
        _hero_choice = profile_hero
    else:
        _hero_choice = "mo"
    Net.room_changed.connect(_on_room_changed_sig)
    Net.phase_changed.connect(_on_phase_changed_sig)
    Net.discovery_changed.connect(_on_discovery_changed_sig)
    # v2.0.0：进入/回到房间时刷新自己的联机 loadout（升级属性/装备/灵宝/穴窍 + 丹囊快照）。
    Net.set_my_loadout(GameState.get_lan_loadout())
    _rebuild()

func _on_room_changed_sig(_r: Dictionary) -> void:
    _queue_rebuild()

func _on_phase_changed_sig(_p: String) -> void:
    _queue_rebuild()

func _queue_rebuild() -> void:
    if _rebuild_queued:
        return
    _rebuild_queued = true
    call_deferred("_do_rebuild")

func _do_rebuild() -> void:
    _rebuild_queued = false
    if not is_inside_tree():
        return
    _rebuild()

func _rebuild() -> void:
    if Net.phase == "in_battle":
        return
    UIStyle.clean(self)
    _disc_list_vb = null
    _disc_status_l = null
    _disc_panel = null
    _disc_scroll = null
    _nick_edit = null
    _ip_edit = null
    match Net.phase:
        "connecting":
            _mode = "connecting"
            _build_connecting()
        "in_room":
            _mode = "room"
            _build_room()
        _:
            _mode = "entry"
            _build_entry()

# ================= 入口页 ===================
func _paint_topbar(title_text: String, subtitle: String) -> void:
    UIStyle.add_bg(self, BG, 0.38)
    UIStyle.add_side_gradient(self, true, 0.55, 0.45)
    UIStyle.add_ambient(self, "petal", 18)
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.86)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 96)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 96)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bl)
    var title := UIStyle.brush(title_text, 60, UIStyle.C_GOLD_L)
    title.position = Vector2(176, 4)
    title.size = Vector2(420, 68)
    add_child(title)
    var sub := UIStyle.label(subtitle, 19, UIStyle.C_MIST)
    sub.position = Vector2(182, 68)
    sub.size = Vector2(640, 24)
    add_child(sub)

func _build_entry() -> void:
    _paint_topbar("同袍论剑", "局域网双人对战 · 三骰定先手 · 携修行入局")
    var back := UIStyle.button("返回落雁镇", "ghost", 20, 138)
    back.position = Vector2(22, 24)
    back.size = Vector2(138, 44)
    back.pressed.connect(_go_back_hub)
    add_child(back)
    var online_btn := UIStyle.button("网络联机大厅 · 未开放", "ghost", 19, 220)
    online_btn.position = Vector2(1028, 26)
    online_btn.size = Vector2(220, 42)
    online_btn.pressed.connect(func(): app.show_screen("online"))
    add_child(online_btn)

    var nr := HBoxContainer.new()
    nr.add_theme_constant_override("separation", 10)
    nr.position = Vector2(48, 108)
    nr.size = Vector2(1184, 48)
    add_child(nr)
    nr.add_child(UIStyle.label("侠名", 23, UIStyle.C_PARCH))
    _nick_edit = UIStyle.line_edit("输入你的侠名", _nickname, 12, 224)
    nr.add_child(_nick_edit)
    var nhint := UIStyle.label("（联机显示用 · 12 字内）", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, true)
    nr.add_child(nhint)
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    nr.add_child(sp)
    nr.add_child(UIStyle.label("同一局域网 · 最多两人 · 三骰定先手", 19, UIStyle.C_GOLD))

    # 创立房间
    var hp := UIStyle.panel(18, Color(0.028, 0.043, 0.06, 0.93), Color(0.45, 0.38, 0.26, 0.86), 2)
    hp.position = Vector2(48, 170)
    hp.size = Vector2(560, 436)
    add_child(hp)
    var hv := UIStyle.vbox(6)
    hp.add_child(hv)
    hv.add_child(UIStyle.brush("创 立 房 间", 44, UIStyle.C_GOLD_L))
    hv.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var hh := UIStyle.hbox(12)
    hh.add_child(UIStyle.ui_icon("lan", 60, UIStyle.C_GOLD_L))
    var hdesc := UIStyle.vbox(2)
    hdesc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hdesc.add_child(UIStyle.label("摆下两盏灯，一壶酒，等一位同袍。", 23, UIStyle.C_PARCH))
    hdesc.add_child(UIStyle.label("你将成为房主，可任选命格；开局三骰定先手，房间最多两位侠客。", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true))
    hh.add_child(hdesc)
    hv.add_child(hh)
    hv.add_child(UIStyle.label("① 创建房间后，把界面上的局域网地址告诉好友。", 19, UIStyle.C_BONE))
    hv.add_child(UIStyle.label("② 好友刷新附近房间，或输入地址来加入你的房间。", 19, UIStyle.C_BONE))
    hv.add_child(UIStyle.label("③ 双方各选命格并准备，由房主点「开始对局」，三骰定先手。", 19, UIStyle.C_BONE))
    var ips := Net.get_local_ips()
    var ip_panel := UIStyle.panel(8, Color(0.035, 0.052, 0.065, 0.86), Color(0.4, 0.35, 0.25, 0.55), 1, false)
    var ip_h := UIStyle.hbox(6)
    ip_h.add_child(UIStyle.ui_icon("lantern", 24))
    var ips_text := " / ".join(PackedStringArray(ips))
    var ipl := UIStyle.label("本机地址：%s" % ips_text, 19, UIStyle.C_GOLD_L)
    ipl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    ipl.clip_text = true
    ip_h.add_child(ipl)
    var copyb := UIStyle.button("复制", "ghost", 17, 64)
    copyb.custom_minimum_size = Vector2(64, 34)
    copyb.pressed.connect(_copy_ip)
    ip_h.add_child(copyb)
    ip_panel.add_child(ip_h)
    hv.add_child(ip_panel)
    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    hv.add_child(fill)
    var create_btn := UIStyle.button("创 立 房 间", "primary", 25, 340)
    create_btn.custom_minimum_size.y = 54
    create_btn.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    create_btn.pressed.connect(_on_create_pressed)
    hv.add_child(create_btn)

    # 加入房间
    var jp := UIStyle.panel(18, Color(0.028, 0.043, 0.06, 0.93), Color(0.45, 0.38, 0.26, 0.86), 2)
    jp.position = Vector2(632, 170)
    jp.size = Vector2(600, 436)
    add_child(jp)
    var jv := UIStyle.vbox(5)
    jp.add_child(jv)
    jv.add_child(UIStyle.brush("叩 门 入 席", 44, UIStyle.C_GOLD_L))
    jv.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var rr := UIStyle.hbox(8)
    var refresh := UIStyle.button("刷新附近房间", "jade", 20, 200)
    refresh.pressed.connect(_on_refresh_discovery)
    rr.add_child(refresh)
    _disc_status_l = UIStyle.label("正在寻觅附近的论剑台……", 18, UIStyle.C_MIST)
    _disc_status_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _disc_status_l.clip_text = true
    rr.add_child(_disc_status_l)
    jv.add_child(rr)
    _disc_panel = UIStyle.panel(7, Color(0.022, 0.034, 0.046, 0.8), Color(0.36, 0.32, 0.25, 0.65), 1, false)
    _disc_panel.custom_minimum_size = Vector2(0, 150)
    jv.add_child(_disc_panel)
    _disc_scroll = ScrollContainer.new()
    _disc_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _disc_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_disc_scroll)
    _disc_panel.add_child(_disc_scroll)
    _disc_list_vb = UIStyle.vbox(4)
    _disc_list_vb.custom_minimum_size.x = 534
    _disc_scroll.add_child(_disc_list_vb)
    var ip_row := UIStyle.hbox(8)
    ip_row.add_child(UIStyle.label("房主 IP", 21, UIStyle.C_PARCH))
    _ip_edit = UIStyle.line_edit("例如 192.168.1.20", "", 64, 260)
    ip_row.add_child(_ip_edit)
    var jb := UIStyle.button("加 入 房 间", "primary", 23, 150)
    jb.pressed.connect(_on_join_pressed)
    ip_row.add_child(jb)
    jv.add_child(ip_row)
    jv.add_child(UIStyle.label("本机双开测试可填 127.0.0.1；也可直接点击上方发现的房间加入。", 17, UIStyle.C_DIM))
    jv.add_child(UIStyle.label("若局域网广播被防火墙拦截，请向房主索要 IP 手动加入。", 17, UIStyle.C_DIM))

    var foot1 := UIStyle.label("同一 Wi-Fi / 局域网  ·  三骰定先手（各三枚）  ·  最多两人  ·  ENet UDP 28777  /  发现端口 28778", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    foot1.position = Vector2(140, 622)
    foot1.size = Vector2(1000, 26)
    add_child(foot1)
    var foot2 := UIStyle.label("切磋携带：各自装备、丹药、修炼等级与穴窍加成；等级限制：双方修炼等级相差 ≤ 1 级。", 18, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    foot2.position = Vector2(140, 650)
    foot2.size = Vector2(1000, 26)
    add_child(foot2)
    var foot3 := UIStyle.label("⚠ 若无法连接，请确认在同一局域网，并允许 Godot / 游戏通过 Windows 防火墙。", 17, Color(0.67, 0.62, 0.48, 0.75), null, HORIZONTAL_ALIGNMENT_CENTER)
    foot3.position = Vector2(140, 676)
    foot3.size = Vector2(1000, 24)
    add_child(foot3)

    _refresh_discovery_ui(Net.discovered_rooms)
    if not Net.is_discovering():
        Net.start_discovery(1.5)
        _disc_status_l.text = "正在寻觅附近的论剑台……"
        call_deferred("_sync_discovery_status")

func _sync_discovery_status() -> void:
    if _disc_status_l != null and is_instance_valid(_disc_status_l):
        var arr := _dedupe_rooms(Net.discovered_rooms)
        if Net.is_discovering():
            _disc_status_l.text = "正在寻觅附近的论剑台……"
        elif arr.size() > 0:
            _disc_status_l.text = "发现 %d 个附近房间" % arr.size()
        else:
            _disc_status_l.text = "尚未发现房间 · 可稍后刷新或手动输入 IP"

func _copy_ip() -> void:
    var ips := Net.get_local_ips()
    if ips.is_empty():
        app.toast("未取得本机局域网地址，请手动查看网络设置。", "warn")
        return
    var first := str(ips[0])
    DisplayServer.clipboard_set(first)
    app.toast("已复制本机地址：%s" % first, "success", 1.8)

func _go_back_hub() -> void:
    Net.leave_room()
    app.show_screen("hub")

func _on_create_pressed() -> void:
    if Net.phase != "idle":
        return
    var nm := _nickname
    if _nick_edit != null:
        nm = _nick_edit.text
    nm = GameState.clean_name(nm)
    _nickname = nm
    var hc := _hero_choice
    if not GameData.HEROES.has(hc):
        hc = GameState.get_hero_id()
    if not GameData.HEROES.has(hc):
        hc = "mo"
    var res: Dictionary = Net.host_room(nm, hc, "", GameState.get_lan_loadout())
    if not res.get("ok", false):
        app.toast(str(res.get("error", "无法创建房间")), "warn")
        Audio.play_sfx("error")
        return
    Audio.play_sfx("seal")

func _on_join_pressed() -> void:
    if Net.phase != "idle":
        return
    var ip := _ip_edit.text.strip_edges() if _ip_edit != null else ""
    if ip == "":
        app.toast("请先输入房主 IP 地址，或从附近房间列表选择。", "warn")
        Audio.play_sfx("error")
        return
    _join_by_ip(ip)

func _join_by_ip(ip: String) -> void:
    if Net.phase != "idle":
        return
    var nm := _nick_edit.text if _nick_edit != null else _nickname
    nm = GameState.clean_name(nm)
    _nickname = nm
    var hc := _hero_choice
    if not GameData.HEROES.has(hc):
        hc = "mo"
    var res: Dictionary = Net.join_room(ip, nm, hc, GameState.get_lan_loadout())
    if not res.get("ok", false):
        app.toast(str(res.get("error", "无法加入房间")), "warn")
        Audio.play_sfx("error")
        return
    Audio.play_sfx("seal")

func _on_refresh_discovery() -> void:
    if Net.phase != "idle":
        return
    Net.start_discovery(1.6)
    if _disc_status_l != null:
        _disc_status_l.text = "正在寻觅附近的论剑台……"
    _refresh_discovery_ui(Net.discovered_rooms)
    Audio.play_sfx("ui_click")

func _dedupe_rooms(rooms: Array) -> Array:
    var by_key: Dictionary = {}
    for r in rooms:
        if not (r is Dictionary):
            continue
        var d: Dictionary = r
        var key := "%s|%s|%s" % [str(d.get("room_name", "")), str(d.get("host_name", "")), str(d.get("port", 28777))]
        if not by_key.has(key):
            by_key[key] = d.duplicate(true)
        else:
            var old: Dictionary = by_key[key]
            if str(old.get("host_ip", "")) == "127.0.0.1" and str(d.get("host_ip", "")) != "127.0.0.1":
                by_key[key] = d.duplicate(true)
    var out: Array = []
    for k in by_key:
        out.append(by_key[k])
    return out

func _on_discovery_changed_sig(rooms: Array) -> void:
    if _mode == "entry":
        _refresh_discovery_ui(rooms)
        if _disc_status_l != null and is_instance_valid(_disc_status_l):
            var arr := _dedupe_rooms(rooms)
            if Net.is_discovering():
                _disc_status_l.text = "正在寻觅附近的论剑台……"
            elif arr.size() > 0:
                _disc_status_l.text = "发现 %d 个附近房间" % arr.size()
            else:
                _disc_status_l.text = "尚未发现房间 · 可稍后刷新或手动输入 IP"

func _refresh_discovery_ui(rooms: Array) -> void:
    if _disc_list_vb == null or not is_instance_valid(_disc_list_vb):
        return
    UIStyle.clean(_disc_list_vb)
    var arr := _dedupe_rooms(rooms)
    if arr.is_empty():
        var e1 := UIStyle.label("尚未发现附近的论剑台。", 19, UIStyle.C_DIM)
        _disc_list_vb.add_child(e1)
        _disc_list_vb.add_child(UIStyle.label("可点击「刷新附近房间」，或输入房主 IP 直接加入。", 17, UIStyle.C_DIM))
        return
    for r in arr:
        var d: Dictionary = r
        var full := bool(d.get("has_guest", false)) or str(d.get("status", "waiting")) == "battle"
        var rowp := UIStyle.panel(5, Color(0.035, 0.05, 0.065, 0.9), Color(0.35, 0.32, 0.26, 0.6), 1, false)
        var rh := UIStyle.hbox(6)
        rowp.add_child(rh)
        var tv := UIStyle.vbox(0)
        tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        tv.add_child(UIStyle.label("%s" % str(d.get("room_name", "论剑台")), 20, UIStyle.C_GOLD_L))
        tv.add_child(UIStyle.label("房主：%s  ·  %s" % [str(d.get("host_name", "")), str(d.get("host_ip", ""))], 17, UIStyle.C_MIST))
        rh.add_child(tv)
        if full:
            rh.add_child(UIStyle.label("已满", 18, UIStyle.C_DIM))
        else:
            var jb := UIStyle.button("加入", "jade", 18, 82)
            jb.custom_minimum_size = Vector2(82, 38)
            jb.pressed.connect(_join_by_ip.bind(str(d.get("host_ip", ""))))
            rh.add_child(jb)
        _disc_list_vb.add_child(rowp)

# ================= 叩门中 ===================
func _build_connecting() -> void:
    UIStyle.add_bg(self, BG, 0.55)
    UIStyle.add_ambient(self, "dust", 18)
    var title := UIStyle.brush("叩 门 中", 68, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER)
    title.position = Vector2(440, 210)
    title.size = Vector2(400, 86)
    add_child(title)
    var l := UIStyle.label("正在向房主递上名帖，请稍候……", 25, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER)
    l.position = Vector2(390, 316)
    l.size = Vector2(500, 34)
    add_child(l)
    var l2 := UIStyle.label("连接成功后将自动进入论剑房间。", 20, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    l2.position = Vector2(390, 356)
    l2.size = Vector2(500, 28)
    add_child(l2)
    var cancel := UIStyle.button("取 消 叩 门", "ghost", 22, 200)
    cancel.position = Vector2(540, 418)
    cancel.size = Vector2(200, 50)
    cancel.pressed.connect(func():
        Net.leave_room()
        _queue_rebuild()
    )
    add_child(cancel)

# ================= 房间 ===================
func _room_ips() -> Array:
    var arr: Array = _room.get("local_ips", [])
    if arr.is_empty():
        arr = Net.get_local_ips()
    var out: Array = []
    for ip in arr:
        if not out.has(str(ip)):
            out.append(str(ip))
    return out

func _on_room_room_changed_ignore() -> void:
    pass

func _build_room() -> void:
    _room = Net.room.duplicate(true)
    if _room.is_empty():
        _build_connecting()
        return
    _paint_topbar("同袍论剑", "房间已开 · 煮酒候同袍 · 以武会友，点到为止")
    var leave_b := UIStyle.button("离开房间", "ghost", 20, 118)
    leave_b.position = Vector2(22, 24)
    leave_b.size = Vector2(118, 44)
    leave_b.pressed.connect(_confirm_leave_room)
    add_child(leave_b)
    var guide := UIStyle.button("同袍规则", "ghost", 20, 112)
    guide.position = Vector2(1144, 24)
    guide.size = Vector2(112, 44)
    guide.pressed.connect(func(): app.open_help("lan"))
    add_child(guide)

    # 房间信息条
    var strip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.92), Color(0.45, 0.38, 0.26, 0.85), 1, false)
    strip.position = Vector2(48, 94)
    strip.size = Vector2(1184, 48)
    add_child(strip)
    var sh := UIStyle.hbox(8)
    strip.add_child(sh)
    sh.add_child(UIStyle.label("房 间", 19, UIStyle.C_GOLD))
    var rn := UIStyle.label(str(_room.get("room_name", "论剑台")), 23, UIStyle.C_GOLD_L)
    sh.add_child(rn)
    var div := ColorRect.new()
    div.color = Color(0.42, 0.36, 0.24, 0.55)
    div.custom_minimum_size = Vector2(1, 28)
    sh.add_child(div)
    if Net.is_host:
        var ips := _room_ips()
        var ip_label := UIStyle.label("局域网地址：%s" % " / ".join(PackedStringArray(ips)), 19, UIStyle.C_PARCH)
        ip_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        ip_label.clip_text = true
        sh.add_child(ip_label)
        var cb := UIStyle.button("复制 IP", "ghost", 17, 88)
        cb.custom_minimum_size = Vector2(88, 34)
        cb.pressed.connect(_copy_ip)
        sh.add_child(cb)
    else:
        var who := UIStyle.label("已连接房主：%s  ·  等候房主布置战局" % str(_room.get("host_name", "")), 19, UIStyle.C_PARCH)
        who.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        sh.add_child(who)
    sh.add_child(UIStyle.label("端口 28777", 17, UIStyle.C_DIM))

    var host_seat := _make_seat(true, 48)
    add_child(host_seat)
    var guest_seat := _make_seat(false, 768)
    add_child(guest_seat)
    var vs := UIStyle.brush("VS", 106, Color(0.925, 0.816, 0.541, 0.86), HORIZONTAL_ALIGNMENT_CENTER)
    vs.position = Vector2(514, 258)
    vs.size = Vector2(252, 116)
    add_child(vs)
    var v1 := UIStyle.label("同 袍 论 剑", 21, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    v1.position = Vector2(514, 374)
    v1.size = Vector2(252, 28)
    add_child(v1)
    var v2 := UIStyle.label("三骰定先手 · 双方各掷三次\n携装备丹药与修炼加成", 17, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    v2.position = Vector2(514, 408)
    v2.size = Vector2(252, 50)
    add_child(v2)
    var v3 := UIStyle.label("等级限制：修炼等级差 ≤ 1 级", 16, Color(0.68, 0.66, 0.58, 0.7), null, HORIZONTAL_ALIGNMENT_CENTER)
    v3.position = Vector2(514, 470)
    v3.size = Vector2(252, 24)
    add_child(v3)

    # 底部状态与按钮
    var is_host := Net.is_host
    var hr := bool(_room.get("host_ready", false))
    var gr := bool(_room.get("guest_ready", false))
    var has_guest := bool(_room.get("has_guest", false))
    var my_ready := hr if is_host else gr
    var status := ""
    var sc := UIStyle.C_MIST
    if not has_guest:
        status = "虚位以待 · 等待侠客叩门…… 请把本机地址告诉好友，或让好友刷新附近房间。"
    elif hr and gr:
        status = "双方已准备，可以开始对局。" if is_host else "双方已准备，等待房主开始对局……"
        sc = UIStyle.C_JADE_L
    elif hr and not gr:
        status = "房主已准备，等待客人准备……"
    elif gr and not hr:
        status = "客人已准备，等待房主准备……"
    else:
        status = "双方尚未准备。各选命格，准备就绪后由房主开局。"
    var sl := UIStyle.label(status, 21, sc, null, HORIZONTAL_ALIGNMENT_CENTER)
    sl.position = Vector2(140, 558)
    sl.size = Vector2(1000, 28)
    add_child(sl)
    var btn_row := HBoxContainer.new()
    btn_row.add_theme_constant_override("separation", 12)
    btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
    btn_row.position = Vector2(0, 596)
    btn_row.size = Vector2(1280, 54)
    add_child(btn_row)
    var ready_btn := UIStyle.button("取 消 准 备" if my_ready else "准 备", "jade" if my_ready else "primary", 24, 190)
    ready_btn.custom_minimum_size.y = 50
    ready_btn.pressed.connect(_on_ready_toggle)
    btn_row.add_child(ready_btn)
    if is_host:
        var start_btn := UIStyle.button("开 始 对 局", "primary", 25, 230)
        start_btn.custom_minimum_size.y = 50
        start_btn.disabled = not (has_guest and hr and gr)
        start_btn.add_theme_color_override("font_color", UIStyle.C_PARCH)
        if not has_guest:
            start_btn.text = "等 待 客 人"
        elif not (hr and gr):
            start_btn.text = "等 待 双 方 准 备"
        start_btn.pressed.connect(_on_start_battle)
        btn_row.add_child(start_btn)
    var leave2 := UIStyle.button("离 开 房 间", "ghost", 21, 160)
    leave2.custom_minimum_size.y = 50
    leave2.pressed.connect(_confirm_leave_room)
    btn_row.add_child(leave2)
    var hint := UIStyle.label("每位侠客可随时点选自己的命格；双方准备后由房主开始。操作以鼠标点击为主。", 17, Color(0.66, 0.66, 0.59, 0.7), null, HORIZONTAL_ALIGNMENT_CENTER)
    hint.position = Vector2(240, 664)
    hint.size = Vector2(800, 24)
    add_child(hint)

func _pid_style(selected: bool, hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.09, 0.085, 0.06, 0.97) if selected else (Color(0.065, 0.085, 0.105, 0.96) if hover else Color(0.03, 0.045, 0.06, 0.9))
    sb.border_color = UIStyle.C_GOLD_L if selected else (UIStyle.C_GOLD if hover else Color(0.38, 0.33, 0.25, 0.7))
    sb.set_border_width_all(2 if selected else 1)
    sb.anti_aliasing = false
    return sb

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _level_name(lvl: int) -> String:
    for row in ExpansionData.CULTIVATION_LEVELS:
        if int((row as Dictionary).get("level", 0)) == lvl:
            return str((row as Dictionary).get("name", ""))
    return ""


func _make_seat(is_host_seat: bool, x: float) -> PanelContainer:
    var local := (is_host_seat and Net.is_host) or ((not is_host_seat) and not Net.is_host)
    var has_guest := bool(_room.get("has_guest", false))
    var has_player := is_host_seat or has_guest
    var pname := str(_room.get("host_name" if is_host_seat else "guest_name", ""))
    var hero_id := str(_room.get("host_hero" if is_host_seat else "guest_hero", "mo"))
    var ready := bool(_room.get("host_ready" if is_host_seat else "guest_ready", false))
    var hero: Dictionary = GameData.get_hero(hero_id)
    var lo_raw: Variant = _room.get("host_loadout" if is_host_seat else "guest_loadout", {})
    var lo: Dictionary = lo_raw if typeof(lo_raw) == TYPE_DICTIONARY else {}
    var lvl := int(lo.get("level", 1))
    var lvl_name := _level_name(lvl)
    var pill_n := (lo.get("pills", []) as Array).size() if typeof(lo.get("pills", [])) == TYPE_ARRAY else 0
    var accent: Color = Color.from_string(str(hero.get("accent", "#d9d2bd")), UIStyle.C_GOLD_L) if has_player else UIStyle.C_GOLD_D
    var p := UIStyle.panel(14, Color(0.028, 0.043, 0.06, 0.93), Color(0.45, 0.38, 0.26, 0.86) if has_player else Color(0.32, 0.31, 0.27, 0.75), 2)
    p.position = Vector2(x, 154)
    p.size = Vector2(464, 390)
    var v := UIStyle.vbox(3)
    p.add_child(v)
    var hd := UIStyle.hbox(6)
    hd.add_child(UIStyle.label("房主" if is_host_seat else "客人", 20, UIStyle.C_GOLD if is_host_seat else UIStyle.C_JADE_L))
    if local and has_player:
        hd.add_child(UIStyle.label("· 你", 19, accent))
    if has_player:
        hd.add_child(UIStyle.label("· Lv.%d %s · 丹囊 %d 枚" % [lvl, lvl_name, pill_n], 17, UIStyle.C_MIST))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hd.add_child(sp)
    if has_player:
        if ready:
            hd.add_child(UIStyle.ui_icon("check", 20, UIStyle.C_JADE_L))
            hd.add_child(UIStyle.label("已准备", 19, UIStyle.C_JADE_L))
        else:
            hd.add_child(UIStyle.label("未准备", 18, UIStyle.C_DIM))
    v.add_child(hd)
    if not has_player:
        var box := Control.new()
        box.size_flags_vertical = Control.SIZE_EXPAND_FILL
        box.mouse_filter = Control.MOUSE_FILTER_IGNORE
        var ic := UIStyle.ui_icon("lan", 104, Color(0.68, 0.62, 0.46, 0.65))
        ic.position = Vector2(158, 48)
        ic.size = Vector2(104, 104)
        box.add_child(ic)
        var t := UIStyle.brush("虚 位 以 待", 46, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER)
        t.position = Vector2(40, 162)
        t.size = Vector2(340, 56)
        box.add_child(t)
        var l1 := UIStyle.label("等待侠客叩门……", 22, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
        l1.position = Vector2(40, 222)
        l1.size = Vector2(340, 30)
        box.add_child(l1)
        var l2 := UIStyle.label("请把上方的局域网地址告诉好友，\n或让好友刷新附近房间、输入 IP 加入。", 18, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
        l2.position = Vector2(20, 266)
        l2.size = Vector2(380, 52)
        box.add_child(l2)
        v.add_child(box)
        v.add_child(UIStyle.spacer(2))
        v.add_child(UIStyle.label("同袍将至，先饮一杯。", 17, Color(0.68, 0.66, 0.58, 0.65), null, HORIZONTAL_ALIGNMENT_CENTER))
        return p
    var portrait := TextureRect.new()
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    portrait.custom_minimum_size = Vector2(0, 142)
    portrait.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
    if ResourceLoader.exists(str(hero.get("portrait", ""))):
        portrait.texture = load(str(hero.get("portrait", "")))
    v.add_child(portrait)
    var nr := UIStyle.hbox(6)
    var nl := UIStyle.brush(pname, 44, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    nl.custom_minimum_size.y = 48
    nl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    nl.clip_text = true
    nr.add_child(nl)
    v.add_child(nr)
    var hl := UIStyle.label("%s · %s" % [str(hero.get("name", "")), str(hero.get("title", ""))], 21, accent)
    v.add_child(hl)
    if local:
        var hrow := HBoxContainer.new()
        hrow.add_theme_constant_override("separation", 6)
        hrow.mouse_filter = Control.MOUSE_FILTER_IGNORE
        for hid in GameData.HERO_ORDER:
            var hh: Dictionary = GameData.get_hero(str(hid))
            var sel := str(hid) == hero_id
            var hb := Button.new()
            hb.custom_minimum_size = Vector2(140, 60)
            hb.size = Vector2(140, 60)
            hb.focus_mode = Control.FOCUS_NONE
            hb.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
            hb.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
            hb.add_theme_stylebox_override("normal", _pid_style(sel, false))
            hb.add_theme_stylebox_override("hover", _pid_style(sel, true))
            hb.add_theme_stylebox_override("pressed", _pid_style(sel, true))
            var ch := UIStyle.hbox(4)
            ch.alignment = BoxContainer.ALIGNMENT_CENTER
            ch.add_child(UIStyle.icon(str(hh.get("face", "")), 36))
            ch.add_child(UIStyle.label(str(hh.get("name", "")), 18, UIStyle.C_PARCH))
            hb.add_child(ch)
            ch.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
            ch.alignment = BoxContainer.ALIGNMENT_CENTER
            _ignore_mouse(ch)
            hb.pressed.connect(_on_hero_pick.bind(str(hid)))
            hrow.add_child(hb)
        v.add_child(hrow)
        v.add_child(UIStyle.label("点选命格即可更换（房主 / 客人各选各的）", 16, UIStyle.C_DIM))
    else:
        var pd := UIStyle.label("命格被动 · %s：%s" % [str(hero.get("passive_name", "")), str(hero.get("passive_desc", ""))], 17, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        pd.custom_minimum_size.x = 410
        v.add_child(pd)
        var st := UIStyle.label("已准备，等待开始。" if ready else "正在挑选命格……", 18, UIStyle.C_JADE_L if ready else UIStyle.C_DIM)
        v.add_child(st)
    return p

func _on_hero_pick(hid: String) -> void:
    if not GameData.HEROES.has(hid):
        return
    _hero_choice = hid
    Net.set_my_hero(hid)
    Audio.play_sfx("ui_click")

func _on_ready_toggle() -> void:
    var cur := false
    if Net.is_host:
        cur = bool(_room.get("host_ready", false))
    else:
        cur = bool(_room.get("guest_ready", false))
    Net.set_my_ready(not cur)
    Audio.play_sfx("ui_click")

func _on_start_battle() -> void:
    Net.start_battle()
    Audio.play_sfx("seal")

func _confirm_leave_room() -> void:
    var msg := "离开房间后，你的房间与等待的联结都会断开。" if Net.is_host else "离开后你将被移出房间，房主仍会留在房间中。"
    app.confirm("离开房间？", msg, "离开", Callable(self, "_do_leave_room"), "继续论剑", true)

func _do_leave_room() -> void:
    Net.leave_room()
    _queue_rebuild()

func on_escape() -> void:
    if Net.phase == "in_room":
        _confirm_leave_room()
    elif Net.phase == "connecting":
        Net.leave_room()
        _queue_rebuild()
    else:
        _go_back_hub()