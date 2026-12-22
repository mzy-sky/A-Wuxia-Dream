extends Control

var app: Control
var screen_params: Dictionary = {}
var _tab: String = "cards"
var _tab_row: HBoxContainer
var _content_area: Control
var _selected_card: String = "n01"
var _selected_recipe: String = "huichun"
var _card_views: Dictionary = {}
var _card_detail_box: VBoxContainer
const BG := "res://assets/art/backgrounds/hub.png"
const TABS := [["cards", "武 学 卡 牌"], ["recipes", "丹 方 丹 药"], ["ingredients", "百 草 奇 珍"], ["enemies", "悬 赏 强 敌"]]

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var t := str(screen_params.get("tab", "cards"))
    if ["cards", "recipes", "ingredients", "enemies"].has(t):
        _tab = t
    UIStyle.add_bg(self, BG, 0.58)
    UIStyle.add_side_gradient(self, true, 0.55, 0.4)
    UIStyle.add_ambient(self, "dust", 18)
    _build()

func _build() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.88)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 86)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 86)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bl)
    var back := UIStyle.button("返回落雁镇", "ghost", 20, 138)
    back.position = Vector2(22, 21)
    back.size = Vector2(138, 44)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)
    var title := UIStyle.brush("江湖录", 58, UIStyle.C_GOLD_L)
    title.position = Vector2(174, 4)
    title.size = Vector2(260, 64)
    add_child(title)
    var sub := UIStyle.label("武学、丹方、奇珍与强敌 · 一纸江湖，尽收眼底", 19, UIStyle.C_MIST)
    sub.position = Vector2(180, 63)
    sub.size = Vector2(600, 24)
    add_child(sub)
    var stat := UIStyle.label("武学 %d  ·  丹方 %d  ·  奇珍 %d  ·  强敌 %d" % [GameData.CARDS.size(), GameData.RECIPES.size(), GameData.INGREDIENTS.size(), GameData.ENEMIES.size()], 19, UIStyle.C_GOLD)
    stat.position = Vector2(790, 34)
    stat.size = Vector2(456, 26)
    stat.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    add_child(stat)
    _tab_row = UIStyle.hbox(8)
    _tab_row.position = Vector2(24, 98)
    _tab_row.size = Vector2(1232, 46)
    add_child(_tab_row)
    _content_area = Control.new()
    _content_area.position = Vector2(24, 152)
    _content_area.size = Vector2(1232, 544)
    _content_area.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_content_area)
    _build_tabs()
    _build_content()

func _build_tabs() -> void:
    UIStyle.clean(_tab_row)
    for item in TABS:
        var tid := str(item[0])
        var b := UIStyle.button(str(item[1]), "primary" if tid == _tab else "secondary", 22, 168)
        b.pressed.connect(_switch_tab.bind(tid))
        _tab_row.add_child(b)

func _switch_tab(tid: String) -> void:
    if _tab == tid:
        return
    _tab = tid
    Audio.play_sfx("ui_click")
    _build_tabs()
    _build_content()

func _build_content() -> void:
    UIStyle.clean(_content_area)
    _card_views.clear()
    _card_detail_box = null
    match _tab:
        "cards": _build_cards_tab()
        "recipes": _build_recipes_tab()
        "ingredients": _build_ingredients_tab()
        "enemies": _build_enemies_tab()

func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)

func _make_scroll(pos: Vector2, sz: Vector2) -> ScrollContainer:
    var s := ScrollContainer.new()
    s.position = pos
    s.size = sz
    s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    s.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(s)
    _content_area.add_child(s)
    return s

