extends SceneTree
## v1.1 扩展系统（GameState/ExpansionData）自动化测试
## 运行：godot --headless --path <project> --script res://tests/test_expansion.gd

const GS = preload("res://scripts/autoload/game_state.gd")
const Exp = preload("res://scripts/data/expansion_data.gd")
const TEST_PATH := "res://tools/_test_expansion_save.json"

var gs
var passed: int = 0
var failed: int = 0

func _check(cond: bool, msg: String) -> void:
    if cond:
        passed += 1
        print("[PASS] " + msg)
    else:
        failed += 1
        print("[FAIL] " + msg)

func _init() -> void:
    print("============================================================")
    print("  《一个武侠梦》v1.1 扩展系统自动化测试")
    print("============================================================")
    var abs_path := ProjectSettings.globalize_path(TEST_PATH)
    if FileAccess.file_exists(abs_path):
        DirAccess.remove_absolute(abs_path)
    gs = GS.new()
    gs.save_path = TEST_PATH
    root.add_child(gs)
    _t_cultivation()
    _t_shop()
    _t_forge()
    _t_cycle()
    _t_secret()
    _t_legacy()
    print("")
    print("============================================================")
    print("SUMMARY: %d PASS, %d FAIL" % [passed, failed])
    print("============================================================")
    if FileAccess.file_exists(abs_path):
        DirAccess.remove_absolute(abs_path)
    if failed > 0:
        quit(1)
    else:
        print("RESULT: ALL PASS")
        quit(0)

func _t_cultivation() -> void:
    print("--- 修炼进度 / 机缘 ---")
    gs.new_game("mo", "试剑人")
    _check(gs.get_fate() == 0 and gs.get_cultivation_level() == 1, "新档机缘 0 / 修炼 Lv.1")
    _check(gs.get_coins() == 80 and gs.get_mineral_count("tiemeng") == 2, "新档银两 80 / 初始矿物")
    var info0: Dictionary = gs.get_cultivation_info()
    _check(int(info0.get("next_at", 0)) == 20 and is_equal_approx(float(info0.get("progress", 0.0)), 0.0), "Lv.1 进度 0/20")
    gs.add_fate(19)
    _check(gs.get_cultivation_level() == 1, "机缘 19 仍 Lv.1")
    gs.add_fate(1)
    _check(gs.get_cultivation_level() == 2 and gs.get_realm().get("name", "") == "炼气", "机缘 20 晋升 Lv.2 炼气")
    _check(int(gs.get_cultivation_info().get("next_at", 0)) == 50, "Lv.2 下一阈值 50")
    gs.add_fate(30)
    _check(gs.get_cultivation_level() == 3, "机缘 50 晋升 Lv.3")
    var lp: Dictionary = gs.get_cultivation_info()
    _check(int(lp.get("progress_value", -1)) == 0 and int(lp.get("progress_max", 0)) == 40, "Lv.3 进度归零 0/40")
    var bb2: Dictionary = gs.get_battle_bonuses()
    _check(int(bb2.get("max_hp", 0)) >= 4, "修炼等级加成进入战斗加成（每级 +2 气血）")
    gs.add_pill("huichun", 1)
    var lo: Dictionary = gs.get_lan_loadout()
    _check(int(lo.get("level", 0)) == 3, "v2 get_lan_loadout.level=3")
    _check(lo.get("bonuses", {}) == gs.get_battle_bonuses(), "v2 get_lan_loadout.bonuses 等于 get_battle_bonuses")
    _check((lo.get("pills", []) as Array).size() == 1 and str((lo.get("pills", []) as Array)[0].get("id", "")) == "huichun", "v2 get_lan_loadout 携丹囊快照")
    var lost: int = gs.lose_fate(100)
    _check(lost == 50 and gs.get_fate() == 0 and gs.get_cultivation_level() == 1, "机缘可被扣除并降级（扣到 0）")
    _check(not gs.lose_fate(5), "空机缘再扣为 0（不为负）")

