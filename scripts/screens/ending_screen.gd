extends Control

var app: Control
var screen_params: Dictionary = {}
const BG := "res://assets/art/backgrounds/battle_cliff.png"

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    GameState.mark_ending_seen()
    UIStyle.add_bg(self, BG, 0.68)
    UIStyle.add_side_gradient(self, true, 0.55, 0.5)
    UIStyle.add_ambient(self, "petal", 30)
    _build()

func _build() -> void:
    var top := UIStyle.label("终 幕  ·  血 月 落 尽", 22, UIStyle.C_GOLD, null, HORIZONTAL_ALIGNMENT_CENTER)
    top.position = Vector2(440, 26)
    top.size = Vector2(400, 30)
    add_child(top)
    var title := UIStyle.brush("一梦江湖", 108, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER)
    title.position = Vector2(390, 48)
    title.size = Vector2(500, 128)
    add_child(title)
    var div := UIStyle.divider(UIStyle.C_GOLD_D, 2)
    div.position = Vector2(480, 184)
    div.size = Vector2(320, 2)
    add_child(div)
    var v := VBoxContainer.new()
    v.position = Vector2(176, 200)
    v.size = Vector2(928, 314)
    v.add_theme_constant_override("separation", 8)
    add_child(v)
    for p in GameData.ENDING_PARAGRAPHS:
        var l := UIStyle.label(str(p), 23, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, true, true)
        l.custom_minimum_size.x = 900
        l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
        v.add_child(l)
    var hero: Dictionary = GameState.get_hero()
    var realm: Dictionary = GameState.get_realm()
    var st := GameState.get_stats()
    var summary := "%s  ·  %s  ·  %s  ·  六道悬赏皆破  ·  胜场 %d" % [GameState.get_player_name(), str(hero.get("name", "")), str(realm.get("name", "凡尘")), int(st.get("wins", 0))]
    var sum_l := UIStyle.label(summary, 20, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    sum_l.position = Vector2(210, 540)
    sum_l.size = Vector2(860, 30)
    add_child(sum_l)
    var cr := UIStyle.label("《一个武侠梦》  ·  原创像素武侠卡牌  ·  Godot 4  ·  GDScript", 17, Color(0.66, 0.66, 0.58, 0.75), null, HORIZONTAL_ALIGNMENT_CENTER)
    cr.position = Vector2(290, 684)
    cr.size = Vector2(600, 24)
    add_child(cr)
    var stay := UIStyle.label("「 武侠梦未醒，你的江湖，才刚刚开始。 」", 21, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    stay.position = Vector2(370, 584)
    stay.size = Vector2(540, 30)
    add_child(stay)
    var back := UIStyle.button("回 到 落 雁 镇", "primary", 25, 280)
    back.position = Vector2(500, 616)
    back.size = Vector2(280, 52)
    back.pressed.connect(func(): app.show_screen("hub"))
    add_child(back)

func on_escape() -> void:
    app.show_screen("hub")