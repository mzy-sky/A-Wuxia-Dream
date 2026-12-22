extends Node

var app: Control
var _arg_map: Dictionary = {}
var _smoke_fail: int = 0
var _smoke_pass: int = 0
const OUT_DIR := "res://screenshots/"

func _ready() -> void:
    print("[QA] args=", OS.get_cmdline_user_args())
    for a in OS.get_cmdline_user_args():
        if a.begins_with("--"):
            var eq := a.find("=")
            if eq > 0:
                _arg_map[a.substr(2, eq - 2)] = a.substr(eq + 1)
            else:
                _arg_map[a.substr(2)] = "1"
    var fail_safe := get_tree().create_timer(120.0)
    fail_safe.timeout.connect(func():
        print("[QA] FAILSAFE EXIT")
        get_tree().quit(2)
    )
    call_deferred("_run")

func _wait(sec: float) -> void:
    await get_tree().create_timer(sec).timeout

func _qa_resolve_dice() -> void:
    await _wait(0.15)
    var dp = app.get("_dice_panel")
    if dp == null:
        return
    var rng = dp.get("_rng")
    if rng != null:
        for seed_i in range(1, 200):
            dp.set("_decided", false)
            rng.seed = seed_i
            dp.call("_on_roll_pressed")
            if bool(dp.get("_decided")) and int(dp.get("_player_roll")) > int(dp.get("_enemy_roll")):
                break
    else:
        var tries := 0
        while not bool(dp.get("_decided")) and tries < 12:
            dp.call("_on_roll_pressed")
            await _wait(0.05)
            tries += 1
    if bool(dp.get("_decided")):
        dp.call("_on_roll_pressed")
    await _wait(0.35)

func _frames(n: int = 2) -> void:
    for i in range(n):
        await get_tree().process_frame

func _shot(name: String) -> void:
    await RenderingServer.frame_post_draw
    await _frames(2)
    await RenderingServer.frame_post_draw
    var img := get_viewport().get_texture().get_image()
    var path := ProjectSettings.globalize_path(OUT_DIR + name + ".png")
    var err := img.save_png(path)
    print("[QA] shot %s -> %s (%dx%d) err=%d" % [name, path, img.get_width(), img.get_height(), err])

func _make_profile(hero_id: String = "mo") -> void:
    GameState.new_game(hero_id, "测试少侠")
    GameState.mark_tutorial_seen()

