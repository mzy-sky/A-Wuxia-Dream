extends Control

var app: Control
var screen_params: Dictionary = {}
var _selected_node: String = ""
var _paths_row: HBoxContainer
var _detail_v: VBoxContainer
var _xp_l: Label
var _cult_l: Label
var _cult_bar: PixelBar
var _realm_l: Label
var _unlock_btn: Button
var _node_buttons: Dictionary = {}
const BG := "res://assets/art/backgrounds/cultivation.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    UIStyle.add_bg(self, BG, 0.3)
    UIStyle.add_ambient(self, "dust", 26)
    _pick_initial()
    _build()
    _refresh_all()

func _pick_initial() -> void:
    for nid in ["a1", "b1", "c1", "a2", "b2", "c2", "a3", "b3", "c3"]:
        if GameState.get_node_status(nid) == "available":
            _selected_node = nid
            return
    var unlocked := GameState.get_unlocked_nodes()
    if unlocked.size() > 0:
        _selected_node = str(unlocked[unlocked.size() - 1])
    else:
        _selected_node = "a1"

func _build() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.86)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 90)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 90)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bl)
    var back := UIStyle.button("返回落雁镇", "ghost", 20, 138)
    back.position = Vector2(22, 22)
    back.size = Vector2(138, 44)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)
    var title := UIStyle.brush("周天闭关", 58, UIStyle.C_GOLD_L)
    title.position = Vector2(174, 4)
    title.size = Vector2(300, 64)
    add_child(title)
    var sub := UIStyle.label("任督冲脉 · 九穴周天 · 一呼一吸，皆是修行", 19, UIStyle.C_MIST)
    sub.position = Vector2(180, 64)
    sub.size = Vector2(520, 24)
    add_child(sub)
    var info := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.82), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    info.position = Vector2(624, 8)
    info.size = Vector2(502, 70)
    var iv := UIStyle.vbox(2)
    info.add_child(iv)
    var ix := UIStyle.hbox(6)
    ix.add_child(UIStyle.ui_icon("meditate", 22))
    _xp_l = UIStyle.label("", 20, UIStyle.C_GOLD_L)
    ix.add_child(_xp_l)
    _cult_l = UIStyle.label("", 18, UIStyle.C_PARCH)
    _cult_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    ix.add_child(_cult_l)
    iv.add_child(ix)
    _cult_bar = PixelBar.new()
    _cult_bar.fill_color = Color(0.42, 0.33, 0.18)
    _cult_bar.fill_hi = UIStyle.C_GOLD_L
    _cult_bar.border_color = UIStyle.C_GOLD_D
    _cult_bar.custom_minimum_size = Vector2(470, 14)
    _cult_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    iv.add_child(_cult_bar)
    add_child(info)
    var guide := UIStyle.button("闭关指引", "ghost", 20, 112)
    guide.position = Vector2(1144, 24)
    guide.size = Vector2(112, 44)
    guide.pressed.connect(func(): app.open_help("cultivation"))
    add_child(guide)

    var left := UIStyle.panel(12, Color(0.025, 0.038, 0.052, 0.84), Color(0.45, 0.38, 0.26, 0.75), 1)
    left.position = Vector2(24, 102)
    left.size = Vector2(858, 598)
    add_child(left)
    _paths_row = UIStyle.hbox(10)
    _paths_row.alignment = BoxContainer.ALIGNMENT_CENTER
    left.add_child(_paths_row)

    var right := UIStyle.panel(18, Color(0.028, 0.042, 0.058, 0.92), Color(0.45, 0.38, 0.26, 0.85), 2)
    right.position = Vector2(898, 102)
    right.size = Vector2(358, 598)
    add_child(right)
    _detail_v = UIStyle.vbox(7)
    right.add_child(_detail_v)
    _refresh_all()

func _refresh_all() -> void:
    var info: Dictionary = GameState.get_cultivation_info()
    _xp_l.text = "修为 %d" % GameState.get_xp()
    if bool(info.get("is_max", false)):
        _cult_l.text = "修炼 Lv.%d %s · 机缘 %d · 已臻圆满" % [int(info.get("level", 1)), str(info.get("name", "")), GameState.get_fate()]
        _cult_bar.set_values(1.0, 1.0)
    else:
        _cult_l.text = "修炼 Lv.%d %s · 机缘 %d/%d → %s" % [int(info.get("level", 1)), str(info.get("name", "")), GameState.get_fate(), int(info.get("next_at", 0)), str(info.get("next_name", ""))]
        _cult_bar.set_values(float(info.get("progress_value", 0)), float(info.get("progress_max", 1)))
    _refresh_paths()
    _refresh_detail()

