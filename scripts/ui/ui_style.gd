extends RefCounted
class_name UIStyle

## 全游戏共用的色板、字体、像素面板与控件工厂。
const FONT_PIXEL: Font = preload("res://assets/fonts/FusionPixel12.ttf")
const FONT_BRUSH: Font = preload("res://assets/fonts/MaShanZheng.ttf")

const C_INK := Color(0.031, 0.043, 0.067)
const C_INK2 := Color(0.051, 0.071, 0.098)
const C_INK3 := Color(0.078, 0.114, 0.149)
const C_TEAL := Color(0.106, 0.188, 0.212)
const C_TEAL2 := Color(0.161, 0.278, 0.290)
const C_TEAL3 := Color(0.263, 0.412, 0.404)
const C_MIST := Color(0.722, 0.761, 0.714)
const C_BONE := Color(0.851, 0.824, 0.741)
const C_PARCH := Color(0.937, 0.902, 0.808)
const C_CINNABAR := Color(0.749, 0.227, 0.188)
const C_CINNABAR_L := Color(0.890, 0.329, 0.247)
const C_CINNABAR_D := Color(0.561, 0.165, 0.153)
const C_GOLD := Color(0.788, 0.643, 0.341)
const C_GOLD_L := Color(0.925, 0.816, 0.541)
const C_GOLD_D := Color(0.604, 0.478, 0.247)
const C_JADE := Color(0.294, 0.604, 0.494)
const C_JADE_L := Color(0.529, 0.780, 0.651)
const C_POISON := Color(0.435, 0.298, 0.569)
const C_POISON_L := Color(0.651, 0.506, 0.761)
const C_EMBER := Color(0.882, 0.451, 0.239)
const C_EMBER_L := Color(0.949, 0.643, 0.318)
const C_WHITE := Color(0.96, 0.94, 0.86)
const C_DIM := Color(0.53, 0.57, 0.55)
const C_DANGER := Color(0.84, 0.29, 0.25)
const C_SHADOW := Color(0.0, 0.0, 0.0, 0.55)

static func hex(h: String) -> Color:
    return Color.from_string(h, C_BONE)

static func clean(node: Node) -> void:
    for c in node.get_children():
        node.remove_child(c)
        c.queue_free()

static func apply_theme(root: Control) -> void:
    var th := Theme.new()
    th.default_font = FONT_PIXEL
    th.default_font_size = 22
    var tip_panel := StyleBoxFlat.new()
    tip_panel.bg_color = Color(0.04, 0.055, 0.075, 0.97)
    tip_panel.border_color = C_GOLD_D
    tip_panel.set_border_width_all(2)
    tip_panel.set_content_margin_all(10)
    th.set_stylebox("panel", "TooltipPanel", tip_panel)
    th.set_color("font_color", "TooltipLabel", C_PARCH)
    th.set_font("font", "TooltipLabel", FONT_PIXEL)
    th.set_font_size("font_size", "TooltipLabel", 20)
    # 滚动条
    var scroll_sb := StyleBoxFlat.new()
    scroll_sb.bg_color = Color(0.03, 0.045, 0.06, 0.5)
    scroll_sb.set_corner_radius_all(0)
    var grab := StyleBoxFlat.new()
    grab.bg_color = C_GOLD_D
    grab.set_corner_radius_all(0)
    var grab_h := StyleBoxFlat.new()
    grab_h.bg_color = C_GOLD
    grab_h.set_corner_radius_all(0)
    for t in ["VScrollBar", "HScrollBar"]:
        th.set_stylebox("scroll", t, scroll_sb)
        th.set_stylebox("grabber", t, grab)
        th.set_stylebox("grabber_highlight", t, grab_h)
        th.set_stylebox("grabber_pressed", t, grab_h)
    root.theme = th

static func label(text: String, font_size: int = 24, color: Color = C_BONE, font: Font = null, align: int = HORIZONTAL_ALIGNMENT_LEFT, outline: bool = false, wrap: bool = false) -> Label:
    var l := Label.new()
    l.text = text
    l.mouse_filter = Control.MOUSE_FILTER_IGNORE
    l.add_theme_font_override("font", font if font != null else FONT_PIXEL)
    l.add_theme_font_size_override("font_size", font_size)
    l.add_theme_color_override("font_color", color)
    l.add_theme_constant_override("line_spacing", 6)
    l.horizontal_alignment = align
    l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    if outline:
        l.add_theme_color_override("font_outline_color", Color(0.015, 0.02, 0.03, 0.92))
        l.add_theme_constant_override("outline_size", 5)
    if wrap:
        l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    return l

static func brush(text: String, font_size: int = 64, color: Color = C_GOLD_L, align: int = HORIZONTAL_ALIGNMENT_LEFT, outline: bool = true) -> Label:
    return label(text, font_size, color, FONT_BRUSH, align, outline)

