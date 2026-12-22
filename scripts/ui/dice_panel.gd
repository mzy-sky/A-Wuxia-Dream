extends PanelContainer
## 人机对战前：掷骰定先手（点数大者先手；平手重掷）。
## 用法：app.open_dice_roll(title, subtitle, func(first_side): ...)

signal decided(first_side: int, player_roll: int, enemy_roll: int)

var app: Control
var title_text: String = "掷 骰 定 先 手"
var subtitle_text: String = "点数大者先手 · 平手重掷"
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _player_roll: int = 0
var _enemy_roll: int = 0
var _decided: bool = false
var _player_cells: Array = []
var _enemy_cells: Array = []
var _player_result_l: Label
var _enemy_result_l: Label
var _result_l: Label
var _roll_btn: Button
var _hint_l: Label

func _ready() -> void:
    _rng.randomize()
    custom_minimum_size = Vector2(610, 0)
    UIStyle.style_panel(self, 28, Color(0.035, 0.05, 0.07, 0.985), UIStyle.C_GOLD_D, 2)
    var v := UIStyle.vbox(10)
    add_child(v)
    v.add_child(UIStyle.label("先 手 之 争  ·  一 骰 定 乾 坤", 18, UIStyle.C_GOLD, null, HORIZONTAL_ALIGNMENT_CENTER))
    var title := UIStyle.brush(title_text, 54, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, true)
    title.custom_minimum_size.y = 68
    v.add_child(title)
    var sub := UIStyle.label(subtitle_text, 21, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(sub)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var row := UIStyle.hbox(24)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    row.add_child(_make_side("你", true))
    var vs := UIStyle.label("VS", 30, UIStyle.C_GOLD)
    vs.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    row.add_child(vs)
    row.add_child(_make_side("对手", false))
    v.add_child(row)
    _result_l = UIStyle.label("掷骰吧——谁的点数大，谁便先出手。", 23, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    _result_l.custom_minimum_size.x = 520
    _result_l.custom_minimum_size.y = 34
    v.add_child(_result_l)
    _hint_l = UIStyle.label("先手影响首回合的攻守节奏；平手则重掷。", 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    v.add_child(_hint_l)
    var btn_row := UIStyle.hbox(8)
    btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
    _roll_btn = UIStyle.button("掷 骰", "primary", 26, 240)
    _roll_btn.pressed.connect(_on_roll_pressed)
    btn_row.add_child(_roll_btn)
    v.add_child(btn_row)

func _make_side(label_text: String, is_player: bool) -> VBoxContainer:
    var col := UIStyle.vbox(5)
    col.alignment = BoxContainer.ALIGNMENT_CENTER
    var nm := UIStyle.label(label_text, 23, UIStyle.C_GOLD_L if is_player else UIStyle.C_CINNABAR_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    col.add_child(nm)
    var die_panel := UIStyle.panel(10, Color(0.06, 0.075, 0.095, 0.96), UIStyle.C_GOLD_D, 2)
    die_panel.custom_minimum_size = Vector2(124, 124)
    var grid := GridContainer.new()
    grid.columns = 3
    grid.add_theme_constant_override("h_separation", 4)
    grid.add_theme_constant_override("v_separation", 4)
    var cells: Array = []
    for i in range(9):
        var dot := UIStyle.label("", 30, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER, false, false)
        dot.custom_minimum_size = Vector2(30, 30)
        dot.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
        grid.add_child(dot)
        cells.append(dot)
    die_panel.add_child(grid)
    col.add_child(die_panel)
    var res := UIStyle.label("？", 26, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER)
    res.custom_minimum_size.y = 30
    col.add_child(res)
    if is_player:
        _player_cells = cells
        _player_result_l = res
    else:
        _enemy_cells = cells
        _enemy_result_l = res
    return col

func _set_die(cells: Array, value: int) -> void:
    var pips := {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]}
    var show: Array = pips.get(value, [])
    for i in range(cells.size()):
        (cells[i] as Label).text = "●" if show.has(i) else ""

func _on_roll_pressed() -> void:
    if _decided:
        var out_side: int = 0 if _player_roll > _enemy_roll else 1
        if app != null and app.has_method("close_modal"):
            app.close_modal(false)
        Audio.play_sfx("seal")
        decided.emit(out_side, _player_roll, _enemy_roll)
        return
    _player_roll = _rng.randi_range(1, 6)
    _enemy_roll = _rng.randi_range(1, 6)
    _set_die(_player_cells, _player_roll)
    _set_die(_enemy_cells, _enemy_roll)
    _player_result_l.text = "%d 点" % _player_roll
    _enemy_result_l.text = "%d 点" % _enemy_roll
    Audio.play_sfx("card_draw")
    if _player_roll == _enemy_roll:
        _decided = false
        _result_l.text = "平手！重掷一骰，再定先手。"
        _result_l.add_theme_color_override("font_color", UIStyle.C_EMBER_L)
        _roll_btn.text = "再 掷 一 次"
        return
    _decided = true
    if _player_roll > _enemy_roll:
        _result_l.text = "你掷出 %d 点，胜过对手 %d 点 —— 你 先 手。" % [_player_roll, _enemy_roll]
        _result_l.add_theme_color_override("font_color", UIStyle.C_JADE_L)
    else:
        _result_l.text = "对手掷出 %d 点，胜过你的 %d 点 —— 对 手 先 手。" % [_enemy_roll, _player_roll]
        _result_l.add_theme_color_override("font_color", UIStyle.C_EMBER_L)
    _roll_btn.text = "开 始 论 剑"
    Audio.play_sfx("turn_start")
