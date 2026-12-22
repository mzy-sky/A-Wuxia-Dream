extends Control

## 秘境试炼界面（v1.1 · 江湖万象）
## 选择页（周四开放 / 五境 / 等级区间 / 本周已入 / 可入原因） + 2D 横版长卷剧场。
## 路由名：secret_realm。只依赖 app（main.gd）、GameState 秘境 API、ExpansionData、
## 可选 Events.play_trial_event 与 app.open_dice_roll。
##
## 返回本屏的参数约定（lead 的 BattleScreen）：
##   - 战斗胜利：{trial_id}（不传 failed）→ 只读 GameState.get_secret_run() 恢复；
##     index >= nodes.size() 时自动 secret_finish_run() 并显示圆满总结。
##   - 战斗失败：{trial_id, failed: true}（run 已被 BattleScreen 清掉）→ 提示并回选择页。
##   - 从 hub 进入：{}。

const BG_MAIN := "res://assets/art/backgrounds/secret_realm.png"
const BG_HUB := "res://assets/art/backgrounds/hub.png"
const ORDINALS: Array = ["壹", "贰", "叁", "肆", "伍", "陆", "柒", "捌"]

const CARD_W := 236.0
const CARD_H := 286.0
const NODE_GAP := 52.0
const CANVAS_PAD := 72.0
const CANVAS_H := 360.0
const CARD_Y := 36.0
const SCROLL_Y := 102.0
const SCROLL_H := 378.0

# ---- QA 可读状态（名字固定，勿改） ----
var app: Control
var screen_params: Dictionary = {}
var _mode: String = "select"             # select / theater / summary
var _trial_id: String = ""
var _nodes: Array = []
var _current_index: int = 0
var _run: Dictionary = {}
var _window: Dictionary = {}
var _summary: Dictionary = {}
var _selected_trial_id: String = ""
var _last_result_text: String = ""
var _notice_text: String = ""
var _notice_kind: String = "info"

# ---- 内部 ----
var _busy: bool = false
var _event_open: bool = false
var _pending_battle: Dictionary = {}
var _battle_launched: bool = false
var _scroll: ScrollContainer = null
var _node_controls: Array = []
var _enter_btn: Button = null
var _summary_nodes: Array = []


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    if not GameState.has_profile():
        app.show_screen("title", {}, false)
        return
    _window = GameState.get_secret_window()
    _apply_entry_params()
    if _mode == "theater" and _current_index >= _nodes.size():
        _finish_run()
    elif _mode == "theater":
        _build_theater()
        _scroll_to_current()
    elif _mode == "select":
        _build_select()


# ============================================================
# 入口参数 / 从 run 恢复
# ============================================================

func _apply_entry_params() -> void:
    _mode = "select"
    _busy = false
    _event_open = false
    _pending_battle = {}
    _battle_launched = false
    _last_result_text = ""
    _notice_text = ""
    _notice_kind = "info"
    _summary = {}
    _summary_nodes = []
    var ptid := str(screen_params.get("trial_id", ""))
    var failed := bool(screen_params.get("failed", false)) or bool(screen_params.get("secret_failed", false))
    if failed:
        if ptid != "" and not ExpansionData.get_trial(ptid).is_empty():
            _selected_trial_id = ptid
        _notice_text = "试炼失利 · 此行未竟，下周四再整旗鼓。"
        _notice_kind = "warn"
        _toast("试炼失利，此程未竟……", "warn")
        return
    var run: Dictionary = GameState.get_secret_run()
    var run_tid := str(run.get("trial_id", ""))
    if bool(run.get("active", false)) and not ExpansionData.get_trial(run_tid).is_empty():
        # 从论剑台（或别的场景）归来：只认 GameState.get_secret_run()，不重发任何奖励。
        _adopt_run(run)
        _mode = "theater"
        if ptid != "":
            _last_result_text = "论剑得胜，前路已开。"
        return
    if ptid != "" and not ExpansionData.get_trial(ptid).is_empty():
        _selected_trial_id = ptid
    if bool(screen_params.get("victory", false)):
        _notice_text = "论剑得胜 · 试炼已圆满，下周四再启。"
        _notice_kind = "success"


func _adopt_run(run: Dictionary) -> void:
    _run = run.duplicate(true)
    _trial_id = str(_run.get("trial_id", ""))
    var raw_nodes: Variant = _run.get("nodes", [])
    _nodes = (raw_nodes as Array).duplicate(true) if raw_nodes is Array else []
    _current_index = clampi(int(_run.get("index", 0)), 0, _nodes.size())


# ============================================================
# 通用小工具
# ============================================================

func _toast(text: String, kind: String = "info", duration: float = 2.8) -> void:
    if app != null and app.has_method("toast"):
        app.call("toast", text, kind, duration)


func _modal_open() -> bool:
    return app != null and app.has_method("has_modal") and bool(app.call("has_modal"))


func _bg_main() -> String:
    if ResourceLoader.exists(BG_MAIN):
        return BG_MAIN
    if ResourceLoader.exists(BG_HUB):
        return BG_HUB
    return ""


func _page_bg(trial: Dictionary = {}) -> String:
    if ResourceLoader.exists(BG_MAIN):
        return BG_MAIN
    if not trial.is_empty():
        var tbg := str(trial.get("bg", ""))
        if tbg != "" and ResourceLoader.exists(tbg):
            return tbg
    if ResourceLoader.exists(BG_HUB):
        return BG_HUB
    return ""


func _clear_root() -> void:
    for c in get_children():
        remove_child(c)
        c.queue_free()
    _scroll = null
    _node_controls = []
    _enter_btn = null


func _ignore_mouse(node: Node) -> void:
    if node is Control:
        (node as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
    for c in node.get_children():
        _ignore_mouse(c)


func _trial_accent(trial: Dictionary) -> Color:
    return Color.from_string(str(trial.get("color", "#eccf8a")), UIStyle.C_GOLD_L)


func _enemy_name(enemy_id: String) -> String:
    if enemy_id == "":
        return "无名灵兽"
    var e: Dictionary = ExpansionData.get_enemy(enemy_id)
    return str(e.get("name", enemy_id))


func _treasure_name(tid: String) -> String:
    if tid == "":
        return ""
    var t: Dictionary = ExpansionData.get_treasure(tid)
    return str(t.get("name", tid))


func _ingredient_name(iid: String) -> String:
    var it: Dictionary = GameData.get_ingredient(iid)
    return str(it.get("name", iid))


func _mineral_name(mid: String) -> String:
    var m: Dictionary = ExpansionData.get_mineral(mid)
    return str(m.get("name", mid))


func _equipment_name(eid: String, quality: int = 0) -> String:
    if eid == "":
        return "未知装备"
    var e: Dictionary = ExpansionData.get_equipment(eid)
    var nm := str(e.get("name", eid))
    if quality >= 0 and quality < GameData.QUALITY_NAMES.size():
        return "%s·%s" % [nm, str(GameData.QUALITY_NAMES[quality])]
    return nm


func _ordinal(i: int) -> String:
    if i >= 0 and i < ORDINALS.size():
        return "第 %s 幕" % str(ORDINALS[i])
    return "第 %d 幕" % (i + 1)


func _ui_icon_exists(icon_name: String) -> bool:
    return ResourceLoader.exists("res://assets/art/ui/%s.png" % icon_name)


func _chip(text: String, color: Color = UIStyle.C_BONE, icon_name: String = "") -> PanelContainer:
    var p := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.82), Color(0.53, 0.44, 0.28, 0.6), 1, false)
    p.custom_minimum_size.y = 42
    var h := UIStyle.hbox(6)
    p.add_child(h)
    if icon_name != "" and _ui_icon_exists(icon_name):
        h.add_child(UIStyle.ui_icon(icon_name, 22))
    h.add_child(UIStyle.label(text, 19, color))
    return p


