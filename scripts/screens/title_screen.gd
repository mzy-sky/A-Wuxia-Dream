extends Control

var app: Control
var screen_params: Dictionary = {}

const BG := "res://assets/art/backgrounds/title.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    UIStyle.add_bg(self, BG, 0.12)
    UIStyle.add_side_gradient(self, true, 0.92, 0.64)
    var bottom_grad := ColorRect.new()
    bottom_grad.color = Color(0.015, 0.022, 0.034, 0.45)
    bottom_grad.anchor_top = 1.0
    bottom_grad.anchor_bottom = 1.0
    bottom_grad.anchor_left = 0.0
    bottom_grad.anchor_right = 1.0
    bottom_grad.offset_top = -150
    bottom_grad.offset_bottom = 0
    bottom_grad.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bottom_grad)
    UIStyle.add_ambient(self, "petal", 26)
    _build()

func _build() -> void:
    var has_profile := GameState.has_profile()
    var left := VBoxContainer.new()
    left.add_theme_constant_override("separation", 4)
    left.position = Vector2(70, 36)
    left.size = Vector2(720, 640)
    left.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(left)

    var kicker := HBoxContainer.new()
    kicker.add_theme_constant_override("separation", 12)
    kicker.mouse_filter = Control.MOUSE_FILTER_IGNORE
    kicker.add_child(UIStyle.divider(UIStyle.C_GOLD, 2))
    var kicker_line := UIStyle.divider(UIStyle.C_GOLD, 2)
    kicker_line.custom_minimum_size = Vector2(44, 2)
    kicker.add_child(kicker_line)
    kicker.add_child(UIStyle.label("WUXIA  ·  PIXEL  CARD  SAGA", 20, UIStyle.C_GOLD_L))
    left.add_child(kicker)
    left.add_child(UIStyle.spacer(2))

    var title := UIStyle.brush("一个武侠梦", 130, UIStyle.C_GOLD_L)
    title.custom_minimum_size = Vector2(0, 148)
    title.add_theme_constant_override("outline_size", 2)
    title.add_theme_color_override("font_outline_color", Color(0.10, 0.06, 0.03, 0.75))
    left.add_child(title)

    var sub_row := HBoxContainer.new()
    sub_row.add_theme_constant_override("separation", 16)
    sub_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
    sub_row.add_child(UIStyle.label("一 纸 江 湖  ·  半 盏 浮 生", 27, UIStyle.C_PARCH))
    var seal := _make_seal()
    sub_row.add_child(seal)
    left.add_child(sub_row)
    left.add_child(UIStyle.spacer(2))
    left.add_child(UIStyle.label("剑、丹、符，不过一场不愿醒的梦。", 24, UIStyle.C_MIST))
    left.add_child(UIStyle.spacer(5))

    if has_profile:
        var s := GameState.get_save_summary()
        var save_panel := UIStyle.panel(8, Color(0.04, 0.06, 0.08, 0.72), Color(0.63, 0.51, 0.29, 0.75), 1, false)
        save_panel.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
        var sr := UIStyle.hbox(12)
        sr.add_child(UIStyle.ui_icon("lantern", 24))
        sr.add_child(UIStyle.label("旧梦 · %s · %s · %s · 已破悬赏 %d/6" % [str(s.get("hero_name", "")), str(s.get("hero_title", "")), str(s.get("realm", "凡尘")), int(s.get("defeated", 0))], 22, UIStyle.C_GOLD_L))
        save_panel.add_child(sr)
        left.add_child(save_panel)
        left.add_child(UIStyle.spacer(5))
    else:
        left.add_child(UIStyle.spacer(14))

    var menu := VBoxContainer.new()
    menu.add_theme_constant_override("separation", 6)
    menu.custom_minimum_size.x = 372
    menu.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
    menu.mouse_filter = Control.MOUSE_FILTER_PASS
    left.add_child(menu)

    if has_profile:
        var cont := UIStyle.button("续写前缘", "primary", 24, 372)
        cont.pressed.connect(func(): app.show_screen("hub"))
        menu.add_child(cont)
        var re := UIStyle.button("另起一梦", "secondary", 21, 372)
        re.pressed.connect(_on_new_game)
        menu.add_child(re)
    else:
        var start := UIStyle.button("踏入江湖", "primary", 24, 372)
        start.pressed.connect(func(): app.show_screen("hero_select", {"new_game": true}))
        menu.add_child(start)
    var guide := UIStyle.button("江湖指引", "ghost", 21, 372)
    guide.pressed.connect(func(): app.open_help("general"))
    menu.add_child(guide)
    var settings := UIStyle.button("设 置", "ghost", 21, 372)
    settings.pressed.connect(func(): app.open_settings())
    menu.add_child(settings)
    var quit_btn := UIStyle.button("归 隐", "ghost", 21, 372)
    quit_btn.pressed.connect(_on_quit)
    menu.add_child(quit_btn)

    # 右上角题签
    var ver_panel := UIStyle.panel(9, Color(0.025, 0.038, 0.055, 0.68), Color(0.55, 0.45, 0.28, 0.55), 1, false)
    ver_panel.position = Vector2(858, 24)
    ver_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var vr := UIStyle.hbox(8)
    vr.add_child(UIStyle.label("原创像素武侠  ·  单机 / 局域网", 18, UIStyle.C_BONE))
    ver_panel.add_child(vr)
    add_child(ver_panel)

    var foot := UIStyle.label("WUXIA DREAM   ·   v1.1.0   ·   MADE WITH GODOT 4", 16, Color(0.62, 0.64, 0.59, 0.75))
    foot.position = Vector2(780, 684)
    foot.size = Vector2(468, 24)
    foot.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    add_child(foot)

    var quote := UIStyle.label("「 梦里不知身是客，一晌贪欢。 」", 20, Color(0.76, 0.74, 0.65, 0.72))
    quote.position = Vector2(780, 646)
    quote.size = Vector2(468, 28)
    quote.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    add_child(quote)

func _make_seal() -> Control:
    var p := PanelContainer.new()
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.53, 0.12, 0.10, 0.94)
    sb.border_color = UIStyle.C_GOLD_D
    sb.set_border_width_all(2)
    sb.content_margin_left = 8
    sb.content_margin_right = 8
    sb.content_margin_top = 1
    sb.content_margin_bottom = 1
    sb.anti_aliasing = false
    p.add_theme_stylebox_override("panel", sb)
    p.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var l := UIStyle.brush("入梦", 30, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, false)
    p.add_child(l)
    return p

func _on_new_game() -> void:
    var s := GameState.get_save_summary()
    app.confirm("另起一梦", "此去将覆盖当前「%s · %s」的江湖存档（设置与已读指引会保留）。当真要重开吗？" % [str(s.get("hero_name", "")), str(s.get("hero_title", ""))], "重开江湖", func(): app.show_screen("hero_select", {"new_game": true}), "再想想", true)

func _on_quit() -> void:
    app.confirm("就此归隐？", "江湖未远，梦犹未竟。确定要离开这场武侠梦吗？", "归隐", Callable(app, "quit_game"), "再留片刻", true)

func on_escape() -> void:
    _on_quit()