static func rich(text: String, font_size: int = 22, color: Color = C_BONE) -> RichTextLabel:
    var r := RichTextLabel.new()
    r.bbcode_enabled = true
    r.fit_content = true
    r.scroll_active = false
    r.mouse_filter = Control.MOUSE_FILTER_IGNORE
    r.add_theme_font_override("normal_font", FONT_PIXEL)
    r.add_theme_font_size_override("normal_font_size", font_size)
    r.add_theme_color_override("default_color", color)
    r.add_theme_constant_override("line_separation", 5)
    r.text = text
    return r

static func panel(pad: int = 20, bg: Color = Color(0.04, 0.058, 0.08, 0.9), border: Color = C_GOLD_D, border_w: int = 2, shadow: bool = true) -> PanelContainer:
    var p := PanelContainer.new()
    var sb := StyleBoxFlat.new()
    sb.bg_color = bg
    sb.border_color = border
    sb.set_border_width_all(border_w)
    sb.set_content_margin_all(pad)
    sb.corner_radius_top_left = 0
    sb.corner_radius_top_right = 0
    sb.corner_radius_bottom_left = 0
    sb.corner_radius_bottom_right = 0
    sb.anti_aliasing = false
    if shadow:
        sb.shadow_color = Color(0, 0, 0, 0.35)
        sb.shadow_size = 8
        sb.shadow_offset = Vector2(0, 4)
    p.add_theme_stylebox_override("panel", sb)
    return p

static func panel_soft(pad: int = 14, border: Color = Color(0.4, 0.4, 0.33, 0.5)) -> PanelContainer:
    return panel(pad, Color(0.045, 0.065, 0.085, 0.78), border, 1, false)

static func style_panel(p: PanelContainer, pad: int = 20, bg: Color = Color(0.04, 0.058, 0.08, 0.9), border: Color = C_GOLD_D, border_w: int = 2, shadow: bool = true) -> PanelContainer:
    var sb := StyleBoxFlat.new()
    sb.bg_color = bg
    sb.border_color = border
    sb.set_border_width_all(border_w)
    sb.set_content_margin_all(pad)
    sb.anti_aliasing = false
    if shadow:
        sb.shadow_color = Color(0, 0, 0, 0.38)
        sb.shadow_size = 10
        sb.shadow_offset = Vector2(0, 5)
    p.add_theme_stylebox_override("panel", sb)
    return p

static func _btn_style(bg: Color, border: Color, border_w: int = 2, pad_x: int = 22, pad_y: int = 10) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = bg
    sb.border_color = border
    sb.set_border_width_all(border_w)
    sb.content_margin_left = pad_x
    sb.content_margin_right = pad_x
    sb.content_margin_top = pad_y
    sb.content_margin_bottom = pad_y
    sb.anti_aliasing = false
    sb.shadow_color = Color(0, 0, 0, 0.28)
    sb.shadow_size = 4
    sb.shadow_offset = Vector2(0, 3)
    return sb

