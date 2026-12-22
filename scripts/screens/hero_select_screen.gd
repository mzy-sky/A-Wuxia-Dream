extends Control

var app: Control
var screen_params: Dictionary = {}
var selected_hero: String = "mo"
var _name_edit: LineEdit
var _summary: Label
var _buttons: Dictionary = {}
var _confirm_btn: Button
const BG := "res://assets/art/backgrounds/hero_select.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    UIStyle.add_bg(self, BG, 0.28)
    UIStyle.add_side_gradient(self, false, 0.0, 0.2)
    UIStyle.add_ambient(self, "petal", 22)
    _build()

func _build() -> void:
    var back := UIStyle.button("返回", "ghost", 21, 90)
    back.position = Vector2(34, 22)
    back.size = Vector2(90, 44)
    back.pressed.connect(func(): app.show_screen("title"))
    add_child(back)

    var title := UIStyle.brush("择一道，入江湖", 62, UIStyle.C_GOLD_L)
    title.position = Vector2(132, 8)
    title.size = Vector2(520, 72)
    add_child(title)
    var sub := UIStyle.label("三命格 · 一梦之间", 21, UIStyle.C_MIST)
    sub.position = Vector2(136, 72)
    sub.size = Vector2(400, 28)
    add_child(sub)

    var step := UIStyle.label("初入江湖   ·   选择命格", 20, UIStyle.C_GOLD)
    step.position = Vector2(984, 38)
    step.size = Vector2(260, 28)
    step.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    add_child(step)

    var cards := HBoxContainer.new()
    cards.add_theme_constant_override("separation", 20)
    cards.position = Vector2(80, 104)
    cards.size = Vector2(1120, 512)
    add_child(cards)
    for hid in GameData.HERO_ORDER:
        cards.add_child(_make_hero_card(str(hid)))

    var bottom := HBoxContainer.new()
    bottom.add_theme_constant_override("separation", 10)
    bottom.position = Vector2(80, 642)
    bottom.size = Vector2(1120, 56)
    add_child(bottom)
    bottom.add_child(UIStyle.label("侠名", 23, UIStyle.C_PARCH))
    _name_edit = UIStyle.line_edit("输入你的侠名", GameState.get_player_name() if GameState.has_profile() else GameData.STARTING_PLAYER_NAME, 12, 220)
    bottom.add_child(_name_edit)
    var hint := UIStyle.label("（会显示在存档与联机房间中）", 17, UIStyle.C_DIM)
    bottom.add_child(hint)
    _summary = UIStyle.label("", 21, UIStyle.C_GOLD_L)
    _summary.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _summary.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    bottom.add_child(_summary)
    _confirm_btn = UIStyle.button("执此一念，入江湖", "primary", 25, 286)
    _confirm_btn.pressed.connect(_on_confirm)
    bottom.add_child(_confirm_btn)

    _select_hero("mo")

