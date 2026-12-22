extends Control

var app: Control
var screen_params: Dictionary = {}
var _bm = null
var _state: Dictionary = {}
var _hero: Dictionary = {}
var _enemy: Dictionary = {}
var _is_lan: bool = false
var _is_host: bool = true
var _local_side: int = 0
var _enemy_id: String = "e1"
var _lan_config: Dictionary = {}
var _lan_started: bool = false
var _lan_dice_panel: Control = null
var _content: Control
var _fx_layer: Control
var _hand_views: Array = []
var _hand_sig: String = ""
var _selected_uid: String = ""
var _hover_uid: String = ""
var _busy: bool = false
var _waiting_for_host: bool = false
var _guest_state_ready: bool = false
var _waiting_initial: bool = false
var _request_timer: Timer
var _request_attempts: int = 0
var _result_shown: bool = false
var _reward_claimed: bool = false
var _return_requested: bool = false
var _remote_queue: Array = []
var _remote_draining: bool = false
var _incoming_queue: Array = []
var _incoming_draining: bool = false
var _shake_time: float = 0.0
var _shake_amp: float = 0.0
var _enemy_portrait_cache: String = ""
var _player_portrait_cache: String = ""

var _top_sub: Label
var _turn_l: Label
var _log_box: VBoxContainer
var _prompt_l: Label
var _enemy_panel: PanelContainer
var _enemy_name_l: Label
var _enemy_title_l: Label
var _enemy_hp_l: Label
var _enemy_hp_bar: PixelBar
var _enemy_status_flow: HFlowContainer
var _enemy_portrait: TextureRect
var _enemy_click: Button
var _intent_icon: TextureRect
var _intent_name_l: Label
var _intent_desc_l: Label
var _player_panel: PanelContainer
var _player_name_l: Label
var _player_title_l: Label
var _player_hp_l: Label
var _player_hp_bar: PixelBar
var _player_status_flow: HFlowContainer
var _player_portrait: TextureRect
var _qi_box: HBoxContainer
var _play_btn: Button
var _end_btn: Button
var _pill_btn: Button
var _pill_note: Label
var _surrender_btn: Button
var _pile_l: Label
var _cycle: int = 1
var _first_side: int = 0
var _secret_ctx: Dictionary = {}
var _event_battle: Dictionary = {}
var _battle_event_forced: String = ""
var _battle_event_done: bool = false
var _helper_reward_done: bool = false
var _event_loss_applied: bool = false
var _secret_fail_handled: bool = false
var _ally_status_l: Label
var _helper_status_l: Label

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _is_lan = bool(screen_params.get("lan", false))
    _cycle = maxi(1, int(screen_params.get("cycle", GameState.get_cycle())))
    _first_side = clampi(int(screen_params.get("first_side", 0)), 0, 1)
    _secret_ctx = screen_params.get("secret", {}) if screen_params.get("secret", {}) is Dictionary else {}
    _event_battle = screen_params.get("event_battle", {}) if screen_params.get("event_battle", {}) is Dictionary else {}
    _battle_event_forced = str(screen_params.get("force_battle_event", ""))
    if _is_lan:
        _is_host = Net.is_host
        _local_side = 0 if _is_host else 1
        _lan_config = screen_params.get("lan_config", {})
        _prepare_lan_placeholder()
    else:
        _is_host = true
        _local_side = 0
        _enemy_id = str(screen_params.get("enemy_id", "e1"))
        _hero = GameState.get_hero()
        _enemy = ExpansionData.get_enemy(_enemy_id)
        if _enemy.is_empty():
            _enemy = GameData.get_enemy(_enemy_id)
        _bm = BattleModel.new()
        _bm.setup({
            "mode": "ai", "hero_id": GameState.get_hero_id(), "player_name": GameState.get_player_name(),
            "enemy_id": _enemy_id, "meta": GameState.get_battle_bonuses(),
            "cycle": _cycle, "first_side": _first_side
        })
        _state = _bm.state
        if _state.get("log", []) is Array:
            var dlog: Array = _state["log"]
            dlog.append("掷骰定先手：%s" % ("对手抢得先机，先出手！" if _first_side == 1 else "你抢得先机。"))
            while dlog.size() > 40: dlog.pop_front()
    var bg_path := "res://assets/art/backgrounds/battle_bamboo.png"
    if not _is_lan:
        bg_path = str(_enemy.get("background", bg_path))
    UIStyle.add_bg(self, bg_path, 0.22)
    UIStyle.add_side_gradient(self, false, 0.0, 0.3)
    UIStyle.add_ambient(self, "ember", 16)
    _content = Control.new()
    _content.name = "BattleContent"
    _content.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _content.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_content)
    _fx_layer = Control.new()
    _fx_layer.name = "FxLayer"
    _fx_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _fx_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _fx_layer.z_index = 30
    add_child(_fx_layer)
    _build_ui()
    _refresh()
    _connect_battle_signals()
    if _is_lan:
        call_deferred("_open_lan_dice_panel")
    else:
        if int(_state.get("winner", -1)) != -1:
            call_deferred("_show_result")
        else:
            call_deferred("_opening_banner")
        if _battle_event_forced != "":
            call_deferred("_maybe_trigger_battle_event")

func _prepare_lan_placeholder() -> void:
    var h0 := str(_lan_config.get("host_hero", "mo"))
    var h1 := str(_lan_config.get("guest_hero", "su"))
    var d0: Dictionary = GameData.get_hero(h0)
    var d1: Dictionary = GameData.get_hero(h1)
    if d0.is_empty(): d0 = GameData.get_hero("mo"); h0 = "mo"
    if d1.is_empty(): d1 = GameData.get_hero("su"); h1 = "su"
    _hero = d0
    _enemy = d1
    var fs := clampi(int(_lan_config.get("first_side", 0)), 0, 1)
    var maxhp0: int = maxi(1, int(d0.get("hp", 0)) + _lan_loadout_bonus(0, "max_hp"))
    var maxhp1: int = maxi(1, int(d1.get("hp", 1)) + _lan_loadout_bonus(1, "max_hp"))
    _state = {
        "mode": "lan", "heroes": [h0, h1],
        "names": [str(_lan_config.get("host_name", "房主")), str(_lan_config.get("guest_name", "客人"))],
        "faces": [str(d0.get("face", "")), str(d1.get("face", ""))],
        "enemy_id": "", "background": "res://assets/art/backgrounds/battle_bamboo.png",
        "active": fs, "round": 1, "first_side": fs,
        "hp": [maxhp0, maxhp1],
        "max_hp": [maxhp0, maxhp1],
        "block": [0, 0], "qi": [0, 0], "max_qi": [int(d0.get("qi", 3)), int(d1.get("qi", 3))],
        "statuses": [_empty_status(), _empty_status()],
        "hands": [[], []], "draw_pile": [[], []], "discard_pile": [[], []], "exhaust_pile": [[], []],
        "enemy_intent": {}, "winner": -1, "pill_used_this_turn": false,
        "pill_used_this_turn_sides": [false, false],
        "pill_bags": [_lan_loadout_pills(0), _lan_loadout_pills(1)],
        "first_sword_used": [false, false], "first_block_used": [false, false], "first_pill_used": [false, false],
        "cards_played_this_turn": [0, 0], "types_played_this_turn": [{}, {}],
        "hand_counts": [0, 0], "log": ["—— 同袍论剑 · 三骰定先手 ——"],
        "metas": [_lan_loadout_bonuses(0), _lan_loadout_bonuses(1)],
        "meta": _lan_loadout_bonuses(0),
    }


func _lan_loadout(side: int) -> Dictionary:
    var key := "host_loadout" if side == 0 else "guest_loadout"
    var raw: Variant = _lan_config.get(key, {})
    if typeof(raw) == TYPE_DICTIONARY:
        return raw as Dictionary
    return {}


func _lan_loadout_bonuses(side: int) -> Dictionary:
    var raw: Variant = _lan_loadout(side).get("bonuses", {})
    if typeof(raw) == TYPE_DICTIONARY:
        return (raw as Dictionary).duplicate(true)
    return {}


func _lan_loadout_bonus(side: int, key: String) -> int:
    return int(_lan_loadout_bonuses(side).get(key, 0))


func _lan_loadout_pills(side: int) -> Array:
    var raw: Variant = _lan_loadout(side).get("pills", [])
    if typeof(raw) == TYPE_ARRAY:
        return (raw as Array).duplicate(true)
    return []


func _open_lan_dice_panel() -> void:
    if not _is_lan or _lan_dice_panel != null:
        return
    var hd: Variant = _lan_config.get("host_dice", [1, 1, 1])
    var gd: Variant = _lan_config.get("guest_dice", [1, 1, 1])
    var p: Control = load("res://scripts/ui/lan_dice_panel.gd").new()
    p.set("app", app)
    p.set("host_name", str(_lan_config.get("host_name", "房主")))
    p.set("guest_name", str(_lan_config.get("guest_name", "客人")))
    p.set("host_dice", (hd as Array).duplicate() if typeof(hd) == TYPE_ARRAY else [1, 1, 1])
    p.set("guest_dice", (gd as Array).duplicate() if typeof(gd) == TYPE_ARRAY else [1, 1, 1])
    p.set("first_side", clampi(int(_lan_config.get("first_side", 0)), 0, 1))
    p.set("local_side", _local_side)
    p.connect("confirmed", _on_lan_dice_confirmed)
    _lan_dice_panel = p
    app.open_modal(p)


func _on_lan_dice_confirmed() -> void:
    if _lan_started or not _is_lan:
        return
    _lan_started = true
    _lan_dice_panel = null
    if _is_host:
        _bm = BattleModel.new()
        _bm.setup({
            "mode": "lan",
            "hero_id": str(_lan_config.get("host_hero", "mo")),
            "player_name": str(_lan_config.get("host_name", "房主")),
            "opp_hero_id": str(_lan_config.get("guest_hero", "su")),
            "opp_name": str(_lan_config.get("guest_name", "客人")),
            "first_side": clampi(int(_lan_config.get("first_side", 0)), 0, 1),
            "host_loadout": _lan_loadout(0),
            "guest_loadout": _lan_loadout(1),
        })
        _state = _bm.state
        _refresh()
        call_deferred("_host_send_initial")
    else:
        _refresh()
        if not _guest_state_ready:
            call_deferred("_start_requesting_state")

