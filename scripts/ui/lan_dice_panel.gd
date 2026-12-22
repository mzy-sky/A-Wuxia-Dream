extends PanelContainer
## v2.0.0 联机三骰定先手面板：双方各 3 枚 d6，累计点数大者先手（平手由房主在开战前整组重掷）。
## 由 BattleScreen 用 app.open_modal() 打开；数据来自 battle_started config。

signal confirmed

var app: Control
var host_name: String = "房主"
var guest_name: String = "客人"
var host_dice: Array = [1, 1, 1]
var guest_dice: Array = [1, 1, 1]
var first_side: int = 0
var local_side: int = 0
var _confirmed: bool = false

const PIP_MAP := {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]}

func _ready() -> void:
    custom_minimum_size = Vector2(640, 0)
    UIStyle.style_panel(self, 28, Color(0.035, 0.05, 0.07, 0.985), UIStyle.C_GOLD_D, 2)
    var v := UIStyle.vbox(10)
    add_child(v)
    v.add_child(UIStyle.label("同 袍 论 剑  ·  三 骰 定 先 手", 18, UIStyle.C_GOLD, null, HORIZONTAL_ALIGNMENT_CENTER))
    var title := UIStyle.brush("三 骰 定 先 手", 54, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, true)
    title.custom_minimum_size.y = 68
    v.add_child(title)
    var sub := UIStyle.label("双方各掷三次 · 累计点数大者先手 · 平手整组重掷", 21, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(sub)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var row := UIStyle.hbox(26)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    row.add_child(_make_side(0, host_name, host_dice))
    var vs := UIStyle.label("VS", 30, UIStyle.C_GOLD)
    vs.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    row.add_child(vs)
    row.add_child(_make_side(1, guest_name, guest_dice))
    v.add_child(row)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var hsum := _sum(host_dice)
    var gsum := _sum(guest_dice)
    var result_text := ""
    if hsum > gsum:
        result_text = "房主 %d : %d 客人 —— %s 先手" % [hsum, gsum, host_name]
    elif gsum > hsum:
        result_text = "房主 %d : %d 客人 —— %s 先手" % [hsum, gsum, guest_name]
    else:
        result_text = "双方 %d : %d 平手 —— 平手重掷" % [hsum, gsum]
    var result_l := UIStyle.label(result_text, 26, UIStyle.C_JADE_L, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    result_l.custom_minimum_size.x = 560
    result_l.custom_minimum_size.y = 36
    v.add_child(result_l)
    var hint_text := "你掷出 %d 点，对方 %d 点 —— %s" % [_sum(host_dice if local_side == 0 else guest_dice), _sum(guest_dice if local_side == 0 else host_dice), "你 先 手" if first_side == local_side else "对 方 先 手"]
    v.add_child(UIStyle.label(hint_text, 20, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER))
    v.add_child(UIStyle.label("先手由三骰总点数决定；装备、丹药与修炼加成都将带入此局。", 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER))
    var btn_row := UIStyle.hbox(8)
    btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
    var btn := UIStyle.button("开 始 论 剑", "primary", 26, 240)
    btn.pressed.connect(_on_confirm_pressed)
    btn_row.add_child(btn)
    v.add_child(btn_row)

func _sum(rolls: Array) -> int:
    var t := 0
    for r in rolls:
        t += int(r)
    return t

func _make_side(side: int, pname: String, rolls: Array) -> VBoxContainer:
    var col := UIStyle.vbox(5)
    col.alignment = BoxContainer.ALIGNMENT_CENTER
    var who := "房主" if side == 0 else "客人"
    var hs := "%s · %s%s" % [who, pname, "（你）" if side == local_side else ""]
    var nm := UIStyle.label(hs, 23, UIStyle.C_GOLD_L if side == 0 else UIStyle.C_JADE_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    col.add_child(nm)
    var dr := UIStyle.hbox(6)
    dr.alignment = BoxContainer.ALIGNMENT_CENTER
    for i in range(3):
        dr.add_child(_make_die(int(rolls[i]) if i < rolls.size() else 0))
    col.add_child(dr)
    col.add_child(UIStyle.label("总点 %d" % _sum(rolls), 27, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER))
    return col

func _make_die(value: int) -> PanelContainer:
    var dp := UIStyle.panel(8, Color(0.06, 0.075, 0.095, 0.96), UIStyle.C_GOLD_D, 2)
    dp.custom_minimum_size = Vector2(62, 62)
    var grid := GridContainer.new()
    grid.columns = 3
    grid.add_theme_constant_override("h_separation", 2)
    grid.add_theme_constant_override("v_separation", 2)
    var show: Array = PIP_MAP.get(value, [])
    for i in range(9):
        var dot := UIStyle.label("●" if show.has(i) else "", 17, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
        dot.custom_minimum_size = Vector2(14, 14)
        dot.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
        grid.add_child(dot)
    dp.add_child(grid)
    return dp

func _on_confirm_pressed() -> void:
    if _confirmed:
        return
    _confirmed = true
    if app != null and app.has_method("close_modal"):
        app.close_modal(false)
    Audio.play_sfx("seal")
    confirmed.emit()
