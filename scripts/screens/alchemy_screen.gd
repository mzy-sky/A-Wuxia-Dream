extends Control

var app: Control
var screen_params: Dictionary = {}
var _selected: Array = []
var _fire: String = "wen"
var _rng := RandomNumberGenerator.new()

var _slot_row: HBoxContainer
var _ingredient_grid: GridContainer
var _fire_row: HBoxContainer
var _fire_desc: Label
var _combo_l: Label
var _brew_btn: Button
var _recipe_grid: VBoxContainer
var _scroll: ScrollContainer
var _discover_l: Label
var _alchemy_l: Label
const BG := "res://assets/art/backgrounds/alchemy.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _rng.randomize()
    UIStyle.add_bg(self, BG, 0.3)
    UIStyle.add_ambient(self, "ember", 20)
    _build()
    _refresh_all()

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
    var title := UIStyle.brush("百草丹房", 58, UIStyle.C_GOLD_L)
    title.position = Vector2(174, 4)
    title.size = Vector2(300, 64)
    add_child(title)
    var sub := UIStyle.label("十三丹方 · 九转成丹 · 一炉一味皆是道", 19, UIStyle.C_MIST)
    sub.position = Vector2(180, 64)
    sub.size = Vector2(500, 24)
    add_child(sub)
    var info := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.82), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    info.position = Vector2(694, 22)
    info.size = Vector2(430, 48)
    _alchemy_l = UIStyle.label("", 19, UIStyle.C_GOLD_L)
    _alchemy_l.clip_text = true
    info.add_child(_alchemy_l)
    add_child(info)
    var guide := UIStyle.button("炼丹指引", "ghost", 20, 112)
    guide.position = Vector2(1144, 24)
    guide.size = Vector2(112, 44)
    guide.pressed.connect(func(): app.open_help("alchemy"))
    add_child(guide)

    _build_cauldron_panel()
    _build_ingredient_panel()
    _build_recipe_panel()