func _run() -> void:
    await _wait(0.8)
    var mode := str(_arg_map.get("qa", "all"))
    print("[QA] mode=", mode)
    match mode:
        "title":
            await _shot("qa_title")
        "hero_select":
            _make_profile("mo")
            app.show_screen("hero_select", {"new_game": true}, false)
            await _wait(0.8)
            await _shot("qa_hero_select")
        "hub":
            _make_profile("mo")
            app.show_screen("hub", {}, false)
            await _wait(0.8)
            await _shot("qa_hub")
        "help":
            _make_profile("mo")
            app.show_screen("hub", {}, false)
            await _wait(0.6)
            app.open_help("battle")
            await _wait(0.6)
            await _shot("qa_help")
        "settings":
            app.open_settings()
            await _wait(0.6)
            await _shot("qa_settings")
        "encounter":
            _make_profile("mo")
            GameState.add_xp(40)
            app.show_screen("encounter", {}, false)
            await _wait(0.8)
            await _shot("qa_encounter")
        "reward":
            _make_profile("mo")
            var rw := {"enemy_id": "e1", "first_clear": true, "xp": 40, "ingredients": {"chilingzhi": 1, "xuejiecao": 1, "leijimu": 1, "zhusha": 1}, "fate_gain": 5, "coins_gain": 21, "minerals_gain": {"tiemeng": 1}, "equipment": {"id": "eq_qingfeng", "quality": 1}, "is_final_first": false}
            app.show_screen("reward", {"enemy_id": "e1", "reward": rw, "choices": ["m04", "n05", "q06"]}, false)
            await _wait(0.8)
            await _shot("qa_reward")
        "alchemy":
            _make_profile("mo")
            app.show_screen("alchemy", {}, false)
            await _wait(0.8)
            await _shot("qa_alchemy")
            var scr = app.current_screen
            if scr != null and scr.has_method("_fill_recipe"):
                scr._fill_recipe(GameData.get_recipe("huichun"))
                await _wait(0.5)
                await _shot("qa_alchemy_filled")
        "cultivation":
            _make_profile("mo")
            GameState.data["xp"] = 90
            GameState.data["unlocked_nodes"] = ["a1", "b1"]
            GameState.save_game()
            GameState.state_changed.emit()
            app.show_screen("cultivation", {}, false)
            await _wait(0.8)
            await _shot("qa_cultivation")
        "compendium":
            _make_profile("mo")
            app.show_screen("compendium", {}, false)
            await _wait(0.8)
            await _shot("qa_compendium_cards")
            var scr = app.current_screen
            if scr != null and scr.has_method("_switch_tab"):
                scr._switch_tab("recipes")
                await _wait(0.5)
                await _shot("qa_compendium_recipes")
                scr._switch_tab("ingredients")
                await _wait(0.5)
                await _shot("qa_compendium_ingredients")
                scr._switch_tab("enemies")
                await _wait(0.5)
                await _shot("qa_compendium_enemies")
        "lan":
            _make_profile("mo")
            app.show_screen("lan", {}, false)
            await _wait(1.8)
            await _shot("qa_lan")
        "online":
            _make_profile("mo")
            app.show_screen("online", {}, false)
            await _wait(0.8)
            await _shot("qa_online")
        "ending":
            _make_profile("mo")
            GameState.data["defeated"] = ["e1", "e2", "e3", "e4", "e5", "e6"]
            GameState.data["unlocked_nodes"] = ["a1", "b1", "c1", "a2", "b2", "c2", "a3", "b3", "c3"]
            GameState.data["stats"]["wins"] = 12
            GameState.save_game()
            app.show_screen("ending", {}, false)
            await _wait(0.9)
            await _shot("qa_ending")
        "battle":
            _make_profile("mo")
            app.show_screen("battle", {"enemy_id": "e1"}, false)
            await _wait(1.4)
            await _shot("qa_battle")
            var scr = app.current_screen
            if scr != null and scr.get("_hand_views") != null and scr._hand_views.size() > 0:
                var uid := str(scr._hand_views[0].uid)
                scr._on_card_clicked(uid, false)
                await _wait(0.4)
                await _shot("qa_battle_selected")
                scr._try_play_selected()
                await _wait(1.0)
                await _shot("qa_battle_played")
                scr._on_end_turn_pressed()
                await _wait(2.2)
                await _shot("qa_battle_enemy_turn")
        "forge":
            _make_profile("mo")
            GameState.add_coins(260)
            GameState.add_minerals({"tiemeng": 20, "chitong": 20, "xuantie": 20, "hanyin": 20, "lingyu": 10, "xingyun": 10, "longlin": 8})
            GameState.add_fate(12)
            var fc = GameState.craft_equipment("eq_qingfeng")
            if fc.get("ok", false):
                GameState.equip_equipment(str(fc.get("entry", {}).get("uid", "")))
            app.show_screen("forge", {}, false)
            await _wait(0.9)
            await _shot("qa_forge")
        "shop":
            _make_profile("mo")
            GameState.add_coins(360)
            GameState.add_fate(14)
            app.show_screen("shop", {}, false)
            await _wait(0.9)
            await _shot("qa_shop")
        "secret":
            _make_profile("mo")
            GameState.set_debug_local_time({"year": 2026, "month": 12, "day": 17, "weekday": 4})
            app.show_screen("secret_realm", {}, false)
            await _wait(1.0)
            await _shot("qa_secret")
        "event":
            _make_profile("mo")
            app.show_screen("hub", {}, false)
            await _wait(0.8)
            if app.has_modal():
                app.close_modal(false)
                await _wait(0.2)
            Events.debug_force_hall_event(app, "hall_duel_1")
            await _wait(0.5)
            await _shot("qa_event")
            var dlg = Events.get_active_dialog()
            if dlg != null:
                dlg.debug_skip_dialogue()
                await _wait(0.3)
                await _shot("qa_event_choice")
                dlg.debug_choose(0)
                await _wait(0.6)
            await _shot("qa_event_dice")
            await _qa_resolve_dice()
            await _wait_until(func(): return app.current_name == "battle" and not bool(app.get("_switching")), 8.0)
            await _wait(1.4)
            await _shot("qa_event_battle")
        "secret_stage":
            _make_profile("mo")
            GameState.set_debug_local_time({"year": 2026, "month": 12, "day": 17, "weekday": 4})
            app.show_screen("secret_realm", {}, false)
            await _wait(0.9)
            if app.current_screen != null and app.current_screen.has_method("_enter_trial"):
                app.current_screen._enter_trial("trial_qingluo")
            await _wait(0.9)
            await _shot("qa_secret_stage")
        "dice":
            _make_profile("mo")
            app.show_screen("encounter", {}, false)
            await _wait(0.8)
            app.open_dice_roll("掷骰定先手", "论剑台 · 周目 1 · 刀疤三", func(_first_side: int): pass)
            await _wait(0.5)
            await _shot("qa_dice")
            var dp = app.get("_dice_panel")
            if dp != null:
                dp.call("_on_roll_pressed")
                await _wait(0.35)
                await _shot("qa_dice_rolled")
        "expansion":
            await _run_expansion_qa()
            print("[EXPANSION] SUMMARY: %d PASS, %d FAIL" % [_smoke_pass, _smoke_fail])
            get_tree().quit(0 if _smoke_fail == 0 else 1)
            return
        "smoke":
            await _run_smoke()
            print("[SMOKE] SUMMARY: %d PASS, %d FAIL" % [_smoke_pass, _smoke_fail])
            get_tree().quit(0 if _smoke_fail == 0 else 1)
            return
        "clicktest":
            await _run_clicktest()
            print("[CLICKTEST] SUMMARY: %d PASS, %d FAIL" % [_smoke_pass, _smoke_fail])
            get_tree().quit(0 if _smoke_fail == 0 else 1)
            return
        "lanhost":
            await _run_lan_host()
            print("[LANHOST] SUMMARY: %d PASS, %d FAIL" % [_smoke_pass, _smoke_fail])
            get_tree().quit(0 if _smoke_fail == 0 else 1)
            return
        "lanclient":
            await _run_lan_client()
            print("[LANCLIENT] SUMMARY: %d PASS, %d FAIL" % [_smoke_pass, _smoke_fail])
            get_tree().quit(0 if _smoke_fail == 0 else 1)
            return
        _:
            print("[QA] unknown mode: ", mode)
    print("[QA] done mode=", mode)
    get_tree().quit()
# ================= UI SMOKE ===================
func _check(cond: bool, label: String) -> void:
    if cond:
        _smoke_pass += 1
        print("[SMOKE] PASS: " + label)
    else:
        _smoke_fail += 1
        print("[SMOKE] FAIL: " + label)

func _wait_until(cond: Callable, timeout: float = 8.0) -> bool:
    var t := 0.0
    while t < timeout:
        if cond.call():
            return true
        await _wait(0.1)
        t += 0.1
    return bool(cond.call())

