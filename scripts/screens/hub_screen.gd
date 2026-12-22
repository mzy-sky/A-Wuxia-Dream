extends Control

var app: Control
var screen_params: Dictionary = {}
var _next_enemy_id: String = ""
const BG := "res://assets/art/backgrounds/hub.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    if not GameState.has_profile():
        app.show_screen("title", {}, false)
        return
    UIStyle.add_bg(self, BG, 0.12)
    var dim := ColorRect.new()
    dim.color = Color(0.018, 0.028, 0.04, 0.22)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(dim)
    UIStyle.add_ambient(self, "petal", 18)
    _build()
    if get_node_or_null("/root/Events") != null:
        call_deferred("_maybe_hall_event")
    if bool(screen_params.get("fresh", false)) and not GameState.has_seen_tutorial():
        GameState.mark_tutorial_seen()
        call_deferred("_show_intro")

func _build() -> void:
    _build_topbar()
    _build_hero_panel()
    _build_center()
    _build_bounty_panel()

func _build_topbar() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.033, 0.047, 0.82)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 68)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var line := ColorRect.new()
    line.color = UIStyle.C_GOLD_D
    line.position = Vector2(0, 68)
    line.size = Vector2(1280, 2)
    line.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(line)

    var emblem := UIStyle.icon("res://assets/art/ui/brand/emblem.png", 46)
    emblem.position = Vector2(26, 11)
    emblem.size = Vector2(46, 46)
    add_child(emblem)
    var brand := UIStyle.brush("一个武侠梦", 38, UIStyle.C_GOLD_L)
    brand.position = Vector2(80, 8)
    brand.size = Vector2(220, 48)
    brand.add_theme_constant_override("outline_size", 3)
    add_child(brand)
    var crumb := UIStyle.label("落 雁 镇", 18, UIStyle.C_MIST)
    crumb.position = Vector2(318, 25)
    crumb.size = Vector2(120, 26)
    add_child(crumb)

    var tr := HBoxContainer.new()
    tr.add_theme_constant_override("separation", 6)
    tr.alignment = BoxContainer.ALIGNMENT_END
    tr.position = Vector2(406, 12)
    tr.size = Vector2(850, 44)
    add_child(tr)

    var cult: Dictionary = GameState.get_cultivation_info()
    var xp_chip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.78), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    xp_chip.custom_minimum_size.y = 42
    var xr := UIStyle.hbox(5)
    xr.add_child(UIStyle.ui_icon("meditate", 22))
    xr.add_child(UIStyle.label("修为 %d" % GameState.get_xp(), 19, UIStyle.C_GOLD_L))
    xp_chip.add_child(xr)
    tr.add_child(xp_chip)

    var fate_chip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.78), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    fate_chip.custom_minimum_size.y = 42
    var fr := UIStyle.hbox(5)
    fr.add_child(_icon_or("fate", "meditate", 22, UIStyle.C_GOLD_L))
    var fate_txt := "机缘 %d" % GameState.get_fate()
    if not bool(cult.get("is_max", false)):
        fate_txt = "机缘 %d/%d" % [GameState.get_fate(), int(cult.get("next_at", 0))]
    fr.add_child(UIStyle.label(fate_txt, 19, UIStyle.C_GOLD_L))
    fate_chip.add_child(fr)
    tr.add_child(fate_chip)

    var coin_chip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.78), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    coin_chip.custom_minimum_size.y = 42
    var cr := UIStyle.hbox(5)
    cr.add_child(_icon_or("coin", "lantern", 22, UIStyle.C_GOLD_L))
    cr.add_child(UIStyle.label("银两 %d" % GameState.get_coins(), 19, UIStyle.C_GOLD_L))
    coin_chip.add_child(cr)
    tr.add_child(coin_chip)

    var cyc_chip := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.78), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    cyc_chip.custom_minimum_size.y = 42
    cyc_chip.add_child(UIStyle.label("周目 %d" % GameState.get_cycle(), 19, UIStyle.C_GOLD))
    tr.add_child(cyc_chip)

    var comp := UIStyle.button("江湖录", "secondary", 19, 76)
    comp.pressed.connect(func(): app.show_screen("compendium"))
    tr.add_child(comp)
    var guide := UIStyle.button("指引", "ghost", 19, 56)
    guide.pressed.connect(func(): app.open_help("general"))
    tr.add_child(guide)
    var set_btn := UIStyle.button("设置", "ghost", 19, 56)
    set_btn.pressed.connect(func(): app.open_settings())
    tr.add_child(set_btn)
    var title_btn := UIStyle.button("归隐", "ghost", 19, 56)
    title_btn.pressed.connect(func(): app.show_screen("title"))
    tr.add_child(title_btn)