func _empty_status() -> Dictionary:
    return {"strength": 0, "poison": 0, "vulnerable": 0, "weak": 0, "regen": 0, "stun": 0}

func _connect_battle_signals() -> void:
    if not _is_lan:
        return
    if _is_host:
        if not Net.remote_battle_action.is_connected(_on_remote_action):
            Net.remote_battle_action.connect(_on_remote_action)
    else:
        if not Net.battle_state.is_connected(_on_net_battle_state):
            Net.battle_state.connect(_on_net_battle_state)
        if not Net.battle_ended.is_connected(_on_net_battle_ended):
            Net.battle_ended.connect(_on_net_battle_ended)

func _opening_banner() -> void:
    await get_tree().create_timer(0.35).timeout
    _show_banner("论 剑 开 始", UIStyle.C_GOLD_L, 0.9)
    Audio.play_sfx("turn_start")

# ================= 界面构建 ===================
func _build_ui() -> void:
    var band := ColorRect.new()
    band.color = Color(0.022, 0.032, 0.046, 0.88)
    band.position = Vector2(0, 0)
    band.size = Vector2(1280, 56)
    band.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _content.add_child(band)
    var bl := ColorRect.new()
    bl.color = UIStyle.C_GOLD_D
    bl.position = Vector2(0, 56)
    bl.size = Vector2(1280, 2)
    bl.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _content.add_child(bl)
    var brand := UIStyle.brush("论剑台", 34, UIStyle.C_GOLD_L)
    brand.position = Vector2(22, 6)
    brand.size = Vector2(132, 44)
    brand.add_theme_constant_override("outline_size", 3)
    _content.add_child(brand)
    _top_sub = UIStyle.label("", 20, UIStyle.C_MIST)
    _top_sub.position = Vector2(146, 16)
    _top_sub.size = Vector2(420, 28)
    _content.add_child(_top_sub)
    _turn_l = UIStyle.label("第 1 回合 · 你的回合", 24, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER)
    _turn_l.position = Vector2(440, 12)
    _turn_l.size = Vector2(420, 34)
    _content.add_child(_turn_l)
    var help_b := UIStyle.button("指引", "ghost", 20, 74)
    help_b.position = Vector2(1052, 9)
    help_b.size = Vector2(76, 40)
    help_b.custom_minimum_size = Vector2(76, 40)
    help_b.pressed.connect(func():
        if not app.has_modal():
            app.open_help("battle")
    )
    _content.add_child(help_b)
    _surrender_btn = UIStyle.button("认输", "ghost", 20, 74)
    _surrender_btn.position = Vector2(1136, 9)
    _surrender_btn.size = Vector2(76, 40)
    _surrender_btn.custom_minimum_size = Vector2(76, 40)
    _surrender_btn.pressed.connect(_on_surrender_pressed)
    _content.add_child(_surrender_btn)

    # 战报
    var lp := UIStyle.panel(10, Color(0.025, 0.039, 0.055, 0.8), Color(0.43, 0.37, 0.26, 0.72), 1, false)
    lp.position = Vector2(432, 68)
    lp.size = Vector2(414, 156)
    _content.add_child(lp)
    var lv := UIStyle.vbox(2)
    lp.add_child(lv)
    var lh := UIStyle.hbox(6)
    lh.add_child(UIStyle.label("江 湖 战 报", 18, UIStyle.C_GOLD))
    var lsp := Control.new()
    lsp.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    lh.add_child(lsp)
    lh.add_child(UIStyle.label("以武证道", 16, UIStyle.C_DIM))
    lv.add_child(lh)
    lv.add_child(UIStyle.divider(Color(0.4, 0.34, 0.24, 0.55), 1))
    _log_box = UIStyle.vbox(1)
    _log_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
    lv.add_child(_log_box)

    _prompt_l = UIStyle.label("", 20, UIStyle.C_GOLD_L, null, HORIZONTAL_ALIGNMENT_CENTER, true, true)
    _prompt_l.position = Vector2(432, 232)
    _prompt_l.size = Vector2(414, 62)
    _content.add_child(_prompt_l)

    _build_enemy_panel()
    _build_player_panel()
    _build_side_controls()
    _ally_status_l = UIStyle.label("", 17, UIStyle.C_CINNABAR_L, null, HORIZONTAL_ALIGNMENT_LEFT, true, true)
    _ally_status_l.position = Vector2(858, 354)
    _ally_status_l.size = Vector2(224, 54)
    _ally_status_l.visible = false
    _content.add_child(_ally_status_l)
    _helper_status_l = UIStyle.label("", 17, UIStyle.C_JADE_L, null, HORIZONTAL_ALIGNMENT_LEFT, true, true)
    _helper_status_l.position = Vector2(858, 390)
    _helper_status_l.size = Vector2(224, 54)
    _helper_status_l.visible = false
    _content.add_child(_helper_status_l)