func _make_hero_card(hero_id: String) -> Button:
    var hero: Dictionary = GameData.get_hero(hero_id)
    var accent := Color.from_string(str(hero.get("accent", "#d9d2bd")), UIStyle.C_GOLD_L)
    var btn := Button.new()
    btn.focus_mode = Control.FOCUS_NONE
    btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    btn.custom_minimum_size = Vector2(360, 512)
    btn.size = Vector2(360, 512)
    btn.clip_contents = true
    btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    btn.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))
    btn.pressed.connect(func(): _select_hero(hero_id))
    btn.tooltip_text = "「%s」\n%s" % [str(hero.get("quote", "")), str(hero.get("bio", ""))]
    _buttons[hero_id] = btn

    var mc := UIStyle.margin(14, 10, 14, 10)
    btn.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var v := UIStyle.vbox(5)
    mc.add_child(v)

    var top := UIStyle.hbox(8)
    var path_l := UIStyle.label("%s · %s" % [str(hero.get("path", "")), str(hero.get("title", ""))], 19, accent)
    path_l.clip_text = true
    path_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(path_l)
    top.add_child(UIStyle.label("难度 %s" % str(hero.get("difficulty", "易")), 18, UIStyle.C_DIM))
    v.add_child(top)

    var portrait := TextureRect.new()
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    portrait.custom_minimum_size = Vector2(0, 200)
    portrait.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var pp := str(hero.get("portrait", ""))
    if ResourceLoader.exists(pp):
        portrait.texture = load(pp)
    v.add_child(portrait)

    var name_row := UIStyle.hbox(10)
    var name_l := UIStyle.brush(str(hero.get("name", "")), 54, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    name_l.add_theme_font_override("font", UIStyle.FONT_BRUSH)
    name_l.custom_minimum_size.y = 58
    name_row.add_child(name_l)
    var ttl := UIStyle.label(str(hero.get("title", "")), 23, accent)
    ttl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    name_row.add_child(ttl)
    v.add_child(name_row)

    var passive_panel := UIStyle.panel(9, Color(0.03, 0.045, 0.062, 0.76), Color(accent.r, accent.g, accent.b, 0.42), 1, false)
    var pv := UIStyle.vbox(2)
    pv.add_child(UIStyle.label("命格被动 · %s" % str(hero.get("passive_name", "")), 20, accent))
    var pd := UIStyle.label(str(hero.get("passive_desc", "")), 19, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    pd.custom_minimum_size.x = 300
    pv.add_child(pd)
    passive_panel.add_child(pv)
    v.add_child(passive_panel)

    var tags := "  ·  ".join(hero.get("tags", []))
    v.add_child(UIStyle.label(tags, 18, accent))

    var stat_row := UIStyle.hbox(14)
    stat_row.add_child(UIStyle.stat_chip("hp", "气血 %d" % int(hero.get("hp", 0)), UIStyle.C_PARCH, 23, 20))
    stat_row.add_child(UIStyle.stat_chip("qi", "内力 %d" % int(hero.get("qi", 0)), UIStyle.C_PARCH, 23, 20))
    var deck_l := UIStyle.label("牌组 %d" % (hero.get("start_deck", []) as Array).size(), 19, UIStyle.C_DIM)
    deck_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    deck_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    stat_row.add_child(deck_l)
    v.add_child(stat_row)

    _ignore_mouse(mc)
    _apply_card_style(hero_id, false)
    return btn

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _card_style(hero_id: String, is_sel: bool) -> StyleBoxFlat:
    var accent := Color.from_string(str(GameData.get_hero(hero_id).get("accent", "#d9d2bd")), UIStyle.C_GOLD_L)
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.036, 0.05, 0.068, 0.94) if is_sel else Color(0.03, 0.043, 0.06, 0.88)
    sb.border_color = UIStyle.C_GOLD_L if is_sel else Color(0.38, 0.34, 0.27, 0.8)
    sb.set_border_width_all(3 if is_sel else 2)
    sb.shadow_color = Color(0, 0, 0, 0.4)
    sb.shadow_size = 10 if is_sel else 5
    sb.shadow_offset = Vector2(0, 4)
    sb.anti_aliasing = false
    return sb

func _apply_card_style(hero_id: String, is_sel: bool) -> void:
    var b: Button = _buttons.get(hero_id, null)
    if b == null:
        return
    b.add_theme_stylebox_override("normal", _card_style(hero_id, is_sel))
    b.add_theme_stylebox_override("hover", _card_style(hero_id, true))
    b.add_theme_stylebox_override("pressed", _card_style(hero_id, true))

func _select_hero(hero_id: String) -> void:
    if not GameData.HEROES.has(hero_id):
        return
    var prev := selected_hero
    selected_hero = hero_id
    _apply_card_style(prev, false)
    _apply_card_style(hero_id, true)
    var hero: Dictionary = GameData.get_hero(hero_id)
    if _summary != null:
        _summary.text = "已择 · %s · %s" % [str(hero.get("name", "")), str(hero.get("path", ""))]
    Audio.play_sfx("seal")

func _on_confirm() -> void:
    if selected_hero == "":
        app.toast("请先选择一门命格", "warn")
        return
    var nm := _name_edit.text if _name_edit != null else ""
    if nm.strip_edges() == "":
        nm = GameData.STARTING_PLAYER_NAME
    if not GameState.new_game(selected_hero, nm):
        app.toast("无法开始新游戏", "warn")
        return
    Audio.play_sfx("seal")
    app.show_screen("hub", {"fresh": true})

func on_escape() -> void:
    app.show_screen("title")