extends Control

## 根控制器：屏幕切换、转场、弹窗、提示、全局联机信号。
const SCREEN_PATHS := {
    "title": "res://scripts/screens/title_screen.gd",
    "hero_select": "res://scripts/screens/hero_select_screen.gd",
    "hub": "res://scripts/screens/hub_screen.gd",
    "encounter": "res://scripts/screens/encounter_screen.gd",
    "battle": "res://scripts/screens/battle_screen.gd",
    "reward": "res://scripts/screens/reward_screen.gd",
    "alchemy": "res://scripts/screens/alchemy_screen.gd",
    "cultivation": "res://scripts/screens/cultivation_screen.gd",
    "compendium": "res://scripts/screens/compendium_screen.gd",
    "lan": "res://scripts/screens/lan_screen.gd",
    "online": "res://scripts/screens/online_screen.gd",
    "ending": "res://scripts/screens/ending_screen.gd",
    "forge": "res://scripts/screens/forge_screen.gd",
    "shop": "res://scripts/screens/shop_screen.gd",
    "secret_realm": "res://scripts/screens/secret_realm_screen.gd",
}
const BGM_BY_SCREEN := {
    "title": "title", "hero_select": "title", "online": "title",
    "battle": "battle",
    "hub": "sanctum", "encounter": "sanctum", "reward": "sanctum",
    "alchemy": "sanctum", "cultivation": "sanctum", "compendium": "sanctum",
    "lan": "sanctum", "ending": "sanctum",
    "forge": "sanctum", "shop": "sanctum", "secret_realm": "sanctum",
}

var current_screen: Control = null
var current_name: String = ""
var _switching: bool = false
var _pending_screen: Dictionary = {}
var screen_layer: Control
var modal_layer: Control
var toast_layer: Control
var toast_root: VBoxContainer
var _fade: ColorRect
var _modal_root: Control = null
var _toast_seq: int = 0
var _last_back_ms: int = 0
var _boot_done: bool = false
var _dice_panel: Control = null

func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    UIStyle.apply_theme(self)
    GameState.apply_display_settings()
    _build_layers()
    _connect_net()
    _boot_done = true
    show_screen("title", {}, false)
    var user_args := OS.get_cmdline_user_args()
    var is_qa := false
    for ua in user_args:
        if str(ua).begins_with("--qa"):
            is_qa = true
    if is_qa:
        var ev_node = get_node_or_null("/root/Events")
        if ev_node != null:
            ev_node.set("auto_enabled", false)
        var qa: Node = load("res://scripts/dev/qa_runner.gd").new()
        qa.set("app", self)
        add_child(qa)

func _build_layers() -> void:
    screen_layer = Control.new()
    screen_layer.name = "ScreenLayer"
    screen_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    screen_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(screen_layer)

    modal_layer = Control.new()
    modal_layer.name = "ModalLayer"
    modal_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    modal_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    modal_layer.z_index = 50
    add_child(modal_layer)

    toast_layer = Control.new()
    toast_layer.name = "ToastLayer"
    toast_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    toast_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    toast_layer.z_index = 80
    add_child(toast_layer)
    toast_root = VBoxContainer.new()
    toast_root.add_theme_constant_override("separation", 8)
    toast_root.alignment = BoxContainer.ALIGNMENT_CENTER
    toast_root.anchor_left = 0.5
    toast_root.anchor_right = 0.5
    toast_root.anchor_top = 0.0
    toast_root.anchor_bottom = 0.0
    toast_root.offset_left = -320
    toast_root.offset_right = 320
    toast_root.offset_top = 22
    toast_root.offset_bottom = 200
    toast_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
    toast_layer.add_child(toast_root)

    _fade = ColorRect.new()
    _fade.name = "Fade"
    _fade.color = Color(0.012, 0.016, 0.026, 1.0)
    _fade.modulate.a = 0.0
    _fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _fade.z_index = 100
    add_child(_fade)

func _connect_net() -> void:
    if Net.has_signal("battle_started"):
        Net.battle_started.connect(_on_net_battle_started)
    if Net.has_signal("battle_returned"):
        Net.battle_returned.connect(_on_net_battle_returned)
    if Net.has_signal("peer_left"):
        Net.peer_left.connect(_on_net_peer_left)
    if Net.has_signal("error_occurred"):
        Net.error_occurred.connect(_on_net_error)