func _build_enemy_panel() -> void:
    _enemy_panel = UIStyle.panel(12, Color(0.027, 0.042, 0.058, 0.9), Color(0.5, 0.41, 0.26, 0.85), 2)
    _enemy_panel.position = Vector2(858, 66)
    _enemy_panel.size = Vector2(400, 286)
    _enemy_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _content.add_child(_enemy_panel)
    var h := UIStyle.hbox(12)
    _enemy_panel.add_child(h)
    _enemy_portrait = TextureRect.new()
    _enemy_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    _enemy_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    _enemy_portrait.custom_minimum_size = Vector2(126, 260)
    _enemy_portrait.size = Vector2(126, 260)
    _enemy_portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
    h.add_child(_enemy_portrait)
    var ev := UIStyle.vbox(3)
    ev.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(ev)
    var nr := UIStyle.hbox(7)
    _enemy_name_l = UIStyle.brush("", 40, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    _enemy_name_l.custom_minimum_size.y = 46
    _enemy_name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _enemy_name_l.clip_text = true
    _enemy_name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    nr.add_child(_enemy_name_l)
    _enemy_title_l = UIStyle.label("", 19, UIStyle.C_GOLD)
    _enemy_title_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    nr.add_child(_enemy_title_l)
    ev.add_child(nr)
    var hp_row := UIStyle.hbox(6)
    hp_row.add_child(UIStyle.ui_icon("hp", 20))
    _enemy_hp_l = UIStyle.label("0 / 0", 19, UIStyle.C_PARCH)
    _enemy_hp_l.custom_minimum_size.x = 78
    hp_row.add_child(_enemy_hp_l)
    _enemy_hp_bar = PixelBar.new()
    _enemy_hp_bar.fill_color = Color(0.6, 0.19, 0.16)
    _enemy_hp_bar.fill_hi = Color(0.9, 0.34, 0.26)
    _enemy_hp_bar.custom_minimum_size = Vector2(110, 18)
    _enemy_hp_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hp_row.add_child(_enemy_hp_bar)
    ev.add_child(hp_row)
    _enemy_status_flow = HFlowContainer.new()
    _enemy_status_flow.add_theme_constant_override("h_separation", 6)
    _enemy_status_flow.add_theme_constant_override("v_separation", 2)
    _enemy_status_flow.custom_minimum_size.y = 26
    ev.add_child(_enemy_status_flow)
    var ip := UIStyle.panel(7, Color(0.035, 0.05, 0.065, 0.86), Color(0.55, 0.45, 0.27, 0.6), 1, false)
    ip.size_flags_vertical = Control.SIZE_EXPAND_FILL
    var ih := UIStyle.hbox(7)
    ip.add_child(ih)
    _intent_icon = UIStyle.icon("", 30)
    _intent_icon.custom_minimum_size = Vector2(30, 30)
    ih.add_child(_intent_icon)
    var iv := UIStyle.vbox(1)
    iv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _intent_name_l = UIStyle.label("", 19, UIStyle.C_GOLD_L)
    iv.add_child(_intent_name_l)
    _intent_desc_l = UIStyle.label("", 17, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    _intent_desc_l.custom_minimum_size.x = 190
    iv.add_child(_intent_desc_l)
    ih.add_child(iv)
    ev.add_child(ip)
    _enemy_click = Button.new()
    _enemy_click.flat = true
    _enemy_click.focus_mode = Control.FOCUS_NONE
    _enemy_click.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    _enemy_click.position = Vector2(858, 66)
    _enemy_click.size = Vector2(400, 286)
    _enemy_click.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
    _enemy_click.pressed.connect(_on_enemy_clicked)
    _content.add_child(_enemy_click)
    _update_enemy_hit_style()

func _build_player_panel() -> void:
    _player_panel = UIStyle.panel(10, Color(0.027, 0.042, 0.058, 0.9), Color(0.5, 0.41, 0.26, 0.85), 2)
    _player_panel.position = Vector2(20, 302)
    _player_panel.size = Vector2(414, 164)
    _player_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _content.add_child(_player_panel)
    var h := UIStyle.hbox(10)
    _player_panel.add_child(h)
    _player_portrait = TextureRect.new()
    _player_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    _player_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    _player_portrait.custom_minimum_size = Vector2(104, 142)
    _player_portrait.size = Vector2(104, 142)
    _player_portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
    h.add_child(_player_portrait)
    var pv := UIStyle.vbox(2)
    pv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    h.add_child(pv)
    var nr := UIStyle.hbox(7)
    _player_name_l = UIStyle.brush("", 34, UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_LEFT, false)
    _player_name_l.custom_minimum_size.y = 40
    _player_name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    _player_name_l.clip_text = true
    _player_name_l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
    nr.add_child(_player_name_l)
    _player_title_l = UIStyle.label("", 18, UIStyle.C_GOLD)
    _player_title_l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    nr.add_child(_player_title_l)
    pv.add_child(nr)
    var hp_row := UIStyle.hbox(6)
    hp_row.add_child(UIStyle.ui_icon("hp", 20))
    _player_hp_l = UIStyle.label("0 / 0", 19, UIStyle.C_PARCH)
    _player_hp_l.custom_minimum_size.x = 78
    hp_row.add_child(_player_hp_l)
    _player_hp_bar = PixelBar.new()
    _player_hp_bar.fill_color = Color(0.22, 0.55, 0.42)
    _player_hp_bar.fill_hi = Color(0.5, 0.86, 0.68)
    _player_hp_bar.custom_minimum_size = Vector2(100, 18)
    _player_hp_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hp_row.add_child(_player_hp_bar)
    pv.add_child(hp_row)
    var qr := UIStyle.hbox(4)
    var ql := UIStyle.label("内力", 18, UIStyle.C_MIST)
    ql.custom_minimum_size.x = 40
    qr.add_child(ql)
    _qi_box = UIStyle.hbox(2)
    qr.add_child(_qi_box)
    pv.add_child(qr)
    _player_status_flow = HFlowContainer.new()
    _player_status_flow.add_theme_constant_override("h_separation", 6)
    _player_status_flow.add_theme_constant_override("v_separation", 2)
    pv.add_child(_player_status_flow)

func _build_side_controls() -> void:
    _play_btn = UIStyle.button("选择手牌", "primary", 22, 166)
    _play_btn.position = Vector2(1090, 356)
    _play_btn.size = Vector2(166, 48)
    _play_btn.custom_minimum_size = Vector2(166, 48)
    _play_btn.pressed.connect(_on_play_pressed)
    _content.add_child(_play_btn)
    _end_btn = UIStyle.button("结 束 回 合", "primary", 23, 166)
    _end_btn.position = Vector2(1090, 412)
    _end_btn.size = Vector2(166, 54)
    _end_btn.custom_minimum_size = Vector2(166, 54)
    _end_btn.pressed.connect(_on_end_turn_pressed)
    _content.add_child(_end_btn)
    _pill_btn = UIStyle.button("丹 囊", "jade", 21, 166)
    _pill_btn.position = Vector2(1090, 474)
    _pill_btn.size = Vector2(166, 48)
    _pill_btn.custom_minimum_size = Vector2(166, 48)
    _pill_btn.pressed.connect(_on_pill_pressed)
    _content.add_child(_pill_btn)
    _pill_note = UIStyle.label("切磋不携丹药", 18, UIStyle.C_DIM, null, HORIZONTAL_ALIGNMENT_CENTER)
    _pill_note.position = Vector2(1090, 482)
    _pill_note.size = Vector2(166, 26)
    _pill_note.visible = false
    _content.add_child(_pill_note)
    _pile_l = UIStyle.label("", 18, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER)
    _pile_l.position = Vector2(1090, 534)
    _pile_l.size = Vector2(166, 86)
    _content.add_child(_pile_l)

# ================= 刷新 UI ===================
func _card_entry(uid: String) -> Dictionary:
    var hand: Array = _state.get("hands", [[], []])[_local_side]
    for e in hand:
        if str(e.get("uid", "")) == uid:
            return e
    return {}

func _can_afford(entry: Dictionary) -> bool:
    var c: Dictionary = GameData.get_card(str(entry.get("id", "")))
    if c.is_empty():
        return false
    return int(c.get("cost", 0)) <= int(_state.get("qi", [0, 0])[_local_side])

func _local_pill_bag() -> Array:
    var bags: Variant = _state.get("pill_bags", [])
    if typeof(bags) == TYPE_ARRAY and (bags as Array).size() > _local_side:
        var b: Variant = (bags as Array)[_local_side]
        if typeof(b) == TYPE_ARRAY:
            return b as Array
    return []


func _pill_used_this_turn() -> bool:
    if _is_lan:
        var flags: Variant = _state.get("pill_used_this_turn_sides", [false, false])
        if typeof(flags) == TYPE_ARRAY and (flags as Array).size() > _local_side:
            return bool((flags as Array)[_local_side])
        return false
    return bool(_state.get("pill_used_this_turn", false))


## 客人本地丹囊与房主权威 state 对齐：收到状态后，离场的丹药 = 自己刚才服下的，扣本地丹囊。
func _reconcile_lan_guest_pills(new_state: Dictionary) -> void:
    if not _is_lan or _is_host:
        return
    var old_bags: Variant = _state.get("pill_bags", [])
    var new_bags: Variant = new_state.get("pill_bags", [])
    if typeof(old_bags) != TYPE_ARRAY or typeof(new_bags) != TYPE_ARRAY:
        return
    if (old_bags as Array).size() <= 1 or (new_bags as Array).size() <= 1:
        return
    var old_arr: Variant = (old_bags as Array)[1]
    var new_arr: Variant = (new_bags as Array)[1]
    if typeof(old_arr) != TYPE_ARRAY or typeof(new_arr) != TYPE_ARRAY:
        return
    var new_uids: Dictionary = {}
    for raw_e in (new_arr as Array):
        if typeof(raw_e) == TYPE_DICTIONARY:
            new_uids[str((raw_e as Dictionary).get("uid", ""))] = true
    for raw_e in (old_arr as Array):
        if typeof(raw_e) != TYPE_DICTIONARY:
            continue
        var uid := str((raw_e as Dictionary).get("uid", ""))
        if uid != "" and not new_uids.has(uid):
            GameState.consume_pill(uid)


func _local_can_act() -> bool:
    if _state.is_empty():
        return false
    if _is_lan and not _lan_started:
        return false
    if int(_state.get("winner", -1)) != -1 or _result_shown:
        return false
    if _busy or _waiting_for_host:
        return false
    if _is_lan and not _is_host and not _guest_state_ready:
        return false
    return int(_state.get("active", 0)) == _local_side

func _refresh() -> void:
    if _state.is_empty():
        return
    var me := _local_side
    var opp := 1 - me
    var heroes: Array = _state.get("heroes", ["mo", "su"])
    var me_hero: Dictionary = GameData.get_hero(str(heroes[me])) if heroes.size() > me else {}
    var opp_hero: Dictionary = GameData.get_hero(str(heroes[opp])) if (not _is_lan and false) else {}
    var opp_title := ""
    var opp_portrait := ""
    var opp_is_enemy := not _is_lan
    if opp_is_enemy:
        var ed: Dictionary = ExpansionData.get_enemy(_enemy_id)
        if ed.is_empty(): ed = GameData.get_enemy(_enemy_id)
        var raw_title := str(ed.get("title", ""))
        var _tparts := raw_title.split(" · ")
        if _tparts.size() > 1:
            raw_title = str(_tparts[_tparts.size() - 1])
        opp_title = raw_title
        opp_portrait = str(ed.get("portrait", ""))
    else:
        var od: Dictionary = GameData.get_hero(str(heroes[opp])) if heroes.size() > opp else {}
        opp_title = str(od.get("title", ""))
        opp_portrait = str(od.get("portrait", ""))
    var me_name := str(me_hero.get("name", ""))
    var me_title := str(me_hero.get("title", ""))
    if _is_lan:
        me_name = str(_state.get("names", ["", ""])[me])
        me_title = "%s · %s" % [str(me_hero.get("name", "")), str(me_hero.get("title", ""))]
    else:
        me_title = "%s · %s" % [str(me_hero.get("title", "")), str(_state.get("names", ["", ""])[me])]
    var e_name := str(_state.get("names", ["", ""])[opp])
    if opp_is_enemy:
        e_name = str(ExpansionData.get_enemy(_enemy_id).get("name", e_name))
    _player_name_l.text = me_name
    _player_title_l.text = me_title
    _enemy_name_l.text = e_name
    _enemy_title_l.text = opp_title
    if opp_portrait != "" and opp_portrait != _enemy_portrait_cache:
        _enemy_portrait_cache = opp_portrait
        if ResourceLoader.exists(opp_portrait):
            _enemy_portrait.texture = load(opp_portrait)
    var mpp := str(me_hero.get("portrait", ""))
    if mpp != "" and mpp != _player_portrait_cache:
        _player_portrait_cache = mpp
        if ResourceLoader.exists(mpp):
            _player_portrait.texture = load(mpp)
    _enemy_hp_l.text = "%d / %d" % [int(_state.hp[opp]), int(_state.max_hp[opp])]
    _enemy_hp_bar.set_values(float(_state.hp[opp]), float(_state.max_hp[opp]))
    _player_hp_l.text = "%d / %d" % [int(_state.hp[me]), int(_state.max_hp[me])]
    _player_hp_bar.set_values(float(_state.hp[me]), float(_state.max_hp[me]))
    _fill_status_flow(_enemy_status_flow, opp)
    _fill_status_flow(_player_status_flow, me)
    UIStyle.clean(_qi_box)
    var qi := int(_state.qi[me])
    var max_qi := int(_state.max_qi[me])
    var orb_count := maxi(3, maxi(qi, 1))
    for i in range(mini(orb_count, 9)):
        var lit := i < qi
        var oi := UIStyle.ui_icon("qi", 23, Color(1, 1, 1, 1) if lit else Color(0.38, 0.42, 0.41, 0.6))
        _qi_box.add_child(oi)
    if qi > 9:
        _qi_box.add_child(UIStyle.label("+%d" % (qi - 9), 18, UIStyle.C_GOLD_L))
    _refresh_intent(opp)
    _refresh_logs()
    _sync_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()
    _turn_l.text = "第 %d 回合 · %s" % [int(_state.get("round", 1)), "你的回合" if int(_state.get("active", 0)) == me else "对方回合"]
    if int(_state.get("winner", -1)) != -1:
        _turn_l.text = "论 剑 已 毕"
    if _is_lan:
        _top_sub.text = "同袍论剑 · %s 对 %s" % [str(_state.names[0]), str(_state.names[1])]
    elif not _secret_ctx.is_empty():
        var trd: Dictionary = ExpansionData.get_trial(str(_secret_ctx.get("trial_id", "")))
        _top_sub.text = "秘境试炼 · %s · %s" % [str(trd.get("name", "")), str(_enemy.get("name", ""))]
    elif not _event_battle.is_empty():
        _top_sub.text = "江湖奇遇 · %s" % str(_event_battle.get("title", "战书"))
    else:
        var ed2: Dictionary = ExpansionData.get_enemy(_enemy_id)
        _top_sub.text = "周目 %d · %s" % [_cycle, str(ed2.get("name", ""))]
    _refresh_extra_status()

func _fill_status_flow(flow: HFlowContainer, side: int) -> void:
    UIStyle.clean(flow)
    var block := int(_state.block[side])
    if block > 0:
        flow.add_child(_status_chip("block", "护盾 %d" % block, Color(0.72, 0.83, 0.95)))
    var st: Dictionary = _state.statuses[side]
    for k in GameData.STATUS_ORDER:
        var val := int(st.get(k, 0))
        if val <= 0:
            continue
        var info: Dictionary = GameData.STATUS_INFO.get(k, {})
        flow.add_child(_status_chip(str(k), "%s %d" % [str(info.get("name", k)), val], Color.from_string(str(info.get("color", "#d9d2bd")), UIStyle.C_BONE)))
    if flow.get_child_count() == 0:
        flow.add_child(UIStyle.label("无状态", 16, Color(0.45, 0.49, 0.48, 0.7)))

func _status_chip(icon_name: String, text: String, color: Color) -> HBoxContainer:
    var h := UIStyle.hbox(3)
    h.mouse_filter = Control.MOUSE_FILTER_IGNORE
    h.add_child(UIStyle.ui_icon(icon_name, 22))
    h.add_child(UIStyle.label(text, 17, color))
    return h

func _refresh_intent(opp: int) -> void:
    if _is_lan:
        var count := int(_state.get("hand_counts", [0, 0])[opp])
        _intent_name_l.text = "同袍 · 对手手牌 %d 张" % count
        _intent_desc_l.text = "以武会友，点到为止。对方回合时静候其变。" if int(_state.active) != _local_side else "对方已按剑而立，轮到你出招。"
        var lip := "res://assets/art/ui/lan.png"
        if ResourceLoader.exists(lip):
            _intent_icon.texture = load(lip)
        return
    var intent: Dictionary = _state.get("enemy_intent", {})
    if intent.is_empty():
        _intent_name_l.text = "意图 · 不可测"
        _intent_desc_l.text = "对方尚未显露招式。"
        _intent_icon.texture = null
        return
    _intent_name_l.text = "意图 · %s" % str(intent.get("name", ""))
    _intent_desc_l.text = str(intent.get("desc", ""))
    var ip := "res://assets/art/ui/%s.png" % str(intent.get("icon", "sword"))
    if ResourceLoader.exists(ip):
        _intent_icon.texture = load(ip)

func _refresh_logs() -> void:
    UIStyle.clean(_log_box)
    var logs: Array = _state.get("log", [])
    var start := maxi(0, logs.size() - 4)
    for i in range(start, logs.size()):
        var l := UIStyle.label(str(logs[i]), 16, UIStyle.C_BONE if i == logs.size() - 1 else Color(0.72, 0.74, 0.68, 0.85))
        l.custom_minimum_size.x = 392
        l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        l.clip_text = true
        l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
        l.mouse_filter = Control.MOUSE_FILTER_IGNORE
        _log_box.add_child(l)

func _sync_hand() -> void:
    var hand: Array = []
    var hh: Array = _state.get("hands", [[], []])
    if hh.size() > _local_side:
        hand = hh[_local_side]
    var uids := PackedStringArray()
    for e in hand:
        var cid := str(e.get("id", ""))
        if cid != "" and cid != "hidden":
            uids.append(str(e.get("uid", "")))
    var sig := "|".join(uids)
    if sig != _hand_sig:
        _hand_sig = sig
        for cv in _hand_views:
            _content.remove_child(cv)
            cv.queue_free()
        _hand_views.clear()
        for e in hand:
            var cid := str(e.get("id", ""))
            if cid == "" or cid == "hidden":
                continue
            var cv := CardView.new()
            cv.setup(str(e.get("uid", "")), cid, true)
            cv.clicked.connect(_on_card_clicked)
            cv.right_clicked.connect(_on_card_right_clicked)
            cv.hovered.connect(_on_card_hovered)
            cv.unhovered.connect(_on_card_unhovered)
            _content.add_child(cv)
            _hand_views.append(cv)
        if _selected_uid != "" and not uids.has(_selected_uid):
            _selected_uid = ""
            _hover_uid = ""
    var qi := int(_state.get("qi", [0, 0])[_local_side])
    for cv in _hand_views:
        var ce := _card_entry(cv.uid)
        cv.set_affordable(_can_afford(ce))
    _layout_hand()

func _layout_hand() -> void:
    var n := _hand_views.size()
    if n == 0:
        return
    var hand_x := 150.0
    var hand_w := 930.0
    var base_y := 478.0
    var step := 178.0
    var start_x := 0.0
    if n <= 5:
        var total := 166.0 + float(n - 1) * step
        start_x = hand_x + (hand_w - total) * 0.5
    else:
        step = (hand_w - 166.0) / float(n - 1)
        start_x = hand_x
    for i in range(n):
        var cv: CardView = _hand_views[i]
        var y := base_y
        if cv.uid == _hover_uid:
            y -= 10.0
        if cv.uid == _selected_uid:
            y -= 28.0
        cv.position = Vector2(roundf(start_x + float(i) * step), roundf(y))
        cv.z_index = 22 if cv.uid == _selected_uid else (20 if cv.uid == _hover_uid else 5 + i)
        cv.set_selected(cv.uid == _selected_uid)

func _refresh_controls() -> void:
    var can_act := _local_can_act()
    _end_btn.disabled = not can_act
    _end_btn.text = "结 束 回 合"
    if not can_act:
        if _busy or _waiting_for_host:
            _end_btn.text = "等 待 中"
        elif int(_state.get("winner", -1)) != -1:
            _end_btn.text = "论 剑 已 毕"
        elif int(_state.get("active", 0)) != _local_side:
            _end_btn.text = "对 方 回 合"
    var sel_entry := _card_entry(_selected_uid) if _selected_uid != "" else {}
    var can_play := can_act and not sel_entry.is_empty() and _can_afford(sel_entry)
    _play_btn.disabled = not can_play
    _play_btn.text = "出 牌" if not sel_entry.is_empty() else "选择手牌"
    _surrender_btn.disabled = _result_shown or _busy or _waiting_for_host or _waiting_initial
    _pill_note.visible = false
    _pill_btn.visible = true
    var pc := _local_pill_bag().size() if _is_lan else GameState.get_pill_count()
    var used := _pill_used_this_turn()
    _pill_btn.disabled = (not can_act) or used or pc <= 0
    if used:
        _pill_btn.text = "丹囊 · 已服丹"
    elif pc <= 0:
        _pill_btn.text = "丹 囊 · 空"
    else:
        _pill_btn.text = "丹 囊 · %d 枚" % pc
    var piles: Array = _state.get("draw_pile", [[], []])
    var discs: Array = _state.get("discard_pile", [[], []])
    var exhs: Array = _state.get("exhaust_pile", [[], []])
    var dn: int = int(piles[_local_side].size()) if piles.size() > _local_side else 0
    var dc: int = int(discs[_local_side].size()) if discs.size() > _local_side else 0
    var ex: int = int(exhs[_local_side].size()) if exhs.size() > _local_side else 0
    _pile_l.text = "牌堆  %d\n弃牌  %d\n消耗  %d" % [dn, dc, ex]

func _refresh_prompt() -> void:
    var col := UIStyle.C_GOLD_L
    var text := ""
    if _result_shown:
        text = ""
    elif _busy or _waiting_for_host:
        text = "凝神出招……"
    elif _is_lan and not _is_host and not _guest_state_ready:
        text = "正在进入论剑……"
    elif int(_state.get("winner", -1)) != -1:
        text = ""
    elif int(_state.get("active", 0)) != _local_side:
        text = "对方回合 · 看清意图，静候其变"
        col = UIStyle.C_MIST
    elif _selected_uid != "":
        var e := _card_entry(_selected_uid)
        var c: Dictionary = GameData.get_card(str(e.get("id", "")))
        if c.is_empty():
            text = ""
        elif _can_afford(e):
            text = "已选【%s】— %s" % [str(c.get("name", "")), "点击敌人或按「出牌」" if str(c.get("target", "enemy")) == "enemy" else "按「出牌」施展"]
        else:
            text = "内力不足，无法施展【%s】" % str(c.get("name", ""))
            col = UIStyle.C_CINNABAR_L
    else:
        text = "点击手牌选择招式 · 双击可快速出牌"
        col = UIStyle.C_MIST
    _prompt_l.text = text
    _prompt_l.add_theme_color_override("font_color", col)

func _update_enemy_hit_style() -> void:
    if _enemy_click == null:
        return
    var highlight := false
    if _selected_uid != "":
        var e := _card_entry(_selected_uid)
        var c: Dictionary = GameData.get_card(str(e.get("id", "")))
        highlight = str(c.get("target", "")) == "enemy" and _local_can_act()
    var empty := StyleBoxFlat.new()
    empty.bg_color = Color(0, 0, 0, 0)
    empty.border_color = Color(0, 0, 0, 0)
    empty.set_border_width_all(0)
    empty.anti_aliasing = false
    var hov := StyleBoxFlat.new()
    hov.bg_color = Color(0, 0, 0, 0)
    hov.border_color = UIStyle.C_GOLD_L if highlight else Color(UIStyle.C_GOLD.r, UIStyle.C_GOLD.g, UIStyle.C_GOLD.b, 0.35)
    hov.set_border_width_all(2)
    hov.anti_aliasing = false
    var nrm := empty
    if highlight:
        nrm = hov.duplicate()
    _enemy_click.add_theme_stylebox_override("normal", nrm)
    _enemy_click.add_theme_stylebox_override("hover", hov)
    _enemy_click.add_theme_stylebox_override("pressed", hov)
    _enemy_click.add_theme_stylebox_override("focus", StyleBoxEmpty.new())

# ================= 交互 ===================
func _on_card_hovered(uid: String) -> void:
    _hover_uid = uid
    _layout_hand()

func _on_card_unhovered(uid: String) -> void:
    if _hover_uid == uid:
        _hover_uid = ""
        _layout_hand()

func _on_card_right_clicked(_uid: String) -> void:
    _clear_selection()

func _clear_selection() -> void:
    _selected_uid = ""
    _hover_uid = ""
    _layout_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()

func _explain_cant_act() -> void:
    if _result_shown or int(_state.get("winner", -1)) != -1:
        return
    if _busy or _waiting_for_host:
        app.toast("稍候，对方正在回应。", "info", 1.2)
    elif int(_state.get("active", 0)) != _local_side:
        app.toast("现在是对方回合。", "info", 1.2)
    elif _is_lan and not _is_host and not _guest_state_ready:
        app.toast("正在进入战局…", "info", 1.2)
    else:
        app.toast("此刻无法行动。", "info", 1.2)

func _on_card_clicked(uid: String, double_click: bool) -> void:
    if _result_shown or int(_state.get("winner", -1)) != -1:
        return
    if not _local_can_act():
        _explain_cant_act()
        return
    var entry := _card_entry(uid)
    if entry.is_empty():
        return
    var c: Dictionary = GameData.get_card(str(entry.get("id", "")))
    if c.is_empty():
        return
    if not _can_afford(entry):
        app.toast("内力不足，无法施展【%s】" % str(c.get("name", "")), "warn", 1.5)
        Audio.play_sfx("error")
        return
    _selected_uid = uid
    _hover_uid = uid
    if double_click:
        _try_play_selected()
        return
    Audio.play_sfx("ui_click")
    _layout_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()

func _on_enemy_clicked() -> void:
    if _selected_uid == "":
        return
    if not _local_can_act():
        _explain_cant_act()
        return
    var entry := _card_entry(_selected_uid)
    var c: Dictionary = GameData.get_card(str(entry.get("id", "")))
    if c.is_empty():
        return
    if str(c.get("target", "enemy")) == "enemy":
        _try_play_selected()
    else:
        app.toast("此招不指向敌人，请按「出牌」施展。", "info", 1.4)

func _on_play_pressed() -> void:
    if _selected_uid == "":
        app.toast("请先选择一张手牌。", "info", 1.2)
        return
    _try_play_selected()

func _try_play_selected() -> void:
    if _selected_uid == "":
        return
    if not _local_can_act():
        _explain_cant_act()
        return
    var entry := _card_entry(_selected_uid)
    if entry.is_empty():
        return
    if not _can_afford(entry):
        app.toast("内力不足。", "warn", 1.4)
        Audio.play_sfx("error")
        return
    var uid := _selected_uid
    _selected_uid = ""
    _hover_uid = ""
    _layout_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()
    if _is_lan:
        if _is_host:
            _host_local_play(uid)
        else:
            _guest_send_action({"type": "play_card", "uid": uid})
    else:
        _ai_play(uid)

func _on_pill_pressed() -> void:
    if _result_shown or int(_state.get("winner", -1)) != -1:
        return
    if not _local_can_act():
        _explain_cant_act()
        return
    if _pill_used_this_turn():
        app.toast("本回合已服用过丹药。", "info", 1.4)
        Audio.play_sfx("error")
        return
    var pills: Array = _local_pill_bag().duplicate(true) if _is_lan else GameState.get_pills()
    if pills.is_empty():
        app.toast("丹囊空空，可去百草丹房炼几枚丹药。", "info", 2.0)
        return
    _open_pill_drawer(pills)

func _open_pill_drawer(pills: Array) -> void:
    var p := UIStyle.panel(24, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_JADE, 2)
    p.custom_minimum_size = Vector2(680, 0)
    var v := UIStyle.vbox(8)
    p.add_child(v)
    var head := UIStyle.hbox(8)
    var title := UIStyle.brush("丹 囊", 48, UIStyle.C_JADE_L, HORIZONTAL_ALIGNMENT_LEFT, false)
    title.custom_minimum_size.y = 52
    head.add_child(title)
    var hs := UIStyle.label("每回合限服一枚 · 不耗内力 · 服用后消耗", 19, UIStyle.C_MIST)
    hs.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    hs.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
    head.add_child(hs)
    v.add_child(head)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var scroll := ScrollContainer.new()
    scroll.custom_minimum_size = Vector2(0, mini(400, 84 * pills.size() + 8))
    scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
    scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
    UIStyle.style_scroll(scroll)
    v.add_child(scroll)
    var list := UIStyle.vbox(5)
    list.custom_minimum_size.x = 622
    list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    scroll.add_child(list)
    for entry in pills:
        var pid := str(entry.get("id", ""))
        var q := int(entry.get("quality", 0))
        var pill: Dictionary = GameData.get_pill(pid)
        if pill.is_empty():
            continue
        var qc := UIStyle.quality_color(q)
        var row := UIStyle.panel(8, Color(0.03, 0.045, 0.06, 0.9), Color(0.38, 0.34, 0.26, 0.65), 1, false)
        var rh := UIStyle.hbox(10)
        row.add_child(rh)
        rh.add_child(UIStyle.icon(str(pill.get("art", "")), 60))
        var cv := UIStyle.vbox(0)
        cv.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        var tr := UIStyle.hbox(6)
        tr.add_child(UIStyle.label(str(pill.get("name", "")), 25, UIStyle.C_PARCH))
        tr.add_child(UIStyle.label("· %s" % str(GameData.QUALITY_NAMES[clampi(q, 0, 3)]), 20, qc))
        cv.add_child(tr)
        var dd := UIStyle.label(GameData.get_pill_description(pid, q), 18, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
        dd.custom_minimum_size.x = 412
        cv.add_child(dd)
        rh.add_child(cv)
        var useb := UIStyle.button("服 用", "jade", 21, 100)
        useb.custom_minimum_size.y = 44
        useb.pressed.connect(_on_pill_chosen.bind(entry))
        rh.add_child(useb)
        list.add_child(row)
    var foot := UIStyle.hbox(8)
    foot.alignment = BoxContainer.ALIGNMENT_END
    var note := UIStyle.label("本回合尚未服用丹药，可择一枚服下。", 18, UIStyle.C_DIM)
    note.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    foot.add_child(note)
    var closeb := UIStyle.button("收好丹囊", "ghost", 21, 130)
    closeb.pressed.connect(func(): app.close_modal())
    foot.add_child(closeb)
    v.add_child(foot)
    app.open_modal(p)

func _on_pill_chosen(entry: Dictionary) -> void:
    app.close_modal(false)
    if _is_lan:
        _lan_use_pill(entry)
    else:
        _ai_use_pill(entry)

func _ai_use_pill(entry: Dictionary) -> void:
    if _is_lan:
        return
    if _busy or not _local_can_act():
        _explain_cant_act()
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var uid := str(entry.get("uid", ""))
    var res: Dictionary = _bm.use_pill(uid, str(entry.get("id", "")), int(entry.get("quality", 0)))
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "丹药无法服用")), "warn")
        Audio.play_sfx("error")
        _refresh()
        return
    GameState.consume_pill(uid)
    await _commit_state(res.state, res.events)
    _after_commit()