func _t_shop() -> void:
    print("--- 商肆 / 工具 / 装扮 / 装饰 / 神兵匣 ---")
    gs.new_game("su", "试剑人")
    gs.add_coins(1000)
    var c0: int = gs.get_coins()
    var f0: int = gs.get_fate()
    var r: Dictionary = gs.buy_shop_item("herb:chilingzhi")
    _check(r.get("ok", false) and gs.get_ingredient_count("chilingzhi") == 4, "商肆买药材成功 +1 库存")
    _check(gs.get_coins() == c0 - 14 and gs.get_fate() == f0 + 1, "买药材扣 14 银两、机缘 +1")
    _check(gs.buy_shop_item("herb:chilingzhi").get("ok", false), "药材可重复购买")
    _check(gs.buy_shop_item("no_such_sku").get("ok", true) == false, "无效 SKU 被拒")
    var before_tool: int = gs.get_coins()
    _check(gs.buy_shop_item("tool:tool_ledger").get("ok", false), "买工具 商贾算盘")
    _check(gs.has_tool("tool_ledger") and gs.get_coins() == before_tool - 110, "算盘入账 / 扣 110")
    _check(gs.get_shop_price("herb:chilingzhi") == 12, "算盘使买入价 -10%（14→12）")
    _check(not gs.buy_shop_item("tool:tool_ledger").get("ok", true), "工具不可重复购买")
    _check(gs.buy_shop_item("cos:cos_title_guhong").get("ok", false), "买称号「孤鸿客」")
    _check(gs.get_equipped_cosmetic("title") == "cos_title_guhong", "装扮自动装备")
    _check(gs.buy_shop_item("decor:decor_lantern").get("ok", false) and gs.get_decor().has("decor_lantern"), "买装饰 青铜灯")
    var eqn0: int = gs.get_equipment().size()
    var cr: Dictionary = gs.buy_shop_item("chest:basic")
    _check(cr.get("ok", false) and gs.get_equipment().size() == eqn0 + 1 and cr.get("entry", {}).get("id", "") != "", "神兵匣开出随机装备")
    var c1: int = gs.get_coins()
    var f1: int = gs.get_fate()
    var sp: int = gs.get_sell_price("ingredient", "chilingzhi")
    var sr: Dictionary = gs.sell_item("ingredient", "chilingzhi")
    _check(sr.get("ok", false) and gs.get_coins() == c1 + sp and gs.get_fate() == f1 + 1, "出售药材得银两 + 机缘 1")
    var eqs: Array = gs.get_equipment()
    var sell_uid := str(eqs[0].get("uid", ""))
    var sell_eq: Dictionary = gs.sell_item("equipment", str(eqs[0].get("id", "")), sell_uid)
    _check(sell_eq.get("ok", false) and gs.get_equipment().size() == eqn0, "出售装备移除库存")
    gs.add_minerals({"tiemeng": 99, "chitong": 99, "xuantie": 99, "hanyin": 99, "lingyu": 99, "xingyun": 99, "longlin": 99})
    gs.add_coins(2000)
    gs.add_fate(8)
    _check(gs.buy_shop_item("tool:tool_hammer").get("ok", false), "买工具 百炼锤")
    _check(gs.get_battle_bonuses().has("attack_bonus"), "战斗加成含新键")

func _t_forge() -> void:
    print("--- 装备打造 / 穿戴 / 灵宝 ---")
    gs.new_game("qing", "试剑人")
    gs.add_minerals({"tiemeng": 10, "chitong": 10, "xuantie": 10, "hanyin": 10, "lingyu": 10, "xingyun": 10, "longlin": 10})
    gs.add_coins(500)
    var f0: int = gs.get_fate()
    var cr: Dictionary = gs.craft_equipment("eq_qingfeng")
    _check(cr.get("ok", false) and gs.get_equipment().size() == 1, "打造青锋剑成功")
    var q := int(cr.get("quality", -1))
    _check(q >= 0 and q <= 3 and gs.get_fate() == f0 + 3 + q * 2, "打造按品质得机缘（3+2q）")
    _check(gs.get_mineral_count("tiemeng") == 10 and gs.get_mineral_count("chitong") == 10, "打造抵扣矿物")
    _check(int(gs.get_stats().get("crafted", 0)) == 1, "stats.crafted +1")
    var uid := str(cr.get("entry", {}).get("uid", ""))
    var er: Dictionary = gs.equip_equipment(uid)
    _check(er.get("ok", false) and gs.get_equipped_uid("weapon") == uid, "装备青锋剑到兵器槽")
    var eb: Dictionary = Exp.equipment_bonuses("eq_qingfeng", q)
    _check(int(gs.get_battle_bonuses().get("attack_bonus", 0)) == int(eb.get("attack_bonus", 0)), "装备加成进入战斗加成")
    _check(gs.unequip_slot("weapon").get("ok", false) and gs.get_equipped_uid("weapon") == "", "卸下兵器槽")
    var keep_min: Dictionary = gs.get_minerals()
    gs.data["minerals"] = {}
    _check(not gs.craft_equipment("eq_zhaodan").get("ok", true), "材料不足时拒绝打造")
    gs.data["minerals"] = keep_min
    gs.add_treasure("treasure_qingmu")
    _check(gs.has_treasure("treasure_qingmu") and not gs.add_treasure("treasure_qingmu"), "灵宝唯一")
    _check(int(gs.get_treasure_bonuses().get("start_regen", 0)) == 1, "灵宝加成生效")
    gs.equip_equipment(uid)
    gs.add_minerals({"tiemeng": 10, "chitong": 10, "xuantie": 10, "hanyin": 10, "lingyu": 10, "xingyun": 10, "longlin": 10})
    _check(gs.craft_equipment("eq_xingyun").get("ok", false), "打造星陨剑")
    _check(gs.get_equipment().size() == 2, "背包内装备 2 件")
    _check(gs.equip_cosmetic("cos_title_jianghu").get("ok", true) == false, "未拥有装扮不能装备")