func _run_smoke() -> void:
    print("[SMOKE] begin; save=", GameState.save_path)
    await _wait(0.8)
    _check(app.current_name == "title", "title loaded")
    _check(not GameState.has_profile(), "fresh save has no profile")
    app.show_screen("hero_select", {"new_game": true}, false)
    await _wait(0.8)
    _check(app.current_name == "hero_select", "hero_select shown")
    var hs = app.current_screen
    hs._select_hero("su")
    hs._name_edit.text = "试剑人"
    hs._on_confirm()
    await _wait_until(func(): return app.current_name == "hub" and not bool(app.get("_switching")), 8.0)
    await _wait(0.7)
    _check(GameState.get_hero_id() == "su", "new game hero = su")
    _check(GameState.get_player_name() == "试剑人", "new game player name saved")
    _check(GameState.get_deck_size() == 10, "starting deck 10")
    if app.has_modal():
        app.close_modal(false)
        await _wait(0.2)
    _check(app.current_name == "hub", "hub loaded")
    _check(app.current_screen._next_enemy_id == "e1", "hub points at first bounty e1")
    app.current_screen._open_deck_modal()
    await _wait(0.4)
    _check(app.has_modal(), "deck modal opens")
    app.close_modal(false)
    await _wait(0.2)
    app.current_screen._on_fight_pressed()
    await _wait_until(func(): return app.has_modal(), 3.0)
    await _qa_resolve_dice()
    await _wait_until(func(): return app.current_name == "battle", 8.0)
    await _wait(1.6)
    _check(app.current_name == "battle", "battle screen shown")
    var bs = app.current_screen
    _check(bs._bm != null and int(bs._state.hp[0]) == 62, "su battle setup hp 62")
    _check(bs._hand_views.size() == 5, "battle opening hand 5")
    bs._bm.state["hp"][1] = 1
    bs._bm.state["hands"][0][0]["id"] = "m01"
    bs._hand_sig = ""
    bs._refresh()
    await _wait(0.25)
    _check(bs._hand_views.size() == 5, "hand views rebuilt after inject")
    var fuid := str(bs._hand_views[0].uid)
    bs._on_card_clicked(fuid, false)
    await _wait(0.15)
    _check(bs._selected_uid == fuid, "card selection works")
    _check(not bs._play_btn.disabled, "play button enabled after select")
    bs._try_play_selected()
    var won := await _wait_until(func(): return bs._result_shown, 8.0)
    _check(won, "victory result overlay shown")
    _check(int(bs._state.winner) == 0, "battle state winner=0")
    _check(not GameState.is_enemy_defeated("e1"), "victory not claimed before button")
    await _shot("qa_battle_result")
    bs._claim_ai_victory()
    await _wait_until(func(): return app.current_name == "reward" and not bool(app.get("_switching")), 8.0)
    await _wait(0.8)
    _check(app.current_name == "reward", "reward screen shown")
    _check(GameState.is_enemy_defeated("e1"), "e1 marked defeated")
    _check(GameState.get_xp() == 60, "xp 20 + 40 = 60 (got %d)" % GameState.get_xp())
    _check(GameState.is_enemy_unlocked("e2"), "e2 unlocked after e1")
    var rs = app.current_screen
    _check(rs.choices.size() == 3, "three reward cards")
    _check(rs._confirm_btn.disabled, "confirm disabled before card picked")
    var picked_id := str(rs.choices[0])
    rs._on_card_clicked("choice_0", false)
    await _wait(0.25)
    _check(not rs._confirm_btn.disabled, "confirm enabled after card picked")
    rs._finish(true)
    await _wait_until(func(): return app.current_name == "hub" and not bool(app.get("_switching")), 8.0)
    await _wait(0.7)
    _check(app.current_name == "hub", "back to hub after reward")
    _check(GameState.get_deck_size() == 11, "deck size 11 after reward")
    _check(str(GameState.get_deck()[10]) == picked_id, "chosen card appended to deck")
    if app.has_modal(): app.close_modal(false)
    app.show_screen("alchemy", {}, false)
    await _wait(0.8)
    _check(app.current_name == "alchemy", "alchemy screen shown")
    var al = app.current_screen
    var pc0 := GameState.get_pill_count()
    var xp0 := int(GameState.get_alchemy_info().get("xp", 0))
    al._fill_recipe(GameData.get_recipe("huichun"))
    await _wait(0.2)
    _check(al._selected.size() == 2, "recipe auto-fill 2 ingredients")
    _check(al._fire == "wen", "recipe sets correct fire")
    al._brew()
    await _wait(0.6)
    _check(app.has_modal(), "alchemy success modal shown")
    _check(GameState.get_pill_count() == pc0 + 1, "pill added to bag")
    _check(int(GameState.get_alchemy_info().get("xp", 0)) > xp0, "alchemy xp gained")
    _check(GameState.get_alchemy().get("discovered", []).has("huichun"), "recipe discovered")
    app.close_modal(false)
    await _wait(0.3)
    al._selected = ["chilingzhi", "zhusha"]
    al._refresh_all()
    var chi0 := GameState.get_ingredient_count("chilingzhi")
    var zhu0 := GameState.get_ingredient_count("zhusha")
    var pc1 := GameState.get_pill_count()
    al._brew()
    await _wait(0.5)
    _check(app.has_modal(), "alchemy failure modal shown")
    _check(GameState.get_pill_count() == pc1, "failure produces no pill")
    _check(GameState.get_ingredient_count("chilingzhi") == chi0 - 1, "failure consumes first ingredient")
    _check(GameState.get_ingredient_count("zhusha") == zhu0, "failure returns last ingredient")
    app.close_modal(false)
    await _wait(0.2)
    # 丹囊：进入战斗后用真实丹药入口服用一枚
    var pills_now: Array = GameState.get_pills()
    _check(pills_now.size() >= 1, "pill is available for battle use")
    app.show_screen("battle", {"enemy_id": "e1"}, false)
    await _wait(1.5)
    var pbs = app.current_screen
    _check(app.current_name == "battle", "second battle for pill test")
    pbs._on_pill_pressed()
    await _wait(0.4)
    _check(app.has_modal(), "pill drawer opens")
    await _shot("qa_battle_pill")
    var pcount0 := GameState.get_pill_count()
    var pe: Dictionary = pills_now[0]
    pbs._on_pill_chosen(pe)
    await _wait(0.4)
    await _wait_until(func(): return pbs._busy == false, 8.0)
    _check(GameState.get_pill_count() == pcount0 - 1, "pill consumed from bag after use")
    _check(bool(pbs._state.get("pill_used_this_turn", false)), "pill_used_this_turn true")
    pbs._on_pill_pressed()
    await _wait(0.3)
    _check(not app.has_modal(), "second pill blocked this turn")
    app.show_screen("cultivation", {}, false)
    await _wait(0.8)
    await _wait(0.8)
    _check(app.current_name == "cultivation", "cultivation screen shown")
    var cu = app.current_screen
    var ux0 := GameState.get_xp()
    var uc0 := GameState.get_unlocked_count()
    cu._on_node_pressed("a1")
    await _wait(0.2)
    cu._unlock_selected()
    await _wait(0.4)
    _check(GameState.is_node_unlocked("a1"), "node a1 unlocked")
    _check(GameState.get_unlocked_count() == uc0 + 1, "unlocked count +1")
    _check(GameState.get_xp() == ux0 - 15, "xp cost 15 deducted")
    _check(int(GameState.get_battle_bonuses().get("max_hp", 0)) == 8, "a1 grants meta max_hp 8")
    app.show_screen("compendium", {}, false)
    await _wait(0.8)
    _check(app.current_name == "compendium", "compendium shown")
    var co = app.current_screen
    co._on_comp_card_clicked("comp_m10", false)
    await _wait(0.2)
    _check(co._selected_card == "m10", "compendium card selection")
    co._switch_tab("recipes")
    await _wait(0.3)
    _check(co._tab == "recipes" and co._selected_recipe == "huichun", "compendium recipes tab")
    co._switch_tab("ingredients")
    await _wait(0.25)
    co._switch_tab("enemies")
    await _wait(0.25)
    _check(co._tab == "enemies", "compendium enemies tab")
    app.open_help("general")
    await _wait(0.4)
    _check(app.has_modal(), "help modal opens")
    app._notification(NOTIFICATION_WM_GO_BACK_REQUEST)
    await _wait(0.3)
    _check(not app.has_modal(), "Android back closes modal")
    app.open_settings()
    await _wait(0.4)
    _check(app.has_modal(), "settings modal opens")
    app._notification(NOTIFICATION_WM_GO_BACK_REQUEST)
    await _wait(0.3)
    _check(not app.has_modal(), "Android back closes settings")
    app.show_screen("lan", {}, false)
    await _wait(1.4)
    _check(app.current_name == "lan" and app.current_screen._mode == "entry", "LAN entry shown")
    app.show_screen("online", {}, false)
    await _wait(0.7)
    _check(app.current_name == "online", "online sealed lobby shown")
    app._notification(NOTIFICATION_WM_GO_BACK_REQUEST)
    app._notification(NOTIFICATION_WM_GO_BACK_REQUEST)
    await _wait(0.5)
    _check(app.current_name == "hub" and not app.has_modal(), "Android back returns to hub (duplicate debounced)")
    var before_deck := GameState.get_deck_size()
    var before_xp := GameState.get_xp()
    var before_nodes := GameState.get_unlocked_nodes()
    var before_pills := GameState.get_pill_count()
    GameState.save_game()
    GameState.data = {}
    GameState.load_from_disk()
    _check(GameState.get_hero_id() == "su" and GameState.get_player_name() == "试剑人", "save/load hero + name")
    _check(GameState.get_deck_size() == before_deck and GameState.get_xp() == before_xp, "save/load deck + xp")
    _check(GameState.get_unlocked_nodes() == before_nodes and GameState.get_pill_count() == before_pills, "save/load nodes + pills")
    print("[SMOKE] finished")
