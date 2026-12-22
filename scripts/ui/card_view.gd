extends Control
class_name CardView

signal clicked(uid: String, double_click: bool)
signal right_clicked(uid: String)
signal hovered(uid: String)
signal unhovered(uid: String)

var uid: String = ""
var card_id: String = ""
var card: Dictionary = {}
var selected: bool = false
var affordable: bool = true
var clickable: bool = false
var is_hovered: bool = false
var cost_override: int = -1
var _cost_label: Label
var _name_label: Label
var _type_label: Label
var _rarity_label: Label
var _desc_label: Label
var _art_rect: TextureRect
var _exhaust_tag: Label

func setup(p_uid: String, p_card_id: String, p_clickable: bool = false) -> void:
    uid = p_uid
    card_id = p_card_id
    card = GameData.get_card(card_id)
    clickable = p_clickable
    custom_minimum_size = Vector2(166, 236)
    size = Vector2(166, 236)
    mouse_filter = Control.MOUSE_FILTER_STOP if clickable else Control.MOUSE_FILTER_IGNORE
    mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if clickable else Control.CURSOR_ARROW
    _build()

func _build() -> void:
    if card.is_empty():
        return
    var tc: Color = UIStyle.type_color(str(card.get("type", "剑招")))
    _art_rect = TextureRect.new()
    _art_rect.position = Vector2(9, 36)
    _art_rect.size = Vector2(148, 90)
    _art_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    _art_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    _art_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _art_rect.clip_contents = true
    var art_path := str(card.get("art", ""))
    if art_path != "" and ResourceLoader.exists(art_path):
        _art_rect.texture = load(art_path)
    add_child(_art_rect)

    var cost := int(card.get("cost", 0)) if cost_override < 0 else cost_override
    _cost_label = UIStyle.label(str(cost), 25, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    _cost_label.position = Vector2(6, 5)
    _cost_label.size = Vector2(30, 30)
    _cost_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_cost_label)

    _name_label = UIStyle.label(str(card.get("name", "")), 20, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER)
    _name_label.position = Vector2(34, 5)
    _name_label.size = Vector2(126, 28)
    _name_label.clip_text = true
    _name_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_name_label)

    _type_label = UIStyle.label(str(card.get("type", "")), 16, tc)
    _type_label.position = Vector2(10, 127)
    _type_label.size = Vector2(80, 18)
    _type_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_type_label)

    var rarity := int(card.get("rarity", 0))
    _rarity_label = UIStyle.label(str(GameData.RARITY_NAMES[clampi(rarity, 0, 3)]), 16, UIStyle.rarity_color(rarity), null, HORIZONTAL_ALIGNMENT_RIGHT)
    _rarity_label.position = Vector2(94, 127)
    _rarity_label.size = Vector2(60, 18)
    _rarity_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_rarity_label)

    _desc_label = UIStyle.label(str(card.get("desc", "")), 17, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _desc_label.position = Vector2(10, 147)
    _desc_label.size = Vector2(146, 80)
    _desc_label.vertical_alignment = VERTICAL_ALIGNMENT_TOP
    _desc_label.max_lines_visible = 4
    _desc_label.clip_text = true
    _desc_label.add_theme_constant_override("line_spacing", 1)
    _desc_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_desc_label)

    if bool(card.get("exhaust", false)):
        _exhaust_tag = UIStyle.label("消耗", 15, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
        _exhaust_tag.position = Vector2(116, 37)
        _exhaust_tag.size = Vector2(38, 20)
        _exhaust_tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
        add_child(_exhaust_tag)

    if clickable:
        mouse_entered.connect(_on_mouse_entered)
        mouse_exited.connect(_on_mouse_exited)

func _on_mouse_entered() -> void:
    is_hovered = true
    queue_redraw()
    hovered.emit(uid)

func _on_mouse_exited() -> void:
    is_hovered = false
    queue_redraw()
    unhovered.emit(uid)

func _gui_input(event: InputEvent) -> void:
    if not clickable:
        return
    if event is InputEventMouseButton and event.pressed:
        if event.button_index == MOUSE_BUTTON_LEFT:
            clicked.emit(uid, event.double_click)
            accept_event()
        elif event.button_index == MOUSE_BUTTON_RIGHT:
            right_clicked.emit(uid)
            accept_event()

func set_selected(v: bool) -> void:
    selected = v
    queue_redraw()

func set_affordable(v: bool) -> void:
    affordable = v
    if _cost_label != null:
        _cost_label.add_theme_color_override("font_color", UIStyle.C_GOLD_L if v else UIStyle.C_CINNABAR_L)
    queue_redraw()

func _draw() -> void:
    if card.is_empty():
        return
    var w := size.x
    var h := size.y
    var tc: Color = UIStyle.type_color(str(card.get("type", "剑招")))
    var tbg: Color = UIStyle.C_INK3
    var tinfo: Dictionary = GameData.CARD_TYPES.get(str(card.get("type", "")), {})
    if tinfo.has("bg"):
        tbg = Color.from_string(str(tinfo["bg"]), UIStyle.C_INK3)
    var border := UIStyle.C_GOLD_D
    if selected:
        border = UIStyle.C_GOLD_L
    elif is_hovered and clickable:
        border = UIStyle.C_GOLD
    # 底
    draw_rect(Rect2(0, 0, w, h), Color(0.033, 0.048, 0.064, 0.985))
    draw_rect(Rect2(2, 2, w - 4, 32), tbg)
    draw_rect(Rect2(2, 34, w - 4, 1), Color(tc.r, tc.g, tc.b, 0.38))
    # 描边
    draw_rect(Rect2(0, 0, w, h), border, false, 2.0)
    draw_rect(Rect2(4, 4, w - 8, h - 8), Color(0.55, 0.47, 0.30, 0.23), false, 1.0)
    # 顶部与底部小角饰
    var accent := UIStyle.C_GOLD_L if selected else Color(tc.r, tc.g, tc.b, 0.8)
    draw_rect(Rect2(2, 2, 4, 4), accent)
    draw_rect(Rect2(w - 6, 2, 4, 4), accent)
    draw_rect(Rect2(2, h - 6, 4, 4), accent)
    draw_rect(Rect2(w - 6, h - 6, 4, 4), accent)
    # 卡图内框
    draw_rect(Rect2(8, 35, w - 16, 92), Color(0.008, 0.012, 0.018, 0.75), false, 2.0)
    # 描述区底色
    draw_rect(Rect2(6, 146, w - 12, 83), Color(0.025, 0.037, 0.05, 0.55))
    # 底部稀有度色条
    draw_rect(Rect2(8, h - 7, w - 16, 2), Color(UIStyle.rarity_color(int(card.get("rarity", 0))), 0.72))
    # 消耗八角
    var c := Vector2(20.0, 20.0)
    var pts: PackedVector2Array = PackedVector2Array([
        c + Vector2(-8, -15), c + Vector2(8, -15), c + Vector2(15, -8), c + Vector2(15, 8),
        c + Vector2(8, 15), c + Vector2(-8, 15), c + Vector2(-15, 8), c + Vector2(-15, -8)
    ])
    draw_colored_polygon(pts, Color(0.025, 0.035, 0.048, 0.98))
    var outline := PackedVector2Array(pts)
    outline.append(pts[0])
    draw_polyline(outline, UIStyle.C_GOLD if affordable else UIStyle.C_CINNABAR, 2.0, true)
    if not affordable:
        draw_rect(Rect2(2, 2, w - 4, h - 4), Color(0.02, 0.025, 0.03, 0.45))
        if _desc_label != null:
            _desc_label.modulate = Color(0.85, 0.85, 0.82, 0.9)
    else:
        if _desc_label != null:
            _desc_label.modulate = Color.WHITE
    if is_hovered and clickable:
        draw_rect(Rect2(0, 0, w, h), UIStyle.C_GOLD_L, false, 3.0)