func _lan_use_pill(entry: Dictionary) -> void:
    if _busy or not _local_can_act():
        _explain_cant_act()
        return
    var uid := str(entry.get("uid", ""))
    if uid == "":
        return
    if not _is_host:
        _guest_send_action({"type": "use_pill", "uid": uid})
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var res: Dictionary = _bm.use_pill(uid, "", 0, 0)
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "丹药无法服用")), "warn")
        Audio.play_sfx("error")
        _refresh()
        return
    GameState.consume_pill(uid)
    _broadcast_state(_bm.get_public_state(1), res.get("events", []), "")
    await _commit_state(res.state, res.events)
    _after_host_commit()

func _on_end_turn_pressed() -> void:
    if not _local_can_act():
        _explain_cant_act()
        return
    _selected_uid = ""
    _hover_uid = ""
    _layout_hand()
    if _is_lan:
        if _is_host:
            _host_local_end()
        else:
            _guest_send_action({"type": "end_turn"})
    else:
        _ai_end_turn()

func _on_surrender_pressed() -> void:
    if _result_shown:
        return
    if _busy or _waiting_for_host or _waiting_initial:
        app.toast("稍候片刻，待这一招落定。", "info", 1.2)
        return
    if _is_lan:
        app.confirm("认输？", "认输将判对方赢得此局，并一同返回房间。切磋不记修为。", "认输", Callable(self, "_do_surrender"), "继续战斗", true)
    else:
        var leave_body := "此战尚未分出胜负。离开不会记录胜败，也不会获得悬赏奖励。"
        if not _secret_ctx.is_empty():
            leave_body = "离开将放弃本次秘境试炼，本周不可再入。"
        elif not _event_battle.is_empty():
            leave_body = "离开视同战败，将按战书约定扣除机缘与资源。"
        app.confirm("离开论剑台？", leave_body, "离开", Callable(self, "_leave_ai_battle"), "继续战斗", true)