func _on_net_battle_started(config: Dictionary) -> void:
    if current_name == "battle":
        return
    show_screen("battle", {"lan": true, "lan_config": config}, false)

func _on_net_battle_returned() -> void:
    if current_name != "lan":
        show_screen("lan", {}, false)

func _on_net_peer_left(reason: String) -> void:
    if reason != "":
        toast(reason, "warn")
    if current_name == "battle":
        show_screen("lan", {}, false)

func _on_net_error(text: String) -> void:
    if text != "":
        toast(text, "warn")

func show_screen(screen_name: String, params: Dictionary = {}, use_fade: bool = true) -> void:
    if not SCREEN_PATHS.has(screen_name):
        push_error("Unknown screen: " + screen_name)
        return
    if _switching:
        _pending_screen = {"name": screen_name, "params": params, "fade": use_fade}
        return
    if not ResourceLoader.exists(str(SCREEN_PATHS[screen_name])):
        push_error("Screen script missing: " + str(SCREEN_PATHS[screen_name]))
        return
    _switching = true
    if use_fade and current_screen != null:
        await _fade_to(1.0, 0.12)
    close_modal(false)
    var scr: Control = load(str(SCREEN_PATHS[screen_name])).new()
    scr.set("app", self)
    scr.set("screen_params", params)
    if current_screen != null:
        screen_layer.remove_child(current_screen)
        current_screen.queue_free()
        current_screen = null
    screen_layer.add_child(scr)
    scr.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    current_screen = scr
    current_name = screen_name
    var bgm_key: String = str(BGM_BY_SCREEN.get(screen_name, "sanctum"))
    if Audio.current_bgm != bgm_key:
        Audio.play_bgm(bgm_key)
    await get_tree().process_frame
    await get_tree().process_frame
    if use_fade:
        await _fade_to(0.0, 0.18)
    else:
        _fade.modulate.a = 0.0
        _fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _switching = false
    if not _pending_screen.is_empty():
        var p: Dictionary = _pending_screen
        _pending_screen = {}
        call_deferred("show_screen", str(p.get("name", "title")), p.get("params", {}), bool(p.get("fade", false)))

func _fade_to(alpha: float, duration: float) -> void:
    _fade.mouse_filter = Control.MOUSE_FILTER_STOP if alpha > 0.01 else Control.MOUSE_FILTER_IGNORE
    var tw := create_tween()
    tw.tween_property(_fade, "modulate:a", alpha, duration)
    await tw.finished

func go_title() -> void:
    show_screen("title")

func go_hub() -> void:
    show_screen("hub")

func go_back_to_hub() -> void:
    show_screen("hub")

func quit_game() -> void:
    get_tree().quit()

# ---------- Modal ----------
func open_modal(node: Control, dim_alpha: float = 0.72) -> void:
    close_modal(false)
    var root := Control.new()
    root.name = "ModalRoot"
    root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root.mouse_filter = Control.MOUSE_FILTER_STOP
    var dim := ColorRect.new()
    dim.color = Color(0.008, 0.012, 0.02, dim_alpha)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    dim.mouse_filter = Control.MOUSE_FILTER_STOP
    root.add_child(dim)
    var cc := CenterContainer.new()
    cc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    cc.mouse_filter = Control.MOUSE_FILTER_IGNORE
    root.add_child(cc)
    cc.add_child(node)
    modal_layer.add_child(root)
    modal_layer.mouse_filter = Control.MOUSE_FILTER_STOP
    _modal_root = root
    if node.has_signal("closed"):
        node.connect("closed", Callable(self, "close_modal"))

func close_modal(animate: bool = true) -> void:
    if _modal_root == null:
        return
    var old := _modal_root
    _modal_root = null
    modal_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    if animate:
        var tw := create_tween()
        tw.tween_property(old, "modulate:a", 0.0, 0.1)
        tw.tween_callback(old.queue_free)
    else:
        old.queue_free()

func has_modal() -> bool:
    return _modal_root != null