func _build_hero_panel() -> void:
    var hero: Dictionary = GameState.get_hero()
    var accent := Color.from_string(str(hero.get("accent", "#d9d2bd")), UIStyle.C_GOLD_L)
    var frame_id := GameState.get_equipped_cosmetic("frame")
    var frame_col := Color(0.49, 0.40, 0.25, 0.85)
    if frame_id != "":
        frame_col = Color.from_string(str(ExpansionData.get_cosmetic(frame_id).get("color", "#d9d2bd")), frame_col)
    var p := UIStyle.panel(16, Color(0.028, 0.042, 0.058, 0.9), frame_col, 2)
    p.position = Vector2(24, 84)
    p.size = Vector2(304, 612)
    add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var top := UIStyle.hbox(6)
    top.add_child(UIStyle.label("侠 客 帖", 23, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    top.add_child(UIStyle.label("命格 · %s" % str(hero.get("path", "")), 19, accent))
    v.add_child(top)
    v.add_child(UIStyle.divider(Color(0.45, 0.37, 0.24, 0.6), 1))

    var portrait_box := Control.new()
    portrait_box.custom_minimum_size = Vector2(0, 176)
    portrait_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var glyph := UIStyle.brush(str(hero.get("path", "")).substr(0, 1), 150, Color(accent.r, accent.g, accent.b, 0.11), HORIZONTAL_ALIGNMENT_RIGHT, false)
    glyph.position = Vector2(140, 8)
    glyph.size = Vector2(136, 160)
    portrait_box.add_child(glyph)
    var portrait := UIStyle.icon(str(hero.get("portrait", "")), 300)
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    portrait.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
    portrait_box.add_child(portrait)
    v.add_child(portrait_box)

    var name_row := UIStyle.hbox(8)
    var name_l := UIStyle.brush(str(hero.get("name", "")), 46, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    name_l.custom_minimum_size.y = 52
    name_row.add_child(name_l)
    var ttl := UIStyle.label(str(hero.get("title", "")), 21, accent)
    ttl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    name_row.add_child(ttl)
    v.add_child(name_row)
    var cos_parts: Array = []
    for cslot in ["title", "frame", "cloak"]:
        var cn := GameState.get_cosmetic_name(cslot)
        if cn != "":
            cos_parts.append(cn)
    if cos_parts.size() > 0:
        var cl := UIStyle.label("装扮 · " + " · ".join(PackedStringArray(cos_parts)), 15, accent, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        cl.custom_minimum_size.x = 270
        v.add_child(cl)

    var rr := UIStyle.hbox(8)
    var realm: Dictionary = GameState.get_realm()
    rr.add_child(UIStyle.label("修炼 Lv.%d · %s" % [int(realm.get("level", 1)), str(realm.get("name", "凡尘"))], 19, Color.from_string(str(realm.get("color", "#d9d2bd")), UIStyle.C_BONE)))
    rr.add_child(UIStyle.label("·", 18, UIStyle.C_DIM))
    rr.add_child(UIStyle.label("已通 %d / 9" % GameState.get_unlocked_count(), 19, UIStyle.C_MIST))
    v.add_child(rr)

    var passive := UIStyle.panel(9, Color(0.03, 0.045, 0.062, 0.76), Color(accent.r, accent.g, accent.b, 0.42), 1, false)
    var pv := UIStyle.vbox(2)
    pv.add_child(UIStyle.label("命格被动 · %s" % str(hero.get("passive_name", "")), 20, accent))
    var pd := UIStyle.label(str(hero.get("passive_desc", "")), 17, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    pd.custom_minimum_size.x = 252
    pv.add_child(pd)
    passive.add_child(pv)
    v.add_child(passive)

    var stats := UIStyle.hbox(10)
    stats.add_child(UIStyle.stat_chip("hp", "%d" % int(hero.get("hp", 0)), UIStyle.C_PARCH, 22, 20))
    stats.add_child(UIStyle.stat_chip("qi", "%d" % int(hero.get("qi", 0)), UIStyle.C_PARCH, 22, 20))
    var sp2 := Control.new()
    sp2.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    stats.add_child(sp2)
    stats.add_child(UIStyle.label("周目 %d · 悬赏 %d / 6" % [GameState.get_cycle(), GameState.get_cycle_defeated().size()], 17, UIStyle.C_GOLD_L))
    v.add_child(stats)
    v.add_child(UIStyle.spacer(2))
    var deck_btn := UIStyle.button("查看牌组  ·  %d 张" % GameState.get_deck_size(), "secondary", 21, 268)
    deck_btn.pressed.connect(_open_deck_modal)
    v.add_child(deck_btn)
    v.add_child(UIStyle.spacer(2))
    v.add_child(UIStyle.label("「%s」" % str(hero.get("quote", "")), 16, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true))
    var rest := Control.new()
    rest.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(rest)

func _build_center() -> void:
    var head := VBoxContainer.new()
    head.position = Vector2(344, 68)
    head.size = Vector2(556, 86)
    head.add_theme_constant_override("separation", 0)
    add_child(head)
    var title := UIStyle.brush("落雁镇 · 夜", 50, UIStyle.C_GOLD_L)
    title.add_theme_font_override("font", UIStyle.FONT_BRUSH)
    title.custom_minimum_size.y = 56
    head.add_child(title)
    var sub := UIStyle.label("灯影摇红，江湖路远。今夜，你欲往何处？", 18, UIStyle.C_MIST)
    sub.add_theme_color_override("font_outline_color", Color(0.015, 0.02, 0.03, 0.9))
    sub.add_theme_constant_override("outline_size", 4)
    head.add_child(sub)

    var cs: Dictionary = GameState.get_cycle_summary()
    var cult: Dictionary = GameState.get_cultivation_info()
    var win: Dictionary = GameState.get_secret_window()
    var grid := GridContainer.new()
    grid.columns = 2
    grid.add_theme_constant_override("h_separation", 14)
    grid.add_theme_constant_override("v_separation", 10)
    grid.position = Vector2(344, 158)
    grid.size = Vector2(556, 398)
    add_child(grid)
    grid.add_child(_make_tile("论剑台", "江湖悬赏 · 以武证道", "周目 %d · 已破 %d / 6" % [cs.cycle, cs.cleared], "sword", Color(0.92, 0.52, 0.4), func(): app.show_screen("encounter")))
    grid.add_child(_make_tile("百草丹房", "十三丹方 · 九转成丹", "丹囊 %d 枚 · 已炼 %d / 13 方" % [GameState.get_pill_count(), (GameState.get_alchemy().get("discovered", []) as Array).size()], "cauldron", UIStyle.C_JADE_L, func(): app.show_screen("alchemy")))
    grid.add_child(_make_tile("周天闭关", "任督冲脉 · 九穴周天", "已通 %d / 9 · 修炼 Lv.%d %s" % [GameState.get_unlocked_count(), int(cult.get("level", 1)), str(cult.get("name", ""))], "meditate", Color(0.76, 0.67, 0.94), func(): app.show_screen("cultivation")))
    var secret_meta := "每周四 00:00–24:00 开放"
    if bool(win.get("is_open", false)):
        secret_meta = "今日开放 · 5 处秘境"
    grid.add_child(_make_tile("秘境试炼", "灵兽 · 灵宝 · 奇遇", secret_meta, "realm", Color(0.62, 0.76, 0.98), func(): app.show_screen("secret_realm")))
    grid.add_child(_make_tile("百炼工坊", "矿石锻造 · 神兵加身", "装备 %d 件 · 已造 %d" % [GameState.get_equipment().size(), int(GameState.get_stats().get("crafted", 0))], "anvil", Color(0.92, 0.71, 0.44), func(): app.show_screen("forge")))
    grid.add_child(_make_tile("江湖商肆", "百草矿物 · 奇货可居", "银两 %d · 5 类货品" % GameState.get_coins(), "shop", UIStyle.C_GOLD_L, func(): app.show_screen("shop")))

    var br := HBoxContainer.new()
    br.add_theme_constant_override("separation", 10)
    br.position = Vector2(344, 562)
    br.size = Vector2(556, 62)
    add_child(br)
    br.add_child(_make_wide_button("同袍论剑", "局域网双人 · 以武会友", "lan", UIStyle.C_GOLD_L, func(): app.show_screen("lan"), ""))
    br.add_child(_make_wide_button("网络联机大厅", "跨域匹配 · 未开放", "online", UIStyle.C_MIST, func(): app.show_screen("online"), "未 开 放"))

    var decor_names: Array = GameState.get_decor_names()
    var dtext := "洞府陈设 · " + ("  ·  ".join(PackedStringArray(decor_names)) if decor_names.size() > 0 else "暂无陈设（可往江湖商肆添置）")
    var dl := UIStyle.label(dtext, 16, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    dl.position = Vector2(344, 636)
    dl.size = Vector2(556, 22)
    add_child(dl)
    var eh := UIStyle.label("江湖奇遇 · 落雁镇偶有奇遇，留心灯火与来客。", 15, Color(0.6, 0.62, 0.57, 0.82), null, HORIZONTAL_ALIGNMENT_CENTER)
    eh.position = Vector2(344, 660)
    eh.size = Vector2(556, 22)
    add_child(eh)

func _make_wide_button(title: String, subtitle: String, icon_name: String, accent: Color, cb: Callable, badge: String = "") -> Button:
    var btn := Button.new()
    btn.custom_minimum_size = Vector2(273, 62)
    btn.size = Vector2(273, 62)
    btn.focus_mode = Control.FOCUS_NONE
    btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    btn.clip_contents = true
    btn.add_theme_stylebox_override("normal", _nav_style(Color(0.033, 0.047, 0.064, 0.86), Color(0.37, 0.34, 0.28, 0.7), 2, false))
    btn.add_theme_stylebox_override("hover", _nav_style(Color(0.05, 0.07, 0.09, 0.95), accent, 2, true))
    btn.add_theme_stylebox_override("pressed", _nav_style(Color(0.04, 0.055, 0.07, 0.98), accent, 2, false))
    btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    btn.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))
    btn.pressed.connect(cb)
    var mc := UIStyle.margin(10, 4, 10, 4)
    btn.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var h := UIStyle.hbox(8)
    mc.add_child(h)
    h.add_child(_icon_or(icon_name, "lantern", 30, accent))
    var tv := UIStyle.vbox(0)
    tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    tv.add_child(UIStyle.label(title, 22, UIStyle.C_PARCH))
    tv.add_child(UIStyle.label(subtitle, 14, UIStyle.C_DIM))
    h.add_child(tv)
    if badge != "":
        h.add_child(UIStyle.label(badge, 15, UIStyle.C_CINNABAR_L))
    h.add_child(UIStyle.label("›", 24, UIStyle.C_GOLD))
    _ignore_mouse(mc)
    return btn

func _icon_or(name: String, fallback: String, sz: int, col: Color) -> Control:
    if ResourceLoader.exists("res://assets/art/ui/%s.png" % name):
        return UIStyle.ui_icon(name, sz, col)
    return UIStyle.ui_icon(fallback, sz, col)

func _nav_style(bg: Color, border: Color, bw: int, hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = bg
    sb.border_color = border
    sb.set_border_width_all(bw)
    sb.shadow_color = Color(0, 0, 0, 0.32)
    sb.shadow_size = 8 if hover else 5
    sb.shadow_offset = Vector2(0, 4)
    sb.anti_aliasing = false
    return sb

func _make_tile(title: String, subtitle: String, meta: String, icon_name: String, accent: Color, cb: Callable) -> Button:
    var btn := Button.new()
    btn.custom_minimum_size = Vector2(271, 126)
    btn.size = Vector2(271, 126)
    btn.focus_mode = Control.FOCUS_NONE
    btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    btn.clip_contents = true
    var base := _nav_style(Color(0.03, 0.045, 0.062, 0.88), Color(0.39, 0.35, 0.28, 0.78), 2, false)
    base.border_width_left = 4
    base.border_color = Color(0.39, 0.35, 0.28, 0.78)
    var hov := _nav_style(Color(0.05, 0.07, 0.09, 0.96), accent, 2, true)
    hov.border_width_left = 4
    var prs := _nav_style(Color(0.04, 0.055, 0.075, 0.98), accent, 2, false)
    prs.border_width_left = 4
    btn.add_theme_stylebox_override("normal", base)
    btn.add_theme_stylebox_override("hover", hov)
    btn.add_theme_stylebox_override("pressed", prs)
    btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    btn.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))
    btn.pressed.connect(cb)
    var mc := UIStyle.margin(14, 6, 12, 4)
    btn.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var v := UIStyle.vbox(1)
    mc.add_child(v)
    var top := UIStyle.hbox(7)
    top.add_child(_icon_or(icon_name, "sword", 32, accent))
    var title_l := UIStyle.brush(title, 31, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    title_l.add_theme_font_override("font", UIStyle.FONT_BRUSH)
    title_l.custom_minimum_size.y = 36
    title_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    top.add_child(title_l)
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    top.add_child(UIStyle.label("›", 24, Color(accent.r, accent.g, accent.b, 0.8)))
    v.add_child(top)
    v.add_child(UIStyle.label(subtitle, 17, UIStyle.C_BONE))
    v.add_child(UIStyle.label(meta, 15, accent))
    _ignore_mouse(mc)
    return btn

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _star_row(n: int) -> HBoxContainer:
    var h := UIStyle.hbox(3)
    h.mouse_filter = Control.MOUSE_FILTER_IGNORE
    for i in range(5):
        h.add_child(UIStyle.ui_icon("star_on" if i < n else "star_off", 20))
    return h

func _build_bounty_panel() -> void:
    var cdef := GameState.get_cycle_defeated()
    _next_enemy_id = ""
    for eid in GameData.ENEMY_ORDER:
        if not cdef.has(eid):
            _next_enemy_id = str(eid)
            break
    var final_done := _next_enemy_id == ""
    if final_done:
        _next_enemy_id = "e6"
    var e: Dictionary = GameData.get_enemy(_next_enemy_id)

    var p := UIStyle.panel(16, Color(0.028, 0.042, 0.058, 0.91), Color(0.49, 0.40, 0.25, 0.85), 2)
    p.position = Vector2(916, 84)
    p.size = Vector2(340, 612)
    add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var top := UIStyle.hbox(8)
    top.add_child(UIStyle.label("江 湖 悬 赏", 24, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    top.add_child(UIStyle.label("周目 %d · 已破 %d / 6" % [GameState.get_cycle(), cdef.size()], 18, UIStyle.C_GOLD))
    v.add_child(top)
    v.add_child(UIStyle.divider(Color(0.45, 0.37, 0.24, 0.6), 1))

    var target := UIStyle.panel(10, Color(0.035, 0.052, 0.07, 0.82), Color(0.39, 0.34, 0.26, 0.72), 1, false)
    var tv := UIStyle.vbox(2)
    target.add_child(tv)
    var hr := UIStyle.hbox(10)
    var face := UIStyle.icon(str(e.get("portrait", "")), 120)
    face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    face.custom_minimum_size = Vector2(120, 144)
    face.size = Vector2(120, 144)
    hr.add_child(face)
    var info := UIStyle.vbox(2)
    info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var nm := UIStyle.brush(str(e.get("name", "")), 42, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    nm.custom_minimum_size.y = 46
    info.add_child(nm)
    info.add_child(UIStyle.label(str(e.get("title", "")), 19, UIStyle.C_GOLD))
    info.add_child(_star_row(int(e.get("difficulty", 1))))
    var tag := UIStyle.label("未败之敌" if not final_done else "本周目已破 · 可入轮回", 17, UIStyle.C_CINNABAR_L if not final_done else UIStyle.C_JADE_L)
    info.add_child(tag)
    hr.add_child(info)
    tv.add_child(hr)
    var desc := UIStyle.label(str(e.get("desc", "")), 18, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    desc.custom_minimum_size.x = 274
    tv.add_child(desc)
    v.add_child(target)

    var reward_text := ""
    var rw: Dictionary = e.get("rewards", {})
    if not final_done:
        reward_text = "首胜修为 +%d  ·  药材 %d 味" % [int(rw.get("xp_first", 0)), (rw.get("ingredients", {}) as Dictionary).size() + (rw.get("first_extra", {}) as Dictionary).size()]
    else:
        reward_text = "再战修为 +%d  ·  药材 %d 味" % [int(rw.get("xp_repeat", 0)), (rw.get("ingredients", {}) as Dictionary).size()]
    v.add_child(UIStyle.label(reward_text, 18, UIStyle.C_GOLD))
    var btn_row := UIStyle.hbox(8)
    var list_btn := UIStyle.button("悬赏榜", "secondary", 21, 124)
    list_btn.pressed.connect(func(): app.show_screen("encounter"))
    btn_row.add_child(list_btn)
    var fight_btn := UIStyle.button("应 战", "primary", 23, 0)
    fight_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    fight_btn.pressed.connect(_on_fight_pressed)
    btn_row.add_child(fight_btn)
    v.add_child(btn_row)

    v.add_child(UIStyle.spacer(2))
    var rumor_panel := UIStyle.panel(11, Color(0.028, 0.042, 0.056, 0.72), Color(0.33, 0.31, 0.25, 0.55), 1, false)
    var rv := UIStyle.vbox(4)
    rv.add_child(UIStyle.label("江 湖 夜 话", 19, UIStyle.C_GOLD_L))
    var rumors: Array = GameData.RUMORS
    var rumor: String = str(rumors[cdef.size() % rumors.size()])
    var rl := UIStyle.label(rumor, 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    rl.custom_minimum_size.x = 270
    rv.add_child(rl)
    rumor_panel.add_child(rv)
    v.add_child(rumor_panel)
    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(fill)
    var footer := UIStyle.label("「 侠之大者，为梦执剑。 」", 18, Color(0.72, 0.7, 0.62, 0.65), null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(footer)

func _on_fight_pressed() -> void:
    var cs: Dictionary = GameState.get_cycle_summary()
    if bool(cs.get("can_advance", false)):
        app.show_screen("encounter")
        return
    var eid := _next_enemy_id
    var ed: Dictionary = ExpansionData.get_enemy(eid)
    app.open_dice_roll("掷骰定先手", "论剑台 · 周目 %d · %s" % [GameState.get_cycle(), str(ed.get("name", ""))], func(first_side: int):
        app.show_screen("battle", {"enemy_id": eid, "first_side": first_side, "cycle": GameState.get_cycle()})
    )

func _maybe_hall_event() -> void:
    await get_tree().create_timer(0.8).timeout
    if not is_inside_tree() or app == null:
        return
    if app.has_modal() or bool(app.get("_switching")):
        return
    var ev = get_node_or_null("/root/Events")
    if ev != null:
        ev.maybe_hall_event(self)

func _show_intro() -> void:
    var p := UIStyle.panel(30, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    p.custom_minimum_size = Vector2(700, 0)
    var v := UIStyle.vbox(12)
    p.add_child(v)
    v.add_child(UIStyle.brush("初入江湖", 54, UIStyle.C_GOLD_L))
    v.add_child(UIStyle.label("落雁镇 · 子夜", 21, UIStyle.C_GOLD))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    for t in [
        "夜雨初歇，你在一盏旧灯下醒来。桌上只有半卷残梦、一枚温热的铜钱，以及窗外落雁镇不灭的灯火。",
        "江湖传闻，血月崖上的魔教护法焰罗刹，守着一场无人能醒的梦。要走到她面前，先得闯过六道悬赏。",
        "论剑、炼丹、闭关——三条路，皆可入道。你的武侠梦，从今夜开始。"
    ]:
        var l := UIStyle.label(t, 23, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        l.custom_minimum_size.x = 630
        v.add_child(l)
    v.add_child(UIStyle.spacer(4))
    var row := UIStyle.hbox(10)
    row.alignment = BoxContainer.ALIGNMENT_END
    var guide := UIStyle.button("先看江湖指引", "secondary", 22, 180)
    guide.pressed.connect(func():
        app.close_modal(false)
        app.open_help("battle")
    )
    row.add_child(guide)
    var go := UIStyle.button("踏入落雁镇", "primary", 23, 200)
    go.pressed.connect(func(): app.close_modal())
    row.add_child(go)
    v.add_child(row)
    app.open_modal(p)

func _open_deck_modal() -> void:
    var p := UIStyle.panel(26, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    p.custom_minimum_size = Vector2(980, 620)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    var head := UIStyle.hbox(10)
    head.add_child(UIStyle.brush("我的牌组", 44, UIStyle.C_GOLD_L))
    var count_l := UIStyle.label("共 %d 张  ·  每次论剑胜利可三选一添一张新牌" % GameState.get_deck_size(), 20, UIStyle.C_MIST)
    count_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    count_l.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
    head.add_child(count_l)
    var close_b := UIStyle.button("合上", "ghost", 21, 100)
    close_b.pressed.connect(func(): app.close_modal())
    head.add_child(close_b)
    v.add_child(head)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    var scroll := ScrollContainer.new()
    scroll.custom_minimum_size = Vector2(0, 480)
    scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    UIStyle.style_scroll(scroll)
    var grid := GridContainer.new()
    grid.columns = 5
    grid.add_theme_constant_override("h_separation", 10)
    grid.add_theme_constant_override("v_separation", 10)
    var deck: Array = GameState.get_deck()
    for i in range(deck.size()):
        var cv := CardView.new()
        cv.setup("deck_%d" % i, str(deck[i]), false)
        grid.add_child(cv)
    scroll.add_child(grid)
    v.add_child(scroll)
    app.open_modal(p)

func on_escape() -> void:
    app.confirm("返回标题", "江湖进度已自动保存，随时可以从标题「续写前缘」继续。", "回到标题", func(): app.show_screen("title"), "继续闯荡")