func _do_surrender() -> void:
    if _result_shown:
        return
    if not _is_lan:
        _leave_ai_battle()
        return
    if _is_host:
        _bm.state["winner"] = 1
        _bm.state["log"].append("房主认输，客人赢得了这场切磋。")
        _state = _bm.state
        if _state.log.size() > 40:
            _state.log.pop_front()
        _broadcast_state(_bm.get_public_state(1), [], "")
        Net.send_battle_end({"winner": 1})
        _busy = false
        _show_result()
    else:
        if not _local_can_act() and not _busy:
            return
        _waiting_for_host = true
        Net.send_battle_action({"type": "surrender"})
        _refresh()

func _leave_ai_battle() -> void:
    if not _secret_ctx.is_empty():
        GameState.abandon_secret_run()
        app.show_screen("secret_realm", {"trial_id": str(_secret_ctx.get("trial_id", "")), "failed": true})
        return
    if not _event_battle.is_empty():
        if not _event_loss_applied:
            _event_loss_applied = true
            Events.apply_duel_loss(_event_battle)
        app.show_screen("hub")
        return
    app.show_screen("hub")

func _retry_ai_with_dice() -> void:
    app.open_dice_roll("掷骰定先手", "再战 · 周目 %d" % _cycle, func(first_side: int):
        app.show_screen("battle", {"enemy_id": _enemy_id, "first_side": first_side, "cycle": _cycle})
    )

