extends Control

var app: Control
var screen_params: Dictionary = {}
var reward: Dictionary = {}
var enemy_id: String = "e1"
var choices: Array = []
var selected_card: String = ""
var _choice_views: Array = []
var _confirm_btn: Button
var _done: bool = false
var _hint: Label

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    reward = screen_params.get("reward", {})
    enemy_id = str(reward.get("enemy_id", screen_params.get("enemy_id", "e1")))
    choices = screen_params.get("choices", [])
    if choices.is_empty():
        choices = ["m01", "n04", "q03"]
    var enemy: Dictionary = GameData.get_enemy(enemy_id)
    var bg := str(enemy.get("background", "res://assets/art/backgrounds/battle_temple.png"))
    UIStyle.add_bg(self, bg, 0.74)
    UIStyle.add_side_gradient(self, true, 0.7, 0.45)
    UIStyle.add_ambient(self, "ember", 16)
    _build(enemy)

func _build(enemy: Dictionary) -> void:
    var title := UIStyle.brush("论剑已胜", 66, UIStyle.C_GOLD_L)
    title.position = Vector2(64, 18)
    title.size = Vector2(360, 78)
    title.add_theme_font_override("font", UIStyle.FONT_BRUSH)
    add_child(title)
    var sub := UIStyle.label("悬赏已破  ·  %s  ·  %s" % [str(enemy.get("name", "")), str(enemy.get("title", ""))], 22, UIStyle.C_MIST)
    sub.position = Vector2(68, 92)
    sub.size = Vector2(640, 30)
    add_child(sub)
    var first_clear := bool(reward.get("first_clear", false))
    var seal := UIStyle.panel(10, Color(0.4, 0.09, 0.075, 0.9) if first_clear else Color(0.05, 0.07, 0.085, 0.9), UIStyle.C_GOLD if first_clear else UIStyle.C_GOLD_D, 2, false)
    seal.position = Vector2(1104, 30)
    seal.custom_minimum_size = Vector2(112, 50)
    var seal_l := UIStyle.brush("首 胜" if first_clear else "再 胜", 30, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, false)
    seal.add_child(seal_l)
    add_child(seal)
    if bool(reward.get("is_final_first", false)):
        var f := UIStyle.label("终章已启 · 血月将落", 22, UIStyle.C_CINNABAR_L)
        f.position = Vector2(878, 88)
        f.size = Vector2(340, 28)
        f.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
        add_child(f)

    # 所得总览
    var p := UIStyle.panel(14, Color(0.03, 0.045, 0.062, 0.93), Color(0.49, 0.4, 0.25, 0.9), 2)
    p.position = Vector2(64, 128)
    p.size = Vector2(1152, 124)
    add_child(p)
    var h := UIStyle.hbox(18)
    p.add_child(h)
    var face := UIStyle.icon(str(enemy.get("face", "")), 96)
    face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    face.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    face.custom_minimum_size = Vector2(96, 96)
    h.add_child(face)
    var xv := UIStyle.vbox(2)
    xv.custom_minimum_size.x = 220
    xv.add_child(UIStyle.label("此 战 所 得", 18, UIStyle.C_GOLD))
    xv.add_child(UIStyle.label("修为  +%d" % int(reward.get("xp", 0)), 32, UIStyle.C_GOLD_L))
    xv.add_child(UIStyle.label("机缘 +%d  ·  银两 +%d" % [int(reward.get("fate_gain", 0)), int(reward.get("coins_gain", 0))], 17, UIStyle.C_JADE_L))
    h.add_child(xv)
    var div := ColorRect.new()
    div.color = Color(0.42, 0.36, 0.24, 0.5)
    div.custom_minimum_size = Vector2(1, 86)
    h.add_child(div)
    var iv := UIStyle.vbox(5)
    iv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var drops: Dictionary = reward.get("ingredients", {})
    var ing_title := "药 材 入 囊" if not first_clear else "药 材 入 囊  ·  含 首 胜 额 外"
    iv.add_child(UIStyle.label(ing_title, 18, UIStyle.C_GOLD))
    var flow := HFlowContainer.new()
    flow.add_theme_constant_override("h_separation", 8)
    flow.add_theme_constant_override("v_separation", 4)
    for iid in drops:
        var chip := UIStyle.panel(4, Color(0.035, 0.05, 0.065, 0.75), Color(0.34, 0.31, 0.24, 0.55), 1, false)
        var ch := UIStyle.hbox(4)
        ch.add_child(UIStyle.icon(str(GameData.get_ingredient(str(iid)).get("art", "")), 30))
        ch.add_child(UIStyle.label("%s ×%d" % [str(GameData.get_ingredient(str(iid)).get("name", iid)), int(drops[iid])], 20, UIStyle.C_PARCH))
        chip.add_child(ch)
        flow.add_child(chip)
    if drops.is_empty():
        iv.add_child(UIStyle.label("这一战未得药材。", 19, UIStyle.C_DIM))
    else:
        iv.add_child(flow)
    h.add_child(iv)

    # 选牌
    var ch_title := UIStyle.label("择一式，收入牌谱", 29, UIStyle.C_GOLD_L)
    ch_title.position = Vector2(64, 264)
    ch_title.size = Vector2(320, 36)
    add_child(ch_title)
    var ch_sub := UIStyle.label("三选一 · 新牌会加入你的牌组 · 也可以跳过", 19, UIStyle.C_MIST)
    ch_sub.position = Vector2(326, 270)
    ch_sub.size = Vector2(520, 28)
    add_child(ch_sub)
    var card_row := HBoxContainer.new()
    card_row.add_theme_constant_override("separation", 30)
    card_row.position = Vector2(364, 304)
    card_row.size = Vector2(552, 240)
    add_child(card_row)
    for i in range(choices.size()):
        var cid := str(choices[i])
        var cv := CardView.new()
        cv.setup("choice_%d" % i, cid, true)
        cv.clicked.connect(_on_card_clicked)
        cv.hovered.connect(_on_card_hovered)
        cv.unhovered.connect(_on_card_unhovered)
        _choice_views.append(cv)
        card_row.add_child(cv)
    _hint = UIStyle.label("尚未择牌", 20, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    _hint.position = Vector2(364, 554)
    _hint.size = Vector2(552, 28)
    add_child(_hint)

    var btn_row := HBoxContainer.new()
    btn_row.add_theme_constant_override("separation", 12)
    btn_row.position = Vector2(364, 598)
    btn_row.size = Vector2(552, 50)
    btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
    add_child(btn_row)
    var skip := UIStyle.button("跳 过 选 牌", "ghost", 22, 190)
    skip.pressed.connect(func(): _finish(false))
    btn_row.add_child(skip)
    _confirm_btn = UIStyle.button("收 入 牌 组", "primary", 24, 280)
    _confirm_btn.disabled = true
    _confirm_btn.add_theme_color_override("font_color", UIStyle.C_PARCH)
    _confirm_btn.pressed.connect(func(): _finish(true))
    btn_row.add_child(_confirm_btn)
    var extra_parts: Array = []
    var mg: Dictionary = reward.get("minerals_gain", {}) if reward.get("minerals_gain", {}) is Dictionary else {}
    for mid in mg:
        extra_parts.append("%s×%d" % [str(ExpansionData.get_mineral(str(mid)).get("name", mid)), int(mg[mid])])
    var eqt: Variant = reward.get("equipment", {})
    if eqt is Dictionary and not (eqt as Dictionary).is_empty():
        extra_parts.append("%s（%s）" % [str(ExpansionData.get_equipment(str(eqt.get("id", ""))).get("name", "")), str(GameData.QUALITY_NAMES[clampi(int(eqt.get("quality", 0)), 0, 3)])])
    for hl in (reward.get("helper_lines", []) if reward.get("helper_lines", []) is Array else []):
        extra_parts.append(str(hl))
    var tip_text := "胜后选牌不消耗药材；牌组可在落雁镇「查看牌组」中翻阅。"
    if extra_parts.size() > 0:
        tip_text = "额外所得：" + " · ".join(PackedStringArray(extra_parts))
    var tip := UIStyle.label(tip_text, 17, Color(0.78, 0.76, 0.66, 0.82), null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    tip.position = Vector2(220, 660)
    tip.size = Vector2(840, 44)
    add_child(tip)

func _on_card_hovered(uid: String) -> void:
    for cv in _choice_views:
        if cv.uid == uid and not cv.selected:
            cv.position.y = -4

func _on_card_unhovered(uid: String) -> void:
    for cv in _choice_views:
        if cv.uid == uid:
            cv.position.y = 0

func _on_card_clicked(uid: String, _double: bool) -> void:
    if _done:
        return
    var idx := int(uid.replace("choice_", ""))
    if idx < 0 or idx >= choices.size():
        return
    selected_card = str(choices[idx])
    for i in range(_choice_views.size()):
        var cv: CardView = _choice_views[i]
        var is_sel := i == idx
        cv.set_selected(is_sel)
        cv.position.y = -10 if is_sel else 0
    _confirm_btn.disabled = false
    _confirm_btn.text = "收 入 牌 组  ·  %s" % str(GameData.get_card(selected_card).get("name", ""))
    _hint.text = "已择「%s」· 点击「收入牌组」收入囊中" % str(GameData.get_card(selected_card).get("name", ""))
    _hint.add_theme_color_override("font_color", UIStyle.C_GOLD_L)
    Audio.play_sfx("seal")

func _finish(with_card: bool) -> void:
    if _done:
        return
    _done = true
    if with_card and selected_card != "":
        GameState.claim_card_reward(selected_card)
        Audio.play_sfx("seal")
    if bool(reward.get("is_final_first", false)):
        app.show_screen("ending", {"first": true})
    else:
        app.show_screen("hub")

func on_escape() -> void:
    if _done:
        return
    app.confirm("离开悬赏结算？", "尚未择牌。离开将视为跳过本次选牌并回到落雁镇。", "跳过并离开", func(): _finish(false), "再想想")