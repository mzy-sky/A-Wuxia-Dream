extends Control

var app: Control
var screen_params: Dictionary = {}
var selected_id: String = ""
var _card_buttons: Dictionary = {}
var _fight_btn: Button
var _detail_desc: Label
var _detail_quote: Label
var _reward_line: Label
var _selected_label: Label
var _cycle_btn: Button
const BG := "res://assets/art/backgrounds/battle_temple.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    UIStyle.add_bg(self, BG, 0.66)
    UIStyle.add_side_gradient(self, true, 0.68, 0.4)
    UIStyle.add_ambient(self, "ember", 20)
    _build()

func _build() -> void:
    var back := UIStyle.button("返回落雁镇", "ghost", 21, 150)
    back.position = Vector2(34, 22)
    back.size = Vector2(150, 44)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)
    var title := UIStyle.brush("论剑台 · 悬赏榜", 50, UIStyle.C_GOLD_L)
    title.position = Vector2(196, 8)
    title.size = Vector2(520, 60)
    add_child(title)
    var sub := UIStyle.label("六道悬赏，一纸江湖。胜者得牌、得修为、得奇珍。", 20, UIStyle.C_MIST)
    sub.position = Vector2(200, 66)
    sub.size = Vector2(620, 28)
    add_child(sub)
    var right := HBoxContainer.new()
    right.add_theme_constant_override("separation", 8)
    right.position = Vector2(884, 24)
    right.size = Vector2(360, 44)
    right.alignment = BoxContainer.ALIGNMENT_END
    add_child(right)
    var xp_chip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.82), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    var xr := UIStyle.hbox(5)
    xr.add_child(UIStyle.ui_icon("meditate", 22))
    xr.add_child(UIStyle.label("修为 %d" % GameState.get_xp(), 20, UIStyle.C_GOLD_L))
    xp_chip.add_child(xr)
    right.add_child(xp_chip)
    _cycle_btn = UIStyle.button("", "secondary", 18, 206)
    _cycle_btn.custom_minimum_size = Vector2(206, 42)
    _cycle_btn.focus_mode = Control.FOCUS_NONE
    _cycle_btn.pressed.connect(_on_cycle_pressed)
    right.add_child(_cycle_btn)

    selected_id = ""
    for eid in GameData.ENEMY_ORDER:
        if GameState.is_enemy_unlocked(str(eid)) and not GameState.is_enemy_defeated(str(eid)):
            selected_id = str(eid)
            break
    if selected_id == "":
        selected_id = "e6" if GameState.is_enemy_defeated("e6") else "e1"

    var grid := GridContainer.new()
    grid.columns = 3
    grid.add_theme_constant_override("h_separation", 16)
    grid.add_theme_constant_override("v_separation", 14)
    grid.position = Vector2(48, 98)
    grid.size = Vector2(1184, 452)
    add_child(grid)
    for i in range(GameData.ENEMY_ORDER.size()):
        grid.add_child(_make_bounty_card(str(GameData.ENEMY_ORDER[i]), i))

    _build_detail()
    _refresh_selection()
    _refresh_cycle_btn()