static func button(text: String, kind: String = "secondary", font_size: int = 24, min_width: float = 0.0) -> Button:
    var b := Button.new()
    b.text = text
    b.focus_mode = Control.FOCUS_NONE
    b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    b.add_theme_font_override("font", FONT_PIXEL)
    b.add_theme_font_size_override("font_size", font_size)
    b.custom_minimum_size = Vector2(min_width, font_size + 26)
    var bg_n := Color(0.055, 0.08, 0.105, 0.94)
    var bg_h := Color(0.10, 0.145, 0.17, 0.98)
    var bg_p := Color(0.04, 0.062, 0.08, 0.98)
    var bd_n := C_GOLD_D
    var bd_h := C_GOLD_L
    var fg_n := C_PARCH
    var fg_h := C_WHITE
    if kind == "primary":
        bg_n = Color(0.47, 0.115, 0.10, 0.97)
        bg_h = Color(0.66, 0.19, 0.15, 0.99)
        bg_p = Color(0.35, 0.085, 0.075, 0.99)
        bd_n = C_GOLD
        bd_h = C_GOLD_L
        fg_n = C_PARCH
        fg_h = Color(1.0, 0.96, 0.82)
    elif kind == "jade":
        bg_n = Color(0.08, 0.24, 0.20, 0.96)
        bg_h = Color(0.13, 0.36, 0.30, 0.99)
        bg_p = Color(0.06, 0.17, 0.14, 0.99)
        bd_n = C_JADE
        bd_h = C_JADE_L
        fg_n = Color(0.88, 0.97, 0.91)
    elif kind == "ghost":
        bg_n = Color(0.03, 0.045, 0.06, 0.0)
        bg_h = Color(0.08, 0.11, 0.14, 0.75)
        bg_p = Color(0.04, 0.06, 0.08, 0.85)
        bd_n = Color(0.45, 0.43, 0.34, 0.45)
        bd_h = C_GOLD
        fg_n = C_MIST
        fg_h = C_WHITE
    elif kind == "danger":
        bg_n = Color(0.24, 0.07, 0.07, 0.95)
        bg_h = Color(0.42, 0.12, 0.11, 0.99)
        bg_p = Color(0.2, 0.05, 0.05, 1.0)
        bd_n = C_CINNABAR
        bd_h = C_CINNABAR_L
        fg_n = C_PARCH
        fg_h = C_WHITE
    b.add_theme_stylebox_override("normal", _btn_style(bg_n, bd_n))
    b.add_theme_stylebox_override("hover", _btn_style(bg_h, bd_h))
    b.add_theme_stylebox_override("pressed", _btn_style(bg_p, bd_h))
    b.add_theme_stylebox_override("disabled", _btn_style(Color(0.055, 0.065, 0.075, 0.8), Color(0.25, 0.27, 0.26, 0.6)))
    b.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    b.add_theme_color_override("font_color", fg_n)
    b.add_theme_color_override("font_hover_color", fg_h)
    b.add_theme_color_override("font_pressed_color", fg_h)
    b.add_theme_color_override("font_disabled_color", Color(0.43, 0.46, 0.45, 0.8))
    b.mouse_entered.connect(func():
        if not b.disabled:
            Audio.play_sfx("ui_hover")
    )
    b.pressed.connect(func():
        Audio.play_sfx("ui_click")
    )
    return b

static func line_edit(placeholder: String = "", initial: String = "", max_len: int = 16, width: float = 260.0) -> LineEdit:
    var e := LineEdit.new()
    e.placeholder_text = placeholder
    e.text = initial
    e.max_length = max_len
    e.custom_minimum_size = Vector2(width, 46)
    e.add_theme_font_override("font", FONT_PIXEL)
    e.add_theme_font_size_override("font_size", 22)
    e.add_theme_color_override("font_color", C_PARCH)
    e.add_theme_color_override("font_placeholder_color", Color(0.48, 0.52, 0.50, 0.8))
    e.add_theme_color_override("caret_color", C_GOLD_L)
    e.add_theme_color_override("selection_color", Color(0.5, 0.2, 0.15, 0.6))
    var normal := StyleBoxFlat.new()
    normal.bg_color = Color(0.035, 0.052, 0.07, 0.95)
    normal.border_color = C_GOLD_D
    normal.set_border_width_all(2)
    normal.content_margin_left = 12
    normal.content_margin_right = 12
    normal.anti_aliasing = false
    var focus := normal.duplicate()
    focus.border_color = C_GOLD_L
    e.add_theme_stylebox_override("normal", normal)
    e.add_theme_stylebox_override("focus", focus)
    e.add_theme_stylebox_override("read_only", normal)
    return e

static func icon(path: String, px: float = 32.0, modulate: Color = Color.WHITE) -> TextureRect:
    var t := TextureRect.new()
    t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    t.custom_minimum_size = Vector2(px, px)
    t.size = Vector2(px, px)
    t.mouse_filter = Control.MOUSE_FILTER_IGNORE
    t.modulate = modulate
    if path != "" and ResourceLoader.exists(path):
        t.texture = load(path)
    return t

static func ui_icon(icon_name: String, px: float = 32.0, modulate: Color = Color.WHITE) -> TextureRect:
    return icon("res://assets/art/ui/" + icon_name + ".png", px, modulate)

static func texture(path: String) -> Texture2D:
    if path != "" and ResourceLoader.exists(path):
        return load(path)
    return null

static func add_bg(parent: Control, path: String, dim: float = 0.0) -> TextureRect:
    var bg := TextureRect.new()
    bg.name = "Background"
    bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
    bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    if path != "" and ResourceLoader.exists(path):
        bg.texture = load(path)
    else:
        var col := ColorRect.new()
        col.color = C_INK
        col.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        col.mouse_filter = Control.MOUSE_FILTER_IGNORE
        parent.add_child(col)
    parent.add_child(bg)
    if dim > 0.0:
        var ov := ColorRect.new()
        ov.color = Color(0.012, 0.018, 0.028, dim)
        ov.mouse_filter = Control.MOUSE_FILTER_IGNORE
        ov.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
        parent.add_child(ov)
    return bg