# ================= REAL INPUT CLICK TEST ===================
func _find_button_by_text(root: Node, needle: String) -> Button:
    if root is Button:
        var b := root as Button
        if b.is_visible_in_tree() and not b.disabled:
            if b.text.find(needle) >= 0:
                return b
            for c in b.get_children():
                var t := _collect_label_text(c)
                if t.find(needle) >= 0:
                    return b
    for ch in root.get_children():
        var found := _find_button_by_text(ch, needle)
        if found != null:
            return found
    return null

func _collect_label_text(node: Node) -> String:
    var out := ""
    if node is Label:
        out += (node as Label).text + " "
    for c in node.get_children():
        out += _collect_label_text(c)
    return out

func _mouse_click(pos: Vector2) -> void:
    var mv := InputEventMouseMotion.new()
    mv.position = pos
    mv.global_position = pos
    get_viewport().push_input(mv)
    await _wait(0.08)
    var down := InputEventMouseButton.new()
    down.button_index = MOUSE_BUTTON_LEFT
    down.pressed = true
    down.position = pos
    down.global_position = pos
    down.button_mask = MOUSE_BUTTON_MASK_LEFT
    get_viewport().push_input(down)
    await _wait(0.1)
    var up := InputEventMouseButton.new()
    up.button_index = MOUSE_BUTTON_LEFT
    up.pressed = false
    up.position = pos
    up.global_position = pos
    get_viewport().push_input(up)
    await _wait(0.2)

func _click_button_text(needle: String) -> bool:
    var b := _find_button_by_text(app, needle)
    if b == null:
        print("[CLICKTEST] button not found: " + needle)
        return false
    await _mouse_click(b.get_global_rect().get_center())
    return true