func _make_bounty_card(eid: String, index: int) -> Button:
    var e: Dictionary = GameData.get_enemy(eid)
    var unlocked := GameState.is_enemy_unlocked(eid)
    var defeated := GameState.is_enemy_defeated(eid)
    var btn := Button.new()
    btn.custom_minimum_size = Vector2(384, 220)
    btn.size = Vector2(384, 220)
    btn.focus_mode = Control.FOCUS_NONE
    btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    btn.clip_contents = true
    btn.disabled = not unlocked
    btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    btn.add_theme_stylebox_override("normal", _card_style(false, unlocked))
    btn.add_theme_stylebox_override("hover", _card_style(true, unlocked))
    btn.add_theme_stylebox_override("pressed", _card_style(true, unlocked))
    btn.add_theme_stylebox_override("disabled", _card_style(false, false))
    btn.pressed.connect(func(): _select(eid))
    btn.mouse_entered.connect(func(): if unlocked: Audio.play_sfx("ui_hover"))
    _card_buttons[eid] = btn

    var mc := UIStyle.margin(14, 10, 14, 10)
    btn.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var h := UIStyle.hbox(12)
    mc.add_child(h)
    var face := TextureRect.new()
    face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    face.custom_minimum_size = Vector2(132, 196)
    face.size = Vector2(132, 196)
    face.mouse_filter = Control.MOUSE_FILTER_IGNORE
    if ResourceLoader.exists(str(e.get("portrait", ""))):
        face.texture = load(str(e.get("portrait", "")))
    if not unlocked:
        face.modulate = Color(0.35, 0.4, 0.42, 0.8)
    h.add_child(face)
    var v := UIStyle.vbox(2)
    v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(v)
    var top := UIStyle.hbox(6)
    var idx_names := ["壹", "贰", "叁", "肆", "伍", "陆"]
    top.add_child(UIStyle.label("悬赏 · %s" % idx_names[index], 17, UIStyle.C_GOLD if unlocked else UIStyle.C_DIM))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    if defeated:
        top.add_child(UIStyle.label("已伏", 17, UIStyle.C_JADE_L))
    elif unlocked:
        top.add_child(UIStyle.label("未败", 17, UIStyle.C_CINNABAR_L))
    else:
        top.add_child(UIStyle.ui_icon("lock", 20, UIStyle.C_DIM))
    v.add_child(top)
    var nm := UIStyle.brush(str(e.get("name", "")), 42, UIStyle.C_PARCH if unlocked else UIStyle.C_DIM, HORIZONTAL_ALIGNMENT_LEFT, false)
    nm.custom_minimum_size.y = 48
    nm.clip_text = true
    v.add_child(nm)
    v.add_child(UIStyle.label(str(e.get("title", "")), 20, UIStyle.C_GOLD if unlocked else UIStyle.C_DIM))
    var stars := HBoxContainer.new()
    stars.add_theme_constant_override("separation", 3)
    stars.mouse_filter = Control.MOUSE_FILTER_IGNORE
    for i in range(5):
        var s := UIStyle.ui_icon("star_on" if i < int(e.get("difficulty", 1)) else "star_off", 19, Color.WHITE if unlocked else Color(0.4, 0.44, 0.43, 0.7))
        stars.add_child(s)
    v.add_child(stars)
    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(fill)
    if unlocked:
        var blurb := UIStyle.label(str(e.get("quote", "")), 16, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        blurb.custom_minimum_size.x = 190
        blurb.custom_minimum_size.y = 44
        v.add_child(blurb)
    else:
        var lock_line := UIStyle.label("击败上一位强敌后解锁", 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        lock_line.custom_minimum_size.x = 190
        v.add_child(lock_line)
    _ignore_mouse(mc)
    return btn

func _card_style(hover: bool, unlocked: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    if not unlocked:
        sb.bg_color = Color(0.03, 0.04, 0.05, 0.78)
        sb.border_color = Color(0.25, 0.27, 0.26, 0.6)
    elif hover:
        sb.bg_color = Color(0.065, 0.085, 0.105, 0.97)
        sb.border_color = UIStyle.C_GOLD_L
    else:
        sb.bg_color = Color(0.035, 0.05, 0.067, 0.92)
        sb.border_color = Color(0.48, 0.4, 0.26, 0.8)
    sb.set_border_width_all(2)
    sb.shadow_color = Color(0, 0, 0, 0.36)
    sb.shadow_size = 6
    sb.shadow_offset = Vector2(0, 3)
    sb.anti_aliasing = false
    return sb

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _select(eid: String) -> void:
    if eid == "" or not GameState.is_enemy_unlocked(eid):
        return
    selected_id = eid
    _refresh_selection()
    Audio.play_sfx("seal")

func _build_detail() -> void:
    var p := UIStyle.panel(14, Color(0.028, 0.042, 0.058, 0.95), Color(0.49, 0.40, 0.25, 0.9), 2)
    p.position = Vector2(48, 562)
    p.size = Vector2(1184, 136)
    add_child(p)
    var h := UIStyle.hbox(14)
    p.add_child(h)
    var left := UIStyle.vbox(2)
    left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var row := UIStyle.hbox(8)
    _selected_label = UIStyle.label("", 25, UIStyle.C_GOLD_L)
    row.add_child(_selected_label)
    row.add_child(UIStyle.label("· 悬赏详情", 19, UIStyle.C_DIM))
    left.add_child(row)
    _detail_desc = UIStyle.label("", 18, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _detail_desc.custom_minimum_size.x = 600
    _detail_desc.custom_minimum_size.y = 44
    left.add_child(_detail_desc)
    _detail_quote = UIStyle.label("", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _detail_quote.custom_minimum_size.x = 600
    _detail_quote.custom_minimum_size.y = 24
    left.add_child(_detail_quote)
    h.add_child(left)
    var rv := UIStyle.vbox(4)
    rv.custom_minimum_size.x = 300
    var rtitle := UIStyle.label("悬 赏 酬 谢", 18, UIStyle.C_GOLD)
    rv.add_child(rtitle)
    _reward_line = UIStyle.label("", 16, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _reward_line.custom_minimum_size.x = 300
    _reward_line.custom_minimum_size.y = 60
    rv.add_child(_reward_line)
    h.add_child(rv)
    _fight_btn = UIStyle.button("拔 剑 应 战", "primary", 25, 212)
    _fight_btn.custom_minimum_size.y = 64
    _fight_btn.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    _fight_btn.pressed.connect(_on_fight)
    h.add_child(_fight_btn)

func _refresh_selection() -> void:
    for eid in _card_buttons:
        var b: Button = _card_buttons[eid]
        var unlocked := GameState.is_enemy_unlocked(str(eid))
        if unlocked:
            b.add_theme_stylebox_override("normal", _selected_style(str(eid)))
            b.add_theme_stylebox_override("hover", _selected_style(str(eid), true))
            b.add_theme_stylebox_override("pressed", _selected_style(str(eid), true))
    if selected_id == "":
        return
    var e: Dictionary = GameData.get_enemy(selected_id)
    var defeated := GameState.is_enemy_defeated(selected_id)
    _selected_label.text = "%s · %s%s" % [str(e.get("name", "")), str(e.get("title", "")), "（已伏，可再战）" if defeated else ""]
    _detail_desc.text = str(e.get("desc", ""))
    _detail_quote.text = "「%s」" % str(e.get("quote", ""))
    var rw: Dictionary = e.get("rewards", {})
    var names: Array = []
    for iid in rw.get("ingredients", {}):
        names.append("%s×%d" % [str(GameData.get_ingredient(str(iid)).get("name", iid)), int(rw["ingredients"][iid])])
    if not defeated:
        _reward_line.text = "首胜修为 +%d；再次 +%d\n%s\n首胜额外：%s" % [int(rw.get("xp_first", 0)), int(rw.get("xp_repeat", 0)), "、".join(PackedStringArray(names.slice(0, 3))), _first_extra_text(e)]
    else:
        _reward_line.text = "再战修为 +%d\n%s" % [int(rw.get("xp_repeat", 0)), "、".join(PackedStringArray(names))]
    var unlocked := GameState.is_enemy_unlocked(selected_id)
    _fight_btn.disabled = not unlocked
    _fight_btn.text = "拔 剑 应 战" if unlocked else "尚 未 解 锁"
    _fight_btn.add_theme_color_override("font_color", UIStyle.C_PARCH)

func _selected_style(eid: String, hover: bool = false) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    var sel := eid == selected_id
    sb.bg_color = Color(0.065, 0.085, 0.105, 0.97) if (sel or hover) else Color(0.035, 0.05, 0.067, 0.92)
    sb.border_color = UIStyle.C_GOLD_L if sel else (UIStyle.C_GOLD if hover else Color(0.48, 0.4, 0.26, 0.8))
    sb.set_border_width_all(3 if sel else 2)
    sb.shadow_color = Color(0, 0, 0, 0.38)
    sb.shadow_size = 8 if sel else 6
    sb.shadow_offset = Vector2(0, 3)
    sb.anti_aliasing = false
    return sb

func _first_extra_text(e: Dictionary) -> String:
    var ex: Dictionary = e.get("rewards", {}).get("first_extra", {})
    var parts: Array = []
    for iid in ex:
        parts.append("%s×%d" % [str(GameData.get_ingredient(str(iid)).get("name", iid)), int(ex[iid])])
    return "、".join(PackedStringArray(parts)) if parts.size() > 0 else "无"

func _refresh_cycle_btn() -> void:
    if _cycle_btn == null:
        return
    var cs: Dictionary = GameState.get_cycle_summary()
    if bool(cs.get("can_advance", false)):
        _cycle_btn.disabled = false
        _cycle_btn.text = "周目 %d · 入轮回 ›" % int(cs.get("cycle", 1))
    else:
        _cycle_btn.disabled = true
        _cycle_btn.text = "周目 %d · 已破 %d / 6" % [int(cs.get("cycle", 1)), int(cs.get("cleared", 0))]

func _on_cycle_pressed() -> void:
    var cs: Dictionary = GameState.get_cycle_summary()
    if not bool(cs.get("can_advance", false)):
        app.toast("先击破本周目六道悬赏，再入下一周目。", "info", 1.8)
        return
    app.confirm("入下一周目？", "你已击破本周目六道悬赏。入轮回后，六位强敌会更强、奖励也更丰厚；修为、机缘、装备、牌组与洞府陈设全部保留。周目无上限，越战越强。", "入轮回 · 周目 %d" % (int(cs.get("cycle", 1)) + 1), func():
        var r: Dictionary = GameState.advance_cycle()
        if r.get("ok", false):
            Audio.play_sfx("unlock")
            selected_id = "e1"
            app.show_screen("encounter", {}, false)
            app.toast("踏入第 %d 周目 · 敌威与奖励皆已提升" % int(r.get("cycle", 1)), "success", 2.4)
    )

func _on_fight() -> void:
    if selected_id == "":
        return
    if not GameState.is_enemy_unlocked(selected_id):
        app.toast("请先击败上一位悬赏强敌", "warn")
        return
    Audio.play_sfx("seal")
    var ed: Dictionary = ExpansionData.get_enemy(selected_id)
    app.open_dice_roll("掷骰定先手", "论剑台 · 周目 %d · %s" % [GameState.get_cycle(), str(ed.get("name", ""))], func(first_side: int):
        app.show_screen("battle", {"enemy_id": selected_id, "first_side": first_side, "cycle": GameState.get_cycle()})
    )

func on_escape() -> void:
    app.show_screen("hub")