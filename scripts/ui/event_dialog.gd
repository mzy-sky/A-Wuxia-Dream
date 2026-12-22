extends PanelContainer
## v1.1 随机事件对话框（galgame 式）。
## 半透明幕布由 app.open_modal() 提供；本面板含 NPC 肖像 / 名号、逐段对话、选项、
## 事件等级星、继续 / 关闭。由 scripts/autoload/events.gd 创建并填好 event_data / choices / on_choice。
## 测试 / QA 辅助：debug_phase() / debug_advance() / debug_skip_dialogue() / debug_choose(i) /
## debug_continue_outcome()。

signal closed
signal choice_made(index: int, choice: Dictionary)

const CONTEXT_LABELS: Dictionary = {
    "hall": "落雁镇 · 江湖偶遇",
    "battle": "战中 · 意外来客",
    "trial": "秘境 · 试炼奇遇",
    "alchemy": "丹房 · 炉边小记"
}
const TYPE_LABELS: Dictionary = {
    "duel": "江湖战书",
    "help": "仗义求助",
    "beggar": "街头乞者",
    "story": "江湖见闻",
    "helper": "仗义援手",
    "scam": "包藏祸心",
    "ally": "敌方援手",
    "trial": "试炼奇遇",
    "alchemy": "丹房小记"
}

const PHASE_DIALOGUE: int = 0
const PHASE_CHOICES: int = 1
const PHASE_OUTCOME: int = 2
const PHASE_DONE: int = 3

## 由 Events 在 add_child 之前填入：
var event_data: Dictionary = {}
var choices: Array = []
var on_choice: Callable = Callable()
var allow_close: bool = true
var player_name: String = "少侠"

var _phase: int = PHASE_DIALOGUE
var _line_index: int = 0
var _outcome_lines: Array = []
var _closed_emitted: bool = false
var _busy: bool = false

var _portrait_rect: TextureRect
var _npc_name_l: Label
var _npc_title_l: Label
var _speaker_l: Label
var _text_l: Label
var _progress_l: Label
var _hint_l: Label
var _next_btn: Button
var _choice_prompt_l: Label
var _choice_box: VBoxContainer
var _close_btn: Button


func _ready() -> void:
    custom_minimum_size = Vector2(1070, 616)
    UIStyle.style_panel(self, 22, Color(0.034, 0.049, 0.068, 0.985), UIStyle.C_GOLD_D, 2)
    _build()
    _render_line()