static func add_side_gradient(parent: Control, from_left: bool = true, alpha: float = 0.85, width_frac: float = 0.55) -> void:
    var grad := Gradient.new()
    var a := Color(C_INK.r, C_INK.g, C_INK.b, alpha)
    var b := Color(C_INK.r, C_INK.g, C_INK.b, 0.0)
    grad.set_color(0, a if from_left else b)
    grad.set_color(1, b if from_left else a)
    var gt := GradientTexture2D.new()
    gt.gradient = grad
    gt.width = 128
    gt.height = 4
    gt.fill_from = Vector2(0, 0)
    gt.fill_to = Vector2(1, 0)
    var tr := TextureRect.new()
    tr.texture = gt
    tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    tr.stretch_mode = TextureRect.STRETCH_SCALE
    tr.mouse_filter = Control.MOUSE_FILTER_IGNORE
    tr.anchor_top = 0.0
    tr.anchor_bottom = 1.0
    tr.anchor_left = 0.0 if from_left else 1.0 - width_frac
    tr.anchor_right = width_frac if from_left else 1.0
    tr.offset_left = 0
    tr.offset_top = 0
    tr.offset_right = 0
    tr.offset_bottom = 0
    parent.add_child(tr)

static func add_ambient(parent: Control, mode: String = "petal", count: int = 24) -> void:
    var p := AmbientParticles.new()
    p.mode = mode
    p.count = count
    parent.add_child(p)
    p.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    p.mouse_filter = Control.MOUSE_FILTER_IGNORE

static func style_scroll(s: ScrollContainer) -> void:
    var vb: VScrollBar = s.get_v_scroll_bar()
    vb.custom_minimum_size = Vector2(10, 0)
    vb.add_theme_stylebox_override("scroll", _scrollbar_style(Color(0.03, 0.045, 0.06, 0.6), 4))
    vb.add_theme_stylebox_override("grabber", _scrollbar_style(C_GOLD_D, 4))
    vb.add_theme_stylebox_override("grabber_highlight", _scrollbar_style(C_GOLD, 4))
    vb.add_theme_stylebox_override("grabber_pressed", _scrollbar_style(C_GOLD_L, 4))

static func _scrollbar_style(col: Color, radius: int) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.bg_color = col
    sb.set_corner_radius_all(radius)
    sb.anti_aliasing = false
    return sb

static func divider(color: Color = C_GOLD_D, h: float = 2.0) -> ColorRect:
    var r := ColorRect.new()
    r.color = color
    r.custom_minimum_size = Vector2(0, h)
    r.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return r

static func spacer(h: float = 12.0, w: float = 0.0) -> Control:
    var c := Control.new()
    c.custom_minimum_size = Vector2(w, h)
    c.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return c

static func hbox(sep: int = 10) -> HBoxContainer:
    var h := HBoxContainer.new()
    h.add_theme_constant_override("separation", sep)
    return h

static func vbox(sep: int = 8) -> VBoxContainer:
    var v := VBoxContainer.new()
    v.add_theme_constant_override("separation", sep)
    return v

static func margin(ml: int = 0, mt: int = 0, mr: int = 0, mb: int = 0) -> MarginContainer:
    var m := MarginContainer.new()
    m.add_theme_constant_override("margin_left", ml)
    m.add_theme_constant_override("margin_top", mt)
    m.add_theme_constant_override("margin_right", mr)
    m.add_theme_constant_override("margin_bottom", mb)
    return m

static func full_rect(c: Control) -> void:
    c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

static func center(c: Control) -> CenterContainer:
    var cc := CenterContainer.new()
    cc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    cc.add_child(c)
    return cc

static func dim_layer(parent: Control, alpha: float = 0.72) -> ColorRect:
    var d := ColorRect.new()
    d.color = Color(0.01, 0.015, 0.025, alpha)
    d.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    d.mouse_filter = Control.MOUSE_FILTER_STOP
    parent.add_child(d)
    return d

static func rarity_color(r: int) -> Color:
    return Color.from_string(str(GameData.RARITY_COLORS[clampi(r, 0, 3)]), C_BONE)

static func quality_color(q: int) -> Color:
    return Color.from_string(str(GameData.QUALITY_COLORS[clampi(q, 0, 3)]), C_BONE)

static func type_color(t: String) -> Color:
    var info: Dictionary = GameData.CARD_TYPES.get(t, {})
    return Color.from_string(str(info.get("color", "#d9d2bd")), C_BONE)

static func stat_chip(icon_name: String, text: String, color: Color = C_BONE, icon_px: float = 26.0, font_size: int = 22) -> HBoxContainer:
    var h := hbox(6)
    h.mouse_filter = Control.MOUSE_FILTER_IGNORE
    h.add_child(ui_icon(icon_name, icon_px))
    h.add_child(label(text, font_size, color))
    return h

static func wrap_label_width(l: Label, w: float) -> Label:
    l.custom_minimum_size.x = w
    l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    return l