func _on_escape() -> void:
    if _result_shown:
        return
    if _selected_uid != "":
        _clear_selection()
        return
    _on_surrender_pressed()

func _on_surrender_escape() -> void:
    _on_escape()

func _process(delta: float) -> void:
    if _shake_time > 0.0:
        _shake_time -= delta
        if _shake_time > 0.0:
            _content.position = Vector2(randf_range(-_shake_amp, _shake_amp), randf_range(-_shake_amp, _shake_amp))
        else:
            _content.position = Vector2.ZERO

# ================= 出牌与回合动作 ===================
func _ai_play(uid: String) -> void:
    if _busy or not _local_can_act():
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var res: Dictionary = _bm.play_card(uid)
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "此招不可行")), "warn")
        Audio.play_sfx("error")
        _refresh()
        return
    await _commit_state(res.state, res.events)
    _after_commit()

func _ai_end_turn() -> void:
    if _busy or not _local_can_act():
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var res: Dictionary = _bm.end_turn()
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "无法结束回合")), "warn")
        _refresh()
        return
    await _commit_state(res.state, res.events)
    _after_commit()

func _host_local_play(uid: String) -> void:
    if _busy or not _local_can_act():
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var res: Dictionary = _bm.play_card(uid)
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "此招不可行")), "warn")
        Audio.play_sfx("error")
        _refresh()
        return
    _broadcast_state(_bm.get_public_state(1), res.events, "")
    await _commit_state(res.state, res.events)
    _after_host_commit()

func _host_local_end() -> void:
    if _busy or not _local_can_act():
        return
    _busy = true
    _refresh_controls()
    _refresh_prompt()
    var res: Dictionary = _bm.end_turn()
    if not res.get("ok", false):
        _busy = false
        app.toast(str(res.get("error", "无法结束回合")), "warn")
        _refresh()
        return
    _broadcast_state(_bm.get_public_state(1), res.events, "")
    await _commit_state(res.state, res.events)
    _after_host_commit()

func _after_commit() -> void:
    if int(_state.get("winner", -1)) != -1 and not _result_shown:
        _show_result()
        return
    if not _is_lan and not _result_shown:
        call_deferred("_maybe_trigger_battle_event")

func _maybe_trigger_battle_event() -> void:
    if _battle_event_done or _is_lan or _result_shown or _busy:
        return
    if app.has_modal():
        return
    if not _secret_ctx.is_empty() or not _event_battle.is_empty():
        return
    if int(_state.get("round", 1)) < 2 and _battle_event_forced == "":
        return
    if int(_state.get("active", 0)) != 0:
        return
    _battle_event_done = true
    if get_node_or_null("/root/Events") == null:
        return
    Events.maybe_battle_event(self, _battle_event_forced)

func apply_battle_helper(helper: Dictionary) -> void:
    if _is_lan or _bm == null:
        return
    var res: Dictionary = _bm.add_helper(helper.duplicate(true))
    if bool(res.get("ok", true)):
        _state = _bm.state
        _refresh()
        app.toast("获得战友：%s" % str(helper.get("name", "")), "success", 1.8)

func apply_battle_ally(ally: Dictionary) -> void:
    if _is_lan or _bm == null:
        return
    var res: Dictionary = _bm.add_enemy_ally(ally.duplicate(true))
    if bool(res.get("ok", true)):
        _state = _bm.state
        _refresh()
        app.toast("敌方援手现身：%s" % str(ally.get("name", "")), "warn", 1.8)

func _refresh_extra_status() -> void:
    if _ally_status_l == null:
        return
    var ally: Dictionary = _state.get("enemy_ally", {}) if _state.get("enemy_ally", {}) is Dictionary else {}
    var has_ally: bool = not ally.is_empty() and int(ally.get("hp", 0)) > 0
    _ally_status_l.visible = has_ally
    if has_ally:
        _ally_status_l.text = "敌方援手 · %s\nHP %d / %d · 每回合 %d 伤" % [str(ally.get("name", "")), int(ally.get("hp", 0)), int(ally.get("max_hp", 0)), int(ally.get("attack", 0))]
    var helper: Dictionary = _state.get("helper", {}) if _state.get("helper", {}) is Dictionary else {}
    var has_helper: bool = not helper.is_empty()
    _helper_status_l.visible = has_helper
    if has_helper:
        _helper_status_l.text = "战友 · %s\n每回合助战 %d 伤" % [str(helper.get("name", "")), int(helper.get("attack", 0))]

func _after_host_commit() -> void:
    if int(_state.get("winner", -1)) != -1:
        Net.send_battle_end({"winner": int(_state.winner)})
        _show_result()

func _commit_state(new_state: Dictionary, events: Array) -> void:
    _busy = true
    await _animate_events(events)
    _state = new_state
    _busy = false
    _waiting_for_host = false
    _refresh()

func _guest_send_action(action: Dictionary) -> void:
    if not _local_can_act():
        _explain_cant_act()
        return
    _selected_uid = ""
    _hover_uid = ""
    _waiting_for_host = true
    _layout_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()
    Net.send_battle_action(action)

# ================= 局域网传输 ===================
func _host_send_initial() -> void:
    await get_tree().create_timer(0.4).timeout
    if not is_inside_tree() or not _is_lan or not _is_host:
        return
    _broadcast_state(_bm.get_public_state(1), [], "")

func _start_requesting_state() -> void:
    _waiting_initial = true
    _guest_state_ready = false
    _request_attempts = 0
    if _request_timer != null:
        _request_timer.stop()
        _request_timer.queue_free()
    _request_timer = Timer.new()
    _request_timer.wait_time = 0.45
    _request_timer.one_shot = false
    add_child(_request_timer)
    _request_timer.timeout.connect(_request_state_tick)
    _request_timer.start()
    call_deferred("_request_state_tick")

func _request_state_tick() -> void:
    if not _waiting_initial:
        if _request_timer != null:
            _request_timer.stop()
        return
    _request_attempts += 1
    if _request_attempts > 24:
        if _request_timer != null:
            _request_timer.stop()
        _prompt_l.text = "未收到战局 · 请退出后重新进入房间"
        _prompt_l.add_theme_color_override("font_color", UIStyle.C_CINNABAR_L)
        app.toast("未能取得战局状态，请返回房间后再试。", "warn")
        return
    if Net.phase == "in_battle":
        Net.send_battle_action({"type": "request_state"})

func _on_net_battle_state(data: Dictionary) -> void:
    if not _is_lan or _is_host:
        return
    if not (data is Dictionary):
        return
    _incoming_queue.append(data)
    if not _incoming_draining:
        _drain_incoming_queue()

func _drain_incoming_queue() -> void:
    _incoming_draining = true
    while not _incoming_queue.is_empty() and is_inside_tree():
        var data: Dictionary = _incoming_queue.pop_front()
        var st = data.get("state", {})
        if not (st is Dictionary) or st.is_empty():
            continue
        var evs: Array = data.get("events", [])
        var tmsg := str(data.get("toast", ""))
        if _waiting_initial:
            _waiting_initial = false
            _guest_state_ready = true
            if _request_timer != null:
                _request_timer.stop()
            _busy = true
            await _animate_events(evs)
            _state = st
            _busy = false
            _refresh()
        else:
            _reconcile_lan_guest_pills(st)
            await _commit_state(st, evs)
            _guest_state_ready = true
        if tmsg != "":
            app.toast(tmsg, "warn", 1.6)
        if int(_state.get("winner", -1)) != -1 and not _result_shown:
            _show_result()
    _incoming_draining = false

func _on_net_battle_ended(result: Dictionary) -> void:
    if not _is_lan or _is_host:
        return
    if _incoming_draining or not _incoming_queue.is_empty():
        return
    if int(_state.get("winner", -1)) == -1 and not _result_shown:
        var w := int(result.get("winner", -1))
        if w >= 0:
            _state["winner"] = w
            _refresh()
            _show_result()

func _broadcast_state(view_state: Dictionary, events: Array, toast_text: String = "") -> void:
    if not (_is_lan and _is_host):
        return
    Net.send_battle_state({
        "state": view_state,
        "events": _sanitize_events(events, 1),
        "toast": toast_text
    })

func _sanitize_events(events: Array, recipient: int) -> Array:
    var out: Array = []
    for ev in events:
        var e: Dictionary = (ev as Dictionary).duplicate(true)
        if str(e.get("type", "")) == "draw" and int(e.get("side", -1)) != recipient:
            e["cards"] = []
            e["uids"] = []
            e["hidden"] = true
        out.append(e)
    return out

func _on_remote_action(action: Dictionary) -> void:
    if not _is_lan or not _is_host:
        return
    if not (action is Dictionary):
        return
    var typ := str(action.get("type", ""))
    if typ == "request_state":
        if _bm == null:
            return
        _broadcast_state(_bm.get_public_state(1), [], "")
        return
    _remote_queue.append(action.duplicate(true))
    if not _remote_draining:
        _drain_remote_queue()

func _drain_remote_queue() -> void:
    _remote_draining = true
    while not _remote_queue.is_empty() and is_inside_tree():
        var action: Dictionary = _remote_queue.pop_front()
        await _handle_remote_action(action)
        if int(_state.get("winner", -1)) != -1:
            _remote_queue.clear()
            break
    _remote_draining = false