func open_dice_roll(title: String, subtitle: String, on_first_side: Callable) -> void:
    var p: Control = load("res://scripts/ui/dice_panel.gd").new()
    p.set("app", self)
    p.set("title_text", title)
    p.set("subtitle_text", subtitle)
    _dice_panel = p
    p.connect("decided", func(first_side: int, _pr: int, _er: int):
        if on_first_side.is_valid():
            on_first_side.call(first_side)
    )
    open_modal(p)

func open_settings() -> void:
    var p: Control = load("res://scripts/ui/settings_panel.gd").new()
    open_modal(p)

func open_help(topic: String = "general") -> void:
    var p: Control = load("res://scripts/ui/help_panel.gd").new()
    p.set("initial_topic", topic)
    open_modal(p)

func confirm(title: String, body: String, ok_text: String, on_ok: Callable, cancel_text: String = "再想想", danger: bool = false) -> void:
    var panel := UIStyle.panel(30, Color(0.04, 0.056, 0.078, 0.98), UIStyle.C_GOLD_D, 2)
    panel.custom_minimum_size = Vector2(560, 0)
    var v := UIStyle.vbox(14)
    panel.add_child(v)
    v.add_child(UIStyle.brush(title, 46, UIStyle.C_GOLD_L))
    v.add_child(UIStyle.divider(UIStyle.C_GOLD_D, 2))
    var body_l := UIStyle.label(body, 24, UIStyle.C_BONE, null, HORIZONTAL_ALIGNMENT_LEFT, false, true)
    body_l.custom_minimum_size.x = 500
    v.add_child(body_l)
    v.add_child(UIStyle.spacer(4))
    var row := UIStyle.hbox(12)
    row.alignment = BoxContainer.ALIGNMENT_END
    var cancel := UIStyle.button(cancel_text, "ghost", 22, 140)
    cancel.pressed.connect(func(): close_modal())
    row.add_child(cancel)
    var ok := UIStyle.button(ok_text, "danger" if danger else "primary", 22, 160)
    ok.pressed.connect(func():
        close_modal(false)
        if on_ok.is_valid():
            on_ok.call()
    )
    row.add_child(ok)
    v.add_child(row)
    open_modal(panel)

# ---------- Toast ----------
func toast(text: String, kind: String = "info", duration: float = 2.4) -> void:
    if text.strip_edges() == "" or toast_root == null:
        return
    _toast_seq += 1
    var border := UIStyle.C_GOLD
    var icon_name := ""
    if kind == "warn":
        border = UIStyle.C_CINNABAR_L
    elif kind == "success":
        border = UIStyle.C_JADE_L
    var p := UIStyle.panel(10, Color(0.035, 0.05, 0.07, 0.97), border, 2, true)
    p.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    p.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var l := UIStyle.label(text, 22, UIStyle.C_PARCH, null, HORIZONTAL_ALIGNMENT_CENTER)
    p.add_child(l)
    toast_root.add_child(p)
    p.modulate.a = 0.0
    var tw := create_tween()
    tw.tween_property(p, "modulate:a", 1.0, 0.14)
    tw.tween_interval(duration)
    tw.tween_property(p, "modulate:a", 0.0, 0.28)
    tw.tween_callback(p.queue_free)

func _notification(what: int) -> void:
    # Android 返回键：走与 Esc 相同的返回逻辑（关闭弹窗 / 上一层），不直接退出游戏。
    # 部分 Android 16 / targetSdk 36 设备会把该通知投递两次；300ms 去抖，避免一次返回跳两层。
    if what == NOTIFICATION_WM_GO_BACK_REQUEST:
        var now := Time.get_ticks_msec()
        if now - _last_back_ms < 300:
            return
        _last_back_ms = now
        _handle_back()

func _handle_back() -> void:
    if _modal_root != null:
        close_modal()
        return
    if current_screen != null and current_screen.has_method("on_escape"):
        current_screen.call("on_escape")

func _unhandled_input(event: InputEvent) -> void:
    if event.is_action_pressed("ui_cancel"):
        _handle_back()
        get_viewport().set_input_as_handled()

func any_screen_has_modal() -> bool:
    return _modal_root != null