func _t_cycle() -> void:
    print("--- 周目 ---")
    gs.new_game("mo", "试剑人")
    _check(gs.get_cycle() == 1 and not gs.can_advance_cycle(), "初始周目 1，不可入轮回")
    for eid in ["e1", "e2", "e3", "e4", "e5"]:
        gs.claim_victory(eid)
    _check(not gs.can_advance_cycle(), "未破 e6 时不可入下一周目")
    var before_xp: int = gs.get_xp()
    var rw: Dictionary = gs.claim_victory("e6")
    _check(rw.get("first_clear", false) and int(rw.get("xp", 0)) > 0, "e6 首胜正常结算")
    _check(gs.can_advance_cycle(), "六悬赏全破可入下一周目")
    _check(int(rw.get("fate_gain", 0)) > 0 and int(rw.get("coins_gain", 0)) > 0 and not (rw.get("minerals_gain", {}) as Dictionary).is_empty(), "胜利附带机缘/银两/矿物")
    var adv: Dictionary = gs.advance_cycle()
    _check(adv.get("ok", false) and gs.get_cycle() == 2 and gs.get_cycle_defeated().is_empty(), "advance_cycle → 周目 2，cycle_defeated 清空")
    _check(is_equal_approx(Exp.cycle_enemy_hp_mult(2), 1.12) and is_equal_approx(Exp.cycle_reward_mult(2), 1.25), "周目倍率函数 1.12 / 1.25")
    var xp0: int = gs.get_xp()
    var r2: Dictionary = gs.claim_victory("e1")
    _check(int(r2.get("xp", 0)) == int(round(10.0 * 1.25)), "周目 2 再战 e1 修为按奖励倍率放大")
    _check(gs.get_xp() == xp0 + int(r2.get("xp", 0)), "周目 2 修为入账")
    for eid in ["e2", "e3", "e4", "e5", "e6"]:
        gs.claim_victory(eid)
    _check(gs.can_advance_cycle() and gs.advance_cycle().get("ok", false) and gs.get_cycle() == 3, "可连续进入周目 3（无上限循环）")