func _handle_remote_action(action: Dictionary) -> void:
    if not _is_lan or not _is_host or _bm == null:
        return
    if _result_shown or int(_bm.state.get("winner", -1)) != -1:
        _broadcast_state(_bm.get_public_state(1), [], "")
        return
    var typ := str(action.get("type", ""))
    if typ == "surrender":
        _bm.state["winner"] = 0
        _bm.state["log"].append("客人认输，你赢得了这场切磋。")
        if _bm.state.log.size() > 40:
            _bm.state.log.pop_front()
        _state = _bm.state
        _broadcast_state(_bm.get_public_state(1), [], "")
        Net.send_battle_end({"winner": 0})
        _busy = false
        _waiting_for_host = false
        _refresh()
        _show_result()
        return
    if int(_bm.state.get("active", 0)) != 1:
        _broadcast_state(_bm.get_public_state(1), [], "还没轮到你出招。")
        return
    var res: Dictionary
    if typ == "play_card":
        res = _bm.play_card(str(action.get("uid", "")))
    elif typ == "end_turn":
        res = _bm.end_turn()
    elif typ == "use_pill":
        res = _bm.use_pill(str(action.get("uid", "")), "", 0, 1)
    else:
        _broadcast_state(_bm.get_public_state(1), [], "无法识别的操作。")
        return
    if not res.get("ok", false):
        _broadcast_state(_bm.get_public_state(1), [], str(res.get("error", "此招不可行。")))
        return
    var evs: Array = res.get("events", [])
    _broadcast_state(_bm.get_public_state(1), evs, "")
    await _commit_state(res.state, evs)
    if int(_state.get("winner", -1)) != -1:
        Net.send_battle_end({"winner": int(_state.winner)})
        _show_result()

# ================= 演出 ===================
func _show_banner(text: String, color: Color = UIStyle.C_GOLD_L, dur: float = 0.8, size: int = 68) -> void:
    if _fx_layer == null:
        return
    var l := UIStyle.brush(text, size, color, HORIZONTAL_ALIGNMENT_CENTER, true)
    l.position = Vector2(240, 214)
    l.size = Vector2(800, 96)
    l.modulate.a = 0.0
    l.z_index = 1
    _fx_layer.add_child(l)
    var tw := create_tween()
    tw.tween_property(l, "modulate:a", 1.0, 0.12)
    tw.tween_interval(maxf(0.12, dur - 0.34))
    tw.tween_property(l, "modulate:a", 0.0, 0.22)
    tw.tween_callback(l.queue_free)

func _target_anchor(side: int) -> Vector2:
    if side == _local_side:
        return Vector2(252, 300)
    return Vector2(1010, 210)

func _spawn_float(text: String, color: Color, side: int, font_size: int = 30) -> void:
    if _fx_layer == null:
        return
    var l := UIStyle.label(text, font_size, color, null, HORIZONTAL_ALIGNMENT_CENTER, true)
    var anchor := _target_anchor(side)
    l.position = anchor + Vector2(randf_range(-30.0, 30.0), randf_range(-14.0, 10.0))
    l.size = Vector2(180, 42)
    l.pivot_offset = Vector2(90, 21)
    l.z_index = 2
    _fx_layer.add_child(l)
    var tw := create_tween().set_parallel(true)
    tw.tween_property(l, "position:y", l.position.y - 46.0, 0.62)
    tw.tween_property(l, "modulate:a", 0.0, 0.62).set_delay(0.25)
    tw.chain().tween_callback(l.queue_free)

func _flash_portrait(side: int, color: Color) -> void:
    var tr: TextureRect = _player_portrait if side == _local_side else _enemy_portrait
    if tr == null:
        return
    var tw := create_tween()
    tw.tween_property(tr, "modulate", color, 0.06)
    tw.tween_property(tr, "modulate", Color.WHITE, 0.2)

func _shake(amount: float) -> void:
    if not bool(GameState.get_setting("screen_shake", true)):
        return
    _shake_time = 0.16
    _shake_amp = amount

func _animate_events(events: Array) -> void:
    if events.is_empty():
        return
    var draw_sounded := false
    for ev in events:
        if not is_inside_tree():
            return
        var typ := str(ev.get("type", ""))
        match typ:
            "turn_start":
                if int(ev.get("side", 0)) == _local_side:
                    if int(ev.get("round", 1)) > 1 or _state.get("mode", "") == "lan":
                        _show_banner("你的回合", UIStyle.C_GOLD_L, 0.55, 56)
                        Audio.play_sfx("turn_start")
                        await get_tree().create_timer(0.12).timeout
                else:
                    _show_banner("对 方 回 合", UIStyle.C_CINNABAR_L, 0.62, 58)
                    Audio.play_sfx("enemy_turn")
                    await get_tree().create_timer(0.2).timeout
            "enemy_action":
                _show_banner("「%s」" % str(ev.get("name", "")), UIStyle.C_GOLD_L, 0.7, 58)
                Audio.play_sfx("enemy_turn")
                await get_tree().create_timer(0.2).timeout
            "play_card":
                Audio.play_sfx("card_play")
                await get_tree().create_timer(0.07).timeout
                if int(ev.get("side", 0)) == _local_side:
                    _spawn_float("【%s】" % str(ev.get("name", "")), UIStyle.C_GOLD_L, int(ev.get("side", 0)), 24)
            "pill":
                _show_banner("丹成 · %s" % str(ev.get("name", "")), UIStyle.C_JADE_L, 0.6, 52)
                Audio.play_sfx("heal")
                await get_tree().create_timer(0.22).timeout
            "damage":
                _handle_damage_event(ev)
                var lost := int(ev.get("hp_loss", 0))
                if lost > 0:
                    await get_tree().create_timer(0.17).timeout
                else:
                    await get_tree().create_timer(0.04).timeout
            "heal":
                var ha := int(ev.get("amount", 0))
                if ha > 0:
                    _spawn_float("+%d" % ha, Color(0.55, 0.9, 0.7), int(ev.get("target", 0)), 30)
                    Audio.play_sfx("heal")
                    await get_tree().create_timer(0.08).timeout
            "block":
                var ba := int(ev.get("amount", 0))
                if ba > 0:
                    _spawn_float("+%d 护盾" % ba, Color(0.72, 0.84, 0.96), int(ev.get("target", 0)), 23)
                    Audio.play_sfx("block")
            "status":
                var d := int(ev.get("delta", 0))
                if d > 0:
                    var sinfo: Dictionary = GameData.STATUS_INFO.get(str(ev.get("status", "")), {})
                    var sn := str(sinfo.get("name", ev.get("status", "")))
                    var sc := Color.from_string(str(sinfo.get("color", "#d9d2bd")), UIStyle.C_BONE)
                    _spawn_float("%s +%d" % [sn, d], sc, int(ev.get("target", 0)), 23)
                    Audio.play_sfx("buff")
            "cleanse":
                _spawn_float("清心", Color(0.65, 0.9, 0.84), int(ev.get("side", 0)), 24)
            "qi":
                if int(ev.get("delta", 0)) > 0 and int(ev.get("side", 0)) == _local_side:
                    _spawn_float("内力 +%d" % int(ev.get("delta", 0)), Color(0.55, 0.84, 0.9), int(ev.get("side", 0)), 22)
            "draw":
                if not draw_sounded and (int(ev.get("side", 0)) == _local_side or not bool(ev.get("hidden", false))):
                    Audio.play_sfx("card_draw")
                    draw_sounded = true
            "stun_skip":
                _spawn_float("定身 · 跳过回合", UIStyle.C_GOLD_L, int(ev.get("side", 0)), 24)
                await get_tree().create_timer(0.12).timeout
            "game_over":
                await get_tree().create_timer(0.14).timeout
            _:
                pass

func _handle_damage_event(ev: Dictionary) -> void:
    var target := int(ev.get("target", 0))
    var lost := int(ev.get("hp_loss", 0))
    var blocked := int(ev.get("blocked", 0))
    var src := str(ev.get("source", "attack"))
    if lost > 0:
        var col := Color(1.0, 0.46, 0.36) if src == "attack" else Color(0.78, 0.58, 0.95)
        _spawn_float("-%d" % lost, col, target, 34 if lost >= 10 else 29)
        _flash_portrait(target, Color(1.0, 0.56, 0.48))
        if src == "poison":
            Audio.play_sfx("poison")
        elif src == "lose_hp":
            Audio.play_sfx("hit")
        else:
            Audio.play_sfx("slash" if int(ev.get("amount", 0)) >= 8 else "hit")
        if target == _local_side:
            _shake(minf(7.0, 2.5 + float(lost) * 0.35))
    elif blocked > 0:
        _spawn_float("格挡 -%d" % blocked, Color(0.72, 0.84, 0.96), target, 24)
        Audio.play_sfx("block")
    if blocked > 0 and lost > 0:
        _spawn_float("护盾 -%d" % blocked, Color(0.72, 0.84, 0.96), target, 20)