func _run_clicktest() -> void:
    await _wait(0.9)
    _check(app.current_name == "title", "clicktest: start at title")
    _check(await _click_button_text("踏入江湖"), "click title primary button")
    await _wait_until(func(): return app.current_name == "hero_select" and not bool(app.get("_switching")), 6.0)
    await _wait(0.8)
    _check(app.current_name == "hero_select", "click -> hero select")
    var hs = app.current_screen
    var su_btn: Button = hs._buttons.get("su", null)
    if su_btn != null:
        await _mouse_click(su_btn.get_global_rect().get_center())
        await _wait(0.3)
    _check(hs.selected_hero == "su", "click su hero card selects it")
    _check(await _click_button_text("执此一念"), "click confirm hero button")
    await _wait_until(func(): return app.current_name == "hub" and not bool(app.get("_switching")), 8.0)
    await _wait(0.8)
    _check(app.current_name == "hub", "click -> hub")
    if app.has_modal():
        await _wait(0.35)
        var joined := await _click_button_text("踏入落雁镇")
        await _wait(0.6)
        if app.has_modal():
            await _click_button_text("踏入落雁镇")
            await _wait(0.5)
        _check(joined and not app.has_modal(), "click through intro modal")
    if app.has_modal():
        app.close_modal(false)
        await _wait(0.2)
    var clicked_tile := await _click_button_text("论剑台")
    _check(clicked_tile, "find and click 论剑台 tile")
    await _wait_until(func(): return app.current_name == "encounter" and not bool(app.get("_switching")), 7.0)
    await _wait(0.8)
    _check(app.current_name == "encounter", "click tile -> encounter")
    if app.current_name == "encounter":
        await _click_button_text("拔 剑 应 战")
        await _wait_until(func(): return app.has_modal(), 3.0)
        await _qa_resolve_dice()
        await _wait_until(func(): return app.current_name == "battle" and not bool(app.get("_switching")), 7.0)
        await _wait(1.5)
    _check(app.current_name == "battle", "click -> battle")
    if app.current_name != "battle":
        print("[CLICKTEST] cannot continue")
        return
    var bs = app.current_screen
    var chosen: CardView = null
    for cv in bs._hand_views:
        var cd: Dictionary = GameData.get_card(cv.card_id)
        if str(cd.get("target", "")) == "enemy" and int(cd.get("cost", 0)) <= int(bs._state.qi[0]):
            chosen = cv
            break
    _check(chosen != null, "found affordable attack card")
    if chosen == null:
        return
    await _mouse_click(chosen.get_global_rect().get_center())
    await _wait(0.3)
    _check(bs._selected_uid == chosen.uid, "mouse click card selects it")
    var ehp0 := int(bs._state.hp[1])
    var qi0 := int(bs._state.qi[0])
    await _mouse_click(bs._enemy_click.get_global_rect().get_center())
    await _wait(0.3)
    await _wait(1.5)
    _check(bs._busy == false, "attack animation finished")
    _check(int(bs._state.hp[1]) < ehp0 or int(bs._state.qi[0]) < qi0 or int(bs._state.statuses[1].get("poison", 0)) > 0 or int(bs._state.cards_played_this_turn[0]) > 0, "mouse click enemy plays enemy-target card (hp %d->%d, qi %d->%d)" % [ehp0, int(bs._state.hp[1]), qi0, int(bs._state.qi[0])])
    if not bs._result_shown and bs._local_can_act():
        var ebtn: Button = bs._end_btn
        await _mouse_click(ebtn.get_global_rect().get_center())
        var went := await _wait_until(func(): return bs._busy == false and int(bs._state.round) >= 2, 10.0)
        _check(went, "click 结束回合 -> enemy turn -> round 2")
    _check(bs._hand_views.size() >= 1, "new turn hand exists")
    print("[CLICKTEST] finished")
# ================= LAN TWO-PROCESS UI TEST ===================
func _find_affordable_card(bs, enemy_only: bool = false) -> CardView:
    for cv in bs._hand_views:
        var cd: Dictionary = GameData.get_card(cv.card_id)
        if cd.is_empty():
            continue
        if int(cd.get("cost", 0)) > int(bs._state.qi[bs._local_side]):
            continue
        if enemy_only and str(cd.get("target", "enemy")) != "enemy":
            continue
        return cv
    return null