func _build() -> void:
    var root_v := UIStyle.vbox(8)
    add_child(root_v)
    # ---------- 顶栏：类型 / 标题 / 等级星 / 关闭 ----------
    var head := UIStyle.hbox(12)
    root_v.add_child(head)
    var hleft := UIStyle.vbox(0)
    hleft.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    head.add_child(hleft)
    var ctx := str(event_data.get("context", ""))
    var typ := str(event_data.get("type", ""))
    var kick := "%s  ·  %s" % [str(CONTEXT_LABELS.get(ctx, ctx)), str(TYPE_LABELS.get(typ, typ))]
    hleft.add_child(UIStyle.label(kick, 17, UIStyle.C_GOLD))
    var title_l := UIStyle.brush(str(event_data.get("title", "江湖偶遇")), 42, UIStyle.C_GOLD_L)
    title_l.custom_minimum_size.y = 48
    hleft.add_child(title_l)
    head.add_child(_build_stars(int(event_data.get("level", 1))))
    _close_btn = UIStyle.button("离 开", "ghost", 18, 84)
    _close_btn.pressed.connect(_on_close_pressed)
    head.add_child(_close_btn)
    root_v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    # ---------- 主体：左肖像 + 右对话 ----------
    var body := UIStyle.hbox(20)
    body.size_flags_vertical = Control.SIZE_EXPAND_FILL
    root_v.add_child(body)
    var left := UIStyle.vbox(4)
    left.custom_minimum_size.x = 252
    body.add_child(left)
    var pp := UIStyle.panel(5, Color(0.02, 0.03, 0.045, 0.92), Color(0.48, 0.4, 0.26, 0.55), 1, false)
    pp.custom_minimum_size = Vector2(252, 332)
    left.add_child(pp)
    _portrait_rect = TextureRect.new()
    _portrait_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    _portrait_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    _portrait_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
    pp.add_child(_portrait_rect)
    _npc_name_l = UIStyle.brush("", 32, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_CENTER, true)
    _npc_name_l.custom_minimum_size.y = 40
    left.add_child(_npc_name_l)
    _npc_title_l = UIStyle.label("", 16, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    _npc_title_l.custom_minimum_size.x = 252
    left.add_child(_npc_title_l)
    var right := UIStyle.vbox(6)
    right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    body.add_child(right)
    _speaker_l = UIStyle.label("", 20, UIStyle.C_GOLD_L)
    _speaker_l.custom_minimum_size.y = 28
    right.add_child(_speaker_l)
    var text_panel := UIStyle.panel(16, Color(0.048, 0.068, 0.088, 0.86), Color(0.52, 0.45, 0.3, 0.42), 1, false)
    text_panel.size_flags_vertical = Control.SIZE_EXPAND_FILL
    text_panel.custom_minimum_size = Vector2(0, 152)
    right.add_child(text_panel)
    _text_l = UIStyle.label("", 25, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _text_l.size_flags_vertical = Control.SIZE_EXPAND_FILL
    _text_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _text_l.vertical_alignment = VERTICAL_ALIGNMENT_TOP
    _text_l.add_theme_constant_override("line_spacing", 8)
    text_panel.add_child(_text_l)
    _choice_prompt_l = UIStyle.label("—— 你 的 选 择 ——", 17, UIStyle.C_GOLD, null, HORIZONTAL_ALIGNMENT_CENTER)
    _choice_prompt_l.visible = false
    right.add_child(_choice_prompt_l)
    _choice_box = UIStyle.vbox(4)
    _choice_box.visible = false
    right.add_child(_choice_box)
    _next_btn = UIStyle.button("继 续 →", "primary", 22, 180)
    _next_btn.size_flags_horizontal = Control.SIZE_SHRINK_END
    _next_btn.pressed.connect(_on_next_pressed)
    right.add_child(_next_btn)
    # ---------- 底栏：进度 + 提示 ----------
    var foot := UIStyle.hbox(8)
    root_v.add_child(foot)
    _progress_l = UIStyle.label("", 16, UIStyle.C_DIM)
    _progress_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    foot.add_child(_progress_l)
    _hint_l = UIStyle.label("", 16, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_RIGHT)
    foot.add_child(_hint_l)
    _setup_portrait()


func _build_stars(level: int) -> HBoxContainer:
    var row := UIStyle.hbox(2)
    row.alignment = BoxContainer.ALIGNMENT_END
    var tag := UIStyle.label("事件等级", 15, UIStyle.C_DIM)
    row.add_child(tag)
    var lv: int = clampi(level, 1, 5)
    for i in range(5):
        row.add_child(UIStyle.ui_icon("star_on" if i < lv else "star_off", 24))
    return row


func _setup_portrait() -> void:
    var npc: Dictionary = event_data.get("npc", {}) if event_data.get("npc", {}) is Dictionary else {}
    _npc_name_l.text = str(npc.get("name", "江湖过客"))
    _npc_title_l.text = str(npc.get("title", ""))
    var tex: Texture2D = null
    for key in ["portrait", "portrait_fallback"]:
        var p := str(npc.get(key, ""))
        if p != "" and ResourceLoader.exists(p):
            tex = load(p) as Texture2D
            if tex != null:
                break
    _portrait_rect.texture = tex
    if tex == null:
        var ph := UIStyle.brush("侠", 120, Color(0.3, 0.28, 0.22, 0.7), HORIZONTAL_ALIGNMENT_CENTER, false)
        ph.size_flags_vertical = Control.SIZE_EXPAND_FILL
        _portrait_rect.add_child(ph)


func _speaker_name(who: String) -> String:
    if who == "narrator":
        return "旁 白"
    if who == "you":
        var pn := player_name.strip_edges()
        return ("%s（你）" % pn) if pn != "" else "你"
    var npc: Dictionary = event_data.get("npc", {}) if event_data.get("npc", {}) is Dictionary else {}
    return str(npc.get("name", ""))


func _render_line() -> void:
    var dlg: Array = event_data.get("dialogue", []) if event_data.get("dialogue", []) is Array else []
    if dlg.is_empty():
        _enter_choices()
        return
    _line_index = clampi(_line_index, 0, dlg.size() - 1)
    var line: Variant = dlg[_line_index]
    var who := "npc"
    var text := ""
    if line is Dictionary:
        who = str((line as Dictionary).get("who", "npc"))
        text = str((line as Dictionary).get("text", ""))
    elif line is String:
        text = str(line)
        who = "narrator"
    _speaker_l.text = _speaker_name(who)
    _text_l.text = text
    _progress_l.text = "第 %d / %d 段" % [_line_index + 1, dlg.size()]
    _next_btn.text = "继 续 →" if _line_index < dlg.size() - 1 else "作 出 选 择 →"
    _next_btn.visible = true
    _choice_box.visible = false
    _choice_prompt_l.visible = false
    _close_btn.visible = allow_close
    _hint_l.text = "点击「继续」推进对话 · Esc 可离开" if allow_close else "点击「继续」推进对话"


func _on_next_pressed() -> void:
    if _phase == PHASE_DIALOGUE:
        var dlg: Array = event_data.get("dialogue", []) if event_data.get("dialogue", []) is Array else []
        if _line_index + 1 < dlg.size():
            _line_index += 1
            _render_line()
        else:
            _enter_choices()
    elif _phase == PHASE_OUTCOME:
        _finish()


func _enter_choices() -> void:
    _phase = PHASE_CHOICES
    _next_btn.visible = false
    _close_btn.visible = false
    _choice_prompt_l.visible = true
    _choice_box.visible = true
    _progress_l.text = "请 作 出 选 择"
    _hint_l.text = "选择后将结算本次奇遇"
    UIStyle.clean(_choice_box)
    for i in range(choices.size()):
        var ch: Dictionary = choices[i] as Dictionary
        var enabled: bool = bool(ch.get("enabled", true))
        var b := UIStyle.button("", "secondary", 21, 0)
        b.text = "%d.  %s" % [i + 1, str(ch.get("text", "……"))]
        b.alignment = HORIZONTAL_ALIGNMENT_LEFT
        b.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
        b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        b.custom_minimum_size = Vector2(0, 44)
        b.disabled = not enabled
        b.pressed.connect(_on_choice_pressed.bind(i))
        _choice_box.add_child(b)
        var hint := str(ch.get("hint", ""))
        if hint != "":
            var hcol: Color = UIStyle.C_DIM if enabled else UIStyle.C_CINNABAR_L
            var hl := UIStyle.label(("不可选：" if not enabled else "") + hint, 15, hcol, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
            hl.custom_minimum_size.x = 560
            hl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
            _choice_box.add_child(hl)


func _on_choice_pressed(i: int) -> void:
    if _phase != PHASE_CHOICES or _busy:
        return
    if i < 0 or i >= choices.size():
        return
    var ch: Dictionary = choices[i] as Dictionary
    if not bool(ch.get("enabled", true)):
        return
    _busy = true
    for c in _choice_box.get_children():
        if c is Button:
            (c as Button).disabled = true
    var res: Variant = null
    if on_choice.is_valid():
        res = on_choice.call(i, ch)
    choice_made.emit(i, ch)
    _busy = false
    if res is Dictionary:
        var r: Dictionary = res as Dictionary
        if bool(r.get("external", false)):
            _phase = PHASE_DONE
            return
        var rl: Variant = r.get("lines", [])
        if rl is Array and (rl as Array).size() > 0:
            _show_outcome(rl as Array, str(r.get("outcome_title", "后 话")))
            return
    _finish()


func _show_outcome(lines: Array, outcome_title: String = "后 话") -> void:
    _phase = PHASE_OUTCOME
    _outcome_lines = lines.duplicate()
    _choice_box.visible = false
    _choice_prompt_l.visible = false
    _close_btn.visible = false
    _speaker_l.text = outcome_title
    var parts: Array = []
    for ln in lines:
        parts.append(str(ln))
    _text_l.text = "\n\n".join(PackedStringArray(parts))
    _next_btn.text = "继 续 →"
    _next_btn.visible = true
    _progress_l.text = "事 件 结 算"
    _hint_l.text = "看完后点击「继续」"


func _finish() -> void:
    if _closed_emitted:
        return
    _closed_emitted = true
    _phase = PHASE_DONE
    closed.emit()


func _on_close_pressed() -> void:
    if not allow_close:
        return
    _finish()


## 试炼事件 allow_close=false：吃掉 Esc，避免 main._handle_back 直接 close_modal 而跳过 on_done。
func _input(event: InputEvent) -> void:
    if allow_close:
        return
    if event.is_action_pressed("ui_cancel"):
        get_viewport().set_input_as_handled()


# ============================================================
# 测试 / QA 辅助（不影响正常流程）
# ============================================================

func debug_phase() -> String:
    return ["dialogue", "choices", "outcome", "done"][clampi(_phase, 0, 3)]


func debug_text() -> String:
    return _text_l.text if _text_l != null else ""


func debug_advance() -> String:
    if _phase == PHASE_DIALOGUE:
        _on_next_pressed()
    return debug_phase()


func debug_skip_dialogue() -> String:
    var guard := 0
    while _phase == PHASE_DIALOGUE and guard < 64:
        _on_next_pressed()
        guard += 1
    return debug_phase()


func debug_choose(i: int) -> String:
    if _phase == PHASE_CHOICES:
        _on_choice_pressed(i)
    return debug_phase()


func debug_continue_outcome() -> String:
    if _phase == PHASE_OUTCOME:
        _on_next_pressed()
    return debug_phase()