# ================= 结算 ===================
func _show_result() -> void:
    if _result_shown:
        return
    var winner := int(_state.get("winner", -1))
    if winner < 0:
        return
    _result_shown = true
    _selected_uid = ""
    _hover_uid = ""
    _layout_hand()
    _refresh_controls()
    _refresh_prompt()
    _update_enemy_hit_style()
    var me_won := winner == _local_side
    Audio.play_sfx("victory" if me_won else "defeat")
    var is_secret := not _secret_ctx.is_empty()
    var is_event := not _event_battle.is_empty()
    var loss_lines: Array = []
    if not _is_lan and not me_won:
        if is_secret:
            if not _secret_fail_handled:
                _secret_fail_handled = true
                GameState.abandon_secret_run()
        elif is_event:
            if not _event_loss_applied:
                _event_loss_applied = true
                var lr: Dictionary = Events.apply_duel_loss(_event_battle)
                loss_lines = lr.get("lines", []) as Array
        else:
            GameState.record_defeat(_enemy_id)
    var root := Control.new()
    root.name = "ResultOverlay"
    root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root.mouse_filter = Control.MOUSE_FILTER_STOP
    root.z_index = 40
    add_child(root)
    var dim := ColorRect.new()
    dim.color = Color(0.01, 0.014, 0.022, 0.79)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    dim.mouse_filter = Control.MOUSE_FILTER_STOP
    root.add_child(dim)
    var cc := CenterContainer.new()
    cc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root.add_child(cc)
    var border := UIStyle.C_GOLD if me_won else UIStyle.C_CINNABAR
    var panel := UIStyle.panel(30, Color(0.04, 0.056, 0.078, 0.985), border, 2)
    panel.custom_minimum_size = Vector2(660, 0)
    cc.add_child(panel)
    var v := UIStyle.vbox(10)
    panel.add_child(v)
    var kick := ""
    var title_text := ""
    if _is_lan:
        kick = "同 袍 论 剑  ·  切 磋 已 毕"
        title_text = "同 袍 论 剑  ·  胜" if me_won else "惜 败 一 招"
    elif is_secret:
        kick = "秘 境 试 炼  ·  战 果"
        title_text = "试 炼 得 胜" if me_won else "试 炼 未 竟"
    elif is_event:
        kick = "江 湖 奇 遇  ·  战 书"
        title_text = "战 书 已 胜" if me_won else "战 书 未 竟"
    elif me_won:
        kick = "江 湖 悬 赏  ·  圆 满"
        title_text = "论 剑 已 胜"
    else:
        kick = "江 湖 悬 赏  ·  暂 败"
        title_text = "一 梦 未 竟"
    v.add_child(UIStyle.label(kick, 20, UIStyle.C_GOLD if me_won else UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER))
    var title := UIStyle.brush(title_text, 68, UIStyle.C_GOLD_L if me_won else UIStyle.C_PARCH, HORIZONTAL_ALIGNMENT_CENTER, true)
    title.custom_minimum_size.y = 80
    v.add_child(title)
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    var sub := ""
    if _is_lan:
        sub = "胜者：%s   ·   切磋不记修为，唯留侠名。" % str(_state.names[winner])
    elif me_won:
        sub = "%s · %s 已败在你手下。" % [str(_enemy.get("name", "")), str(_enemy.get("title", ""))]
    elif is_secret:
        sub = "秘境试炼未竟，此间试炼已止，须待下周四再来。"
    elif is_event:
        sub = "江湖战书 · %s" % str(_event_battle.get("title", "战书"))
    else:
        sub = "胜败乃兵家常事。调息片刻，再战便是。"
    var sl := UIStyle.label(sub, 23, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    sl.custom_minimum_size.x = 580
    v.add_child(sl)
    var note := ""
    if _is_lan:
        note = "本局由房主判定，双方各凭武学与命格被动。"
    elif me_won:
        if is_secret:
            note = "领取试炼所得，继续向秘境深处行进。"
        elif is_event:
            note = "领取奇遇战利品，落雁镇仍有人在等你。"
        else:
            note = "收取修为与药材，再择一式新牌，继续你的江湖路。"
    else:
        if is_secret:
            note = "试炼失败，本次秘境止步；下周四再来。"
        elif is_event:
            if loss_lines.size() > 0:
                note = "战败代价：%s" % "；".join(PackedStringArray(loss_lines))
            else:
                note = "战败的代价已经记下。"
        else:
            note = "此战已记入江湖履历。可回丹房炼丹、闭关通穴后再来。"
    var nl := UIStyle.label(note, 19, UIStyle.C_MIST, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    nl.custom_minimum_size.x = 580
    v.add_child(nl)
    v.add_child(UIStyle.spacer(4))
    var row := UIStyle.hbox(10)
    row.alignment = BoxContainer.ALIGNMENT_END
    if _is_lan:
        var back_btn := UIStyle.button("返 回 房 间", "primary", 24, 220)
        back_btn.pressed.connect(_on_return_room_pressed)
        row.add_child(back_btn)
    elif me_won:
        var claim := UIStyle.button("领 取 战 利 品", "primary", 24, 250)
        claim.pressed.connect(_claim_ai_victory)
        row.add_child(claim)
    elif is_secret:
        var back_secret := UIStyle.button("回到秘境", "primary", 23, 210)
        back_secret.pressed.connect(func(): app.show_screen("secret_realm", {"trial_id": str(_secret_ctx.get("trial_id", "")), "failed": true}))
        row.add_child(back_secret)
    elif is_event:
        var hub_e := UIStyle.button("回到落雁镇", "primary", 23, 200)
        hub_e.pressed.connect(func(): app.show_screen("hub"))
        row.add_child(hub_e)
    else:
        var hub_btn := UIStyle.button("回到落雁镇", "ghost", 22, 170)
        hub_btn.pressed.connect(func(): app.show_screen("hub"))
        row.add_child(hub_btn)
        var retry := UIStyle.button("再 战 此 敌", "primary", 23, 200)
        retry.pressed.connect(_retry_ai_with_dice)
        row.add_child(retry)
    v.add_child(row)

func _loot_lines(loot: Dictionary) -> Array:
    var lines: Array = []
    if int(loot.get("fate", 0)) != 0:
        lines.append("机缘 +%d" % int(loot.get("fate", 0)))
    if int(loot.get("coins", 0)) != 0:
        lines.append("银两 +%d" % int(loot.get("coins", 0)))
    var ing: Variant = loot.get("ingredients", {})
    if ing is Dictionary:
        for iid in ing:
            lines.append("药材 · %s ×%d" % [str(GameData.get_ingredient(str(iid)).get("name", iid)), int(ing[iid])])
    var mn: Variant = loot.get("minerals", {})
    if mn is Dictionary:
        for mid in mn:
            lines.append("矿物 · %s ×%d" % [str(ExpansionData.get_mineral(str(mid)).get("name", mid)), int(mn[mid])])
    var tids: Variant = loot.get("treasures", [])
    if tids is Array:
        for tid in tids:
            lines.append("灵宝 · %s" % str(ExpansionData.get_treasure(str(tid)).get("name", tid)))
    var eqs: Variant = loot.get("equipment", [])
    if eqs is Array:
        for raw_e in eqs:
            if raw_e is Dictionary and ExpansionData.EQUIPMENT.has(str(raw_e.get("id", ""))):
                var ee: Dictionary = ExpansionData.get_equipment(str(raw_e.get("id", "")))
                lines.append("装备 · %s（%s）" % [str(ee.get("name", "")), str(GameData.QUALITY_NAMES[clampi(int(raw_e.get("quality", 0)), 0, 3)])])
    return lines

func _show_reward_popup(heading: String, lines: Array, button_text: String, on_done: Callable) -> void:
    var p := UIStyle.panel(28, Color(0.04, 0.056, 0.078, 0.985), UIStyle.C_GOLD_D, 2)
    p.custom_minimum_size = Vector2(600, 0)
    var v := UIStyle.vbox(10)
    p.add_child(v)
    v.add_child(UIStyle.brush(heading, 48, UIStyle.C_GOLD_L, HORIZONTAL_ALIGNMENT_CENTER, true))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 1))
    var body_lines: Array = []
    for ln in lines:
        body_lines.append(str(ln))
    if body_lines.is_empty():
        body_lines.append("这一番江湖际遇，已记入你的履历。")
    var body := UIStyle.label("\n".join(PackedStringArray(body_lines)), 23, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER, false, true)
    body.custom_minimum_size.x = 520
    v.add_child(body)
    v.add_child(UIStyle.spacer(4))
    var row := UIStyle.hbox(8)
    row.alignment = BoxContainer.ALIGNMENT_CENTER
    var btn := UIStyle.button(button_text, "primary", 23, 250)
    btn.pressed.connect(func():
        app.close_modal(false)
        if on_done.is_valid():
            on_done.call()
    )
    row.add_child(btn)
    v.add_child(row)
    app.open_modal(p)

func _claim_ai_victory() -> void:
    if _reward_claimed:
        return
    _reward_claimed = true
    if not _secret_ctx.is_empty():
        var trial_id := str(_secret_ctx.get("trial_id", ""))
        var node_index := int(_secret_ctx.get("node_index", -1))
        var summary: Dictionary = GameState.claim_secret_battle(trial_id, _enemy_id, node_index)
        if not bool(summary.get("ok", false)):
            app.toast(str(summary.get("error", "试炼结算失败")), "warn")
            app.show_screen("secret_realm", {"trial_id": trial_id})
            return
        var slines: Array = _loot_lines(summary)
        _show_reward_popup("试 炼 所 得", slines, "继续探索", func(): app.show_screen("secret_realm", {"trial_id": trial_id}))
        return
    if not _event_battle.is_empty():
        var res: Dictionary = Events.apply_duel_win(_event_battle)
        var elines: Array = (res.get("lines", []) as Array).duplicate()
        var h2: Dictionary = _state.get("helper", {}) if _state.get("helper", {}) is Dictionary else {}
        if not h2.is_empty() and not _helper_reward_done:
            _helper_reward_done = true
            var hr2: Dictionary = Events.apply_helper_result(h2)
            elines.append_array(hr2.get("lines", []))
        _show_reward_popup("奇 遇 战 利", elines, "回到落雁镇", func(): app.show_screen("hub"))
        return
    var reward: Dictionary = GameState.claim_victory(_enemy_id)
    if reward.is_empty():
        app.show_screen("hub")
        return
    var helper: Dictionary = _state.get("helper", {}) if _state.get("helper", {}) is Dictionary else {}
    if not helper.is_empty() and not _helper_reward_done:
        _helper_reward_done = true
        var hr: Dictionary = Events.apply_helper_result(helper)
        reward["helper_lines"] = hr.get("lines", [])
    var rng := RandomNumberGenerator.new()
    rng.randomize()
    var choices: Array = GameData.roll_card_rewards(GameState.get_hero_id(), rng, 3)
    app.show_screen("reward", {"enemy_id": _enemy_id, "reward": reward, "choices": choices})

func _on_return_room_pressed() -> void:
    if _return_requested:
        return
    _return_requested = true
    if _is_host:
        Net.host_return_room()
    else:
        Net.request_return_room()
        app.toast("已请求返回房间，等待房主…", "info", 1.5)

# ================= 键盘 ===================
func _unhandled_key_input(event: InputEvent) -> void:
    if not (event is InputEventKey):
        return
    var ke: InputEventKey = event
    if not ke.pressed or ke.echo:
        return
    if app.has_modal():
        return
    if ke.keycode == KEY_SPACE or ke.physical_keycode == KEY_SPACE:
        if _local_can_act() and not _result_shown:
            _on_end_turn_pressed()
            get_viewport().set_input_as_handled()
        return
    if ke.keycode == KEY_ESCAPE or ke.physical_keycode == KEY_ESCAPE:
        if _selected_uid != "":
            _clear_selection()
            get_viewport().set_input_as_handled()
        return

func on_escape() -> void:
    _on_escape()