func _node_visual_state(nid: String) -> String:
    return GameState.get_node_status(nid)

func _refresh_paths() -> void:
    UIStyle.clean(_paths_row)
    _node_buttons.clear()
    for pid in GameData.NODE_PATH_ORDER:
        var path: Dictionary = GameData.NODE_PATHS[str(pid)]
        var accent := Color.from_string(str(path.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)
        var col := VBoxContainer.new()
        col.add_theme_constant_override("separation", 2)
        col.custom_minimum_size = Vector2(270, 0)
        col.size_flags_vertical = Control.SIZE_EXPAND_FILL
        _paths_row.add_child(col)
        var hd := HBoxContainer.new()
        hd.add_theme_constant_override("separation", 6)
        var nm := UIStyle.brush(str(path.get("name", "")), 42, accent, HORIZONTAL_ALIGNMENT_LEFT, false)
        nm.custom_minimum_size.y = 48
        hd.add_child(nm)
        var sp := Control.new()
        sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        hd.add_child(sp)
        var done := 0
        for nid in path.get("nodes", []):
            if GameState.is_node_unlocked(str(nid)):
                done += 1
        var pct := UIStyle.label("%d / 3" % done, 20, accent)
        pct.size_flags_vertical = Control.SIZE_SHRINK_CENTER
        hd.add_child(pct)
        col.add_child(hd)
        col.add_child(UIStyle.label(str(path.get("motto", "")), 17, Color(0.72, 0.75, 0.69, 0.86)))
        col.add_child(UIStyle.label(str(path.get("desc", "")), 15, UIStyle.C_DIM))
        col.add_child(UIStyle.spacer(2))
        var nodes: Array = path.get("nodes", [])
        for i in range(nodes.size()):
            var nid := str(nodes[i])
            var n: Dictionary = GameData.get_node(nid)
            var is_sel := nid == _selected_node
            var b := Button.new()
            b.custom_minimum_size = Vector2(270, 118)
            b.size = Vector2(270, 118)
            b.focus_mode = Control.FOCUS_NONE
            b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
            b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
            b.add_theme_stylebox_override("normal", _node_style(nid, accent, false, is_sel))
            b.add_theme_stylebox_override("hover", _node_style(nid, accent, true, is_sel))
            b.add_theme_stylebox_override("pressed", _node_style(nid, accent, true, is_sel))
            b.pressed.connect(_on_node_pressed.bind(nid))
            b.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))
            var mc := UIStyle.margin(10, 8, 10, 8)
            b.add_child(mc)
            mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
            var h := UIStyle.hbox(8)
            mc.add_child(h)
            h.add_child(UIStyle.icon("res://assets/art/ui/%s.png" % str(n.get("icon", "meditate")), 40, accent if GameState.is_node_unlocked(nid) else (UIStyle.C_PARCH if GameState.is_node_available(nid) else UIStyle.C_DIM)))
            var tv := UIStyle.vbox(1)
            tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
            var tr := UIStyle.hbox(5)
            tr.add_child(UIStyle.label(str(n.get("name", "")), 25, UIStyle.C_PARCH if GameState.is_node_available(nid) or GameState.is_node_unlocked(nid) else UIStyle.C_DIM))
            var tsp := Control.new()
            tsp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
            tr.add_child(tsp)
            var st := GameState.get_node_status(nid)
            if st == "unlocked":
                tr.add_child(UIStyle.ui_icon("check", 20, UIStyle.C_JADE_L))
                tr.add_child(UIStyle.label("已通", 16, UIStyle.C_JADE_L))
            elif st == "available":
                tr.add_child(UIStyle.label("可通", 16, UIStyle.C_GOLD_L))
            else:
                tr.add_child(UIStyle.ui_icon("lock", 20, UIStyle.C_DIM))
            tv.add_child(tr)
            var dl := UIStyle.label(str(n.get("desc", "")), 17, UIStyle.C_BONE if st != "locked" else UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
            dl.custom_minimum_size.x = 176
            tv.add_child(dl)
            var cost_l := UIStyle.label("已打通" if st == "unlocked" else "消耗修为 %d" % int(n.get("cost", 0)), 17, UIStyle.C_JADE_L if st == "unlocked" else UIStyle.C_GOLD_L)
            tv.add_child(cost_l)
            h.add_child(tv)
            _ignore_mouse(mc)
            col.add_child(b)
            _node_buttons[nid] = b
            if i < nodes.size() - 1:
                var conn := ColorRect.new()
                conn.color = Color(accent.r, accent.g, accent.b, 0.45 if GameState.is_node_unlocked(nid) else 0.22)
                conn.custom_minimum_size = Vector2(2, 14)
                conn.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
                col.add_child(conn)
        var fill := Control.new()
        fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
        col.add_child(fill)
        col.add_child(UIStyle.label("「 气行周天，百脉自通 」", 16, Color(0.68, 0.7, 0.64, 0.55), null, HORIZONTAL_ALIGNMENT_CENTER))

func _node_style(nid: String, accent: Color, hover: bool, selected: bool) -> StyleBoxFlat:
    var st := GameState.get_node_status(nid)
    var sb := StyleBoxFlat.new()
    if st == "locked":
        sb.bg_color = Color(0.025, 0.035, 0.045, 0.78)
        sb.border_color = Color(0.27, 0.28, 0.26, 0.6)
    elif st == "unlocked":
        sb.bg_color = Color(accent.r * 0.18 + 0.02, accent.g * 0.18 + 0.03, accent.b * 0.18 + 0.04, 0.88)
        sb.border_color = Color(accent.r, accent.g, accent.b, 0.7)
    else:
        sb.bg_color = Color(0.045, 0.062, 0.08, 0.92) if not hover else Color(0.07, 0.09, 0.11, 0.97)
        sb.border_color = accent if hover else Color(accent.r, accent.g, accent.b, 0.6)
    if selected:
        sb.border_color = UIStyle.C_GOLD_L
        sb.set_border_width_all(3)
        sb.bg_color = Color(0.075, 0.085, 0.095, 0.97)
    else:
        sb.set_border_width_all(2)
    sb.shadow_color = Color(0, 0, 0, 0.3)
    sb.shadow_size = 4
    sb.anti_aliasing = false
    return sb

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _on_node_pressed(nid: String) -> void:
    _selected_node = nid
    Audio.play_sfx("ui_click")
    _refresh_all()

func _refresh_detail() -> void:
    UIStyle.clean(_detail_v)
    if _selected_node == "":
        return
    var n: Dictionary = GameData.get_node(_selected_node)
    var path: Dictionary = GameData.NODE_PATHS.get(str(n.get("path", "")), {})
    var accent := Color.from_string(str(path.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)
    var st := GameState.get_node_status(_selected_node)
    var head := UIStyle.hbox(6)
    head.add_child(UIStyle.label("穴 窍 详 情", 21, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(sp)
    head.add_child(UIStyle.label(str(path.get("name", "")), 20, accent))
    _detail_v.add_child(head)
    _detail_v.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    var top := UIStyle.hbox(10)
    top.add_child(UIStyle.icon("res://assets/art/ui/%s.png" % str(n.get("icon", "meditate")), 74, accent))
    var nv := UIStyle.vbox(0)
    nv.add_child(UIStyle.brush(str(n.get("name", "")), 52, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false))
    nv.add_child(UIStyle.label(str(path.get("name", "")) + " · " + str(path.get("motto", "")), 17, accent))
    top.add_child(nv)
    _detail_v.add_child(top)
    var desc := UIStyle.label(str(n.get("desc", "")), 25, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    desc.custom_minimum_size.x = 310
    _detail_v.add_child(desc)
    var st_l := "已打通 · 永久生效" if st == "unlocked" else ("可运转周天" if st == "available" else "需先打通前一穴窍")
    var stc := UIStyle.C_JADE_L if st == "unlocked" else (UIStyle.C_GOLD_L if st == "available" else UIStyle.C_DIM)
    _detail_v.add_child(UIStyle.label(st_l, 20, stc))
    var req := str(n.get("requires", ""))
    if req != "":
        var rn: Dictionary = GameData.get_node(req)
        var req_l := UIStyle.label("前置穴窍：%s%s" % [str(rn.get("name", req)), "（已通）" if GameState.is_node_unlocked(req) else "（未通）"], 18, UIStyle.C_MIST if GameState.is_node_unlocked(req) else UIStyle.C_DIM)
        _detail_v.add_child(req_l)
    var cost_box := UIStyle.panel(8, Color(0.035, 0.05, 0.065, 0.8), Color(0.4, 0.35, 0.25, 0.6), 1, false)
    var ch := UIStyle.hbox(8)
    ch.add_child(UIStyle.ui_icon("meditate", 26))
    ch.add_child(UIStyle.label("消耗修为  %d" % int(n.get("cost", 0)), 23, UIStyle.C_GOLD_L))
    var csp := Control.new()
    csp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    ch.add_child(csp)
    ch.add_child(UIStyle.label("持有 %d" % GameState.get_xp(), 19, UIStyle.C_MIST))
    cost_box.add_child(ch)
    _detail_v.add_child(cost_box)
    _detail_v.add_child(UIStyle.spacer(2))
    # 修炼等级（机缘进度）
    var realm: Dictionary = GameState.get_realm()
    var realm_panel := UIStyle.panel(10, Color(0.032, 0.048, 0.062, 0.85), Color(accent.r, accent.g, accent.b, 0.45), 1, false)
    var rv := UIStyle.vbox(3)
    var rh := UIStyle.hbox(8)
    rh.add_child(UIStyle.label("当前修炼等级", 18, UIStyle.C_DIM))
    var rsp := Control.new()
    rsp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    rh.add_child(rsp)
    rh.add_child(UIStyle.label("Lv.%d · %s" % [int(realm.get("level", 1)), str(realm.get("name", "凡尘"))], 24, Color.from_string(str(realm.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)))
    rv.add_child(rh)
    var bar := PixelBar.new()
    bar.fill_color = Color(0.45, 0.37, 0.2)
    bar.fill_hi = UIStyle.C_GOLD_L
    bar.border_color = UIStyle.C_GOLD_D
    bar.custom_minimum_size = Vector2(300, 16)
    if bool(realm.get("is_max", false)):
        bar.set_values(1.0, 1.0)
    else:
        bar.set_values(float(realm.get("progress_value", 0)), float(realm.get("progress_max", 1)))
    rv.add_child(bar)
    if bool(realm.get("is_max", false)):
        rv.add_child(UIStyle.label("机缘 %d · 已臻登仙圆满" % GameState.get_fate(), 17, UIStyle.C_GOLD_L))
    else:
        rv.add_child(UIStyle.label("机缘 %d / %d · 距 %s 还需 %d" % [GameState.get_fate(), int(realm.get("next_at", 0)), str(realm.get("next_name", "")), maxi(0, int(realm.get("next_at", 0)) - GameState.get_fate())], 17, UIStyle.C_GOLD_L))
    var hid := UIStyle.label("机缘来自：对战、秘境试炼、成功炼丹、打造装备、商肆交易、随机事件。", 15, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    hid.custom_minimum_size.x = 300
    rv.add_child(hid)
    rv.add_child(UIStyle.label("已通穴窍 %d / 9 · 穴窍仍需消耗修为" % GameState.get_unlocked_count(), 15, UIStyle.C_DIM))
    realm_panel.add_child(rv)
    _detail_v.add_child(realm_panel)
    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _detail_v.add_child(fill)
    _unlock_btn = UIStyle.button("运 转 周 天", "primary", 25, 310)
    _unlock_btn.custom_minimum_size.y = 54
    if st == "unlocked":
        _unlock_btn.text = "此 穴 已 通"
        _unlock_btn.disabled = true
    elif st == "locked":
        _unlock_btn.text = "需 先 通 前 穴"
        _unlock_btn.disabled = true
    elif GameState.get_xp() < int(n.get("cost", 0)):
        _unlock_btn.text = "修 为 不 足（还差 %d）" % (int(n.get("cost", 0)) - GameState.get_xp())
        _unlock_btn.disabled = true
    else:
        _unlock_btn.text = "运 转 周 天"
        _unlock_btn.disabled = false
    _unlock_btn.add_theme_color_override("font_color", UIStyle.C_PARCH)
    _unlock_btn.pressed.connect(_unlock_selected)
    _detail_v.add_child(_unlock_btn)
    _detail_v.add_child(UIStyle.label("穴窍加成永久生效，在 AI 悬赏战斗中自动生效；LAN 切磋不启用。", 16, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER, false, true))

func _unlock_selected() -> void:
    var n: Dictionary = GameData.get_node(_selected_node)
    var res: Dictionary = GameState.unlock_node(_selected_node)
    if not res.get("ok", false):
        app.toast(str(res.get("reason", "无法打通")), "warn")
        Audio.play_sfx("error")
        return
    Audio.play_sfx("unlock")
    app.toast("已打通「%s」— %s" % [str(n.get("name", "")), str(n.get("desc", ""))], "success", 2.2)
    var path: Dictionary = GameData.NODE_PATHS.get(str(n.get("path", "")), {})
    var found := false
    for nid in path.get("nodes", []):
        if GameState.get_node_status(str(nid)) == "available":
            _selected_node = str(nid)
            found = true
            break
    if not found:
        for nid in ["a1", "b1", "c1", "a2", "b2", "c2", "a3", "b3", "c3"]:
            if GameState.get_node_status(nid) == "available":
                _selected_node = nid
                break
    _refresh_all()

func on_escape() -> void:
    app.show_screen("hub")