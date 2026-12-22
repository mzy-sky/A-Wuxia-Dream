extends Control

var app: Control
var screen_params: Dictionary = {}
const BG := "res://assets/art/backgrounds/online.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    UIStyle.add_bg(self, BG, 0.34)
    UIStyle.add_side_gradient(self, true, 0.58, 0.5)
    UIStyle.add_ambient(self, "dust", 24)
    _build()

func _build() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.86)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 96)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 96)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(bl)
    var back := UIStyle.button("返回落雁镇", "ghost", 20, 138)
    back.position = Vector2(22, 24)
    back.size = Vector2(138, 44)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)
    var title := UIStyle.brush("网络联机大厅", 58, UIStyle.C_GOLD_L)
    title.position = Vector2(176, 4)
    title.size = Vector2(420, 66)
    add_child(title)
    var sub := UIStyle.label("云海驿站 · 跨域江湖 · 此门尚未开启", 19, UIStyle.C_MIST)
    sub.position = Vector2(182, 68)
    sub.size = Vector2(520, 24)
    add_child(sub)

    var p := UIStyle.panel(28, Color(0.035, 0.05, 0.068, 0.95), Color(0.55, 0.43, 0.24, 0.9), 2)
    p.position = Vector2(200, 114)
    p.size = Vector2(880, 544)
    add_child(p)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    var kicker := UIStyle.label("未 开 放  ·  暂 未 开 发", 21, UIStyle.C_CINNABAR_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(kicker)
    var big := UIStyle.brush("云海驿站 · 封印中", 62, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER)
    big.custom_minimum_size.y = 76
    v.add_child(big)
    var d := UIStyle.divider(UIStyle.C_GOLD_D, 2)
    d.custom_minimum_size.x = 300
    d.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    v.add_child(d)
    var lead := UIStyle.label("此路尚未开通。", 27, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(lead)
    var body := UIStyle.label("「网络联机大厅」的跨域网关、账号体系与天梯服务仍在规划中，当前版本不提供任何跨网络匹配与联机功能。请勿在此页面寻找对局。", 21, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    body.custom_minimum_size.x = 780
    v.add_child(body)
    var cards := HBoxContainer.new()
    cards.add_theme_constant_override("separation", 12)
    cards.alignment = BoxContainer.ALIGNMENT_CENTER
    v.add_child(cards)
    var feats := [["online", "跨域匹配", "与远方侠客论剑"], ["meditate", "天梯段位", "以武名，列群雄"], ["sword", "宗门争霸", "聚同门，争山河"], ["lantern", "江湖名帖", "一键分享战报"]]
    for f in feats:
        var cp := UIStyle.panel(12, Color(0.03, 0.045, 0.06, 0.82), Color(0.33, 0.31, 0.25, 0.6), 1, false)
        cp.custom_minimum_size = Vector2(184, 150)
        var cv := UIStyle.vbox(3)
        cv.alignment = BoxContainer.ALIGNMENT_CENTER
        cp.add_child(cv)
        var ic := UIStyle.ui_icon(str(f[0]), 44, Color(0.62, 0.58, 0.47, 0.7))
        ic.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
        cv.add_child(ic)
        cv.add_child(UIStyle.label(str(f[1]), 25, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER))
        cv.add_child(UIStyle.label(str(f[2]), 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER))
        cv.add_child(UIStyle.ui_icon("lock", 22, UIStyle.C_DIM))
        cards.add_child(cp)
    var sep := UIStyle.divider(Color(0.38, 0.34, 0.26, 0.45), 1)
    v.add_child(sep)
    var avail := UIStyle.label("当前可玩：AI 悬赏论剑（六位强敌）  ·  同袍论剑（局域网双人对战）", 21, UIStyle.C_JADE_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(avail)
    var row := UIStyle.hbox(12)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    var to_lan := UIStyle.button("去同袍论剑（局域网）", "primary", 23, 300)
    to_lan.pressed.connect(func(): app.show_screen("lan"))
    row.add_child(to_lan)
    var to_hub := UIStyle.button("回到落雁镇", "ghost", 22, 180)
    to_hub.pressed.connect(func(): app.show_screen("hub"))
    row.add_child(to_hub)
    v.add_child(row)

    var seal := PanelContainer.new()
    var sb := StyleBoxFlat.new()
    sb.bg_color = Color(0.52, 0.12, 0.1, 0.92)
    sb.border_color = UIStyle.C_GOLD_D
    sb.set_border_width_all(2)
    sb.content_margin_left = 10
    sb.content_margin_right = 10
    sb.content_margin_top = 2
    sb.content_margin_bottom = 2
    sb.anti_aliasing = false
    seal.add_theme_stylebox_override("panel", sb)
    seal.position = Vector2(1000, 182)
    seal.size = Vector2(76, 76)
    seal.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var sl := UIStyle.brush("未\n开", 30, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, false)
    sl.add_theme_constant_override("line_spacing", -2)
    seal.add_child(sl)
    add_child(seal)

    var note := UIStyle.label("“有些江湖，要等梦再深一些，才走得过去。”", 19, Color(0.68, 0.68, 0.61, 0.75), null, HORIZONTAL_ALIGNMENT_CENTER)
    note.position = Vector2(340, 672)
    note.size = Vector2(600, 26)
    add_child(note)

func on_escape() -> void:
    app.show_screen("hub")