func _add_resource_chips(progress_text: String = "") -> void:
    var h := UIStyle.hbox(8)
    h.alignment = BoxContainer.ALIGNMENT_END
    # 靠右锚定：银两/机缘/等级数字变宽时向左生长，始终贴住 1256 右边界，不顶出 1280。
    h.anchor_left = 1.0
    h.anchor_right = 1.0
    h.anchor_top = 0.0
    h.anchor_bottom = 0.0
    h.offset_left = -620.0
    h.offset_right = -24.0
    h.offset_top = 14.0
    h.offset_bottom = 58.0
    h.grow_horizontal = Control.GROW_DIRECTION_BEGIN
    add_child(h)
    if progress_text != "":
        var pc := UIStyle.panel(8, Color(0.19, 0.12, 0.05, 0.9), Color(0.8, 0.65, 0.34, 0.8), 1, false)
        pc.custom_minimum_size.y = 42
        pc.add_child(UIStyle.label(progress_text, 20, UIStyle.C_GOLD_L))
        h.add_child(pc)
    h.add_child(_chip("第 %d 周目" % GameState.get_cycle(), UIStyle.C_BONE))
    h.add_child(_chip("银两 %d" % GameState.get_coins(), UIStyle.C_GOLD_L, "coin"))
    h.add_child(_chip("机缘 %d" % GameState.get_fate(), UIStyle.C_EMBER_L, "fate"))
    var info: Dictionary = GameState.get_cultivation_info()
    var lvl_color := Color.from_string(str(info.get("color", "#eccf8a")), UIStyle.C_GOLD_L)
    h.add_child(_chip("Lv.%d · %s" % [int(info.get("level", 1)), str(info.get("name", "凡尘"))], lvl_color, "meditate"))


func _add_topbar(title_text: String, sub_text: String, back_text: String, back_cb: Callable, progress_text: String = "") -> void:
    var back := UIStyle.button(back_text, "ghost", 21, 144)
    back.position = Vector2(24, 16)
    back.size = Vector2(144, 44)
    back.pressed.connect(back_cb)
    add_child(back)
    var title := UIStyle.brush(title_text, 46, UIStyle.C_GOLD_L)
    title.position = Vector2(182, 2)
    title.size = Vector2(480, 56)
    add_child(title)
    var sub := UIStyle.label(sub_text, 18, UIStyle.C_MIST)
    sub.position = Vector2(185, 54)
    sub.size = Vector2(620, 24)
    add_child(sub)
    _add_resource_chips(progress_text)


# ============================================================
# 选择页
# ============================================================

func _build_select() -> void:
    _mode = "select"
    _window = GameState.get_secret_window()
    _clear_root()
    UIStyle.add_bg(self, _bg_main(), 0.58)
    UIStyle.add_side_gradient(self, true, 0.7, 0.3)
    UIStyle.add_ambient(self, "dust", 22)
    _add_topbar("秘境试炼", "五方秘境 · 修为为引 · 每周四限开", "‹ 返回落雁镇", Callable(self, "_on_select_back"))
    _build_window_band()
    _build_trial_cards()
    _build_select_footer()


func _on_select_back() -> void:
    if app != null:
        app.show_screen("hub")


func _build_window_band() -> void:
    var is_open := bool(_window.get("is_open", false))
    var accent := UIStyle.C_JADE_L if is_open else UIStyle.C_GOLD
    var border := Color(accent.r, accent.g, accent.b, 0.7)
    var p := UIStyle.panel(10, Color(0.022, 0.038, 0.052, 0.9), border, 1, false)
    p.position = Vector2(28, 96)
    p.size = Vector2(1224, 56)
    add_child(p)
    var h := UIStyle.hbox(12)
    p.add_child(h)
    var seal := UIStyle.panel(1, Color(0.045, 0.07, 0.07, 0.9), border, 2, false)
    seal.custom_minimum_size = Vector2(34, 34)
    seal.add_child(UIStyle.brush("开" if is_open else "闭", 24, accent, HORIZONTAL_ALIGNMENT_CENTER, false))
    h.add_child(seal)
    h.add_child(UIStyle.label("秘境开放中" if is_open else "秘境未开", 22, accent))
    h.add_child(UIStyle.label("今日 %s" % str(_window.get("weekday_name", "")), 19, UIStyle.C_BONE))
    h.add_child(UIStyle.label(str(_window.get("ends_text", "")), 19, UIStyle.C_MIST))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    sp.mouse_filter = Control.MOUSE_FILTER_IGNORE
    h.add_child(sp)
    if _notice_text != "":
        var nc := UIStyle.C_EMBER_L
        if _notice_kind == "success":
            nc = UIStyle.C_JADE_L
        elif _notice_kind == "info":
            nc = UIStyle.C_GOLD_L
        h.add_child(UIStyle.label(_notice_text, 19, nc))
    else:
        h.add_child(UIStyle.label(str(_window.get("next_text", "")), 19, UIStyle.C_GOLD_L))


func _build_trial_cards() -> void:
    var row := HBoxContainer.new()
    row.name = "TrialCards"
    row.add_theme_constant_override("separation", 14)
    row.position = Vector2(28, 166)
    row.size = Vector2(1224, 462)
    add_child(row)
    for i in range(ExpansionData.TRIAL_ORDER.size()):
        row.add_child(_make_trial_card(str(ExpansionData.TRIAL_ORDER[i]), i))


func _trial_tag(trial: Dictionary) -> String:
    var s := str(trial.get("subtitle", ""))
    var idx := s.find("·")
    if idx >= 0:
        return s.substr(idx + 1).strip_edges()
    return ""


func _attempted_this_week(trial_id: String) -> bool:
    var attempt := GameState.get_secret_attempt_for(trial_id)
    if attempt == "":
        return false
    var w := int(_window.get("weekday", -1))
    var dk := str(_window.get("date_key", ""))
    if w < 0 or dk == "":
        return false
    var unix := int(Time.get_unix_time_from_datetime_string(dk + "T00:00:00"))
    var delta := 4 - w
    if w == 0:
        delta = -3
    var thu := unix + delta * 86400
    var key := Time.get_datetime_string_from_unix_time(thu, true).substr(0, 10)
    return attempt == key