func _panel(pos: Vector2, size_p: Vector2, title: String, accent: Color = UIStyle.C_GOLD) -> VBoxContainer:
    var p := UIStyle.panel(14, Color(0.028, 0.042, 0.058, 0.91), Color(0.45, 0.38, 0.26, 0.85), 2)
    p.position = pos
    p.size = size_p
    add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var head := UIStyle.hbox(8)
    head.add_child(UIStyle.label(title, 23, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(sp)
    v.add_child(head)
    v.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    return v

func _build_cauldron_panel() -> void:
    var v := _panel(Vector2(24, 102), Vector2(394, 598), "丹 炉 · 三 味 火 候")
    var cauldron := TextureRect.new()
    cauldron.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    cauldron.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    cauldron.custom_minimum_size = Vector2(0, 190)
    cauldron.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    cauldron.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var cp := "res://assets/art/ui/big_cauldron.png"
    if ResourceLoader.exists(cp):
        cauldron.texture = load(cp)
    v.add_child(cauldron)
    var sr := UIStyle.hbox(6)
    sr.alignment = BoxContainer.ALIGNMENT_CENTER
    _slot_row = sr
    v.add_child(sr)
    var fr := UIStyle.hbox(6)
    fr.alignment = BoxContainer.ALIGNMENT_CENTER
    _fire_row = fr
    v.add_child(fr)
    _fire_desc = UIStyle.label("", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    _fire_desc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _fire_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _fire_desc.custom_minimum_size.x = 350
    v.add_child(_fire_desc)
    _combo_l = UIStyle.label("", 20, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    _combo_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    v.add_child(_combo_l)
    var sp := Control.new()
    sp.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(sp)
    _brew_btn = UIStyle.button("开 炉 炼 丹", "primary", 27, 350)
    _brew_btn.custom_minimum_size.y = 54
    _brew_btn.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    _brew_btn.pressed.connect(_brew)
    v.add_child(_brew_btn)
    v.add_child(UIStyle.label("成丹后自动收入丹囊，战斗中点「丹囊」即可服用。", 16, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER))

func _build_ingredient_panel() -> void:
    var v := _panel(Vector2(434, 102), Vector2(328, 598), "百 草 囊")
    var note := UIStyle.label("点击药材放入丹炉，最多三味", 17, UIStyle.C_DIM)
    v.add_child(note)
    var scroll := ScrollContainer.new()
    scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(scroll)
    v.add_child(scroll)
    _ingredient_grid = GridContainer.new()
    _ingredient_grid.columns = 2
    _ingredient_grid.add_theme_constant_override("h_separation", 6)
    _ingredient_grid.add_theme_constant_override("v_separation", 6)
    _ingredient_grid.custom_minimum_size.x = 294
    _ingredient_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    scroll.add_child(_ingredient_grid)

func _build_recipe_panel() -> void:
    var v := _panel(Vector2(778, 102), Vector2(478, 598), "丹 方 图 谱")
    var head2 := UIStyle.hbox(6)
    _discover_l = UIStyle.label("", 18, UIStyle.C_MIST)
    _discover_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head2.add_child(_discover_l)
    head2.add_child(UIStyle.label("点击丹方可一键填药", 17, UIStyle.C_DIM))
    v.add_child(head2)
    _scroll = ScrollContainer.new()
    _scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    _scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(_scroll)
    v.add_child(_scroll)
    _recipe_grid = UIStyle.vbox(4)
    _recipe_grid.custom_minimum_size.x = 430
    _recipe_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _scroll.add_child(_recipe_grid)
    v.add_child(UIStyle.label("火候相合更易出高品；未知组合返还最后一味药材。", 16, UIStyle.C_DIM))

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _selected_count(id: String) -> int:
    var n := 0
    for x in _selected:
        if x == id:
            n += 1
    return n

func _refresh_all() -> void:
    var ai: Dictionary = GameState.get_alchemy_info()
    _alchemy_l.text = "丹道 · %s  ·  造诣 %d" % [str(ai.get("name", "")), int(ai.get("xp", 0))]
    _alchemy_l.tooltip_text = "炼丹成功可提升丹道造诣，造诣越高，越易炼出高品质丹药。"
    _refresh_slots()
    _refresh_ingredients()
    _refresh_fire()
    _refresh_recipes()
    _refresh_combo()

func _refresh_slots() -> void:
    UIStyle.clean(_slot_row)
    for i in range(3):
        var b := Button.new()
        b.custom_minimum_size = Vector2(108, 68)
        b.size = Vector2(108, 68)
        b.focus_mode = Control.FOCUS_NONE
        b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
        b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
        b.add_theme_stylebox_override("normal", _slot_style(false))
        b.add_theme_stylebox_override("hover", _slot_style(true))
        b.add_theme_stylebox_override("pressed", _slot_style(true))
        if i < _selected.size():
            var ing: Dictionary = GameData.get_ingredient(str(_selected[i]))
            var h := UIStyle.hbox(4)
            h.alignment = BoxContainer.ALIGNMENT_CENTER
            h.add_child(UIStyle.icon(str(ing.get("art", "")), 34))
            h.add_child(UIStyle.label(str(ing.get("name", "")), 17, UIStyle.C_PARCH))
            b.add_child(h)
            h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
            h.alignment = BoxContainer.ALIGNMENT_CENTER
            _ignore_mouse(h)
            b.tooltip_text = "点击取出 %s" % str(ing.get("name", ""))
            b.pressed.connect(_remove_slot.bind(i))
        else:
            var l := UIStyle.label("＋", 30, Color(0.72, 0.66, 0.5, 0.8), null, HORIZONTAL_ALIGNMENT_CENTER)
            l.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
            l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
            b.add_child(l)
            b.disabled = true
            b.add_theme_stylebox_override("disabled", _slot_style(false))
        _slot_row.add_child(b)

func _slot_style(hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.045, 0.064, 0.082, 0.94) if hover else Color(0.032, 0.048, 0.063, 0.92)
    sb.border_color = UIStyle.C_GOLD_L if hover else Color(0.48, 0.4, 0.26, 0.8)
    sb.set_border_width_all(2)
    sb.set_content_margin_all(4)
    sb.anti_aliasing = false
    return sb

func _refresh_ingredients() -> void:
    UIStyle.clean(_ingredient_grid)
    for iid in GameData.INGREDIENT_ORDER:
        var ing: Dictionary = GameData.get_ingredient(str(iid))
        var owned := GameState.get_ingredient_count(str(iid))
        var left := owned - _selected_count(str(iid))
        var b := Button.new()
        b.custom_minimum_size = Vector2(144, 74)
        b.size = Vector2(144, 74)
        b.focus_mode = Control.FOCUS_NONE
        b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if left > 0 else Control.CURSOR_ARROW
        b.disabled = left <= 0
        b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
        b.add_theme_stylebox_override("normal", _ing_style(false, false))
        b.add_theme_stylebox_override("hover", _ing_style(true, false))
        b.add_theme_stylebox_override("pressed", _ing_style(true, true))
        b.add_theme_stylebox_override("disabled", _ing_style(false, false, true))
        var mc := UIStyle.margin(6, 4, 6, 4)
        b.add_child(mc)
        mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        var h := UIStyle.hbox(5)
        mc.add_child(h)
        h.add_child(UIStyle.icon(str(ing.get("art", "")), 52, Color.WHITE if left > 0 else Color(0.5, 0.54, 0.52, 0.7)))
        var tv := UIStyle.vbox(0)
        tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        tv.add_child(UIStyle.label(str(ing.get("name", "")), 19, UIStyle.C_PARCH if left > 0 else UIStyle.C_DIM))
        var ct := "余 %d" % left if left > 0 else "已用尽"
        tv.add_child(UIStyle.label(ct, 17, UIStyle.C_GOLD_L if left > 0 else UIStyle.C_CINNABAR_L))
        h.add_child(tv)
        _ignore_mouse(mc)
        b.tooltip_text = str(ing.get("desc", ""))
        b.pressed.connect(_add_ingredient.bind(str(iid)))
        _ingredient_grid.add_child(b)

func _ing_style(hover: bool, pressed: bool, disabled: bool = false) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.06, 0.085, 0.105, 0.96) if hover else Color(0.034, 0.05, 0.066, 0.92)
    sb.border_color = UIStyle.C_GOLD_L if hover else Color(0.36, 0.33, 0.26, 0.75)
    if pressed:
        sb.bg_color = Color(0.09, 0.11, 0.12, 0.98)
    if disabled:
        sb.bg_color = Color(0.026, 0.036, 0.045, 0.72)
        sb.border_color = Color(0.24, 0.25, 0.24, 0.5)
    sb.set_border_width_all(1)
    sb.anti_aliasing = false
    return sb

func _fire_style(selected: bool, hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.42, 0.16, 0.11, 0.95) if selected else (Color(0.07, 0.09, 0.11, 0.95) if hover else Color(0.035, 0.05, 0.066, 0.92))
    sb.border_color = UIStyle.C_GOLD_L if selected else (UIStyle.C_GOLD if hover else Color(0.4, 0.35, 0.27, 0.75))
    sb.set_border_width_all(2)
    sb.anti_aliasing = false
    return sb

func _refresh_fire() -> void:
    UIStyle.clean(_fire_row)
    for fid in GameData.FIRE_ORDER:
        var f: Dictionary = GameData.FIRES[str(fid)]
        var b := Button.new()
        b.custom_minimum_size = Vector2(108, 46)
        b.focus_mode = Control.FOCUS_NONE
        b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
        b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
        b.add_theme_stylebox_override("normal", _fire_style(str(fid) == _fire, false))
        b.add_theme_stylebox_override("hover", _fire_style(str(fid) == _fire, true))
        b.add_theme_stylebox_override("pressed", _fire_style(str(fid) == _fire, true))
        var h := UIStyle.hbox(4)
        h.alignment = BoxContainer.ALIGNMENT_CENTER
        h.add_child(UIStyle.icon(str(f.get("icon", "")), 26))
        h.add_child(UIStyle.label(str(f.get("name", "")), 20, UIStyle.C_GOLD_L if str(fid) == _fire else UIStyle.C_BONE))
        b.add_child(h)
        h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        h.alignment = BoxContainer.ALIGNMENT_CENTER
        _ignore_mouse(h)
        b.pressed.connect(_select_fire.bind(str(fid)))
        _fire_row.add_child(b)
    var fd: Dictionary = GameData.FIRES[_fire]
    _fire_desc.text = "%s：%s" % [str(fd.get("name", "")), str(fd.get("desc", ""))]
    _fire_desc.add_theme_color_override("font_color", Color.from_string(str(fd.get("color", "#d9d2bd")), UIStyle.C_MIST))

func _refresh_combo() -> void:
    if _selected.is_empty():
        _combo_l.text = "丹炉尚空 · 从百草囊中添入一至三味药材"
        _combo_l.add_theme_color_override("font_color", UIStyle.C_DIM)
        _brew_btn.disabled = true
        return
    var recipe: Dictionary = GameData.match_recipe(_selected)
    if recipe.is_empty():
        _combo_l.text = "药性未明 · 可开炉一试，失败返还最后一味药材"
        _combo_l.add_theme_color_override("font_color", UIStyle.C_MIST)
    else:
        var pill: Dictionary = GameData.get_pill(str(recipe.get("pill_id", "")))
        var ok := str(recipe.get("fire", "")) == _fire
        var f: Dictionary = GameData.FIRES[str(recipe.get("fire", "wen"))]
        if ok:
            _combo_l.text = "药性相合 · 成丹【%s】 · 火候相合" % str(pill.get("name", ""))
            _combo_l.add_theme_color_override("font_color", UIStyle.C_JADE_L)
        else:
            _combo_l.text = "药性相合 · 成丹【%s】 · 需用「%s」" % [str(pill.get("name", "")), str(f.get("name", ""))]
            _combo_l.add_theme_color_override("font_color", UIStyle.C_EMBER_L)
    _brew_btn.disabled = false

func _refresh_recipes() -> void:
    UIStyle.clean(_recipe_grid)
    var discovered: Array = GameState.get_alchemy().get("discovered", [])
    _discover_l.text = "已炼成 %d / %d 方" % [discovered.size(), GameData.RECIPES.size()]
    for rec in GameData.RECIPES:
        var pill: Dictionary = GameData.get_pill(str(rec.get("pill_id", "")))
        var fire: Dictionary = GameData.FIRES[str(rec.get("fire", "wen"))]
        var known := discovered.has(str(rec.get("id", "")))
        var b := Button.new()
        b.custom_minimum_size = Vector2(432, 56)
        b.focus_mode = Control.FOCUS_NONE
        b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
        b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
        b.add_theme_stylebox_override("normal", _recipe_style(false, false))
        b.add_theme_stylebox_override("hover", _recipe_style(true, false))
        b.add_theme_stylebox_override("pressed", _recipe_style(true, true))
        var mc := UIStyle.margin(7, 2, 7, 2)
        b.add_child(mc)
        mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        var h := UIStyle.hbox(5)
        mc.add_child(h)
        if known:
            h.add_child(UIStyle.ui_icon("check", 18, UIStyle.C_JADE_L))
        else:
            h.add_child(UIStyle.ui_icon("pill", 18, Color(0.52, 0.54, 0.5, 0.8)))
        var v := UIStyle.vbox(0)
        v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        h.add_child(v)
        var tr := UIStyle.hbox(4)
        tr.add_child(UIStyle.label(str(pill.get("name", "")), 20, UIStyle.C_PARCH))
        var trsp := Control.new()
        trsp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        tr.add_child(trsp)
        tr.add_child(UIStyle.label("已炼成" if known else "未炼成", 15, UIStyle.C_JADE_L if known else UIStyle.C_DIM))
        v.add_child(tr)
        var ir := UIStyle.hbox(4)
        var ing_names := PackedStringArray()
        for iid in rec.get("ingredients", []):
            ing_names.append(str(GameData.get_ingredient(str(iid)).get("name", iid)))
        var il := UIStyle.label(" + ".join(ing_names), 15, UIStyle.C_MIST)
        il.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        il.clip_text = true
        ir.add_child(il)
        ir.add_child(UIStyle.icon(str(fire.get("icon", "")), 17))
        ir.add_child(UIStyle.label(str(fire.get("name", "")), 15, Color.from_string(str(fire.get("color", "#d9d2bd")), UIStyle.C_BONE)))
        v.add_child(ir)
        _ignore_mouse(mc)
        b.tooltip_text = "%s\n%s（%s）\n点击一键填入药材与火候" % [str(pill.get("flavor", "")), GameData.get_pill_description(str(rec.get("pill_id", "")), 1), str(pill.get("name", ""))]
        b.pressed.connect(_fill_recipe.bind(rec))
        _recipe_grid.add_child(b)

func _recipe_style(hover: bool, pressed: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.06, 0.08, 0.10, 0.96) if hover else Color(0.035, 0.05, 0.066, 0.86)
    sb.border_color = UIStyle.C_GOLD if hover else Color(0.27, 0.28, 0.24, 0.55)
    sb.set_border_width_all(1)
    if pressed:
        sb.bg_color = Color(0.08, 0.1, 0.12, 0.98)
    sb.anti_aliasing = false
    return sb

func _add_ingredient(id: String) -> void:
    if _selected.size() >= 3:
        app.toast("丹炉最多容纳三味药材。", "warn", 1.4)
        Audio.play_sfx("error")
        return
    if GameState.get_ingredient_count(id) - _selected_count(id) <= 0:
        app.toast("这味药材已经用尽了。", "warn", 1.4)
        return
    _selected.append(id)
    Audio.play_sfx("ui_click")
    _refresh_all()

func _remove_slot(i: int) -> void:
    if i >= 0 and i < _selected.size():
        _selected.remove_at(i)
        Audio.play_sfx("ui_back")
        _refresh_all()

func _select_fire(fid: String) -> void:
    if not GameData.FIRES.has(fid):
        return
    _fire = fid
    Audio.play_sfx("ui_click")
    _refresh_fire()
    _refresh_combo()

func _fill_recipe(rec: Dictionary) -> void:
    var ings: Array = rec.get("ingredients", [])
    if not GameState.can_afford_ingredients(ings):
        var missing := PackedStringArray()
        for iid in ings:
            if GameState.get_ingredient_count(str(iid)) <= 0:
                missing.append(str(GameData.get_ingredient(str(iid)).get("name", iid)))
        app.toast("药材不足：%s" % "、".join(missing), "warn", 1.8)
        Audio.play_sfx("error")
        return
    _selected = ings.duplicate()
    _fire = str(rec.get("fire", "wen"))
    Audio.play_sfx("seal")
    _refresh_all()

func _brew() -> void:
    if _selected.is_empty():
        return
    var chosen: Array = _selected.duplicate()
    var fire_used := _fire
    var recipe: Dictionary = GameData.match_recipe(chosen)
    if recipe.is_empty():
        # 失败：消耗药材，返还最后一味
        var returned := str(chosen[chosen.size() - 1])
        GameState.spend_ingredients(chosen)
        GameState.add_ingredient(returned, 1)
        GameState.record_brew("", 0, false)
        _selected = []
        Audio.play_sfx("alchemy_fail")
        _refresh_all()
        _show_fail_modal(returned)
        return
    var pill_id := str(recipe.get("pill_id", ""))
    var fire_ok := str(recipe.get("fire", "")) == fire_used
    var q := _roll_quality(fire_ok)
    var discovered: Array = GameState.get_alchemy().get("discovered", [])
    var is_new := not discovered.has(str(recipe.get("id", "")))
    GameState.spend_ingredients(chosen)
    GameState.add_pill(pill_id, q)
    GameState.record_brew(str(recipe.get("id", "")), q, true)
    _selected = []
    Audio.play_sfx("alchemy_success" if q >= 2 else "alchemy_brew")
    _refresh_all()
    _show_success_modal(pill_id, q, is_new, fire_ok)

func _roll_quality(fire_ok: bool) -> int:
    var info: Dictionary = GameState.get_alchemy_info()
    var boost := float(info.get("bonus", 0.0)) + (0.08 if GameState.get_hero_id() == "su" else 0.0) + (0.05 if GameState.has_tool("tool_grind") else 0.0)
    if fire_ok:
        var r := _rng.randf()
        if r < 0.12 + boost * 0.5:
            return 3
        if r < 0.42 + boost:
            return 2
        return 1
    var r2 := _rng.randf()
    if r2 < 0.05 + boost * 0.4:
        return 2
    if r2 < 0.35 + boost:
        return 1
    return 0

func _quality_badge(q: int) -> PanelContainer:
    var p := UIStyle.panel(6, Color(0.035, 0.05, 0.065, 0.9), UIStyle.quality_color(q), 1, false)
    p.add_child(UIStyle.label(str(GameData.QUALITY_NAMES[clampi(q, 0, 3)]), 23, UIStyle.quality_color(q)))
    return p

func _show_success_modal(pill_id: String, q: int, is_new: bool, fire_ok: bool) -> void:
    var pill: Dictionary = GameData.get_pill(pill_id)
    var p := UIStyle.panel(28, Color(0.04, 0.056, 0.078, 0.985), UIStyle.quality_color(q), 2)
    p.custom_minimum_size = Vector2(600, 0)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    v.add_child(UIStyle.label("丹 成 ！", 26, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER))
    var hr := UIStyle.hbox(16)
    hr.alignment = BoxContainer.ALIGNMENT_CENTER
    hr.add_child(UIStyle.icon(str(pill.get("art", "")), 120))
    var iv := UIStyle.vbox(4)
    iv.add_child(UIStyle.brush(str(pill.get("name", "")), 48, UIStyle.quality_color(q), HORIZONTAL_ALIGNMENT_LEFT, false))
    var br := UIStyle.hbox(8)
    br.add_child(_quality_badge(q))
    br.add_child(UIStyle.label("火候相合" if fire_ok else "火候有偏", 19, UIStyle.C_JADE_L if fire_ok else UIStyle.C_EMBER_L))
    if is_new:
        br.add_child(UIStyle.label("· 新丹方悟得", 19, UIStyle.C_GOLD_L))
    iv.add_child(br)
    var fg := 2 + clampi(q, 0, 3) + (1 if GameState.has_tool("tool_grind") else 0)
    iv.add_child(UIStyle.label("已收入丹囊 · 机缘 +%d" % fg, 18, UIStyle.C_JADE_L))
    hr.add_child(iv)
    v.add_child(hr)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var dl := UIStyle.label(GameData.get_pill_description(pill_id, q), 23, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    dl.custom_minimum_size.x = 520
    v.add_child(dl)
    var fl := UIStyle.label("「%s」" % str(pill.get("flavor", "")), 19, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    fl.custom_minimum_size.x = 520
    v.add_child(fl)
    var row := UIStyle.hbox(8)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    var more := UIStyle.button("再炼一炉", "primary", 23, 180)
    more.pressed.connect(func(): _close_brew_modal(Callable()))
    row.add_child(more)
    var go := UIStyle.button("去论剑台", "secondary", 22, 160)
    go.pressed.connect(func(): _close_brew_modal(func(): app.show_screen("encounter")))
    row.add_child(go)
    v.add_child(row)
    app.open_modal(p)

func _show_fail_modal(returned_id: String) -> void:
    var ing: Dictionary = GameData.get_ingredient(returned_id)
    var p := UIStyle.panel(28, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_CINNABAR, 2)
    p.custom_minimum_size = Vector2(560, 0)
    var v := UIStyle.vbox(10)
    p.add_child(v)
    v.add_child(UIStyle.brush("炉火未济", 48, UIStyle.C_EMBER_L, HORIZONTAL_ALIGNMENT_CENTER))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var msg := "药性相冲，未能成丹。\n炉中返还了一味【%s】，丹道经验 +1。" % str(ing.get("name", ""))
    var l := UIStyle.label(msg, 23, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    l.custom_minimum_size.x = 480
    v.add_child(l)
    var tip := UIStyle.label("可对照右侧「丹方图谱」调整药材与火候：点击丹方就能一键填药。", 19, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    tip.custom_minimum_size.x = 480
    v.add_child(tip)
    var row := UIStyle.hbox(8)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    var again := UIStyle.button("再试一炉", "primary", 22, 170)
    again.pressed.connect(func(): _close_brew_modal(Callable()))
    row.add_child(again)
    v.add_child(row)
    app.open_modal(p)

func _close_brew_modal(next_action: Callable) -> void:
    app.close_modal(false)
    await get_tree().create_timer(0.18).timeout
    if not is_inside_tree():
        return
    var ev = get_node_or_null("/root/Events")
    if ev != null and bool(ev.get("auto_enabled")) and ev.maybe_alchemy_event(app):
        return
    if next_action.is_valid():
        next_action.call()

func on_escape() -> void:
    app.show_screen("hub")