func _run_lan_host() -> void:
    print("[LANHOST] begin")
    GameState.new_game("mo", "房主甲")
    GameState.mark_tutorial_seen()
    GameState.add_fate(20)
    GameState.add_pill("huichun", 0)
    Net.lan_dice_override = {"host_dice": [6, 6, 6], "guest_dice": [1, 1, 1], "host_total": 18, "guest_total": 3, "first_side": 0}
    app.show_screen("lan", {}, false)
    await _wait(1.0)
    _check(app.current_name == "lan" and app.current_screen._mode == "entry", "lanhost: entry")
    if app.current_name != "lan" or app.current_screen._mode != "entry":
        return
    app.current_screen._nick_edit.text = "房主甲"
    app.current_screen._on_create_pressed()
    var got_room := await _wait_until(func(): return app.current_name == "lan" and app.current_screen._mode == "room" and bool(app.current_screen._room.get("room_name", "") != ""), 12.0)
    _check(got_room, "lanhost: room created")
    await _wait(0.5)
    if not got_room:
        return
    if not bool(app.current_screen._room.get("host_ready", false)):
        app.current_screen._on_ready_toggle()
        await _wait(0.5)
    _check(bool(app.current_screen._room.get("host_ready", false)), "lanhost: host ready")
    var both := await _wait_until(func(): return app.current_name == "lan" and app.current_screen._mode == "room" and bool(app.current_screen._room.get("has_guest", false)) and bool(app.current_screen._room.get("guest_ready", false)) and bool(app.current_screen._room.get("host_ready", false)), 30.0)
    _check(both, "lanhost: guest joined and both ready")
    if not both:
        return
    await _wait(0.5)
    await _shot("qa_lan_room_host")
    app.current_screen._on_start_battle()
    var inb := await _wait_until(func(): return app.current_name == "battle" and not bool(app.get("_switching")), 12.0)
    await _wait(1.7)
    _check(inb and app.current_name == "battle", "lanhost: battle started")
    if app.current_name != "battle":
        return
    var bs = app.current_screen
    var host_dice_ready := await _wait_until(func(): return bs._lan_dice_panel != null, 4.0)
    _check(host_dice_ready, "lanhost: 3-dice panel opens before battle")
    if host_dice_ready:
        var hdp = bs._lan_dice_panel
        _check(hdp.host_dice == [6, 6, 6] and hdp.guest_dice == [1, 1, 1] and int(hdp.first_side) == 0, "lanhost: receives both 3-dice rolls and first_side")
        await _shot("qa_lan_dice_host")
        hdp._on_confirm_pressed()
        await _wait(0.8)
    _check(bs._lan_started, "lanhost: battle unlocked after dice confirmation")
    await _shot("qa_lan_battle_host")
    _check(bs._is_lan and bs._is_host and bs._local_side == 0, "lanhost: host side 0")
    _check(int(bs._state.hp[0]) == 72 and int(bs._state.hp[1]) == 66, "lanhost: loadout hp (Lv2 mo 72 vs Lv3 su 66)")
    _check(bs._state.pill_bags[0].size() == 1 and bs._state.pill_bags[1].size() == 1, "lanhost: both pill bags carried into state")
    _check(bs._hand_views.size() == 5 and int(bs._state.active) == 0, "lanhost: opening turn host")
    var cv: CardView = _find_affordable_card(bs, false)
    if cv != null:
        bs._on_card_clicked(cv.uid, false)
        await _wait(0.2)
        bs._try_play_selected()
        await _wait_until(func(): return bs._busy == false, 8.0)
        await _wait(0.3)
        _check(true, "lanhost: played a card")
    else:
        print("[LANHOST] no affordable card; ending turn")
    await _wait(0.4)
    if int(bs._state.winner) == -1 and int(bs._state.active) == 0 and not bs._busy:
        bs._on_end_turn_pressed()
    var guest_turn_done := await _wait_until(func(): return int(bs._state.round) >= 2 and int(bs._state.active) == 0 and not bs._busy and not bs._result_shown, 28.0)
    _check(guest_turn_done, "lanhost: guest took a turn and returned control")
    if not guest_turn_done:
        return
    await _wait(0.4)
    var hh: Array = bs._bm.state["hands"][0]
    if hh.size() > 0:
        hh[0]["id"] = "m01"
        bs._bm.state["hp"][1] = 1
        bs._hand_sig = ""
        bs._refresh()
        await _wait(0.3)
        var cv2: CardView = bs._hand_views[0]
        bs._on_card_clicked(cv2.uid, false)
        await _wait(0.2)
        bs._try_play_selected()
        var resshown := await _wait_until(func(): return bs._result_shown, 10.0)
        _check(resshown and int(bs._state.winner) == 0, "lanhost: lethal card -> host win result")
    if not bs._result_shown:
        return
    await _wait(0.7)
    bs._on_return_room_pressed()
    var back := await _wait_until(func(): return app.current_name == "lan" and not bool(app.get("_switching")) and Net.phase == "in_room", 12.0)
    await _wait(0.7)
    _check(back and app.current_name == "lan", "lanhost: returned to room after battle")
    if app.current_name == "lan":
        _check(app.current_screen._mode == "room", "lanhost: room UI after return")
        _check(not bool(app.current_screen._room.get("host_ready", false)) and not bool(app.current_screen._room.get("guest_ready", false)), "lanhost: ready flags reset after return")
    print("[LANHOST] finished")
    await _wait(4.0)
    Net.leave_room()
    await _wait(0.4)

func _run_lan_client() -> void:
    print("[LANCLIENT] begin")
    GameState.new_game("su", "客人乙")
    GameState.mark_tutorial_seen()
    GameState.add_fate(50)
    GameState.add_pill("ningshen", 1)
    await _wait(2.0)
    app.show_screen("lan", {}, false)
    await _wait(0.9)
    _check(app.current_name == "lan" and app.current_screen._mode == "entry", "lanclient: entry")
    if app.current_name != "lan" or app.current_screen._mode != "entry":
        return
    app.current_screen._nick_edit.text = "客人乙"
    app.current_screen._ip_edit.text = "127.0.0.1"
    app.current_screen._on_join_pressed()
    var inroom := await _wait_until(func(): return app.current_name == "lan" and app.current_screen._mode == "room" and not bool(app.get("_switching")), 18.0)
    _check(inroom, "lanclient: joined room")
    if not inroom:
        return
    await _wait(0.6)
    var scr2 = app.current_screen
    _check(str(scr2._room.get("host_name", "")) == "房主甲" and str(scr2._room.get("guest_name", "")) == "客人乙", "lanclient: room names synced")
    await _shot("qa_lan_room_guest")
    if not bool(scr2._room.get("guest_ready", false)):
        scr2._on_ready_toggle()
    await _wait(0.6)
    _check(bool(Net.room.get("guest_ready", false)), "lanclient: guest ready synced")
    var inb := await _wait_until(func(): return app.current_name == "battle" and not bool(app.get("_switching")), 22.0)
    await _wait(1.6)
    _check(inb and app.current_name == "battle", "lanclient: battle started")
    if app.current_name != "battle":
        return
    var bs = app.current_screen
    _check(bs._is_lan and not bs._is_host and bs._local_side == 1, "lanclient: guest side 1")
    var guest_dice_ready := await _wait_until(func(): return bs._lan_dice_panel != null, 4.0)
    _check(guest_dice_ready, "lanclient: 3-dice panel opens before battle")
    if guest_dice_ready:
        var gdp = bs._lan_dice_panel
        _check(gdp.host_dice == [6, 6, 6] and gdp.guest_dice == [1, 1, 1] and int(gdp.first_side) == 0, "lanclient: same 3-dice result received")
        await _shot("qa_lan_dice_guest")
        gdp._on_confirm_pressed()
        await _wait(0.5)
    _check(bs._lan_started, "lanclient: battle unlocked after dice confirmation")
    var gotstate := await _wait_until(func(): return bs._guest_state_ready, 18.0)
    _check(gotstate, "lanclient: initial state received")
    if not gotstate:
        return
    _check(bs._state.heroes == ["mo", "su"], "lanclient: hero ids synced")
    _check(int(bs._state.hp[0]) == 72 and int(bs._state.hp[1]) == 66, "lanclient: loadout hp synced (72 vs 66)")
    _check(bs._state.pill_bags[0].size() == 1 and bs._state.pill_bags[1].size() == 1, "lanclient: both pill bags synced")
    await _shot("qa_lan_battle_guest")
    var myturn := await _wait_until(func(): return bs._guest_state_ready and int(bs._state.active) == 1 and bs._local_can_act(), 22.0)
    _check(myturn, "lanclient: guest turn arrived")
    if not myturn:
        return
    await _wait(0.5)
    var cv: CardView = _find_affordable_card(bs, false)
    if cv != null:
        var uid: String = str(cv.uid)
        bs._on_card_clicked(uid, false)
        await _wait(0.25)
        _check(bs._selected_uid == uid, "lanclient: card select")
        bs._try_play_selected()
        var done := await _wait_until(func(): return bs._busy == false and bs._waiting_for_host == false and not bool(bs._result_shown), 14.0)
        _check(done, "lanclient: action round trip complete")
    else:
        print("[LANCLIENT] no affordable card; skip play")
    await _wait(0.5)
    if int(bs._state.winner) == -1 and int(bs._state.active) == 1 and bs._local_can_act():
        bs._on_end_turn_pressed()
        await _wait(0.3)
        _check(bs._waiting_for_host or int(bs._state.active) == 0, "lanclient: end turn sent")
    var endseen := await _wait_until(func(): return bs._result_shown and int(bs._state.winner) == 0, 28.0)
    _check(endseen, "lanclient: host win result received")
    if not endseen:
        return
    await _wait(0.5)
    var back := await _wait_until(func(): return app.current_name == "lan" and not bool(app.get("_switching")) and Net.phase == "in_room", 18.0)
    await _wait(0.6)
    _check(back and app.current_name == "lan", "lanclient: returned to room")
    if app.current_name == "lan":
        _check(app.current_screen._mode == "room", "lanclient: room UI after return")
    print("[LANCLIENT] finished")
    await _wait(0.8)