func _detail_panel(pos: Vector2, sz: Vector2) -> VBoxContainer:
    var p := UIStyle.panel(16, Color(0.028, 0.042, 0.058, 0.94), Color(0.45, 0.38, 0.26, 0.9), 2)
    p.position = pos
    p.size = sz
    _content_area.add_child(p)
    var v := UIStyle.vbox(5)
    p.add_child(v)
    var hd := UIStyle.hbox(6)
    hd.add_child(UIStyle.label("卷 宗 详 情", 21, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hd.add_child(sp)
    v.add_child(hd)
    v.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    return v

# ---------- 卡牌图鉴 ----------
func _build_cards_tab() -> void:
    var scroll := _make_scroll(Vector2(0, 0), Vector2(878, 544))
    var grid := GridContainer.new()
    grid.columns = 5
    grid.add_theme_constant_override("h_separation", 8)
    grid.add_theme_constant_override("v_separation", 8)
    grid.custom_minimum_size.x = 862
    scroll.add_child(grid)
    for cid in GameData.CARDS:
        var cv := CardView.new()
        cv.setup("comp_%s" % str(cid), str(cid), true)
        cv.clicked.connect(_on_comp_card_clicked)
        cv.hovered.connect(func(_u): pass)
        cv.set_selected(str(cid) == _selected_card)
        grid.add_child(cv)
        _card_views[str(cid)] = cv
    if not GameData.CARDS.has(_selected_card):
        _selected_card = "n01"
    var dv := _detail_panel(Vector2(892, 0), Vector2(340, 544))
    _card_detail_box = dv
    _fill_card_detail()

func _on_comp_card_clicked(uid: String, _dbl: bool) -> void:
    var cid := uid.replace("comp_", "")
    if not GameData.CARDS.has(cid):
        return
    _selected_card = cid
    for k in _card_views:
        (_card_views[k] as CardView).set_selected(str(k) == cid)
    _fill_card_detail()
    Audio.play_sfx("ui_click")

func _fill_card_detail() -> void:
    if _card_detail_box == null:
        return
    # 保留卷宗详情头部与分隔线，只清后面的内容
    while _card_detail_box.get_child_count() > 2:
        var c := _card_detail_box.get_child(_card_detail_box.get_child_count() - 1)
        _card_detail_box.remove_child(c)
        c.queue_free()
    var c: Dictionary = GameData.get_card(_selected_card)
    if c.is_empty():
        return
    var art := TextureRect.new()
    art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    art.custom_minimum_size = Vector2(0, 170)
    art.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    art.mouse_filter = Control.MOUSE_FILTER_IGNORE
    if ResourceLoader.exists(str(c.get("art", ""))):
        art.texture = load(str(c.get("art", "")))
    _card_detail_box.add_child(art)
    var nm := UIStyle.brush(str(c.get("name", "")), 46, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    nm.custom_minimum_size.y = 50
    _card_detail_box.add_child(nm)
    var tr := UIStyle.hbox(10)
    tr.add_child(UIStyle.label(str(c.get("type", "")), 21, UIStyle.type_color(str(c.get("type", "")))))
    tr.add_child(UIStyle.label("· %s" % str(GameData.RARITY_NAMES[clampi(int(c.get("rarity", 0)), 0, 3)]), 21, UIStyle.rarity_color(int(c.get("rarity", 0)))))
    tr.add_child(UIStyle.label("· 内力 %d" % int(c.get("cost", 0)), 21, UIStyle.C_GOLD_L))
    _card_detail_box.add_child(tr)
    var dl := UIStyle.label(str(c.get("desc", "")), 22, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    dl.custom_minimum_size.x = 304
    _card_detail_box.add_child(dl)
    var fl := UIStyle.label("「%s」" % str(c.get("flavor", "")), 19, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    fl.custom_minimum_size.x = 304
    _card_detail_box.add_child(fl)
    var owns := int(GameState.get_deck_counts().get(_selected_card, 0))
    var hr := UIStyle.hbox(8)
    hr.add_child(UIStyle.label("牌组中持有：%d 张" % owns, 19, UIStyle.C_JADE_L if owns > 0 else UIStyle.C_DIM))
    _card_detail_box.add_child(hr)
    var hero_id := str(c.get("hero", "neutral"))
    var hero_name := "中立武学"
    if hero_id != "neutral":
        hero_name = str(GameData.get_hero(hero_id).get("name", "")) + " 命格"
    _card_detail_box.add_child(UIStyle.label("所属：%s · 胜利后可三选一收入牌组" % hero_name, 18, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_LEFT, false, true))

# ---------- 丹方丹药 ----------
func _build_recipes_tab() -> void:
    var scroll := _make_scroll(Vector2(0, 0), Vector2(878, 544))
    var grid := GridContainer.new()
    grid.columns = 2
    grid.add_theme_constant_override("h_separation", 10)
    grid.add_theme_constant_override("v_separation", 8)
    grid.custom_minimum_size.x = 866
    scroll.add_child(grid)
    var discovered: Array = GameState.get_alchemy().get("discovered", [])
    for rec in GameData.RECIPES:
        var rid := str(rec.get("id", ""))
        var pill: Dictionary = GameData.get_pill(str(rec.get("pill_id", "")))
        var fire: Dictionary = GameData.FIRES[str(rec.get("fire", "wen"))]
        var b := Button.new()
        b.custom_minimum_size = Vector2(428, 70)
        b.focus_mode = Control.FOCUS_NONE
        b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
        b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
        b.add_theme_stylebox_override("normal", _tab_row_style(rid == _selected_recipe, false))
        b.add_theme_stylebox_override("hover", _tab_row_style(rid == _selected_recipe, true))
        b.add_theme_stylebox_override("pressed", _tab_row_style(rid == _selected_recipe, true))
        b.pressed.connect(_on_recipe_selected.bind(rid))
        var mc := UIStyle.margin(8, 3, 8, 3)
        b.add_child(mc)
        mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        var h := UIStyle.hbox(8)
        mc.add_child(h)
        h.add_child(UIStyle.icon(str(pill.get("art", "")), 56))
        var v := UIStyle.vbox(0)
        v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        var tr := UIStyle.hbox(6)
        tr.add_child(UIStyle.label(str(pill.get("name", "")), 23, UIStyle.C_PARCH))
        var sp := Control.new()
        sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        tr.add_child(sp)
        if discovered.has(rid):
            tr.add_child(UIStyle.ui_icon("check", 18, UIStyle.C_JADE_L))
            tr.add_child(UIStyle.label("已炼成", 16, UIStyle.C_JADE_L))
        else:
            tr.add_child(UIStyle.label("未炼成", 16, UIStyle.C_DIM))
        v.add_child(tr)
        var names := PackedStringArray()
        for iid in rec.get("ingredients", []):
            names.append(str(GameData.get_ingredient(str(iid)).get("name", iid)))
        v.add_child(UIStyle.label(" + ".join(names), 17, UIStyle.C_MIST))
        var fr := UIStyle.hbox(4)
        fr.add_child(UIStyle.icon(str(fire.get("icon", "")), 20))
        fr.add_child(UIStyle.label(str(fire.get("name", "")), 17, UIStyle.C_GOLD))
        v.add_child(fr)
        h.add_child(v)
        _ignore_mouse(mc)
        grid.add_child(b)
    var dv := _detail_panel(Vector2(892, 0), Vector2(340, 544))
    dv.set_meta("recipe_detail", true)
    _fill_recipe_detail(dv)

func _tab_row_style(selected: bool, hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.09, 0.1, 0.1, 0.97) if selected else (Color(0.065, 0.085, 0.105, 0.96) if hover else Color(0.032, 0.047, 0.064, 0.9))
    sb.border_color = UIStyle.C_GOLD_L if selected else (UIStyle.C_GOLD if hover else Color(0.38, 0.33, 0.25, 0.7))
    sb.set_border_width_all(2 if selected else 1)
    sb.anti_aliasing = false
    return sb

func _on_recipe_selected(rid: String) -> void:
    if _selected_recipe == rid:
        return
    _selected_recipe = rid
    Audio.play_sfx("ui_click")
    _build_content()

func _fill_recipe_detail(dv: VBoxContainer) -> void:
    var rec: Dictionary = GameData.get_recipe(_selected_recipe)
    if rec.is_empty():
        return
    var pill_id := str(rec.get("pill_id", ""))
    var pill: Dictionary = GameData.get_pill(pill_id)
    var fire: Dictionary = GameData.FIRES[str(rec.get("fire", "wen"))]
    var discovered: Array = GameState.get_alchemy().get("discovered", [])
    var top := UIStyle.hbox(10)
    top.add_child(UIStyle.icon(str(pill.get("art", "")), 96))
    var nv := UIStyle.vbox(1)
    var nm := UIStyle.brush(str(pill.get("name", "")), 42, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_LEFT, false)
    nm.custom_minimum_size.y = 46
    nv.add_child(nm)
    nv.add_child(UIStyle.label("阶位 · 第 %d 阶" % int(pill.get("tier", 1)), 18, UIStyle.C_MIST))
    nv.add_child(UIStyle.label("已炼成" if discovered.has(str(rec.get("id", ""))) else "尚未炼成", 18, UIStyle.C_JADE_L if discovered.has(str(rec.get("id", ""))) else UIStyle.C_DIM))
    top.add_child(nv)
    dv.add_child(top)
    var ing_title := UIStyle.label("所需药材", 18, UIStyle.C_GOLD)
    dv.add_child(ing_title)
    var flow := HFlowContainer.new()
    flow.add_theme_constant_override("h_separation", 6)
    flow.add_theme_constant_override("v_separation", 2)
    for iid in rec.get("ingredients", []):
        var ing: Dictionary = GameData.get_ingredient(str(iid))
        var chip := UIStyle.panel(3, Color(0.035, 0.05, 0.065, 0.7), Color(0.34, 0.31, 0.24, 0.55), 1, false)
        var ch := UIStyle.hbox(3)
        ch.add_child(UIStyle.icon(str(ing.get("art", "")), 30))
        ch.add_child(UIStyle.label("%s ×%d" % [str(ing.get("name", "")), GameState.get_ingredient_count(str(iid))], 18, UIStyle.C_PARCH))
        chip.add_child(ch)
        flow.add_child(chip)
    dv.add_child(flow)
    var fr := UIStyle.hbox(6)
    fr.add_child(UIStyle.icon(str(fire.get("icon", "")), 26))
    fr.add_child(UIStyle.label("需用 %s" % str(fire.get("name", "")), 21, Color.from_string(str(fire.get("color", "#d9d2bd")), UIStyle.C_GOLD_L)))
    dv.add_child(fr)
    dv.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    dv.add_child(UIStyle.label("四品药效", 18, UIStyle.C_GOLD))
    for q in range(4):
        var ql := UIStyle.label("%s：%s" % [str(GameData.QUALITY_NAMES[q]), GameData.get_pill_description(pill_id, q)], 18, UIStyle.quality_color(q), null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        ql.custom_minimum_size.x = 304
        dv.add_child(ql)
    var fl := UIStyle.label("「%s」" % str(pill.get("flavor", "")), 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    fl.custom_minimum_size.x = 304
    dv.add_child(fl)
    dv.add_child(UIStyle.label("去「百草丹房」选齐药材与火候，即可开炉炼制。", 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_LEFT, false, true))

# ---------- 奇珍图鉴 ----------
func _build_ingredients_tab() -> void:
    var scroll := _make_scroll(Vector2(0, 0), Vector2(1232, 544))
    var grid := GridContainer.new()
    grid.columns = 4
    grid.add_theme_constant_override("h_separation", 12)
    grid.add_theme_constant_override("v_separation", 12)
    grid.custom_minimum_size.x = 1200
    scroll.add_child(grid)
    for iid in GameData.INGREDIENT_ORDER:
        var ing: Dictionary = GameData.get_ingredient(str(iid))
        var p := UIStyle.panel(12, Color(0.03, 0.045, 0.062, 0.9), Color(0.42, 0.36, 0.26, 0.8), 1, false)
        p.custom_minimum_size = Vector2(288, 152)
        grid.add_child(p)
        var h := UIStyle.hbox(8)
        p.add_child(h)
        h.add_child(UIStyle.icon(str(ing.get("art", "")), 78))
        var v := UIStyle.vbox(1)
        v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        var nr := UIStyle.hbox(5)
        nr.add_child(UIStyle.label(str(ing.get("name", "")), 25, UIStyle.C_PARCH))
        var sp := Control.new()
        sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        nr.add_child(sp)
        nr.add_child(UIStyle.label("持有 ×%d" % GameState.get_ingredient_count(str(iid)), 18, UIStyle.C_GOLD_L))
        v.add_child(nr)
        var dl := UIStyle.label(str(ing.get("desc", "")), 17, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        dl.custom_minimum_size.x = 180
        dl.custom_minimum_size.y = 48
        v.add_child(dl)
        v.add_child(UIStyle.label("「%s」" % str(ing.get("flavor", "")), 15, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_LEFT, false, true))
        h.add_child(v)

# ---------- 强敌图鉴 ----------
func _build_enemies_tab() -> void:
    var scroll := _make_scroll(Vector2(0, 0), Vector2(1232, 544))
    var grid := GridContainer.new()
    grid.columns = 2
    grid.add_theme_constant_override("h_separation", 14)
    grid.add_theme_constant_override("v_separation", 12)
    grid.custom_minimum_size.x = 1220
    scroll.add_child(grid)
    for eid in GameData.ENEMY_ORDER:
        var e: Dictionary = GameData.get_enemy(str(eid))
        var defeated := GameState.is_enemy_defeated(str(eid))
        var unlocked := GameState.is_enemy_unlocked(str(eid))
        var p := UIStyle.panel(12, Color(0.03, 0.045, 0.062, 0.92), UIStyle.C_GOLD_D if defeated or unlocked else Color(0.3, 0.3, 0.28, 0.7), 2 if defeated else 1, false)
        p.custom_minimum_size = Vector2(594, 218)
        grid.add_child(p)
        var h := UIStyle.hbox(12)
        p.add_child(h)
        var face := TextureRect.new()
        face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
        face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
        face.custom_minimum_size = Vector2(130, 190)
        face.size = Vector2(130, 190)
        if ResourceLoader.exists(str(e.get("portrait", ""))):
            face.texture = load(str(e.get("portrait", "")))
        h.add_child(face)
        var v := UIStyle.vbox(2)
        v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        var tr := UIStyle.hbox(6)
        tr.add_child(UIStyle.label("悬赏 · 第 %d 重" % int(e.get("order", 1)), 17, UIStyle.C_GOLD))
        var sp := Control.new()
        sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        tr.add_child(sp)
        if defeated:
            tr.add_child(UIStyle.label("已 伏", 18, UIStyle.C_JADE_L))
        elif unlocked:
            tr.add_child(UIStyle.label("未 败", 18, UIStyle.C_CINNABAR_L))
        else:
            tr.add_child(UIStyle.label("未 解 锁", 18, UIStyle.C_DIM))
        v.add_child(tr)
        var nm := UIStyle.brush(str(e.get("name", "")), 42, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
        nm.custom_minimum_size.y = 46
        v.add_child(nm)
        v.add_child(UIStyle.label(str(e.get("title", "")), 20, UIStyle.C_GOLD))
        var dl := UIStyle.label(str(e.get("desc", "")), 18, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        dl.custom_minimum_size.x = 400
        dl.custom_minimum_size.y = 46
        v.add_child(dl)
        var ql := UIStyle.label("「%s」" % str(e.get("quote", "")), 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        ql.custom_minimum_size.x = 400
        v.add_child(ql)
        h.add_child(v)

func on_escape() -> void:
    app.show_screen("hub")