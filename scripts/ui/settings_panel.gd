extends PanelContainer
signal closed

var _rows: Array = []

func _ready() -> void:
    custom_minimum_size = Vector2(680, 0)
    UIStyle.style_panel(self, 30, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    var v := UIStyle.vbox(12)
    add_child(v)
    var head := UIStyle.hbox(12)
    head.add_child(UIStyle.brush("设 置", 50, UIStyle.C_GOLD_L))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(sp)
    head.add_child(UIStyle.ui_icon("gear", 32, UIStyle.C_GOLD))
    v.add_child(head)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    v.add_child(UIStyle.spacer(2))

    v.add_child(_stepper_row("音乐音量", "music", 0.05, 0.65))
    v.add_child(_stepper_row("音效音量", "sfx", 0.05, 0.8))
    v.add_child(_toggle_row("全屏显示", "切换无边框全屏模式（Alt+Enter 亦可）", "fullscreen"))
    v.add_child(_toggle_row("战斗震屏", "受到重击时画面轻微震动", "screen_shake"))
    v.add_child(UIStyle.spacer(2))
    v.add_child(UIStyle.divider(Color(0.34, 0.32, 0.25, 0.6), 1))
    var tips := UIStyle.panel(12, Color(0.03, 0.045, 0.06, 0.75), Color(0.34, 0.32, 0.25, 0.55), 1, false)
    var tv := UIStyle.vbox(4)
    tv.add_child(UIStyle.label("快捷操作", 20, UIStyle.C_GOLD_L))
    tv.add_child(UIStyle.label("鼠标左键：选牌 / 确认目标    ·    双击卡牌：快速出牌", 19, UIStyle.C_BONE))
    tv.add_child(UIStyle.label("鼠标右键：取消选牌    ·    空格：结束回合    ·    Esc：返回 / 关闭", 19, UIStyle.C_BONE))
    tips.add_child(tv)
    v.add_child(tips)
    v.add_child(UIStyle.spacer(4))
    var foot := UIStyle.hbox(10)
    foot.alignment = BoxContainer.ALIGNMENT_END
    var note := UIStyle.label("设置即时生效并自动保存", 18, UIStyle.C_DIM)
    note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    foot.add_child(note)
    var done := UIStyle.button("完 成", "primary", 23, 150)
    done.pressed.connect(func(): closed.emit())
    foot.add_child(done)
    v.add_child(foot)

func _volume_text(v: float) -> String:
    return "%d%%" % int(round(v * 100.0))

func _stepper_row(title: String, key: String, step: float, fallback: float) -> HBoxContainer:
    var h := UIStyle.hbox(10)
    var val := clampf(float(GameState.get_setting(key, fallback)), 0.0, 1.0)
    var name_l := UIStyle.label(title, 24, UIStyle.C_PARCH)
    name_l.custom_minimum_size.x = 200
    h.add_child(name_l)
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(sp)
    var minus := UIStyle.button("－", "secondary", 21, 48)
    var value_l := UIStyle.label(_volume_text(val), 24, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    value_l.custom_minimum_size.x = 76
    var plus := UIStyle.button("＋", "secondary", 21, 48)
    minus.pressed.connect(func():
        val = clampf(snappedf(val - step, 0.01), 0.0, 1.0)
        GameState.set_setting(key, val)
        value_l.text = _volume_text(val)
    )
    plus.pressed.connect(func():
        val = clampf(snappedf(val + step, 0.01), 0.0, 1.0)
        GameState.set_setting(key, val)
        value_l.text = _volume_text(val)
    )
    h.add_child(minus)
    h.add_child(value_l)
    h.add_child(plus)
    return h

func _toggle_row(title: String, desc: String, key: String) -> HBoxContainer:
    var h := UIStyle.hbox(10)
    var tv := UIStyle.vbox(1)
    tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    tv.add_child(UIStyle.label(title, 24, UIStyle.C_PARCH))
    tv.add_child(UIStyle.label(desc, 18, UIStyle.C_DIM))
    h.add_child(tv)
    var is_on := bool(GameState.get_setting(key, false))
    var btn := UIStyle.button("已开启" if is_on else "已关闭", "jade" if is_on else "secondary", 21, 110)
    btn.pressed.connect(func():
        is_on = not is_on
        GameState.set_setting(key, is_on)
        btn.text = "已开启" if is_on else "已关闭"
        btn.add_theme_color_override("font_color", UIStyle.C_PARCH)
        if key == "fullscreen":
            GameState.apply_display_settings()
        Audio.play_sfx("ui_click")
    )
    h.add_child(btn)
    return h

func _unhandled_input(event: InputEvent) -> void:
    if event.is_action_pressed("ui_cancel"):
        closed.emit()
        get_viewport().set_input_as_handled()