# ================= V1.1 EXPANSION QA ===================
func _run_expansion_qa() -> void:
    print("[EXPANSION] begin")
    await _wait(0.8)
    _make_profile("mo")
    app.show_screen("hub", {}, false)
    await _wait(0.9)
    if app.has_modal():
        app.close_modal(false)
        await _wait(0.2)
    _check(app.current_name == "hub", "expansion: hub loaded")
    _check(_find_button_by_text(app, "秘境试炼") != null, "expansion: hub tile 秘境试炼")
    _check(_find_button_by_text(app, "百炼工坊") != null, "expansion: hub tile 百炼工坊")
    _check(_find_button_by_text(app, "江湖商肆") != null, "expansion: hub tile 江湖商肆")

    # --- Forge ---
    app.show_screen("forge", {}, false)
    await _wait(0.9)
    _check(app.current_name == "forge", "expansion: forge screen opens")
    var f = app.current_screen
    GameState.add_coins(300)
    GameState.add_minerals({"tiemeng": 10, "chitong": 10, "xuantie": 10, "hanyin": 10, "lingyu": 5, "xingyun": 5, "longlin": 4})
    GameState.add_fate(5)
    var eq0: int = GameState.get_equipment().size()
    var cr: Dictionary = f._craft_click("eq_qingfeng")
    await _wait(0.25)
    _check(cr.get("ok", false) and GameState.get_equipment().size() == eq0 + 1, "expansion: forge crafts equipment")
    var new_uid := str(GameState.get_equipment()[eq0].get("uid", ""))
    var er: Dictionary = f._equip_click(new_uid)
    await _wait(0.25)
    _check(er.get("ok", false) and GameState.get_equipped_uid("weapon") == new_uid, "expansion: forge equips equipment")
    await _shot("qa_forge_after")

    # --- Shop ---
    app.show_screen("shop", {}, false)
    await _wait(0.9)
    _check(app.current_name == "shop", "expansion: shop screen opens")
    var sh = app.current_screen
    var c0: int = GameState.get_coins()
    var f0: int = GameState.get_fate()
    var br: Dictionary = sh._buy_click("herb:chilingzhi")
    await _wait(0.25)
    _check(br.get("ok", false) and GameState.get_coins() < c0 and GameState.get_fate() == f0 + 1, "expansion: shop buy herb -> coins down, fate +1")
    var c1: int = GameState.get_coins()
    var cb: Dictionary = sh._buy_click("cos:cos_title_guhong")
    await _wait(0.25)
    _check(cb.get("ok", false) and GameState.get_equipped_cosmetic("title") == "cos_title_guhong", "expansion: shop buy cosmetic + auto equip")
    _check(GameState.get_coins() < c1, "expansion: shop deducted coins for cosmetic")
    await _shot("qa_shop_after")

    # --- Secret realm: selection -> enter -> force clear → summary ---
    GameState.set_debug_local_time({"year": 2026, "month": 12, "day": 17, "weekday": 4})
    app.show_screen("secret_realm", {}, false)
    await _wait(0.9)
    _check(app.current_name == "secret_realm", "expansion: secret select screen opens")
    var sr = app.current_screen
    _check(sr._mode == "select", "expansion: secret starts in select mode")
    var entered = sr._enter_trial("trial_qingluo")
    await _wait(0.5)
    _check(bool(entered) and sr._mode == "theater", "expansion: enter trial -> theater")
    _check((sr._nodes as Array).size() == 5, "expansion: theater has 5 scenes")
    await _shot("qa_secret_theater")
    sr._debug_force_clear_to_summary()
    await _wait(0.6)
    _check(sr._mode == "summary", "expansion: theater complete -> summary")
    _check(GameState.get_secret_run().is_empty(), "expansion: secret run closed after summary")

    # --- Hall duel event (dialogue -> dice -> battle -> win -> reward popup) ---
    GameState.clear_debug_local_time()
    app.show_screen("hub", {}, false)
    await _wait(0.7)
    if app.has_modal():
        app.close_modal(false)
        await _wait(0.2)
    var f_before: int = GameState.get_fate()
    var c_before: int = GameState.get_coins()
    var ev_started: bool = Events.debug_force_hall_event(app, "hall_duel_1")
    await _wait(0.5)
    var dlg = Events.get_active_dialog()
    _check(ev_started and dlg != null and app.has_modal(), "expansion: hall duel event dialog opens")
    if dlg != null:
        dlg.debug_skip_dialogue()
        await _wait(0.25)
        dlg.debug_choose(0)
        await _wait(0.6)
    await _qa_resolve_dice()
    await _wait_until(func(): return app.current_name == "battle" and not bool(app.get("_switching")), 8.0)
    await _wait(1.2)
    _check(app.current_name == "battle", "expansion: event duel battle starts after dice")
    if app.current_name == "battle":
        var ebs = app.current_screen
        _check(not (ebs._event_battle as Dictionary).is_empty(), "expansion: battle has event_battle context")
        ebs._state["hp"][1] = 1
        ebs._state["block"][1] = 0
        ebs._state["statuses"][1]["vulnerable"] = 0
        var c_ev = _find_affordable_card(ebs, true)
        if c_ev != null:
            ebs._on_card_clicked(c_ev.uid, false)
            await _wait(0.15)
            ebs._try_play_selected()
            await _wait_until(func(): return ebs._result_shown, 8.0)
        _check(ebs._result_shown, "expansion: event duel victory reaches result")
        if ebs._result_shown:
            ebs._claim_ai_victory()
            await _wait(0.6)
            _check(app.has_modal(), "expansion: event duel reward popup opens")
            _check(not Events.last_duel_result.is_empty(), "expansion: Events.last_duel_result recorded")
            _check(GameState.get_fate() > f_before and GameState.get_coins() > c_before, "expansion: event duel win grants fate/coins")
            await _click_button_text("回到落雁镇")
            await _wait_until(func(): return app.current_name == "hub" and not bool(app.get("_switching")), 8.0)
            await _wait(0.6)
    _check(app.current_name == "hub", "expansion: event duel returns to hub")

    # --- Battle helper event (accept -> helper attacks -> win -> helper share) ---
    app.show_screen("battle", {"enemy_id": "e1", "first_side": 0, "cycle": 1}, false)
    await _wait(1.3)
    _check(app.current_name == "battle", "expansion: helper test battle starts")
    if app.current_name == "battle":
        var hb = app.current_screen
        var hstarted: bool = Events.debug_force_battle_event(hb, "battle_helper_1")
        await _wait(0.5)
        var hdlg = Events.get_active_dialog()
        _check(hstarted and hdlg != null, "expansion: battle helper dialog opens")
        if hdlg != null:
            hdlg.debug_skip_dialogue()
            await _wait(0.2)
            hdlg.debug_choose(0)
            await _wait(0.3)
            hdlg.debug_continue_outcome()
            await _wait(0.4)
        _check(str((hb._state.get("helper", {}) as Dictionary).get("name", "")) == "白衣剑客", "expansion: helper added to BattleModel")
        await _shot("qa_battle_helper")
        hb._on_end_turn_pressed()
        await _wait_until(func(): return hb._busy == false and int(hb._state.round) >= 2, 10.0)
        var logtext: String = "\n".join(PackedStringArray(hb._state.log))
        _check(logtext.find("援手白衣剑客") >= 0, "expansion: helper attacks at end of player turn")
        if not hb._result_shown:
            hb._state["hp"][1] = 1
            hb._state["block"][1] = 0
            hb._state["statuses"][1]["vulnerable"] = 0
            var c_h = _find_affordable_card(hb, true)
            if c_h != null:
                hb._on_card_clicked(c_h.uid, false)
                await _wait(0.15)
                hb._try_play_selected()
                await _wait_until(func(): return hb._result_shown, 8.0)
        _check(hb._result_shown, "expansion: helper battle reaches result")
        if hb._result_shown:
            hb._claim_ai_victory()
            await _wait_until(func(): return app.current_name == "reward" and not bool(app.get("_switching")), 8.0)
            await _wait(0.6)
            if app.current_name == "reward":
                var rs = app.current_screen
                _check((rs.reward.get("helper_lines", []) as Array).size() > 0, "expansion: reward carries helper share lines")
                _check(int(rs.reward.get("fate_gain", 0)) > 0, "expansion: reward carries fate gain")
                await _shot("qa_reward_helper")
                rs._finish(false)
                await _wait_until(func(): return app.current_name == "hub" and not bool(app.get("_switching")), 8.0)
                await _wait(0.5)

    # --- Battle enemy ally event (accept -> 1v2) ---
    app.show_screen("battle", {"enemy_id": "e1", "first_side": 0, "cycle": 1}, false)
    await _wait(1.3)
    if app.current_name == "battle":
        var ab = app.current_screen
        var astarted: bool = Events.debug_force_battle_event(ab, "battle_ally_1")
        await _wait(0.5)
        var adlg = Events.get_active_dialog()
        _check(astarted and adlg != null, "expansion: battle enemy-ally dialog opens")
        if adlg != null:
            adlg.debug_skip_dialogue()
            await _wait(0.2)
            adlg.debug_choose(0)
            await _wait(0.3)
            adlg.debug_continue_outcome()
            await _wait(0.4)
        _check(str((ab._state.get("enemy_ally", {}) as Dictionary).get("name", "")) == "山匪同伙", "expansion: enemy ally added (1v2)")
        await _shot("qa_battle_ally")
    app.show_screen("hub", {}, false)
    await _wait(0.5)
    print("[EXPANSION] finished")