func _t_secret() -> void:
    print("--- 秘境试炼 ---")
    gs.new_game("qing", "试剑人")
    gs.set_debug_local_time({"year": 2026, "month": 12, "day": 16, "weekday": 3})
    _check(not bool(gs.get_secret_window().get("is_open", true)), "周三未开放")
    _check(not bool(gs.get_trial_status("trial_qingluo").get("allowed", true)), "周三不可入秘境")
    _check(not bool(gs.begin_secret_trial("trial_qingluo").get("ok", true)), "周三 begin_secret_trial 被拒")
    gs.set_debug_local_time({"year": 2026, "month": 12, "day": 17, "weekday": 4})
    _check(bool(gs.get_secret_window().get("is_open", false)), "周四开放")
    _check(bool(gs.get_trial_status("trial_qingluo").get("allowed", false)), "Lv.1 可入 青萝灵谷")
    _check(not bool(gs.get_trial_status("trial_chiyan").get("allowed", true)), "Lv.1 不可入 赤焰熔窟")
    var br: Dictionary = gs.begin_secret_trial("trial_qingluo")
    _check(br.get("ok", false), "周四开始青萝灵谷")
    var run: Dictionary = gs.get_secret_run()
    _check(str(run.get("trial_id", "")) == "trial_qingluo" and (run.get("nodes", []) as Array).size() == 5, "秘境生成 5 个横向场景")
    var kinds: Array = []
    for nd in run.nodes: kinds.append(str(nd.kind))
    _check(kinds.has("battle") and kinds.has("loot") and kinds.has("event") and kinds.has("boss"), "场景含 battle/loot/event/boss")
    _check(bool(gs.get_trial_status("trial_qingluo").get("run_in_progress", false)), "进入后 run_in_progress=true（可继续）")
    var br2: Dictionary = gs.begin_secret_trial("trial_qingluo")
    _check(br2.get("ok", false) and int(br2.get("run", {}).get("index", -1)) == 0, "再次 begin 返回进行中的同一 run")
    var guard := 0
    while int(gs.get_secret_run().get("index", 99)) < (gs.get_secret_run().get("nodes", []) as Array).size() and guard < 12:
        guard += 1
        var rr: Dictionary = gs.get_secret_run()
        var idx := int(rr.get("index", 0))
        var nd: Dictionary = (rr.get("nodes", []) as Array)[idx]
        if str(nd.get("kind", "")) == "battle" or str(nd.get("kind", "")) == "boss":
            var cb: Dictionary = gs.claim_secret_battle("trial_qingluo", str(nd.get("enemy_id", "beast_1")), idx)
            _check(cb.get("ok", false), "claim_secret_battle @%d 成功" % idx)
        else:
            _check(gs.secret_node_cleared(idx).get("ok", false), "secret_node_cleared @%d" % idx)
    _check(int(gs.get_secret_run().get("index", 0)) == 5, "五个场景走完")
    var fin: Dictionary = gs.secret_finish_run()
    _check(fin.get("ok", false), "secret_finish_run 圆满")
    _check(gs.get_secret_run().is_empty(), "完成后 run 清空")
    _check(gs.has_treasure("treasure_qingmu"), "青萝灵谷首通必得灵宝 青木灵珠")
    _check(int(gs.get_stats().get("secret_runs", 0)) == 1, "stats.secret_runs = 1")
    _check(not bool(gs.begin_secret_trial("trial_qingluo").get("ok", true)), "完成后本周仍不可再入")
    gs.set_debug_local_time({"year": 2026, "month": 12, "day": 24, "weekday": 4})
    _check(bool(gs.get_trial_status("trial_qingluo").get("allowed", false)), "下周四可再入")
    _check(bool(gs.begin_secret_trial("trial_qingluo").get("ok", false)), "下周四可开启新一次")
    gs.abandon_secret_run()
    _check(gs.get_secret_run().is_empty(), "放弃后 run 清空")
    _check(not bool(gs.get_trial_status("trial_qingluo").get("allowed", true)), "放弃后本周仍不可再入")
    gs.clear_debug_local_time()

func _t_legacy() -> void:
    print("--- 旧存档升级 ---")
    var legacy := {"version": 1, "hero_id": "mo", "player_name": "旧梦", "deck": ["n01"], "xp": 7, "ingredients": {"zhusha": 2}, "pills": [], "unlocked_nodes": [], "defeated": ["e1", "e2", "e3", "e4", "e5", "e6"], "alchemy": {"discovered": ["huichun"], "brewed": 1, "xp": 5}, "stats": {"battles": 3, "wins": 2}, "settings": {"music": 0.5}, "tutorial_seen": true, "ending_seen": false, "created_at": "", "next_pill_seq": 1}
    var f := FileAccess.open(gs.save_path, FileAccess.WRITE)
    f.store_string(JSON.stringify(legacy))
    f.close()
    gs.load_from_disk()
    _check(gs.get_fate() == 0 and gs.get_coins() == 80, "旧存档补机缘 0 / 银两 80")
    _check(gs.get_equipment().is_empty() and gs.get_mineral_count("tiemeng") == 2 and gs.get_tools().is_empty(), "旧存档补新字段（装备空 / 初始矿物 / 工具空）")
    _check(gs.get_cycle() == 1 and gs.get_cycle_defeated().size() == 6, "旧存档 six defeated 迁移到 cycle_defeated")
    _check(gs.can_advance_cycle(), "旧存档已破六敌可入下一周目")
    _check(int(gs.get_stats().get("crafted", -1)) == 0 and int(gs.get_stats().get("shop_trades", -1)) == 0, "旧存档补新统计键")