func _trial_card_style(accent: Color, hover: bool, enabled: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.anti_aliasing = false
    if enabled:
        sb.bg_color = Color(0.065, 0.09, 0.11, 0.97) if hover else Color(0.032, 0.048, 0.063, 0.94)
        sb.border_color = UIStyle.C_GOLD_L if hover else Color(accent.r, accent.g, accent.b, 0.85)
        sb.set_border_width_all(2)
        sb.shadow_color = Color(0, 0, 0, 0.45)
        sb.shadow_size = 10 if hover else 6
        sb.shadow_offset = Vector2(0, 4)
    else:
        sb.bg_color = Color(0.025, 0.035, 0.045, 0.9)
        sb.border_color = Color(0.3, 0.32, 0.32, 0.55)
        sb.set_border_width_all(2)
        sb.shadow_color = Color(0, 0, 0, 0.25)
        sb.shadow_size = 4
        sb.shadow_offset = Vector2(0, 2)
    return sb


func _make_trial_card(tid: String, i: int) -> Button:
    var trial: Dictionary = ExpansionData.get_trial(tid)
    var st: Dictionary = GameState.get_trial_status(tid)
    var accent := _trial_accent(trial)
    var allowed := bool(st.get("allowed", false))
    var run_ip := bool(st.get("run_in_progress", false))
    var attempted := bool(st.get("attempted", false)) or bool(st.get("attempted_today", false)) or _attempted_this_week(tid)
    var is_open := bool(st.get("open", true))
    var badge := "可 入"
    var badge_col := UIStyle.C_JADE_L
    var cta := "入 境 探 险  ›"
    var reason := str(st.get("reason", ""))
    var reason_col := UIStyle.C_JADE_L
    if run_ip:
        badge = "进 行 中"
        badge_col = UIStyle.C_GOLD_L
        cta = "继 续 试 炼  ›"
        reason = "此境尚在进行中，可继续前行。"
    elif allowed:
        reason = "可入 · 本周尚未入此境。"
    elif attempted:
        badge = "本 周 已 入"
        badge_col = UIStyle.C_GOLD
        cta = "本 周 已 入"
        reason_col = UIStyle.C_GOLD
        if reason == "":
            reason = "本周已入此境，下周四再来。"
    elif not is_open:
        badge = "未 开"
        badge_col = UIStyle.C_DIM
        cta = "秘 境 未 开"
        reason_col = UIStyle.C_MIST
    else:
        badge = "未 可 入"
        badge_col = UIStyle.C_CINNABAR_L
        cta = "尚 不 可 入"
        reason_col = UIStyle.C_EMBER_L
        if reason == "":
            reason = "此刻尚不可入。"

    var btn := Button.new()
    btn.name = "TrialCard_" + tid
    btn.custom_minimum_size = Vector2(232, 462)
    btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    btn.focus_mode = Control.FOCUS_NONE
    btn.clip_contents = true
    btn.disabled = not allowed
    btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if allowed else Control.CURSOR_ARROW
    btn.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    btn.add_theme_stylebox_override("normal", _trial_card_style(accent, false, allowed))
    btn.add_theme_stylebox_override("hover", _trial_card_style(accent, true, allowed))
    btn.add_theme_stylebox_override("pressed", _trial_card_style(accent, true, allowed))
    btn.add_theme_stylebox_override("disabled", _trial_card_style(accent, false, false))
    if allowed:
        btn.pressed.connect(_on_trial_card_pressed.bind(tid))
        btn.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))

    var mc := UIStyle.margin(13, 10, 13, 10)
    btn.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var v := UIStyle.vbox(4)
    mc.add_child(v)

    var top := UIStyle.hbox(4)
    top.add_child(UIStyle.label("试 炼 · %s" % (str(ORDINALS[i]) if i < ORDINALS.size() else str(i + 1)), 16, UIStyle.C_GOLD if allowed else UIStyle.C_DIM))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    top.add_child(UIStyle.label(badge, 16, badge_col))
    v.add_child(top)

    var name_l := UIStyle.brush(str(trial.get("name", tid)), 40, accent if allowed else Color(0.68, 0.68, 0.62), HORIZONTAL_ALIGNMENT_LEFT, false)
    name_l.custom_minimum_size.y = 46
    name_l.clip_text = true
    v.add_child(name_l)

    var sub_row := UIStyle.hbox(6)
    sub_row.add_child(UIStyle.label("Lv.%d–%d" % [int(trial.get("level_min", 1)), int(trial.get("level_max", 1))], 20, accent if allowed else UIStyle.C_GOLD))
    var tag_text := _trial_tag(trial)
    if tag_text != "":
        sub_row.add_child(UIStyle.label("· " + tag_text, 17, UIStyle.C_MIST))
    v.add_child(sub_row)

    v.add_child(UIStyle.divider(Color(0.42, 0.37, 0.27, 0.55), 1))

    var desc_l := UIStyle.label(str(trial.get("desc", "")), 16, UIStyle.C_BONE if allowed else UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    desc_l.custom_minimum_size = Vector2(205, 84)
    v.add_child(desc_l)

    v.add_child(UIStyle.divider(Color(0.42, 0.37, 0.27, 0.35), 1))

    v.add_child(UIStyle.label("灵兽 · " + _enemy_name(str(trial.get("beast_normal", ""))), 17, UIStyle.C_MIST))
    v.add_child(UIStyle.label("灵宝 · " + _treasure_name(str(trial.get("treasure", ""))), 17, UIStyle.C_MIST))
    var fr: Array = trial.get("fate_range", [0, 0])
    var cr: Array = trial.get("coins_range", [0, 0])
    v.add_child(UIStyle.label("机缘 %d–%d · 银两 %d–%d" % [int(fr[0]), int(fr[1]), int(cr[0]), int(cr[1])], 16, UIStyle.C_GOLD_L))

    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
    v.add_child(fill)

    var reason_l := UIStyle.label(reason, 15, reason_col, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    reason_l.custom_minimum_size = Vector2(205, 38)
    v.add_child(reason_l)

    var cta_panel := UIStyle.panel(6, Color(0.47, 0.115, 0.10, 0.96) if allowed else Color(0.035, 0.05, 0.06, 0.9), UIStyle.C_GOLD if allowed else Color(0.3, 0.32, 0.31, 0.65), 1, false)
    cta_panel.custom_minimum_size.y = 42
    var cta_l := UIStyle.label(cta, 20, UIStyle.C_PARCH if allowed else UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    cta_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    cta_panel.add_child(cta_l)
    v.add_child(cta_panel)

    _ignore_mouse(mc)
    return btn


func _build_select_footer() -> void:
    var box := UIStyle.vbox(2)
    box.position = Vector2(30, 638)
    box.size = Vector2(1220, 60)
    add_child(box)
    var row := UIStyle.hbox(8)
    row.add_child(UIStyle.label("行路之诀", 18, UIStyle.C_GOLD))
    row.add_child(UIStyle.label("五境各藏 5–6 幕：战、拾、缘、宝、魁次第而行，行至尽头方得圆满。", 18, UIStyle.C_MIST))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    row.add_child(sp)
    row.add_child(UIStyle.label("每周四 00:00–24:00 开启", 18, UIStyle.C_GOLD_L))
    box.add_child(row)
    box.add_child(UIStyle.label("每次入境须一路行至尽头；中途放弃或失利，此境本周便不可再入。", 17, UIStyle.C_EMBER_L))

# ============================================================
# 选择页交互：确认 → begin_secret_trial → 剧场
# ============================================================

func _on_trial_card_pressed(tid: String) -> void:
    if _mode != "select":
        return
    _selected_trial_id = tid
    var st: Dictionary = GameState.get_trial_status(tid)
    if not bool(st.get("allowed", false)):
        _toast(str(st.get("reason", "此刻尚不可入此境")), "warn")
        return
    _open_trial_confirm(tid)


func _open_trial_confirm(tid: String) -> void:
    var trial: Dictionary = ExpansionData.get_trial(tid)
    if trial.is_empty():
        return
    var st: Dictionary = GameState.get_trial_status(tid)
    if not bool(st.get("allowed", false)):
        _toast(str(st.get("reason", "此刻尚不可入此境")), "warn")
        return
    var body := "%s\n\n此境共 %d 幕 · 灵兽 %s · 灵宝 %s\n\n每周四 00:00–24:00 开放，每处秘境本周仅可入一次。\n入境后须一路行至尽头，未竟而退视为放弃。\n\n此刻可入，要踏入此境吗？" % [str(trial.get("desc", "")), int(trial.get("node_count", 5)), _enemy_name(str(trial.get("beast_normal", ""))), _treasure_name(str(trial.get("treasure", "")))]
    if app != null and app.has_method("confirm"):
        app.call("confirm", "入 境 · %s" % str(trial.get("name", tid)), body, "踏 入 此 境", Callable(self, "_enter_trial").bind(tid), "再 想 想", false)
    else:
        _enter_trial(tid)


## QA 可直接调用：跳过确认框，立即 begin_secret_trial 并进入剧场。返回是否成功。
func _enter_trial(trial_id: String) -> bool:
    if _mode != "select":
        return false
    var res: Dictionary = GameState.begin_secret_trial(trial_id)
    if not bool(res.get("ok", false)):
        _toast(str(res.get("error", "此刻尚不可入此境")), "warn")
        _build_select()
        return false
    _selected_trial_id = trial_id
    _notice_text = ""
    _notice_kind = "info"
    _last_result_text = ""
    _busy = false
    _event_open = false
    _pending_battle = {}
    _battle_launched = false
    var raw_run: Variant = res.get("run", {})
    _adopt_run(raw_run if raw_run is Dictionary else {})
    _mode = "theater"
    Audio.play_sfx("seal")
    _build_theater()
    _scroll_to_current()
    return true


func _on_leave_pressed() -> void:
    if _mode != "theater":
        if app != null:
            app.show_screen("hub")
        return
    var run: Dictionary = GameState.get_secret_run()
    if not bool(run.get("active", false)):
        if app != null:
            app.show_screen("hub")
        return
    var total_n := maxi(1, _nodes.size())
    var body := "此境尚未走完，此时离开将视为放弃。\n本次进度不保，此境本周也不可再入。\n\n当前进度：第 %d / %d 幕。" % [mini(_current_index + 1, total_n), total_n]
    if app != null and app.has_method("confirm"):
        app.call("confirm", "放弃试炼？", body, "放弃并离开", Callable(self, "_do_abandon_and_hub"), "继续试炼", true)
    else:
        _do_abandon_and_hub()


## 确认框「放弃并离开」回调；QA 可直接调用以放弃当前 run 并回 hub。
func _do_abandon_and_hub() -> void:
    _busy = false
    _event_open = false
    _pending_battle = {}
    _battle_launched = false
    if bool(GameState.get_secret_run().get("active", false)):
        GameState.abandon_secret_run()
    if app != null:
        app.show_screen("hub")


## 只切回选择页（不放弃 run；正式流程仅在圆满总结后调用）。
func _go_select() -> void:
    _busy = false
    _event_open = false
    _pending_battle = {}
    _battle_launched = false
    _last_result_text = ""
    _build_select()


func _on_summary_again() -> void:
    _notice_text = "试炼已圆满 · 下周四 00:00 后可再入此境。"
    _notice_kind = "success"
    _go_select()


func on_escape() -> void:
    if _mode == "theater":
        _on_leave_pressed()
    elif _mode == "summary":
        _on_summary_again()
    else:
        _on_select_back()


# ============================================================
# 剧场：进入当前节点
# ============================================================

func _current_node() -> Dictionary:
    if _current_index >= 0 and _current_index < _nodes.size():
        return _nodes[_current_index]
    return {}


## 点当前节点「进入」/ QA 入口：按 node.kind 分派：
##   battle / boss → 骰子 → BattleScreen；loot → add_loot + cleared；
##   event / treasure → Events.play_trial_event（false 时回退：event→loot，treasure→灵宝或 loot）。
func _enter_current_node() -> void:
    if _mode != "theater" or _busy or _battle_launched:
        return
    var run: Dictionary = GameState.get_secret_run()
    if not bool(run.get("active", false)):
        _reload_from_run()
        return
    _adopt_run(run)
    if _current_index >= _nodes.size():
        _finish_run()
        return
    var node: Dictionary = _nodes[_current_index]
    var kind := str(node.get("kind", "loot"))
    if kind == "battle" or kind == "boss":
        if not _pending_battle.is_empty() and not _battle_launched:
            if _modal_open():
                return   # 骰子弹窗仍开着，不重复开
            _pending_battle = {}   # Esc 把骰子弹窗关了 → 视为未掷，可重新进入
        _begin_battle_flow(_current_index, node)
    elif kind == "event" or kind == "treasure":
        if _event_open:
            if _modal_open():
                return
            _event_open = false   # Esc 关了奇遇对话框：视为未触发，可重新进入
        _resolve_event_or_treasure(_current_index, node)
    else:
        _busy = true
        _resolve_loot_node(_current_index)
        _busy = false


func _clear_node_and_continue(node_index: int) -> void:
    var res: Dictionary = GameState.secret_node_cleared(node_index)
    if not bool(res.get("ok", false)):
        _toast(str(res.get("error", "场景推进失败")), "warn")
        _reload_from_run()
        return
    if bool(res.get("finished", false)):
        _finish_run()
    else:
        _reload_from_run()


func _reload_from_run() -> void:
    var run: Dictionary = GameState.get_secret_run()
    if not bool(run.get("active", false)):
        _mode = "select"
        _build_select()
        return
    _adopt_run(run)
    if _current_index >= _nodes.size():
        _finish_run()
        return
    _build_theater()
    _scroll_to_current()


## 最后节点完成 / 战斗胜利返回且 index>=size：secret_finish_run → 圆满总结。
func _finish_run() -> void:
    var snapshot: Array = _nodes.duplicate(true)
    if snapshot.is_empty():
        var rr: Dictionary = GameState.get_secret_run()
        var rn: Variant = rr.get("nodes", [])
        if rn is Array:
            snapshot = (rn as Array).duplicate(true)
    var res: Dictionary = GameState.secret_finish_run()
    if not bool(res.get("ok", false)):
        var err := str(res.get("error", "请稍后再试"))
        _toast("试炼结算未成：" + err, "warn")
        _notice_text = "试炼结算未成：" + err
        _notice_kind = "warn"
        _mode = "select"
        _build_select()
        return
    _summary_nodes = snapshot
    _summary = res.duplicate(true)
    _trial_id = str(res.get("trial_id", _trial_id))
    _run = {}
    if _nodes.is_empty():
        _nodes = snapshot.duplicate(true)
    _current_index = _nodes.size()
    _mode = "summary"
    _last_result_text = ""
    _notice_text = ""
    _notice_kind = "info"
    _busy = false
    _event_open = false
    _pending_battle = {}
    _battle_launched = false
    Audio.play_sfx("victory")
    _build_summary()


# ============================================================
# 战斗节点：掷骰 → BattleScreen
# ============================================================

func _begin_battle_flow(node_index: int, node: Dictionary) -> void:
    var trial: Dictionary = ExpansionData.get_trial(_trial_id)
    var kind := str(node.get("kind", "battle"))
    var enemy_id := str(node.get("enemy_id", ""))
    if enemy_id == "":
        enemy_id = str(trial.get("beast_boss" if kind == "boss" else "beast_normal", "beast_1"))
    var ename := _enemy_name(enemy_id)
    _pending_battle = {"node_index": node_index, "enemy_id": enemy_id}
    _battle_launched = false
    var title := "掷 骰 定 先 手"
    var subtitle := "%s · 第 %d 幕 · %s" % [ename, node_index + 1, str(trial.get("name", ""))]
    var cb := Callable(self, "_on_dice_resolved")
    if app != null and app.has_method("open_dice_roll"):
        app.call("open_dice_roll", title, subtitle, cb)
    else:
        _open_dice_fallback(title, subtitle, cb)


## 骰子回调（也供 QA 直接模拟）：first_side 0=玩家先手，1=敌方先手。
func _on_dice_resolved(first_side: int) -> void:
    if _battle_launched or _mode != "theater":
        return
    if _pending_battle.is_empty():
        return
    _battle_launched = true
    var side := 1 if int(first_side) == 1 else 0
    var params := {
        "enemy_id": str(_pending_battle.get("enemy_id", "")),
        "first_side": side,
        "secret": {"trial_id": _trial_id, "node_index": int(_pending_battle.get("node_index", _current_index))},
        "cycle": GameState.get_cycle(),
    }
    if app != null:
        app.show_screen("battle", params)


func _open_dice_fallback(title: String, subtitle: String, cb: Callable) -> void:
    var path := "res://scripts/ui/dice_panel.gd"
    if app != null and app.has_method("open_modal") and ResourceLoader.exists(path):
        var p: Control = load(path).new()
        p.set("app", app)
        p.set("title_text", title)
        p.set("subtitle_text", subtitle)
        p.connect("decided", func(first_side: int, _pr: int, _er: int): cb.call(first_side))
        app.call("open_modal", p)
        return
    cb.call(0)


# ============================================================
# 奇遇 / 宝匣节点
# ============================================================

func _resolve_event_or_treasure(node_index: int, node: Dictionary) -> void:
    _busy = true
    var played := _try_play_trial_event(node_index)
    _busy = false
    if played:
        return
    if str(node.get("kind", "")) == "treasure":
        _resolve_treasure_node(node_index, node)
    else:
        _resolve_loot_node(node_index)


func _try_play_trial_event(node_index: int) -> bool:
    var ev: Node = get_node_or_null("/root/Events")
    if ev == null or not ev.has_method("play_trial_event"):
        return false
    _event_open = true
    var cb := Callable(self, "_on_trial_event_done").bind(node_index)
    var played: Variant = ev.call("play_trial_event", app, _trial_id, cb)
    if not bool(played):
        _event_open = false
        return false
    return true


## Events.play_trial_event 的 on_done（此时已发奖）：只做 secret_node_cleared。
func _on_trial_event_done(node_index: int) -> void:
    _event_open = false
    _busy = false
    if _mode != "theater":
        return
    var run: Dictionary = GameState.get_secret_run()
    if not bool(run.get("active", false)):
        return
    if str(run.get("trial_id", "")) != _trial_id:
        return
    var raw_nodes: Variant = run.get("nodes", [])
    if not (raw_nodes is Array):
        return
    var arr: Array = raw_nodes as Array
    if node_index < 0 or node_index >= arr.size():
        return
    if bool((arr[node_index] as Dictionary).get("done", false)):
        return
    if node_index != int(run.get("index", -1)):
        return
    var kind := str((arr[node_index] as Dictionary).get("kind", "event"))
    _last_result_text = "宝匣已开，机缘入囊。" if kind == "treasure" else "奇遇已了，继续前行。"
    Audio.play_sfx("unlock")
    _clear_node_and_continue(node_index)


# ============================================================
# 拾遗节点 / 宝匣回退
# ============================================================

func _resolve_loot_node(node_index: int) -> void:
    var trial: Dictionary = ExpansionData.get_trial(_trial_id)
    var loot: Dictionary = _roll_simple_loot(trial)
    var summary: Dictionary = GameState.add_loot(loot)
    _last_result_text = "拾得：" + _loot_brief(summary)
    _toast(_last_result_text, "success", 3.2)
    Audio.play_sfx("unlock")
    _clear_node_and_continue(node_index)


func _roll_simple_loot(trial: Dictionary) -> Dictionary:
    if GameState.has_method("_roll_secret_loot"):
        var rolled: Variant = GameState.call("_roll_secret_loot", trial, false)
        if rolled is Dictionary and not (rolled as Dictionary).is_empty():
            return rolled
    var loot := {"ingredients": {}, "minerals": {}, "fate": 6, "coins": 20}
    var res: Dictionary = trial.get("resources", {})
    var ings: Array = res.get("ingredients", [])
    if ings.size() > 0:
        loot["ingredients"][str(ings[randi() % ings.size()])] = 1
    var mins: Array = res.get("minerals", [])
    if mins.size() > 0:
        loot["minerals"][str(mins[randi() % mins.size()])] = 1
    var fr: Array = trial.get("fate_range", [6, 10])
    var cr: Array = trial.get("coins_range", [18, 30])
    loot["fate"] = randi_range(int(fr[0]), int(fr[1]))
    loot["coins"] = randi_range(int(cr[0]), int(cr[1]))
    return loot


## 无 Events / play_trial_event 返回 false 时的宝匣回退：未拥有→发 trial.treasure；已拥有→loot。
func _resolve_treasure_node(node_index: int, node: Dictionary) -> void:
    var trial: Dictionary = ExpansionData.get_trial(_trial_id)
    var tid := str(node.get("treasure", ""))
    if tid == "":
        tid = str(trial.get("treasure", ""))
    if tid != "" and not GameState.has_treasure(tid) and GameState.add_treasure(tid):
        _last_result_text = "开启秘匣，得灵宝「%s」！" % _treasure_name(tid)
        _toast(_last_result_text, "success", 3.2)
        Audio.play_sfx("unlock")
        _clear_node_and_continue(node_index)
        return
    var loot: Dictionary = _roll_simple_loot(trial)
    var summary: Dictionary = GameState.add_loot(loot)
    _last_result_text = "宝匣灵宝已归你所有，化作灵材：" + _loot_brief(summary)
    _toast(_last_result_text, "success", 3.2)
    Audio.play_sfx("unlock")
    _clear_node_and_continue(node_index)


func _loot_brief(summary: Dictionary) -> String:
    var parts: Array = []
    if int(summary.get("fate", 0)) != 0:
        parts.append("机缘 +%d" % int(summary.get("fate", 0)))
    if int(summary.get("coins", 0)) != 0:
        parts.append("银两 +%d" % int(summary.get("coins", 0)))
    var raw_t: Variant = summary.get("treasures", [])
    if raw_t is Array:
        for tid in (raw_t as Array):
            if str(tid) != "":
                parts.append("灵宝「%s」" % _treasure_name(str(tid)))
    var raw_ing: Variant = summary.get("ingredients", {})
    if raw_ing is Dictionary:
        var ing: Dictionary = raw_ing as Dictionary
        for iid in ing:
            parts.append("%s×%d" % [_ingredient_name(str(iid)), int(ing[iid])])
    var raw_min: Variant = summary.get("minerals", {})
    if raw_min is Dictionary:
        var mins: Dictionary = raw_min as Dictionary
        for mid in mins:
            parts.append("%s×%d" % [_mineral_name(str(mid)), int(mins[mid])])
    var raw_eq: Variant = summary.get("equipment", [])
    if raw_eq is Array:
        for e in (raw_eq as Array):
            if e is Dictionary:
                var eid := str((e as Dictionary).get("id", ""))
                if eid != "":
                    parts.append("装备「%s」" % _equipment_name(eid, int((e as Dictionary).get("quality", 0))))
            elif e is String and str(e) != "":
                parts.append("装备「%s」" % _equipment_name(str(e)))
    if parts.is_empty():
        return "未见所得"
    return "、".join(PackedStringArray(parts))


func _summary_reward_text(res: Dictionary) -> String:
    var raw_loot: Variant = res.get("loot", {})
    var loot: Dictionary = raw_loot if raw_loot is Dictionary else {}
    if loot.is_empty():
        loot = {"fate": int(res.get("fate", 0)), "coins": int(res.get("coins", 0))}
        var tid := str(res.get("treasure", ""))
        if tid != "":
            loot["treasures"] = [tid]
    var txt := _loot_brief(loot)
    if txt == "未见所得":
        return "此行所得已入行囊。"
    return txt


# ============================================================
# QA 辅助（仅推进 UI，不发奖；奖励由真的节点流程发）
# ============================================================

func _debug_force_clear_current_node() -> void:
    if _mode != "theater":
        return
    if _current_index < 0 or _current_index >= _nodes.size():
        return
    _clear_node_and_continue(_current_index)


func _debug_force_clear_to_summary() -> void:
    if _mode != "theater":
        return
    var guard := 0
    while guard < 32:
        var run: Dictionary = GameState.get_secret_run()
        if not bool(run.get("active", false)):
            break
        var raw_nodes: Variant = run.get("nodes", [])
        if not (raw_nodes is Array):
            break
        var arr: Array = raw_nodes as Array
        var idx := int(run.get("index", 0))
        if idx >= arr.size():
            break
        GameState.secret_node_cleared(idx)
        guard += 1
    _reload_from_run()

# ============================================================
# 剧场页：横版长卷
# ============================================================

func _build_theater() -> void:
    _mode = "theater"
    _window = GameState.get_secret_window()
    var trial: Dictionary = ExpansionData.get_trial(_trial_id)
    if trial.is_empty():
        _mode = "select"
        _build_select()
        return
    _clear_root()
    UIStyle.add_bg(self, _page_bg(trial), 0.72)
    UIStyle.add_ambient(self, "dust", 18)
    _add_topbar(str(trial.get("name", "秘境")), "秘境试炼 · %s" % str(trial.get("subtitle", "")), "‹ 离开秘境", Callable(self, "_on_leave_pressed"), "第 %d / %d 幕" % [mini(_current_index + 1, maxi(1, _nodes.size())), _nodes.size()])
    _build_scroll_ribbon(trial)
    _build_scroll(trial)
    _build_current_panel(trial)


func _build_scroll_ribbon(trial: Dictionary) -> void:
    var total := _nodes.size()
    var done_n := 0
    for n in _nodes:
        if n is Dictionary and bool((n as Dictionary).get("done", false)):
            done_n += 1
    var left := UIStyle.label("秘 境 长 卷  ·  第 %d 幕" % mini(_current_index + 1, maxi(total, 1)), 18, UIStyle.C_GOLD)
    left.position = Vector2(30, 79)
    left.size = Vector2(300, 24)
    add_child(left)
    var mid := UIStyle.label("← 拖动长卷 / 滚动条，查看全程 →", 16, UIStyle.C_DIM)
    mid.position = Vector2(440, 81)
    mid.size = Vector2(400, 22)
    mid.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    add_child(mid)
    var right := UIStyle.label("已过 %d 幕 · 尚余 %d 幕" % [done_n, maxi(0, total - done_n)], 18, UIStyle.C_GOLD_L)
    right.position = Vector2(920, 79)
    right.size = Vector2(330, 24)
    right.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    add_child(right)


func _build_scroll(trial: Dictionary) -> void:
    _node_controls = []
    var n := _nodes.size()
    var canvas_w: float = maxf(1280.0, CANVAS_PAD * 2.0 + n * CARD_W + maxf(0.0, float(n - 1)) * NODE_GAP)
    var wrap := Control.new()
    wrap.name = "TheaterScrollWrap"
    wrap.position = Vector2(0, SCROLL_Y)
    wrap.size = Vector2(1280, SCROLL_H)
    wrap.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(wrap)

    var scroll := ScrollContainer.new()
    scroll.name = "RealmScroll"
    scroll.position = Vector2.ZERO
    scroll.size = Vector2(1280, SCROLL_H)
    scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    scroll.follow_focus = false
    scroll.clip_contents = true
    wrap.add_child(scroll)
    _scroll = scroll
    _style_hscroll(scroll)

    var canvas := Control.new()
    canvas.name = "ScrollCanvas"
    canvas.custom_minimum_size = Vector2(canvas_w, CANVAS_H)
    canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
    scroll.add_child(canvas)

    var pano_path := str(trial.get("bg", ""))
    if pano_path == "" or not ResourceLoader.exists(pano_path):
        pano_path = BG_MAIN if ResourceLoader.exists(BG_MAIN) else (BG_HUB if ResourceLoader.exists(BG_HUB) else "")
    var pano := TextureRect.new()
    pano.name = "Panorama"
    pano.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    pano.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    pano.texture = load(pano_path) if pano_path != "" and ResourceLoader.exists(pano_path) else null
    pano.mouse_filter = Control.MOUSE_FILTER_IGNORE
    canvas.add_child(pano)
    pano.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var trial_accent := _trial_accent(trial)
    var tint := ColorRect.new()
    tint.color = Color(trial_accent.r, trial_accent.g, trial_accent.b, 0.16)
    tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
    canvas.add_child(tint)
    tint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var shade := ColorRect.new()
    shade.color = Color(0.012, 0.018, 0.028, 0.62)
    shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
    canvas.add_child(shade)
    shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var centers: Array = []
    for i in range(n):
        centers.append(Vector2(CANVAS_PAD + i * (CARD_W + NODE_GAP) + CARD_W * 0.5, CARD_Y + CARD_H * 0.5))
    var painter := RoutePainter.new()
    painter.name = "RoutePainter"
    painter.centers = centers
    painter.current_index = _current_index
    painter.accent = trial_accent
    painter.position = Vector2.ZERO
    painter.size = Vector2(canvas_w, CANVAS_H)
    painter.mouse_filter = Control.MOUSE_FILTER_IGNORE
    canvas.add_child(painter)

    var hb := HBoxContainer.new()
    hb.name = "NodeRow"
    hb.position = Vector2(CANVAS_PAD, CARD_Y)
    hb.size = Vector2(n * CARD_W + maxf(0.0, float(n - 1)) * NODE_GAP, CARD_H)
    hb.add_theme_constant_override("separation", int(NODE_GAP))
    hb.mouse_filter = Control.MOUSE_FILTER_IGNORE
    canvas.add_child(hb)
    for i in range(n):
        var node: Dictionary = _nodes[i]
        var card := _make_scene_card(i, node, trial)
        hb.add_child(card)
        _node_controls.append(card)

    # 左右渐隐（盖在滚动层两端，不拦截输入）
    UIStyle.add_side_gradient(wrap, true, 0.92, 0.085)
    UIStyle.add_side_gradient(wrap, false, 0.92, 0.085)
    var top_line := ColorRect.new()
    top_line.color = Color(0.75, 0.62, 0.36, 0.45)
    top_line.position = Vector2.ZERO
    top_line.size = Vector2(1280, 2)
    top_line.mouse_filter = Control.MOUSE_FILTER_IGNORE
    wrap.add_child(top_line)


func _style_hscroll(s: ScrollContainer) -> void:
    var hb := s.get_h_scroll_bar()
    if hb == null:
        return
    hb.custom_minimum_size = Vector2(0, 8)
    var track := StyleBoxFlat.new()
    track.bg_color = Color(0.03, 0.045, 0.06, 0.65)
    track.set_corner_radius_all(5)
    track.anti_aliasing = false
    var grab := StyleBoxFlat.new()
    grab.bg_color = UIStyle.C_GOLD_D
    grab.set_corner_radius_all(5)
    grab.anti_aliasing = false
    var grab_h := StyleBoxFlat.new()
    grab_h.bg_color = UIStyle.C_GOLD
    grab_h.set_corner_radius_all(5)
    grab_h.anti_aliasing = false
    hb.add_theme_stylebox_override("scroll", track)
    hb.add_theme_stylebox_override("grabber", grab)
    hb.add_theme_stylebox_override("grabber_highlight", grab_h)
    hb.add_theme_stylebox_override("grabber_pressed", grab_h)


## 把当前节点滚动到视口中央（布局两帧后执行）。
func _scroll_to_current() -> void:
    if _scroll == null:
        return
    await get_tree().process_frame
    await get_tree().process_frame
    if not is_instance_valid(_scroll):
        return
    if _current_index < 0 or _current_index >= _node_controls.size():
        return
    var ctrl: Control = _node_controls[_current_index]
    if not is_instance_valid(ctrl):
        return
    var sc_rect := _scroll.get_global_rect()
    var c_rect := ctrl.get_global_rect()
    var target := _scroll.scroll_horizontal + int(round(c_rect.get_center().x - sc_rect.get_center().x))
    _scroll.scroll_horizontal = maxi(0, target)
    await get_tree().process_frame
    if is_instance_valid(_scroll):
        _scroll.scroll_horizontal = clampi(_scroll.scroll_horizontal, 0, int(_scroll.get_h_scroll_bar().max_value))


func _kind_meta(kind: String) -> Dictionary:
    match kind:
        "battle":
            return {"tag": "拦路灵兽", "glyph": "战", "color": "#e47b54"}
        "boss":
            return {"tag": "镇关之兽", "glyph": "魁", "color": "#e8a34a"}
        "loot":
            return {"tag": "灵材拾遗", "glyph": "拾", "color": "#7fbf8e"}
        "event":
            return {"tag": "山野奇遇", "glyph": "缘", "color": "#b8a4ea"}
        "treasure":
            return {"tag": "灵宝秘匣", "glyph": "宝", "color": "#eccf8a"}
    return {"tag": "未知之景", "glyph": "？", "color": "#d9d2bd"}


func _node_headline(node: Dictionary, trial: Dictionary) -> String:
    var kind := str(node.get("kind", "loot"))
    if kind == "battle" or kind == "boss":
        var eid := str(node.get("enemy_id", ""))
        if eid == "":
            eid = str(trial.get("beast_boss" if kind == "boss" else "beast_normal", ""))
        return _enemy_name(eid)
    if kind == "treasure":
        var tid := str(node.get("treasure", ""))
        if tid == "":
            tid = str(trial.get("treasure", ""))
        return _treasure_name(tid) if tid != "" else "灵宝秘匣"
    if kind == "event":
        return "缘法一问"
    if kind == "loot":
        return "山野遗珍"
    return "秘境一幕"


func _node_blurb(node: Dictionary, trial: Dictionary) -> String:
    match str(node.get("kind", "loot")):
        "battle":
            return "拦路灵兽，胜则前行。先掷骰定先手，再赴论剑台。"
        "boss":
            return "镇关之兽，成败在此一战。胜则试炼圆满。"
        "loot":
            return "山野遗珍，俯拾即是。得灵材与机缘，继续前行。"
        "event":
            return "山野奇遇，缘法自现。或得机缘，或试心性。"
        "treasure":
            return "秘匣静候有缘。开匣可得灵宝，已拥有则化作灵材。"
    return "秘境之景，且行且看。"


func _node_story(node: Dictionary, trial: Dictionary) -> String:
    var kind := str(node.get("kind", "loot"))
    var head := _node_headline(node, trial)
    match kind:
        "battle":
            return "「%s」拦于长卷之中。先掷骰定先手，再赴论剑台；胜则前行，败则此程止步。" % head
        "boss":
            return "「%s」镇守此境尽头。胜则试炼圆满，败则此行止步。" % head
        "loot":
            return "山野遗珍，俯拾即是。拾得灵材与机缘，便继续赶路。"
        "event":
            return "山野之间忽有奇遇。且看这一程的缘法，是得是失。"
        "treasure":
            return "秘匣静候有缘人。开匣可得灵宝「%s」；若已拥有，则化作灵材。" % head
    return "且行且看。"


func _node_art_path(node: Dictionary) -> String:
    var kind := str(node.get("kind", "loot"))
    if kind == "battle" or kind == "boss":
        var eid := str(node.get("enemy_id", ""))
        if eid == "":
            return ""
        var e: Dictionary = ExpansionData.get_enemy(eid)
        return str(e.get("face", ""))
    if kind == "treasure":
        var tid := str(node.get("treasure", ""))
        if tid == "":
            tid = str(ExpansionData.get_trial(_trial_id).get("treasure", ""))
        if tid == "":
            return ""
        return str(ExpansionData.get_treasure(tid).get("art", ""))
    return ""


func _node_emblem(node: Dictionary, accent: Color, size: float = 60.0) -> Control:
    var meta := _kind_meta(str(node.get("kind", "loot")))
    var box := UIStyle.panel(4, Color(0.03, 0.045, 0.06, 0.94), Color(accent.r, accent.g, accent.b, 0.85), 2, false)
    box.custom_minimum_size = Vector2(size, size)
    box.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    var art := _node_art_path(node)
    if art != "" and ResourceLoader.exists(art):
        var tr := UIStyle.icon(art, size - 8.0)
        tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
        tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
        tr.custom_minimum_size = Vector2(size - 8.0, size - 8.0)
        tr.size = Vector2(size - 8.0, size - 8.0)
        box.add_child(tr)
    else:
        box.add_child(UIStyle.brush(str(meta.get("glyph", "？")), int(size * 0.55), accent, HORIZONTAL_ALIGNMENT_CENTER, false))
    return box


func _scene_card_style(state: String, trial_accent: Color, accent: Color, hover: bool) -> StyleBoxFlat:
    var sb := StyleBoxFlat.new()
    sb.anti_aliasing = false
    if state == "current":
        sb.bg_color = Color(0.06, 0.08, 0.095, 0.97) if hover else Color(0.038, 0.055, 0.068, 0.95)
        sb.border_color = UIStyle.C_GOLD_L if hover else accent
        sb.set_border_width_all(3)
        sb.shadow_color = Color(accent.r, accent.g, accent.b, 0.35 if hover else 0.22)
        sb.shadow_size = 14 if hover else 10
        sb.shadow_offset = Vector2(0, 4)
    elif state == "done":
        sb.bg_color = Color(0.026, 0.043, 0.048, 0.93)
        sb.border_color = Color(0.36, 0.58, 0.5, 0.8)
        sb.set_border_width_all(2)
        sb.shadow_color = Color(0, 0, 0, 0.25)
        sb.shadow_size = 4
        sb.shadow_offset = Vector2(0, 2)
    else:
        sb.bg_color = Color(0.023, 0.033, 0.042, 0.88)
        sb.border_color = Color(0.28, 0.31, 0.32, 0.55)
        sb.set_border_width_all(2)
        sb.shadow_color = Color(0, 0, 0, 0.2)
        sb.shadow_size = 3
        sb.shadow_offset = Vector2(0, 2)
    return sb


func _make_scene_card(i: int, node: Dictionary, trial: Dictionary) -> Button:
    var is_current := i == _current_index
    var is_done := bool(node.get("done", false)) or i < _current_index
    var state := "current" if is_current else ("done" if is_done else "future")
    var kind := str(node.get("kind", "loot"))
    var meta := _kind_meta(kind)
    var accent := Color.from_string(str(meta.get("color", "#d9d2bd")), UIStyle.C_GOLD)
    var trial_accent := _trial_accent(trial)

    var card := Button.new()
    card.name = "SceneCard_%d" % i
    card.custom_minimum_size = Vector2(CARD_W, CARD_H)
    card.focus_mode = Control.FOCUS_NONE
    card.clip_contents = true
    card.disabled = not is_current
    card.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if is_current else Control.CURSOR_ARROW
    card.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    card.add_theme_stylebox_override("normal", _scene_card_style(state, trial_accent, accent, false))
    card.add_theme_stylebox_override("hover", _scene_card_style(state, trial_accent, accent, true))
    card.add_theme_stylebox_override("pressed", _scene_card_style(state, trial_accent, accent, true))
    card.add_theme_stylebox_override("disabled", _scene_card_style(state, trial_accent, accent, false))
    if is_current:
        card.pressed.connect(_enter_current_node)
        card.mouse_entered.connect(func(): Audio.play_sfx("ui_hover"))

    var mc := UIStyle.margin(12, 10, 12, 10)
    card.add_child(mc)
    mc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var v := UIStyle.vbox(4)
    mc.add_child(v)

    var top := UIStyle.hbox(4)
    top.add_child(UIStyle.label(_ordinal(i), 17, accent if is_current else (UIStyle.C_JADE_L if is_done else UIStyle.C_DIM)))
    var sp := Control.new()
    sp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    top.add_child(sp)
    var state_text := "当 前" if is_current else ("已 过" if is_done else "未 至")
    var state_col := UIStyle.C_GOLD_L if is_current else (UIStyle.C_JADE_L if is_done else UIStyle.C_DIM)
    top.add_child(UIStyle.label(state_text, 17, state_col))
    v.add_child(top)

    var head_row := UIStyle.hbox(10)
    head_row.add_child(_node_emblem(node, accent, 60))
    var tv := UIStyle.vbox(1)
    tv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    tv.add_child(UIStyle.label(str(meta.get("tag", "秘境之景")), 15, accent if not is_done else UIStyle.C_JADE_L))
    var head_l := UIStyle.brush(_node_headline(node, trial), 25, UIStyle.C_PARCH if not is_done else UIStyle.C_MIST, HORIZONTAL_ALIGNMENT_LEFT, false)
    head_l.custom_minimum_size.y = 32
    head_l.clip_text = true
    tv.add_child(head_l)
    head_row.add_child(tv)
    v.add_child(head_row)

    var blurb := UIStyle.label(_node_blurb(node, trial), 16, UIStyle.C_BONE if is_current else UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    blurb.custom_minimum_size = Vector2(207, 62)
    v.add_child(blurb)

    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
    v.add_child(fill)

    if is_current:
        v.add_child(UIStyle.divider(Color(accent.r, accent.g, accent.b, 0.45), 1))
    var cta := "进 入 此 景  ›" if is_current else ("已 过 此 景" if is_done else "未 至 此 景")
    var cta_panel := UIStyle.panel(6, Color(0.47, 0.115, 0.10, 0.96) if is_current else Color(0.035, 0.05, 0.06, 0.85), UIStyle.C_GOLD if is_current else Color(0.3, 0.32, 0.31, 0.55), 1, false)
    cta_panel.custom_minimum_size.y = 40
    var cta_l := UIStyle.label(cta, 19, UIStyle.C_PARCH if is_current else (UIStyle.C_JADE_L if is_done else UIStyle.C_DIM), null, HORIZONTAL_ALIGNMENT_CENTER)
    cta_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    cta_panel.add_child(cta_l)
    v.add_child(cta_panel)

    _ignore_mouse(mc)
    return card


func _build_current_panel(trial: Dictionary) -> void:
    if _current_index >= _nodes.size():
        return
    var node: Dictionary = _nodes[_current_index]
    var kind := str(node.get("kind", "loot"))
    var meta := _kind_meta(kind)
    var accent := Color.from_string(str(meta.get("color", "#d9d2bd")), UIStyle.C_GOLD)
    var trial_accent := _trial_accent(trial)

    var p := UIStyle.panel(12, Color(0.022, 0.035, 0.048, 0.95), Color(trial_accent.r, trial_accent.g, trial_accent.b, 0.65), 2)
    p.position = Vector2(28, 486)
    p.custom_minimum_size = Vector2(1224, 0)
    add_child(p)
    var h := UIStyle.hbox(16)
    p.add_child(h)
    var left := UIStyle.vbox(3)
    left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(left)

    var head_row := UIStyle.hbox(10)
    head_row.add_child(UIStyle.label("当 前 场 景  ·  第 %d / %d 幕" % [mini(_current_index + 1, _nodes.size()), _nodes.size()], 17, UIStyle.C_GOLD))
    head_row.add_child(UIStyle.label("· " + str(meta.get("tag", "")), 17, accent))
    if kind == "battle" or kind == "boss":
        var eid := str(node.get("enemy_id", ""))
        if eid == "":
            eid = str(trial.get("beast_boss" if kind == "boss" else "beast_normal", ""))
        var e: Dictionary = ExpansionData.get_enemy(eid)
        if not e.is_empty():
            head_row.add_child(UIStyle.label("· 气血 %d" % int(e.get("hp", 0)), 17, UIStyle.C_MIST))
    left.add_child(head_row)

    left.add_child(UIStyle.brush(_node_headline(node, trial), 30, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false))

    var story := UIStyle.label(_node_story(node, trial), 19, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    story.custom_minimum_size.x = 860
    left.add_child(story)

    if _last_result_text != "":
        var last_l := UIStyle.label("◇ " + _last_result_text, 17, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        last_l.custom_minimum_size.x = 860
        left.add_child(last_l)

    left.add_child(UIStyle.label("退出提示：未竟而退，视为放弃本次试炼，本周不可再入此境。", 16, UIStyle.C_EMBER_L))

    var rv := UIStyle.vbox(6)
    rv.custom_minimum_size.x = 236
    rv.alignment = BoxContainer.ALIGNMENT_CENTER
    _enter_btn = UIStyle.button("进 入 此 景", "primary", 25, 236)
    _enter_btn.custom_minimum_size.y = 56
    _enter_btn.pressed.connect(_enter_current_node)
    rv.add_child(_enter_btn)
    var leave := UIStyle.button("放弃试炼 · 离开", "ghost", 19, 236)
    leave.pressed.connect(_on_leave_pressed)
    rv.add_child(leave)
    h.add_child(rv)

    # 让面板按内容撑开高度（宽度固定 1224）
    p.size = Vector2(1224, p.get_combined_minimum_size().y)


class RoutePainter extends Control:
    var centers: Array = []
    var current_index: int = 0
    var accent: Color = Color(1, 1, 1)

    func _draw() -> void:
        if centers.size() < 2:
            return
        for i in range(centers.size() - 1):
            var a: Vector2 = centers[i]
            var b: Vector2 = centers[i + 1]
            if i < current_index:
                draw_line(a, b, Color(0.42, 0.72, 0.6, 0.75), 4.0, true)
            elif i == current_index:
                draw_dashed_line(a, b, Color(0.93, 0.82, 0.54, 0.95), 4.0, 12.0, true, true)
            else:
                draw_dashed_line(a, b, Color(0.45, 0.47, 0.48, 0.55), 2.0, 8.0, true, true)
        for i in range(centers.size()):
            var c: Vector2 = centers[i]
            var col := Color(0.42, 0.72, 0.6, 0.85) if i < current_index else (Color(0.93, 0.82, 0.54, 0.95) if i == current_index else Color(0.4, 0.42, 0.43, 0.5))
            draw_circle(c, 5.0 if i == current_index else 3.0, col)

# ============================================================
# 圆满总结页
# ============================================================

func _build_summary() -> void:
    _mode = "summary"
    _window = GameState.get_secret_window()
    _clear_root()
    var trial: Dictionary = ExpansionData.get_trial(_trial_id)
    var accent := _trial_accent(trial)
    UIStyle.add_bg(self, _page_bg(trial), 0.5)
    UIStyle.add_side_gradient(self, true, 0.5, 0.3)
    UIStyle.add_side_gradient(self, false, 0.5, 0.3)
    UIStyle.add_ambient(self, "dust", 26)

    var p := UIStyle.panel(24, Color(0.024, 0.036, 0.052, 0.965), UIStyle.C_GOLD_D, 2)
    p.position = Vector2(190, 30)
    p.size = Vector2(900, 660)
    add_child(p)
    var v := UIStyle.vbox(6)
    p.add_child(v)

    v.add_child(UIStyle.label("秘 境 试 炼  ·  圆 满", 18, UIStyle.C_GOLD, null, HORIZONTAL_ALIGNMENT_CENTER))
    var title := UIStyle.brush("试 炼 圆 满", 58, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, true)
    title.custom_minimum_size.y = 78
    v.add_child(title)
    v.add_child(UIStyle.label("%s · %s" % [str(trial.get("name", "")), str(trial.get("subtitle", ""))], 22, accent, null, HORIZONTAL_ALIGNMENT_CENTER))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    v.add_child(_build_summary_trail(trial))

    var desc := UIStyle.label(str(trial.get("desc", "")), 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    desc.custom_minimum_size.x = 800
    v.add_child(desc)

    var rp := UIStyle.panel(14, Color(0.04, 0.06, 0.076, 0.94), Color(accent.r, accent.g, accent.b, 0.6), 1, false)
    var rv := UIStyle.vbox(5)
    rp.add_child(rv)
    rv.add_child(UIStyle.label("圆 满 结 算", 21, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER))
    var reward_text := _summary_reward_text(_summary)
    var rl := UIStyle.label(reward_text, 24, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    rl.custom_minimum_size.x = 800
    rv.add_child(rl)
    var tid := str(trial.get("treasure", ""))
    if tid != "" and GameState.has_treasure(tid):
        rv.add_child(UIStyle.label("灵宝「%s」已入囊中" % _treasure_name(tid), 18, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER))
    v.add_child(rp)

    v.add_child(UIStyle.label("行程 %d / %d 幕 · 皆已过 · 沿途战利已随时入囊 · 本周此境已入，下周四 00:00 后可再入" % [_summary_nodes.size(), _summary_nodes.size()], 17, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER))

    var fill := Control.new()
    fill.size_flags_vertical = Control.SIZE_EXPAND_FILL
    v.add_child(fill)

    var row := UIStyle.hbox(14)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    var again := UIStyle.button("再 选 他 境", "secondary", 22, 200)
    again.pressed.connect(_on_summary_again)
    row.add_child(again)
    var home := UIStyle.button("返 回 落 雁 镇", "primary", 22, 200)
    home.pressed.connect(_on_summary_home)
    row.add_child(home)
    v.add_child(row)


func _on_summary_home() -> void:
    if app != null:
        app.show_screen("hub")


func _build_summary_trail(trial: Dictionary) -> HBoxContainer:
    var row := UIStyle.hbox(8)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    if _summary_nodes.is_empty():
        row.add_child(UIStyle.label("五 幕 皆 过  ·  圆 满", 20, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER))
        return row
    for i in range(_summary_nodes.size()):
        if i > 0:
            var conn := UIStyle.label("—", 18, UIStyle.C_GOLD_D)
            conn.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
            row.add_child(conn)
        var node: Dictionary = _summary_nodes[i]
        var meta := _kind_meta(str(node.get("kind", "loot")))
        var col := Color.from_string(str(meta.get("color", "#d9d2bd")), UIStyle.C_GOLD)
        var cell := UIStyle.vbox(2)
        cell.alignment = BoxContainer.ALIGNMENT_CENTER
        var box := UIStyle.panel(2, Color(0.04, 0.055, 0.07, 0.94), col, 2, false)
        box.custom_minimum_size = Vector2(42, 42)
        box.add_child(UIStyle.brush(str(meta.get("glyph", "？")), 26, col, HORIZONTAL_ALIGNMENT_CENTER, false))
        cell.add_child(box)
        cell.add_child(UIStyle.label(str(meta.get("tag", "秘境之景")), 15, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER))
        row.add_child(cell)
    return row