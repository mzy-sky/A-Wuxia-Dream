extends SceneTree

## BattleModel / EnemyAI 自动化测试。
## 运行：godot --headless --path <project> --script res://tests/test_battle_model.gd
## 全部通过 exit 0；有 FAIL 则 exit 1。

const BattleModelScript = preload("res://scripts/core/battle_model.gd")
const EnemyAIScript = preload("res://scripts/core/enemy_ai.gd")
const GameDataScript = preload("res://scripts/data/game_data.gd")

const STATUS_KEYS: Array = ["strength", "poison", "vulnerable", "weak", "regen", "stun"]
const TYPE_KEYS: Array = ["剑招", "身法", "内功", "符法", "丹术"]

var passed: int = 0
var failed: int = 0
var _uid_seq: int = 0


func _init() -> void:
    print("============================================================")
    print("  《一个武侠梦》BattleModel 自动化测试")
    print("============================================================")
    _t_setup()
    _t_cards_basic()
    _t_statuses()
    _t_passives()
    _t_meta()
    _t_pills()
    _t_conditions()
    _t_enemy_ai()
    _t_win_lose()
    _t_lan()
    _t_misc()
    print("")
    print("============================================================")
    print("SUMMARY: %d PASS, %d FAIL" % [passed, failed])
    print("============================================================")
    if failed > 0:
        print("RESULT: FAIL")
        quit(1)
    else:
        print("RESULT: ALL PASS")
        quit(0)


# ------------------------------------------------------------
# 断言/辅助
# ------------------------------------------------------------

func _check(cond: bool, msg: String) -> void:
    if cond:
        passed += 1
        print("  [PASS] " + msg)
    else:
        failed += 1
        print("  [FAIL] " + msg)


func _eq(actual: Variant, expected: Variant, msg: String) -> void:
    if actual == expected:
        _check(true, msg)
    else:
        _check(false, "%s  (expected=%s, actual=%s)" % [msg, str(expected), str(actual)])


func _section(title: String) -> void:
    print("")
    print("== " + title + " ==")


func _zero_statuses() -> Dictionary:
    var d: Dictionary = {}
    for k in STATUS_KEYS:
        d[k] = 0
    return d


func _zero_types() -> Dictionary:
    var d: Dictionary = {}
    for k in TYPE_KEYS:
        d[k] = 0
    return d


func _new_ai(hero_id: String = "mo", enemy_id: String = "e1", meta: Dictionary = {}, seed: int = 20261215):
    var bm = BattleModelScript.new()
    bm.setup({"mode": "ai", "hero_id": hero_id, "enemy_id": enemy_id, "meta": meta, "seed": seed})
    return bm


func _new_lan(hero_id: String = "mo", opp_id: String = "su", seed: int = 7, extra: Dictionary = {}):
    var cfg: Dictionary = {"mode": "lan", "hero_id": hero_id, "player_name": "房主", "opp_hero_id": opp_id, "opp_name": "客人", "seed": seed}
    for k in extra:
        cfg[k] = extra[k]
    var bm = BattleModelScript.new()
    bm.setup(cfg)
    return bm


func _give(bm, side: int, ids: Array) -> Array:
    var uids: Array = []
    var hand: Array = []
    for cid in ids:
        _uid_seq += 1
        var uid: String = "t%d_%d" % [side, _uid_seq]
        hand.append({"uid": uid, "id": str(cid)})
        uids.append(uid)
    bm.state["hands"][side] = hand
    bm.state["hand_counts"][side] = hand.size()
    return uids


## 清空双方状态/护盾/回合标记，设置 side0 手牌与内力（不动 hp / active / round / enemy_intent）。
func _prep(bm, hand_ids: Array = [], qi: int = 3) -> Array:
    for s in [0, 1]:
        bm.state["block"][s] = 0
        bm.state["statuses"][s] = _zero_statuses()
        bm.state["first_sword_used"][s] = false
        bm.state["first_block_used"][s] = false
        bm.state["first_pill_used"][s] = false
        bm.state["cards_played_this_turn"][s] = 0
        bm.state["types_played_this_turn"][s] = _zero_types()
    bm.state["pill_used_this_turn"] = false
    bm.state["qi"][0] = qi
    return _give(bm, 0, hand_ids)


func _evs(events: Array, etype: String) -> Array:
    var out: Array = []
    for e in events:
        if str((e as Dictionary).get("type", "")) == etype:
            out.append(e)
    return out


func _ev(events: Array, etype: String) -> Dictionary:
    for e in events:
        if str((e as Dictionary).get("type", "")) == etype:
            return e as Dictionary
    return {}


func _ids(cards: Array) -> Array:
    var out: Array = []
    for c in cards:
        if typeof(c) == TYPE_STRING:
            out.append(str(c))
        else:
            out.append(str((c as Dictionary).get("id", "")))
    return out


func _has_log(bm, needle: String) -> bool:
    for line in bm.state["log"] as Array:
        if str(line).find(needle) >= 0:
            return true
    return false


func _snap(bm) -> String:
    return JSON.stringify(bm.state)


# ------------------------------------------------------------
# A. setup / 初始状态
# ------------------------------------------------------------

func _t_setup() -> void:
    _section("A. setup：三英雄初始 HP / 抽牌 5 / 内力 3 / 牌堆 10")
    var required_state_keys: Array = ["mode", "heroes", "names", "faces", "enemy_id", "background", "active", "round",
        "hp", "max_hp", "block", "qi", "max_qi", "statuses", "hands", "draw_pile", "discard_pile", "exhaust_pile",
        "enemy_intent", "winner", "pill_used_this_turn", "first_sword_used", "first_block_used", "first_pill_used",
        "cards_played_this_turn", "types_played_this_turn", "hand_counts", "log"]
    for hid in ["mo", "su", "qing"]:
        var bm = _new_ai(hid, "e1", {}, 123)
        var hero: Dictionary = GameDataScript.HEROES[hid] as Dictionary
        var enemy: Dictionary = GameDataScript.ENEMIES["e1"] as Dictionary
        print("-- hero=%s --" % hid)
        _eq(int(bm.state["hp"][0]), int(hero["hp"]), "%s 初始气血" % hid)
        _eq(int(bm.state["max_hp"][0]), int(hero["hp"]), "%s 最大气血" % hid)
        _eq(int(bm.state["hp"][1]), int(enemy["hp"]), "%s 对 e1 敌方初始气血" % hid)
        _eq((bm.state["hands"][0] as Array).size(), 5, "%s 初始手牌 5 张" % hid)
        _eq((bm.state["draw_pile"][0] as Array).size(), 5, "%s 初始抽牌堆 5 张" % hid)
        _eq((bm.state["discard_pile"][0] as Array).size(), 0, "%s 初始弃牌堆 0" % hid)
        var total: int = (bm.state["hands"][0] as Array).size() + (bm.state["draw_pile"][0] as Array).size() + (bm.state["discard_pile"][0] as Array).size() + (bm.state["exhaust_pile"][0] as Array).size()
        _eq(total, 10, "%s 初始牌堆总数 10" % hid)
        _eq(int(bm.state["qi"][0]), 3, "%s 初始内力 3" % hid)
        _eq(bm.state["max_qi"], [3, 3], "%s max_qi [3,3]" % hid)
        _eq(int(bm.state["active"]), 0, "%s setup 后 active=0" % hid)
        _eq(int(bm.state["round"]), 1, "%s setup 后 round=1" % hid)
        _eq(int(bm.state["winner"]), -1, "%s setup 后 winner=-1" % hid)
        _eq(bm.state["heroes"], [hid, "e1"], "%s heroes=[hero,enemy]" % hid)
        _eq(bm.state["names"], ["无名少侠", "刀疤三"], "%s 默认 names" % hid)
        _eq(bm.state["faces"][0], hero["face"], "%s 英雄 face 路径" % hid)
        _eq(bm.state["faces"][1], enemy["face"], "%s 敌人 face 路径" % hid)
        _eq(bm.state["enemy_id"], "e1", "%s enemy_id" % hid)
        _eq(bm.state["background"], enemy["background"], "%s background 来自敌人数据" % hid)
        _eq(bm.state["hand_counts"], [5, 0], "%s hand_counts [5,0]" % hid)
        _eq(str((bm.state["enemy_intent"] as Dictionary).get("id", "")), str((enemy["pattern"] as Array)[0]), "%s 初始意图=pattern[0]" % hid)
        var intent: Dictionary = bm.state["enemy_intent"] as Dictionary
        _check(intent.has("name") and intent.has("desc") and intent.has("icon") and intent.has("effects"), "%s enemy_intent 含 name/desc/icon/effects" % hid)
        var all_status_zero: bool = true
        for s in [0, 1]:
            for k in STATUS_KEYS:
                if not (bm.state["statuses"][s] as Dictionary).has(k) or int((bm.state["statuses"][s] as Dictionary)[k]) != 0:
                    all_status_zero = false
        _check(all_status_zero, "%s 双方 statuses 六键齐全且为 0" % hid)
        var type_zero: bool = true
        for k in TYPE_KEYS:
            if int((bm.state["types_played_this_turn"][0] as Dictionary).get(k, -1)) != 0:
                type_zero = false
        _check(type_zero, "%s types_played_this_turn 五类齐全且为 0" % hid)
        var has_all: bool = true
        for k in required_state_keys:
            if not bm.state.has(k):
                has_all = false
        _check(has_all, "%s state 必需字段齐全" % hid)
        _check((bm.state["log"] as Array).size() >= 1 and typeof((bm.state["log"] as Array)[0]) == TYPE_STRING, "%s 初始 log 有中文战报" % hid)

        # 手牌 uid 唯一且牌 id 合法
        var seen: Dictionary = {}
        var all_valid: bool = true
        for c in bm.state["hands"][0] as Array:
            var cd: Dictionary = c as Dictionary
            if seen.has(str(cd["uid"])) or not GameDataScript.CARDS.has(str(cd["id"])):
                all_valid = false
            seen[str(cd["uid"])] = true
        _check(all_valid, "%s 初始手牌 uid 唯一且 id 合法" % hid)

    # seed 可复现
    var a = _new_ai("mo", "e1", {}, 2024)
    var b = _new_ai("mo", "e1", {}, 2024)
    _eq(JSON.stringify(a.state["hands"][0]), JSON.stringify(b.state["hands"][0]), "相同 seed：初始手牌一致")
    _eq(JSON.stringify(a.state["draw_pile"][0]), JSON.stringify(b.state["draw_pile"][0]), "相同 seed：抽牌堆一致")
    _eq(JSON.stringify(a.state["enemy_intent"]), JSON.stringify(b.state["enemy_intent"]), "相同 seed：初始意图一致")
    # 自定义名字
    var named = BattleModelScript.new()
    named.setup({"mode": "ai", "hero_id": "su", "player_name": "测试侠客", "enemy_id": "e2", "seed": 1})
    _eq(named.state["names"], ["测试侠客", "阿紫"], "player_name 可自定义；敌方名为敌人数据名")
    _eq(named.state["heroes"], ["su", "e2"], "enemy e2：heroes=[su,e2]")


# ------------------------------------------------------------
# B. 出牌 / 伤害 / 护盾 / 抽牌 / 洗牌 / 弃牌 / exhaust
# ------------------------------------------------------------

func _t_cards_basic() -> void:
    _section("B. 出牌扣费 / 伤害 / 护盾 / 抽牌 / 洗牌 / 手牌上限 / exhaust")

    # B1 基础剑法：扣费、伤害、弃牌、计数、事件、战报
    var bm = _new_ai("su", "e1", {}, 11)
    var uids: Array = _prep(bm, ["n01"])
    _eq(bm.get_effective_cost(uids[0]), 1, "get_effective_cost(n01)=1")
    var can: Dictionary = bm.can_play_card(uids[0])
    _check(bool(can["ok"]) and str(can["reason"]) == "", "can_play_card 可出牌 ok=true reason 空")
    var hp_before: int = int(bm.state["hp"][1])
    var r: Dictionary = bm.play_card(uids[0])
    _check(bool(r["ok"]), "play_card(n01) 成功")
    _eq(str(r["error"]), "", "成功时 error 为空")
    _eq(int(bm.state["qi"][0]), 2, "n01 扣 1 内力（3->2）")
    _eq(int(bm.state["hp"][1]), hp_before - 6, "n01 造成 6 伤害")
    _eq((bm.state["hands"][0] as Array).size(), 0, "打出的牌离开手牌")
    _eq((bm.state["discard_pile"][0] as Array).size(), 1, "n01 进入弃牌堆")
    _eq(str(((bm.state["discard_pile"][0] as Array)[0] as Dictionary)["id"]), "n01", "弃牌堆里 id=n01")
    _eq(str(((bm.state["discard_pile"][0] as Array)[0] as Dictionary)["uid"]), str(uids[0]), "弃牌保留原 uid")
    _eq(int(bm.state["cards_played_this_turn"][0]), 1, "cards_played_this_turn=1")
    _eq(int((bm.state["types_played_this_turn"][0] as Dictionary)["剑招"]), 1, "types_played 剑招=1")
    _eq(int(bm.state["hand_counts"][0]), 0, "hand_counts 更新为 0")
    var dmg_events: Array = _evs(r["events"], "damage")
    _eq(dmg_events.size(), 1, "n01 产生 1 个 damage 事件")
    if dmg_events.size() == 1:
        var de: Dictionary = dmg_events[0] as Dictionary
        _eq(int(de["amount"]), 6, "damage.amount=6")
        _eq(int(de["blocked"]), 0, "damage.blocked=0")
        _eq(int(de["hp_loss"]), 6, "damage.hp_loss=6")
        _eq(str(de["source"]), "attack", "damage.source=attack")
        _eq(int(de["target"]), 1, "damage.target=1")
    var pc: Dictionary = _ev(r["events"], "play_card")
    _eq(str(pc.get("card_id", "")), "n01", "play_card 事件 card_id=n01")
    _eq(str(pc.get("name", "")), "基础剑法", "play_card 事件 name=基础剑法")
    _eq(str(pc.get("card_type", "")), "剑招", "play_card 事件 card_type=剑招")
    _eq(int(_ev(r["events"], "qi").get("delta", 0)), -1, "qi 事件 delta=-1")
    _check(_has_log(bm, "你打出【基础剑法】，造成 6 点伤害。"), "战报精确包含 你打出【基础剑法】，造成 6 点伤害。")
    _check(_has_log(bm, "你打出【基础剑法】"), "战报含牌名")

    # B2 失败不改 state
    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n01"], 0)
    var before: String = _snap(bm)
    var c2: Dictionary = bm.can_play_card(uids[0])
    _check(not bool(c2["ok"]) and str(c2["reason"]) == "内力不足", "内力不足：can_play_card ok=false reason=内力不足")
    var r2: Dictionary = bm.play_card(uids[0])
    _check(not bool(r2["ok"]) and str(r2["error"]) == "内力不足", "内力不足：play_card 失败 error=内力不足")
    _eq(_snap(bm), before, "play_card 失败不改 state")
    var r3: Dictionary = bm.play_card("no_such_uid")
    _check(not bool(r3["ok"]) and str(r3["error"]) == "手牌中没有这张牌", "未知 uid：play_card 失败 error=手牌中没有这张牌")
    _eq(_snap(bm), before, "未知 uid 失败不改 state")
    var c3: Dictionary = bm.can_play_card("no_such_uid")
    _check(not bool(c3["ok"]) and str(c3["reason"]) == "手牌中没有这张牌", "未知 uid：can_play_card reason=手牌中没有这张牌")
    _check(bm.get_effective_cost("no_such_uid") == 0, "未知 uid 的 get_effective_cost=0")
    _eq(bm.get_effective_cost("m01"), 1, "get_effective_cost 可回退按卡牌 id 取 cost")

    # B3 护盾（su，无 qing 被动）
    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n03"])
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "铁布衫可打出")
    _eq(int(bm.state["block"][0]), 7, "铁布衫获得 7 护盾")
    _eq(int(bm.state["qi"][0]), 2, "铁布衫耗 1 内力")
    var bl: Array = _evs(r["events"], "block")
    _eq(bl.size(), 1, "普通英雄 block 事件 1 个")
    if bl.size() == 1:
        _eq(int((bl[0] as Dictionary)["amount"]), 7, "block 事件 amount=7")
        _eq(int((bl[0] as Dictionary)["target"]), 0, "block 事件 target=0")

    # B4 护盾先吸收敌方攻击伤害
    bm = _new_ai("su", "e1", {}, 11)
    _prep(bm, [])
    bm.state["block"][0] = 5
    bm.state["hp"][0] = 62
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["slash"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _check(bool(r["ok"]), "end_turn 成功")
    _eq(int(bm.state["hp"][0]), 60, "5 护盾抵消 7 伤害：62->60")
    _eq(int(bm.state["block"][0]), 0, "新回合开始清空自身 block")
    _eq(int(bm.state["active"]), 0, "AI end_turn 一次后回到 active=0")
    _eq(int(bm.state["round"]), 2, "side0 新回合 round=2")
    _eq(int(bm.state["hp"][1]), 44, "敌方未被玩家伤害")
    _eq((bm.state["hands"][0] as Array).size(), 5, "新回合已抽 5 张")
    var hit: Dictionary = {}
    for nde in _evs(r["events"], "damage"):
        if str((nde as Dictionary).get("source", "")) == "attack":
            hit = nde as Dictionary
    _eq(int(hit.get("amount", -1)), 7, "敌方攻击 damage.amount=7")
    _eq(int(hit.get("blocked", -1)), 5, "先扣护盾 blocked=5")
    _eq(int(hit.get("hp_loss", -1)), 2, "hp_loss=2")
    _check(_ev(r["events"], "enemy_action").get("intent_id", "") == "slash", "enemy_action 事件 intent_id=slash")
    _check(_has_log(bm, "刀疤三使出【劈风刀】"), "战报包含 刀疤三使出【劈风刀】")
    _check(_has_log(bm, "你受到 2 点伤害"), "战报含 你受到 2 点伤害")

    # B5 抽牌 + 条件抽牌 + 手牌上限
    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n05"])
    bm.state["draw_pile"][0] = [{"uid": "d3", "id": "n01"}, {"uid": "d2", "id": "n01"}, {"uid": "d1", "id": "n01"}]
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "心眼可打出")
    _eq(_ids(bm.state["hands"][0] as Array), ["n01", "n01"], "心眼（条件不满足）抽 2 张")
    _eq(str((bm.state["hands"][0] as Array)[0]["uid"]), "d1", "抽牌从抽牌堆顶（数组末尾）开始")
    _eq((bm.state["draw_pile"][0] as Array).size(), 1, "抽 2 后抽牌堆剩 1")
    _eq(int(bm.state["hand_counts"][0]), 2, "hand_counts=2")
    _eq(_evs(r["events"], "draw").size(), 2, "每抽一张一个 draw 事件（2 个）")
    if _evs(r["events"], "draw").size() > 0:
        _eq((((_evs(r["events"], "draw")[0]) as Dictionary)["cards"] as Array).size(), 1, "draw 事件 cards 含 1 个 id")
        _eq(str((((_evs(r["events"], "draw")[0]) as Dictionary)["cards"] as Array)[0]), "n01", "draw 事件 cards[0]=n01")
    _eq(_ids(bm.state["discard_pile"][0] as Array), ["n05"], "心眼进弃牌堆")
    _eq(int(bm.state["cards_played_this_turn"][0]), 1, "出牌计数在效果结算后 +1")

    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n05"])
    bm.state["cards_played_this_turn"][0] = 2
    bm.state["draw_pile"][0] = [{"uid": "d3", "id": "n01"}, {"uid": "d2", "id": "n01"}, {"uid": "d1", "id": "n01"}]
    r = bm.play_card(uids[0])
    _eq((bm.state["hands"][0] as Array).size(), 3, "played_at_least 2：心眼抽 2+1=3")
    _eq(_evs(r["events"], "draw").size(), 3, "draw 事件 3 个")

    bm = _new_ai("su", "e1", {}, 11)
    var ten_ids: Array = ["n05"]
    for i in range(9):
        ten_ids.append("n01")
    uids = _prep(bm, ten_ids)
    bm.state["draw_pile"][0] = [{"uid": "z3", "id": "n01"}, {"uid": "z2", "id": "n01"}, {"uid": "z1", "id": "n01"}]
    r = bm.play_card(uids[0])
    _eq((bm.state["hands"][0] as Array).size(), 10, "手牌上限 10：打出 1 张后抽满到 10")
    _eq(_evs(r["events"], "draw").size(), 1, "手牌满后只抽 1 张")
    _eq((bm.state["draw_pile"][0] as Array).size(), 2, "被上限拦下的牌留在抽牌堆")
    _eq(int(bm.state["hand_counts"][0]), 10, "hand_counts=10")

    # B6 抽牌堆空 -> 洗弃牌堆
    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n05"])
    bm.state["draw_pile"][0] = []
    bm.state["discard_pile"][0] = [{"uid": "x1", "id": "n01"}, {"uid": "x2", "id": "n01"}, {"uid": "x3", "id": "n01"}]
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "抽牌堆空时可洗牌继续抽")
    _eq(_evs(r["events"], "shuffle").size(), 1, "触发 1 个 shuffle 事件")
    _eq((bm.state["hands"][0] as Array).size(), 2, "洗牌后抽 2 张")
    _eq((bm.state["draw_pile"][0] as Array).size(), 1, "洗牌后抽牌堆剩 1")
    _eq(_ids(bm.state["discard_pile"][0] as Array), ["n05"], "打出的 n05 结算后才进弃牌堆")
    var all_uids: Array = []
    for c in bm.state["hands"][0] as Array:
        all_uids.append(str((c as Dictionary)["uid"]))
    for c in bm.state["draw_pile"][0] as Array:
        all_uids.append(str((c as Dictionary)["uid"]))
    all_uids.sort()
    _eq(all_uids, ["x1", "x2", "x3"], "洗牌后旧弃牌 3 张在抽牌堆+手牌中不丢")

    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["n05"])
    bm.state["draw_pile"][0] = []
    bm.state["discard_pile"][0] = []
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "无牌可抽也不报错")
    _eq((bm.state["hands"][0] as Array).size(), 0, "无牌可抽时 hand 为空")
    _eq(_evs(r["events"], "draw").size(), 0, "无牌可抽不产生 draw 事件")

    # B7 回合结束弃手牌 + 新回合抽 5
    bm = _new_ai("su", "e1", {}, 11)
    _prep(bm, ["n01", "n03"])
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    var disc_ev: Dictionary = _ev(r["events"], "discard")
    _eq(_ids(disc_ev.get("cards", []) as Array), ["n01", "n03"], "end_turn 弃掉手牌（discard 事件）")
    _eq((bm.state["hands"][0] as Array).size(), 5, "结束回合后新回合抽 5 张")
    _eq((bm.state["discard_pile"][0] as Array).size(), 2, "被弃手牌进入弃牌堆")
    _eq(int(bm.state["cards_played_this_turn"][0]), 0, "新回合重置 cards_played_this_turn")
    _eq(int(bm.state["hand_counts"][0]), 5, "hand_counts=5")
    _eq(_evs(r["events"], "turn_end").size(), 2, "turn_end 事件：side0 + side1")

    # B8 exhaust
    bm = _new_ai("su", "e1", {}, 11)
    uids = _prep(bm, ["m10"])
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "m10（exhaust）可打出")
    _eq(int(bm.state["qi"][0]), 0, "m10 耗 3 内力")
    _eq(int(bm.state["hp"][1]), 44 - 18, "m10 三段 6 共 18 伤害")
    _eq(_evs(r["events"], "damage").size(), 3, "m10 产生 3 个 damage 事件")
    _eq((bm.state["exhaust_pile"][0] as Array).size(), 1, "exhaust 牌进入 exhaust_pile")
    _eq(_ids(bm.state["exhaust_pile"][0] as Array), ["m10"], "exhaust_pile 内为 m10")
    _eq((bm.state["discard_pile"][0] as Array).size(), 0, "exhaust 牌不进弃牌堆")
    _eq(str(_ev(r["events"], "exhaust").get("card_id", "")), "m10", "产生 exhaust 事件")


# ------------------------------------------------------------
# C. 状态：力量/虚弱/易伤/中毒/回春/定身/净化
# ------------------------------------------------------------

func _t_statuses() -> void:
    _section("C. 状态结算：力量 / 虚弱 / 易伤 / 中毒 / 回春 / 定身 / 净化")

    # 力量：每段攻击 +N
    var bm = _new_ai("su", "e1", {}, 21)
    var uids: Array = _prep(bm, ["n01"])
    bm.state["statuses"][0]["strength"] = 2
    var r: Dictionary = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 8, "力量 2：n01 6+2=8 伤害")
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 8, "力量加成后 damage.amount=8")

    # 虚弱：floor(x*0.75)
    bm = _new_ai("su", "e1", {}, 21)
    uids = _prep(bm, ["n01"])
    bm.state["statuses"][0]["weak"] = 1
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 4, "虚弱：floor(6*0.75)=4 伤害")

    # 易伤：floor(x*1.5)
    bm = _new_ai("su", "e1", {}, 21)
    uids = _prep(bm, ["n01"])
    bm.state["statuses"][1]["vulnerable"] = 1
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 9, "易伤：floor(6*1.5)=9 伤害")

    # weak / vulnerable 回合结束各 -1（只减行动方自己的）
    bm = _new_ai("su", "e1", {}, 21)
    _prep(bm, [])
    bm.state["statuses"][0]["weak"] = 2
    bm.state["statuses"][0]["vulnerable"] = 3
    bm.state["statuses"][1]["vulnerable"] = 2
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["statuses"][0]["weak"]), 1, "side0 回合结束 weak 2->1")
    _eq(int(bm.state["statuses"][0]["vulnerable"]), 2, "side0 回合结束 vulnerable 3->2")
    _eq(int(bm.state["statuses"][1]["vulnerable"]), 1, "side1 回合结束 vulnerable 2->1（只减自己）")
    _eq(int(bm.state["statuses"][1]["weak"]), 0, "side1 weak 未受影响仍为 0")

    # 中毒：敌方回合开始掉血（无视护盾）并 -1，且先于敌人行动
    bm = _new_ai("su", "e1", {}, 21)
    _prep(bm, [])
    bm.state["hp"][1] = 44
    bm.state["block"][1] = 10
    bm.state["statuses"][1]["poison"] = 5
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["hp"][1]), 39, "敌方中毒 5：回合开始 44->39")
    _eq(int(bm.state["statuses"][1]["poison"]), 4, "中毒触发后层数 5->4")
    _eq(int(bm.state["block"][1]), 6, "中毒不消耗护盾：之后 guard 的 6 护盾独自生效")
    var poison_events: Array = []
    for nde in _evs(r["events"], "damage"):
        if str((nde as Dictionary).get("source", "")) == "poison":
            poison_events.append(nde)
    _eq(poison_events.size(), 1, "中毒产生 1 个 damage(source=poison) 事件")
    if poison_events.size() == 1:
        _eq(int((poison_events[0] as Dictionary).get("blocked", -1)), 0, "中毒 damage.blocked=0")
        _eq(int((poison_events[0] as Dictionary).get("hp_loss", -1)), 5, "中毒 hp_loss=5")
    _check(r["events"].find(poison_events[0]) < r["events"].find(_ev(r["events"], "enemy_action")), "中毒结算先于敌人行动")

    # 回春先于中毒：先回复再扣血；两者都 -1
    bm = _new_ai("su", "e1", {}, 21)
    _prep(bm, [])
    bm.state["hp"][0] = 50
    bm.state["statuses"][0]["regen"] = 3
    bm.state["statuses"][0]["poison"] = 4
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 49, "回春 3 后中毒 4：50->53->49")
    _eq(int(bm.state["statuses"][0]["regen"]), 2, "回春层数 3->2")
    _eq(int(bm.state["statuses"][0]["poison"]), 3, "中毒层数 4->3")
    var heal_idx: int = -1
    var poison_idx: int = -1
    for i in range((r["events"] as Array).size()):
        var ee: Dictionary = r["events"][i] as Dictionary
        if str(ee.get("type", "")) == "heal" and heal_idx == -1:
            heal_idx = i
        if str(ee.get("type", "")) == "damage" and str(ee.get("source", "")) == "poison" and poison_idx == -1:
            poison_idx = i
    _check(heal_idx >= 0 and poison_idx > heal_idx, "回合开始顺序：回春 heal 在中毒 damage 之前")

    # 定身（敌方）：跳过整个敌方回合，没有 enemy_action，层数 -1 并回到 side0
    bm = _new_ai("su", "e1", {}, 21)
    _prep(bm, [])
    bm.state["statuses"][1]["stun"] = 1
    r = bm.end_turn()
    _eq(_evs(r["events"], "stun_skip").size(), 1, "敌方 stun_skip 事件 1 个")
    _eq(int(_ev(r["events"], "stun_skip").get("side", -1)), 1, "stun_skip.side=1")
    _eq(_evs(r["events"], "enemy_action").size(), 0, "被定身的敌人不会行动")
    _eq(int(bm.state["statuses"][1]["stun"]), 0, "定身层数 -1 为 0")
    _eq(int(bm.state["active"]), 0, "敌方被跳过：自动回到 active=0")
    _eq(int(bm.state["round"]), 2, "敌方被跳过：仍进入 side0 新回合 round=2")
    _eq(int(bm.state["hp"][0]), 62, "敌方被定身：玩家未受伤")
    _eq((bm.state["hands"][0] as Array).size(), 5, "敌方被定身：玩家照常抽 5")
    _eq(str((bm.state["enemy_intent"] as Dictionary).get("id", "")), "slash", "被定身未行动：enemy_intent 不变")

    # 定身（玩家）：side0 下个回合被跳过，敌人连续行动两次
    bm = _new_ai("mo", "e1", {}, 21)
    _prep(bm, [])
    bm.state["statuses"][0]["stun"] = 1
    r = bm.end_turn()
    _eq(_evs(r["events"], "stun_skip").size(), 1, "玩家 stun_skip 事件 1 个")
    _eq(int(_ev(r["events"], "stun_skip").get("side", -1)), 0, "stun_skip.side=0")
    _eq(_evs(r["events"], "enemy_action").size(), 2, "玩家被跳过：敌人连续行动 2 次（slash + double）")
    _eq(int(bm.state["hp"][0]), 57, "玩家 70 - 7(slash) - 6(double) = 57：跳过的回合无敌方伤害空档")
    _eq(int(bm.state["round"]), 3, "玩家跳过一回合后 round=3")
    _eq(int(bm.state["active"]), 0, "stun 跳过结束后回到 active=0")
    _eq(int(bm.state["statuses"][0]["stun"]), 0, "玩家 stun 层数归 0")
    _eq(str((bm.state["enemy_intent"] as Dictionary).get("id", "")), "guard", "两次行动后敌人意图=guard")
    var turns0: int = 0
    for te in _evs(r["events"], "turn_start"):
        if int((te as Dictionary)["side"]) == 0: turns0 += 1
    _eq(turns0, 2, "events 中 side0 turn_start 两次（round2 被跳过 + round3 正常）")

    # 净化：weak/vulnerable/poison 归零，stun 不动（q05 净天地神咒）
    bm = _new_ai("qing", "e1", {}, 21)
    uids = _prep(bm, ["q05"])
    bm.state["statuses"][0] = {"strength": 2, "poison": 5, "vulnerable": 3, "weak": 2, "regen": 1, "stun": 1}
    bm.state["hp"][0] = 50
    bm.state["draw_pile"][0] = [{"uid": "dd2", "id": "n01"}, {"uid": "dd1", "id": "n01"}]
    r = bm.play_card(uids[0])
    _check(bool(r["ok"]), "q05（净天地神咒）可打出")
    _eq(int(bm.state["statuses"][0]["weak"]), 0, "cleanse：weak 归零")
    _eq(int(bm.state["statuses"][0]["vulnerable"]), 0, "cleanse：vulnerable 归零")
    _eq(int(bm.state["statuses"][0]["poison"]), 0, "cleanse：poison 归零")
    _eq(int(bm.state["statuses"][0]["stun"]), 1, "cleanse：stun 不动")
    _eq(int(bm.state["statuses"][0]["strength"]), 2, "cleanse：strength 不动")
    _eq(int(bm.state["statuses"][0]["regen"]), 1, "cleanse：regen 不动")
    _eq(int(bm.state["hp"][0]), 54, "q05 回复 4：50->54")
    _eq((bm.state["hands"][0] as Array).size(), 1, "q05 抽 1 张")
    var ce: Dictionary = _ev(r["events"], "cleanse")
    _eq(int(ce.get("side", -1)), 0, "cleanse 事件 side=0")
    _eq(int(((ce.get("removed", {}) as Dictionary)).get("poison", -1)), 5, "cleanse.removed.poison=5")
    _check(r["events"].find(ce) < r["events"].find(_ev(r["events"], "heal")), "cleanse 事件在 heal 之前（按 effects 顺序）")


# ------------------------------------------------------------
# D. 英雄被动：mo / su / qing
# ------------------------------------------------------------

func _t_passives() -> void:
    _section("D. 英雄被动：mo 首剑 +3 / su 首丹 +2 / qing 首盾 +2")

    # mo：每回合第一张剑招的第一次攻击效果每段 +3
    var bm = _new_ai("mo", "e1", {}, 31)
    var uids: Array = _prep(bm, ["m01"])
    var r: Dictionary = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 12, "mo 首张剑招 m01：9+3=12 伤害")
    _check(bool(bm.state["first_sword_used"][0]), "mo 首张剑招后 first_sword_used[0]=true")
    var d1: Array = _evs(r["events"], "damage")
    _eq(int((d1[0] as Dictionary)["amount"]), 12, "mo 被动反映在 damage.amount")

    # 同一回合第二张剑招不再 +3
    var u2: Array = _give(bm, 0, ["m01"])
    r = bm.play_card(u2[0])
    _eq(int(bm.state["hp"][1]), 32 - 9, "mo 第二张剑招无加成：9 伤害（32->23）")
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 9, "第二张剑招 damage.amount=9")

    # 多段：只加在「第一个 attack 效果」的每段上
    bm = _new_ai("mo", "e1", {}, 31)
    uids = _prep(bm, ["m02"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 11, "mo 首张 m02：第一段 4+3=7，第二段 4，共 11")
    var d2: Array = _evs(r["events"], "damage")
    _eq(d2.size(), 2, "m02 两段 damage")
    if d2.size() == 2:
        _eq(int((d2[0] as Dictionary)["amount"]), 7, "m02 第一段 amount=7（含 mo +3）")
        _eq(int((d2[1] as Dictionary)["amount"]), 4, "m02 第二段 amount=4（不再加成）")

    # 先打非剑招牌不消耗首剑
    bm = _new_ai("mo", "e1", {}, 31)
    uids = _prep(bm, ["m03", "m01"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["statuses"][0]["strength"]), 2, "m03 获得 2 力量")
    _check(not bool(bm.state["first_sword_used"][0]), "非剑招牌不消耗首张剑招标记")
    r = bm.play_card(uids[1])
    _eq(int(bm.state["hp"][1]), 44 - 14, "先 m03（力量+2）再首剑 m01：9+2+3=14")
    _check(bool(bm.state["first_sword_used"][0]), "首剑打出后 first_sword_used[0]=true")

    # 首剑标记每回合重置（下回合第一张剑招再次 +3，且可穿透敌方护盾）
    bm = _new_ai("mo", "e1", {}, 31)
    uids = _prep(bm, ["m01"])
    bm.play_card(uids[0])
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _check(not bool(bm.state["first_sword_used"][0]), "回合结束/新回合后 first_sword_used 重置 false")
    _eq(int(bm.state["block"][1]), 6, "guard 后敌方 block=6")
    u2 = _give(bm, 0, ["m01"])
    r = bm.play_card(u2[0])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 12, "新回合首张剑招再次 +3：amount=12")
    _eq(int(bm.state["hp"][1]), 32 - 6, "12 伤害先被 6 护盾挡下：hp 32->26")

    # su：每回合首次服用丹药额外回复 2
    bm = _new_ai("su", "e1", {}, 31)
    _prep(bm, [])
    bm.state["hp"][0] = 50
    r = bm.use_pill("pu1", "huichun", 0)
    _check(bool(r["ok"]), "su 首次用回春丹成功")
    _eq(int(bm.state["hp"][0]), 60, "回春丹 q0 8 + su 被动 2 = 10：50->60")
    var heals: Array = _evs(r["events"], "heal")
    _eq(heals.size(), 2, "su 首丹：heal 事件 2 个（8 与被动 2）")
    if heals.size() == 2:
        _eq(int((heals[0] as Dictionary)["amount"]), 8, "先结算丹药 heal 8")
        _eq(int((heals[1] as Dictionary)["amount"]), 2, "再结算 su 被动 heal 2")
    _check(bool(bm.state["first_pill_used"][0]), "首次用丹后 first_pill_used[0]=true")
    _check(bool(bm.state["pill_used_this_turn"]), "用丹后 pill_used_this_turn=true")
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _check(not bool(bm.state["first_pill_used"][0]), "新回合 first_pill_used 重置")
    _check(not bool(bm.state["pill_used_this_turn"]), "新回合 pill_used_this_turn 重置")
    bm.state["hp"][0] = 40
    r = bm.use_pill("pu2", "huichun", 0)
    _eq(int(bm.state["hp"][0]), 50, "下回合首次用丹：su 被动再次 +2（40->50）")
    _eq(_evs(r["events"], "heal").size(), 2, "下一次首丹同样有 2 个 heal 事件")

    # qing：每回合首次获得护盾额外 +2（先加 value 再触发），同回合第二次不加
    bm = _new_ai("qing", "e1", {}, 31)
    uids = _prep(bm, ["q02"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["block"][0]), 10, "qing 首张护盾牌 q02：8 + 2 被动 = 10 护盾")
    _check(bool(bm.state["first_block_used"][0]), "qing 首盾后 first_block_used[0]=true")
    var blks: Array = _evs(r["events"], "block")
    _eq(blks.size(), 2, "qing 首盾产生 2 个 block 事件（8 + 被动 2）")
    if blks.size() == 2:
        _eq(int((blks[0] as Dictionary)["amount"]), 8, "先加 value=8")
        _eq(int((blks[1] as Dictionary)["amount"]), 2, "再触发 qing 被动=2")
        _check(bool((blks[1] as Dictionary).get("passive", false)), "被动 block 事件 passive=true")
    var u3: Array = _give(bm, 0, ["q02"])
    r = bm.play_card(u3[0])
    _eq(int(bm.state["block"][0]), 18, "同回合第二张护盾牌不再触发 +2：10+8=18")
    _eq(_evs(r["events"], "block").size(), 1, "同回合第二次 block 只有 1 个事件")

    # qing 与 start_block 叠加：开局 4 + 2 = 6，且消耗本回合首盾
    bm = _new_ai("qing", "e1", {"start_block": 4}, 31)
    _eq(int(bm.state["block"][0]), 6, "qing + start_block 4：开局 4+2=6 护盾")
    _check(bool(bm.state["first_block_used"][0]), "开局护盾也消耗 qing 每回合首盾标记")
    uids = _give(bm, 0, ["q02"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["block"][0]), 14, "qing 开局已触发首盾：q02 只 +8 → 14")
    _eq(_evs(r["events"], "block").size(), 1, "q02 不再触发 qing 被动（block 事件 1 个）")
    bm = _new_ai("su", "e1", {"start_block": 4}, 31)
    _eq(int(bm.state["block"][0]), 4, "非 qing 英雄 start_block 只有 4 护盾")

    # qing 被动每回合重置：新回合首盾再次 +2
    bm = _new_ai("qing", "e1", {}, 31)
    uids = _prep(bm, ["q02"])
    bm.play_card(uids[0])
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["block"][0]), 0, "新回合开始清空护盾")
    _check(not bool(bm.state["first_block_used"][0]), "新回合 first_block_used 重置")
    u3 = _give(bm, 0, ["q02"])
    r = bm.play_card(u3[0])
    _eq(int(bm.state["block"][0]), 10, "新回合第一张护盾牌再次 8+2=10")


# ------------------------------------------------------------
# E. meta 加成（仅 AI side0）
# ------------------------------------------------------------

func _t_meta() -> void:
    _section("E. meta：max_hp / start_block / start_regen / attack_bonus / first_attack_bonus / start_strength / pill_heal / enemy_start_poison / draw_bonus")

    # max_hp
    var bm = _new_ai("mo", "e1", {"max_hp": 8}, 41)
    _eq(int(bm.state["max_hp"][0]), 78, "meta.max_hp 8：max_hp 70->78")
    _eq(int(bm.state["hp"][0]), 78, "meta.max_hp 8：初始 hp 同步 78")
    _eq(int(bm.state["max_hp"][1]), 44, "meta.max_hp 不影响敌人")

    # start_strength
    bm = _new_ai("su", "e1", {"start_strength": 2}, 41)
    _eq(int(bm.state["statuses"][0]["strength"]), 2, "meta.start_strength 2：开局力量=2")
    var uids: Array = _give(bm, 0, ["n01"])
    var r: Dictionary = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 8, "start_strength 2：n01 6+2=8 伤害")

    # start_regen：开局获得层数，不立即在满血时被消耗
    bm = _new_ai("su", "e1", {"start_regen": 2}, 41)
    _eq(int(bm.state["statuses"][0]["regen"]), 2, "meta.start_regen 2：setup 后 regen=2（未立即消耗）")
    bm.state["hp"][0] = 50
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 52, "start_regen：下回合开始回复 2（50->52）")
    _eq(int(bm.state["statuses"][0]["regen"]), 1, "start_regen 触发后 2->1")

    # enemy_start_poison
    bm = _new_ai("su", "e1", {"enemy_start_poison": 3}, 41)
    _eq(int(bm.state["statuses"][1]["poison"]), 3, "meta.enemy_start_poison 3：开局敌方中毒=3")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][1]), 41, "敌方首次回合开始：中毒 3 → 44->41")
    _eq(int(bm.state["statuses"][1]["poison"]), 2, "敌方中毒 3->2")
    _eq(int(bm.state["hp"][0]), 55, "enemy_start_poison 不妨碍敌方 slash：62->55")

    # draw_bonus
    bm = _new_ai("su", "e1", {"draw_bonus": 1}, 41)
    _eq((bm.state["hands"][0] as Array).size(), 6, "meta.draw_bonus 1：初始手牌 6（5+1）")
    _eq((bm.state["draw_pile"][0] as Array).size(), 4, "meta.draw_bonus 1：初始抽牌堆 4")
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq((bm.state["hands"][0] as Array).size(), 6, "draw_bonus：新回合仍抽 6 张")
    var draw_side0: int = 0
    for de in _evs(r["events"], "draw"):
        if int((de as Dictionary)["side"]) == 0: draw_side0 += 1
    _eq(draw_side0, 6, "draw_bonus：新回合产生 6 个 side0 draw 事件")

    # attack_bonus：每段 +N（只 AI side0）
    bm = _new_ai("su", "e1", {"attack_bonus": 2}, 41)
    uids = _prep(bm, ["n01"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 8, "attack_bonus 2：n01 6+2=8")
    uids = _give(bm, 0, ["m02"])
    r = bm.play_card(uids[0])
    var da: Array = _evs(r["events"], "damage")
    _eq(da.size(), 2, "attack_bonus：m02 两段 damage")
    if da.size() == 2:
        _eq(int((da[0] as Dictionary)["amount"]), 6, "attack_bonus 每段：4+2=6（第一段）")
        _eq(int((da[1] as Dictionary)["amount"]), 6, "attack_bonus 每段：4+2=6（第二段）")
    bm = _new_ai("su", "e1", {"attack_bonus": 2}, 41)
    _prep(bm, [])
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["slash"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 62 - 7, "attack_bonus 不作用于敌人：slash 仍是 7")

    # first_attack_bonus：每回合第一张剑招（第一个 attack 效果每段）+N
    bm = _new_ai("su", "e1", {"first_attack_bonus": 4}, 41)
    uids = _prep(bm, ["m01", "m01"])
    r = bm.play_card(uids[0])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 13, "first_attack_bonus 4：首张 m01 9+4=13")
    r = bm.play_card(uids[1])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 9, "第一张剑招之后不再 +4（第二张 9）")
    _eq(int(bm.state["hp"][1]), 44 - 22, "首剑 13 + 次剑 9 = 22 伤害")

    bm = _new_ai("su", "e1", {"first_attack_bonus": 4}, 41)
    uids = _prep(bm, ["m02"])
    r = bm.play_card(uids[0])
    da = _evs(r["events"], "damage")
    if da.size() == 2:
        _eq(int((da[0] as Dictionary)["amount"]), 8, "first_attack_bonus 只加第一个 attack 效果：4+4=8")
        _eq(int((da[1] as Dictionary)["amount"]), 4, "第二个 attack 效果仍为 4")
    _eq(int(bm.state["hp"][1]), 44 - 12, "m02 + first_attack_bonus：8+4=12")

    bm = _new_ai("su", "e1", {"first_attack_bonus": 4}, 41)
    uids = _prep(bm, ["n03", "m01"])
    bm.play_card(uids[0])
    r = bm.play_card(uids[1])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 13, "非剑招先行不消耗 first_attack_bonus：m01 9+4=13")

    # mo 被动 + first_attack_bonus + attack_bonus 叠加
    bm = _new_ai("mo", "e1", {"attack_bonus": 2, "first_attack_bonus": 4}, 41)
    uids = _prep(bm, ["m01"])
    r = bm.play_card(uids[0])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 18, "叠加：9+attack_bonus2+mo3+first_attack_bonus4=18")
    _eq(int(bm.state["hp"][1]), 44 - 18, "叠加后 hp 44->26")

    # 伤害公式顺序：+力量 -> 虚弱 x0.75 -> 易伤 x1.5 -> +attack_bonus -> +mo -> +first_attack_bonus
    bm = _new_ai("mo", "e1", {"attack_bonus": 2, "first_attack_bonus": 4}, 41)
    uids = _prep(bm, ["m01"])
    bm.state["statuses"][0]["strength"] = 3
    bm.state["statuses"][0]["weak"] = 1
    bm.state["statuses"][1]["vulnerable"] = 1
    r = bm.play_card(uids[0])
    _eq(int(_ev(r["events"], "damage").get("amount", 0)), 22, "公式顺序：floor(floor((9+3)*0.75)*1.5)+2+3+4 = 22")
    _eq(int(bm.state["hp"][1]), 44 - 22, "公式顺序后 hp 44->22")

    # pill_heal
    bm = _new_ai("su", "e1", {"pill_heal": 3}, 41)
    _prep(bm, [])
    bm.state["hp"][0] = 40
    r = bm.use_pill("ph1", "huichun", 0)
    _eq(int(bm.state["hp"][0]), 53, "pill_heal 3 + su 2 + 回春 8：40->53")
    var hls: Array = _evs(r["events"], "heal")
    _eq(hls.size(), 3, "su 首丹 + pill_heal：heal 事件 3 个 [8,2,3]")
    if hls.size() == 3:
        _eq(int((hls[2] as Dictionary)["amount"]), 3, "最后一个 heal 为 meta.pill_heal=3")
    bm = _new_ai("mo", "e1", {"pill_heal": 3}, 41)
    _prep(bm, [])
    bm.state["hp"][0] = 40
    r = bm.use_pill("ph2", "huichun", 0)
    _eq(int(bm.state["hp"][0]), 51, "非 su 英雄 pill_heal：回春 8 + 3 = 11（40->51）")

    # start_block 仅首回合（首回合开始），新回合不重复发放
    bm = _new_ai("su", "e1", {"start_block": 4}, 41)
    _eq(int(bm.state["block"][0]), 4, "start_block 开局获得 4 护盾")
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["block"][0]), 0, "start_block 只在首回合：新回合清空后不再发放")


# ------------------------------------------------------------
# F. 丹药
# ------------------------------------------------------------

func _t_pills() -> void:
    _section("F. 丹药 quality 数值 / 每回合限一次 / 各类效果 / 失败不改 state")

    var expected_heal: Array = [8, 11, 14, 18]
    for q in [0, 1, 2, 3]:
        var bm = _new_ai("mo", "e1", {}, 51)
        _prep(bm, [])
        bm.state["hp"][0] = 20
        var r: Dictionary = bm.use_pill("pu_q%d" % q, "huichun", q)
        _check(bool(r["ok"]), "回春丹 quality=%d 使用成功" % q)
        _eq(int(bm.state["hp"][0]), 20 + int(expected_heal[q]), "回春丹 q%d 回复 %d" % [q, int(expected_heal[q])])
        var pe: Dictionary = _ev(r["events"], "pill")
        _eq(str(pe.get("pill_uid", "")), "pu_q%d" % q, "pill 事件含 pill_uid（q%d）" % q)
        _eq(str(pe.get("pill_id", "")), "huichun", "pill 事件 pill_id=huichun")
        _eq(str(pe.get("name", "")), "回春丹", "pill 事件 name=回春丹")
        _eq(int(pe.get("quality", -1)), q, "pill 事件 quality=%d" % q)
        _eq(int(pe.get("side", -1)), 0, "pill 事件 side=0")
        _check(bool(bm.state["pill_used_this_turn"]), "用丹后 pill_used_this_turn=true")
        _check(bool(bm.state["first_pill_used"][0]), "用丹后 first_pill_used[0]=true（非 su 也标记）")
        _eq(int(bm.state["cards_played_this_turn"][0]), 0, "用丹不计入 cards_played_this_turn")
        var spec_val: int = int((GameDataScript.get_pill_effects("huichun", q)[0] as Dictionary)["value"])
        _eq(spec_val, int(expected_heal[q]), "GameData.get_pill_effects(huichun,q%d) 数值=%d" % [q, int(expected_heal[q])])

    # 每回合限一次；失败不改 state；新回合重置
    var bm2 = _new_ai("mo", "e1", {}, 51)
    _prep(bm2, [])
    bm2.state["hp"][0] = 20
    var r2: Dictionary = bm2.use_pill("p_first", "huichun", 0)
    _check(bool(r2["ok"]), "本回合第一枚丹药成功")
    _eq(int(bm2.state["hp"][0]), 28, "回春 q0 后 hp 20->28")
    var before: String = _snap(bm2)
    var r3: Dictionary = bm2.use_pill("p_second", "huichun", 1)
    _check(not bool(r3["ok"]), "同回合第二枚丹药失败")
    _eq(str(r3["error"]), "本回合已服用过丹药", "第二枚丹药 error 精确为 本回合已服用过丹药")
    _eq(_snap(bm2), before, "丹药失败不改 state")
    bm2.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    bm2.end_turn()
    _check(not bool(bm2.state["pill_used_this_turn"]), "新回合 pill_used_this_turn 重置 false")
    _check(not bool(bm2.state["first_pill_used"][0]), "新回合 first_pill_used[0] 重置 false")
    r3 = bm2.use_pill("p_third", "huichun", 0)
    _check(bool(r3["ok"]), "新回合可再次服用丹药")
    _eq(int(bm2.state["hp"][0]), 36, "新回合回春 q0：28->36")

    # 非法 quality / 未知 pill_id / active / winner
    var bm3 = _new_ai("mo", "e1", {}, 51)
    _prep(bm3, [])
    before = _snap(bm3)
    var r4: Dictionary = bm3.use_pill("badq", "huichun", 4)
    _check(not bool(r4["ok"]) and str(r4["error"]) == "丹药品质无效", "quality=4：error=丹药品质无效")
    r4 = bm3.use_pill("badq", "huichun", -1)
    _check(not bool(r4["ok"]) and str(r4["error"]) == "丹药品质无效", "quality=-1：error=丹药品质无效")
    r4 = bm3.use_pill("badp", "not_a_pill", 0)
    _check(not bool(r4["ok"]) and str(r4["error"]) == "丹药不存在", "未知 pill_id：error=丹药不存在")
    _eq(_snap(bm3), before, "非法丹药调用不改 state")
    bm3.state["active"] = 1
    r4 = bm3.use_pill("x", "huichun", 0)
    _check(not bool(r4["ok"]) and str(r4["error"]) == "当前不是你的回合", "active!=0 时 use_pill 失败")
    bm3.state["active"] = 0

    # 各类型丹药效果（直接走 GameData.get_pill_effects）
    var bm4 = _new_ai("mo", "e1", {}, 51)
    _prep(bm4, [])
    r4 = bm4.use_pill("p_tiegu", "tiegu", 2)
    _eq(int(bm4.state["block"][0]), 14, "铁骨丹 q2：14 护盾")
    bm4 = _new_ai("mo", "e1", {}, 51)
    _prep(bm4, [])
    r4 = bm4.use_pill("p_cuidu", "cuidu", 3)
    _eq(int(bm4.state["statuses"][1]["poison"]), 8, "淬毒丹 q3：敌方 8 层中毒")
    bm4 = _new_ai("mo", "e1", {}, 51)
    _prep(bm4, [])
    bm4.state["qi"][0] = 0
    bm4.state["draw_pile"][0] = [{"uid": "pd3", "id": "n01"}, {"uid": "pd2", "id": "n01"}, {"uid": "pd1", "id": "n01"}]
    r4 = bm4.use_pill("p_ningshen", "ningshen", 2)
    _eq(int(bm4.state["qi"][0]), 1, "凝神丹 q2：获得 1 内力")
    _eq((bm4.state["hands"][0] as Array).size(), 2, "凝神丹 q2：抽 2 张")
    _eq(_evs(r4["events"], "draw").size(), 2, "凝神丹产生 2 个 draw 事件")

    bm4 = _new_ai("mo", "e1", {}, 51)
    _prep(bm4, [])
    bm4.state["statuses"][0] = {"strength": 2, "poison": 5, "vulnerable": 3, "weak": 2, "regen": 1, "stun": 1}
    bm4.state["hp"][0] = 40
    bm4.state["draw_pile"][0] = [{"uid": "px1", "id": "n01"}, {"uid": "px2", "id": "n01"}]
    r4 = bm4.use_pill("p_qingxin", "qingxin", 0)
    _eq(int(bm4.state["hp"][0]), 44, "清心丹 q0：回复 4（40->44）")
    _eq(int(bm4.state["statuses"][0]["weak"]), 0, "清心丹 cleanse：weak=0")
    _eq(int(bm4.state["statuses"][0]["vulnerable"]), 0, "清心丹 cleanse：vulnerable=0")
    _eq(int(bm4.state["statuses"][0]["poison"]), 0, "清心丹 cleanse：poison=0")
    _eq(int(bm4.state["statuses"][0]["stun"]), 1, "清心丹 cleanse：stun 不动")
    _eq((bm4.state["hands"][0] as Array).size(), 1, "清心丹 q0：抽 1 张")
    _eq(_evs(r4["events"], "cleanse").size(), 1, "清心丹产生 cleanse 事件")


# ------------------------------------------------------------
# G. 条件 effect（cond）
# ------------------------------------------------------------

func _t_conditions() -> void:
    _section("G. 条件 effect：played_at_least / played_type / status（执行当下检查）")

    # m06：基本 7+7；此前已出 3 张 → 第三段 +5
    var bm = _new_ai("su", "e1", {}, 61)
    var uids: Array = _prep(bm, ["m06"])
    var r: Dictionary = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 14, "m06（played_at_least 3 不满足）：7+7=14")
    _eq(_evs(r["events"], "damage").size(), 2, "m06 不满足条件时 2 段 damage")
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["m06"])
    bm.state["cards_played_this_turn"][0] = 3
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 19, "m06（此前已出 3 张）：7+7+5=19")
    var dm4: Array = _evs(r["events"], "damage")
    _eq(dm4.size(), 3, "m06 满足条件时 3 段 damage")
    if dm4.size() == 3:
        _eq(int((dm4[2] as Dictionary)["amount"]), 5, "m06 第三段 amount=5")
    _eq(int(bm.state["cards_played_this_turn"][0]), 4, "预置 3 张后出牌 → 计数 4（条件判定时不含当前牌）")

    # m05 played_type 剑招 >=1
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["m05"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["block"][0]), 8, "m05 无剑招历史：只有 8 护盾")
    _eq(int(_ev(r["events"], "block").get("amount", 0)), 8, "m05 block 事件 amount=8")
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["m05"])
    bm.state["types_played_this_turn"][0]["剑招"] = 1
    r = bm.play_card(uids[0])
    _eq(int(bm.state["block"][0]), 12, "m05 有剑招历史：8+4=12 护盾")
    _eq(_evs(r["events"], "block").size(), 2, "m05 满足条件：2 个 block 事件")

    # s03 status opponent poison >=1（在攻击之后、状态施加当下检查）
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s03"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 39, "s03（敌方无毒）：只造成 5 伤害")
    _eq(int(bm.state["statuses"][1]["poison"]), 0, "s03（敌方无毒）：不施加中毒")
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s03"])
    bm.state["statuses"][1]["poison"] = 1
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 39, "s03（敌方已中毒）：5 伤害")
    _eq(int(bm.state["statuses"][1]["poison"]), 4, "s03：已有 1 毒 + 3 = 4 层")

    # s08：先施加 6 毒，后一条 cond 在同一张牌内看到新毒 → 再 +4（执行当下检查）
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s08"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["statuses"][1]["poison"]), 10, "s08 执行当下检查：6 毒后 cond 成立再 +4 = 10")
    _eq(int(bm.state["hp"][1]), 44, "s08 不造成伤害")
    _eq(int(bm.state["qi"][0]), 1, "s08 耗 2 内力（3->1）")

    # s07：无毒只 4 伤害；有毒 4+10 伤害并回复 3
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s07"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 40, "s07（无毒）：4 伤害")
    _eq(int(bm.state["hp"][0]), 62, "s07（无毒）：不回血")
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s07"])
    bm.state["statuses"][1]["poison"] = 2
    bm.state["hp"][0] = 50
    r = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 44 - 14, "s07（有毒）：4+10=14 伤害")
    _eq(int(bm.state["hp"][0]), 53, "s07（有毒）：回复 3（50->53）")

    # s06：有毒时力量 +1 再 +1
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s06"])
    r = bm.play_card(uids[0])
    _eq(int(bm.state["statuses"][0]["strength"]), 1, "s06（无毒）：只 +1 力量")
    bm = _new_ai("su", "e1", {}, 61)
    uids = _prep(bm, ["s06"])
    bm.state["statuses"][1]["poison"] = 1
    r = bm.play_card(uids[0])
    _eq(int(bm.state["statuses"][0]["strength"]), 2, "s06（有毒）：+1 再 +1 = 2 力量")
    _eq(_evs(r["events"], "status").size(), 2, "s06 满足条件产生 2 个 status 事件")


# ------------------------------------------------------------
# H. 敌人 AI：pattern 循环 / 四类 special / 不连续重复 / desc 估算
# ------------------------------------------------------------

func _t_enemy_ai() -> void:
    _section("H. 敌人 AI：意图循环、特殊意图、条件判定、不连续重复、desc 估算")

    for eid in GameDataScript.ENEMY_ORDER:
        var ebm = _new_ai("mo", str(eid), {}, 71)
        var pat: Array = (GameDataScript.ENEMIES[eid] as Dictionary)["pattern"] as Array
        _eq(str((ebm.state["enemy_intent"] as Dictionary).get("id", "")), str(pat[0]), "%s 初始意图=pattern[0]=%s" % [str(eid), str(pat[0])])

    # e1：slash -> double -> guard -> slash ...，普通 pattern 循环
    var bm = _new_ai("mo", "e1", {}, 71)
    _prep(bm, [])
    _eq(str((bm.state["enemy_intent"] as Dictionary).get("id", "")), "slash", "e1 初始意图 slash")
    _eq(str((bm.state["enemy_intent"] as Dictionary).get("desc", "")), "造成 7 点伤害。", "无修正时 enemy_intent.desc 保持数据原文")
    var r: Dictionary = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 63, "e1 slash：70->63")
    _eq(int(bm.state["round"]), 2, "end_turn 后 round=2")
    _eq(str(bm.state["enemy_intent"]["id"]), "double", "slash 后选下一个 double")
    _eq(_evs(r["events"], "enemy_action").size(), 1, "一次 end_turn 只执行一个意图")
    _eq(str(_ev(r["events"], "enemy_action").get("intent_id", "")), "slash", "enemy_action.intent_id=slash")
    _eq(str((_ev(r["events"], "intent").get("intent", {}) as Dictionary).get("id", "")), "double", "intent 事件：下一个意图 double")
    _check(_has_log(bm, "刀疤三使出【劈风刀】，你受到 7 点伤害。"), "e1 slash 战报与契约示例一致")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 57, "e1 double：3+3=6 → 63->57")
    _eq(str(bm.state["enemy_intent"]["id"]), "guard", "double 后 guard")
    _eq(int(bm.state["round"]), 3, "第 2 次 end_turn 后 round=3")
    _eq(_evs(r["events"], "damage").size(), 2, "double 产生 2 个 damage 事件")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 57, "guard 不攻击：hp 不变")
    _eq(int(bm.state["block"][1]), 6, "guard 给敌人 6 护盾")
    _eq(int(bm.state["statuses"][1]["strength"]), 1, "guard 给敌人 1 力量")
    _eq(str(bm.state["enemy_intent"]["id"]), "slash", "guard 后回到 pattern[0]=slash")
    _check(str(bm.state["enemy_intent"]["desc"]).find("当前约 8 点") >= 0, "力量改变伤害时 desc 追加 当前约 8 点")
    _eq(int((bm.state["enemy_intent"] as Dictionary).get("damage_estimate", -1)), 8, "enemy_intent.damage_estimate=8")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 49, "e1 力量 1 的 slash：7+1=8 → 57->49")
    _eq(int(bm.state["block"][1]), 0, "敌人新回合开始清空自己的 6 护盾")
    _eq(str(bm.state["enemy_intent"]["id"]), "double", "第 4 次 end_turn 后意图 double")

    # e5：low_hp → blood_sacrifice；且同一特殊意图不会连续两次（规则要求）
    bm = _new_ai("mo", "e5", {}, 71)
    _prep(bm, [])
    bm.state["hp"][1] = 30
    _eq(str(bm.state["enemy_intent"]["id"]), "stab", "e5 初始 stab")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 62, "e5 stab：4+4 → 70->62")
    _eq(int(bm.state["statuses"][0]["vulnerable"]), 1, "e5 stab 施加 1 层易伤")
    _eq(str(bm.state["enemy_intent"]["id"]), "blood_sacrifice", "e5 低血：stab 后选 special blood_sacrifice")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][1]), 26, "blood_sacrifice 自损 4：30->26")
    _eq(int(bm.state["statuses"][1]["strength"]), 3, "blood_sacrifice 获得 3 力量")
    _eq(int(bm.state["statuses"][0]["vulnerable"]), 0, "玩家易伤在自身回合结束 -1 归 0")
    _eq(str(bm.state["enemy_intent"]["id"]), "throat", "上一次已用 blood_sacrifice → 跳回 pattern 下一个 throat")
    _eq(_evs(r["events"], "damage").size(), 1, "blood_sacrifice 只有 1 个 damage 事件")
    if _evs(r["events"], "damage").size() == 1:
        var bd: Dictionary = _evs(r["events"], "damage")[0] as Dictionary
        _eq(str(bd.get("source", "")), "lose_hp", "blood_sacrifice damage.source=lose_hp")
        _eq(int(bd.get("target", -1)), 1, "blood_sacrifice target=1（自己）")
        _eq(int(bd.get("blocked", -1)), 0, "lose_hp blocked=0")
    _eq(int(_ev(r["events"], "lose_hp").get("side", -1)), 1, "blood_sacrifice 产生 lose_hp 事件")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 48, "e5 throat：11+3=14 → 62->48")
    _eq(int(bm.state["statuses"][0]["weak"]), 2, "e5 throat 施加 2 虚弱")
    _eq(str(bm.state["enemy_intent"]["id"]), "blood_sacrifice", "throat 后 low_hp 仍成立 → 再次 blood_sacrifice")

    # e3：player_block（>=8）→ pierce；用过后不连续重复
    bm = _new_ai("mo", "e3", {}, 71)
    _prep(bm, [])
    bm.state["block"][0] = 8
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e3"]["intents"]["shirt"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["block"][1]), 10, "e3 shirt 给自身 10 护盾")
    _eq(int(bm.state["statuses"][1]["strength"]), 1, "e3 shirt 给自身 1 力量")
    _eq(str(bm.state["enemy_intent"]["id"]), "pierce", "玩家 block>=8：shirt 后选 special pierce")
    _eq(int(bm.state["block"][0]), 0, "新回合开始玩家 block 清零")
    bm.state["block"][0] = 10
    r = bm.end_turn()
    var pierce_dmg: Array = _evs(r["events"], "damage")
    _eq(pierce_dmg.size(), 1, "e3 pierce 产生 1 个 damage 事件")
    if pierce_dmg.size() == 1:
        _eq(int((pierce_dmg[0] as Dictionary)["amount"]), 10, "e3 shirt 后力量 1：pierce 9+1=10")
        _eq(int((pierce_dmg[0] as Dictionary)["blocked"]), 0, "pierce ignore_block：blocked=0")
        _eq(int((pierce_dmg[0] as Dictionary)["hp_loss"]), 10, "pierce hp_loss=10")
    _eq(int(bm.state["hp"][0]), 60, "pierce 无视 10 护盾直扣 10 血：70->60")
    _eq(str(bm.state["enemy_intent"]["id"]), "shirt", "pierce 用过且玩家仍有 block：不重复 pierce，回 pattern 下一个 shirt")

    # e6：turn_3（round%3==0）→ hell；low_hp 不成立时也要按回合触发
    bm = _new_ai("mo", "e6", {}, 71)
    _prep(bm, [])
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 61, "e6 claw：9 伤害 → 70->61")
    _eq(str(bm.state["enemy_intent"]["id"]), "wave", "e6 claw 后 wave")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 49, "e6 wave：4x3=12 → 61->49")
    _eq(str(bm.state["enemy_intent"]["id"]), "guard", "e6 wave 后 guard")
    r = bm.end_turn()
    _eq(int(bm.state["round"]), 4, "e6 第 3 次 end_turn 后 round=4")
    _eq(int(bm.state["hp"][0]), 49, "e6 guard 不攻击：hp 不变")
    _eq(str(bm.state["enemy_intent"]["id"]), "hell", "round=3 时 turn_3 生效 → hell")
    _eq(int(bm.state["statuses"][1]["strength"]), 2, "e6 guard 获得 2 力量")
    _eq(int(bm.state["block"][1]), 12, "e6 guard 获得 12 护盾")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 33, "e6 hell：14+2=16 → 49->33")
    _eq(str(bm.state["enemy_intent"]["id"]), "soul", "hell 后回 pattern 进程：soul")
    _eq(int(bm.state["round"]), 5, "e6 第 4 次 end_turn 后 round=5")

    # 条件函数单测（含数据里没有的 player_poisoned）
    var st: Dictionary = {"hp": [10, 30], "max_hp": [70, 80], "block": [8, 0], "statuses": [_zero_statuses(), _zero_statuses()], "round": 3}
    _check(EnemyAIScript.condition_met("low_hp", st), "low_hp：30 <= 80*0.45=36 为真")
    st["hp"][1] = 37
    _check(not EnemyAIScript.condition_met("low_hp", st), "low_hp：37 > 36 为假")
    _check(EnemyAIScript.condition_met("player_block", st), "player_block：block 8 >= 8 为真")
    st["block"][0] = 7
    _check(not EnemyAIScript.condition_met("player_block", st), "player_block：7 < 8 为假")
    _check(not EnemyAIScript.condition_met("player_poisoned", st), "player_poisoned：0 层为假")
    st["statuses"][0]["poison"] = 2
    _check(not EnemyAIScript.condition_met("player_poisoned", st), "player_poisoned：2 层为假")
    st["statuses"][0]["poison"] = 3
    _check(EnemyAIScript.condition_met("player_poisoned", st), "player_poisoned：3 层为真")
    _check(EnemyAIScript.condition_met("turn_3", st), "turn_3：round 3 为真")
    st["round"] = 4
    _check(not EnemyAIScript.condition_met("turn_3", st), "turn_3：round 4 为假")
    st["round"] = 6
    _check(EnemyAIScript.condition_met("turn_3", st), "turn_3：round 6 为真")
    _check(not EnemyAIScript.condition_met("no_such_condition", st), "未知 when 条件为假")
    _check(not EnemyAIScript.condition_met("turn_3", {"round": 1}), "缺字段时安全返回 false（不崩溃）")

    # 合成敌人：player_poisoned special（GameData 暂无此 trigger 的敌人）
    var syn: Dictionary = {
        "intents": {
            "hit": {"id": "hit", "name": "击", "desc": "造成 1 点伤害。", "icon": "sword", "effects": [{"type": "attack", "value": 1}]},
            "venom": {"id": "venom", "name": "噬", "desc": "施毒。", "icon": "poison", "effects": [{"type": "status", "target": "opponent", "status": "poison", "value": 3}]},
        },
        "pattern": ["hit"],
        "specials": [{"intent": "venom", "when": "player_poisoned"}],
    }
    var sst: Dictionary = {"hp": [60, 40], "max_hp": [70, 44], "block": [0, 0], "statuses": [_zero_statuses(), _zero_statuses()], "round": 1, "enemy_pattern_index": 0, "enemy_last_intent_id": "hit"}
    sst["statuses"][0]["poison"] = 3
    _eq(str((EnemyAIScript.choose_next(syn, sst) as Dictionary).get("id", "")), "venom", "player_poisoned special 被选中（合成数据）")
    sst["statuses"][0]["poison"] = 2
    _eq(str((EnemyAIScript.choose_next(syn, sst) as Dictionary).get("id", "")), "hit", "player_poisoned 不满足时回 pattern")


# ------------------------------------------------------------
# I. 胜负 / 死亡停止结算
# ------------------------------------------------------------

func _t_win_lose() -> void:
    _section("I. 胜负：立即判胜 / 停止后续效果 / 死亡后拒绝操作 / 中毒致死")

    # 打空敌方血量：winner=0，game_over，之后操作全部失败且不改 state
    var bm = _new_ai("su", "e1", {}, 81)
    var uids: Array = _prep(bm, ["n01", "n01"])
    bm.state["hp"][1] = 12
    var r: Dictionary = bm.play_card(uids[0])
    _eq(int(bm.state["hp"][1]), 6, "第 1 张 n01 后敌方 hp 12->6，winner 仍 -1")
    _eq(int(bm.state["winner"]), -1, "未死亡时 winner=-1")
    r = bm.play_card(uids[1])
    _check(bool(r["ok"]), "致死一击仍返回 ok=true（正常结算）")
    _eq(int(bm.state["hp"][1]), 0, "hp 不低于 0：12-6-6=0")
    _eq(int(bm.state["winner"]), 0, "敌方 hp<=0 → winner=0")
    _eq(_evs(r["events"], "game_over").size(), 1, "恰好 1 个 game_over 事件")
    _eq(int(_ev(r["events"], "game_over").get("winner", -1)), 0, "game_over.winner=0")
    _eq(str(r["events"][r["events"].size() - 1]["type"]), "game_over", "game_over 是最后一个事件")
    _check(_has_log(bm, "你击败了刀疤三！"), "胜利战报：你击败了刀疤三！")
    var after: String = _snap(bm)
    var c: Dictionary = bm.can_play_card("anything")
    _check(not bool(c["ok"]) and str(c["reason"]) == "战斗已结束", "胜利后 can_play_card 返回 战斗已结束")
    var rp: Dictionary = bm.play_card(uids[0])
    _check(not bool(rp["ok"]) and str(rp["error"]) == "战斗已结束", "胜利后 play_card 失败：战斗已结束")
    var rt: Dictionary = bm.end_turn()
    _check(not bool(rt["ok"]) and str(rt["error"]) == "战斗已结束", "胜利后 end_turn 失败：战斗已结束")
    var ru: Dictionary = bm.use_pill("p", "huichun", 0)
    _check(not bool(ru["ok"]) and str(ru["error"]) == "战斗已结束", "胜利后 use_pill 失败：战斗已结束")
    _eq(_snap(bm), after, "胜利后的失败调用不改 state")

    # 致死一击后停止后续 effect：m08 的 lose_hp 3 不应再扣自己
    bm = _new_ai("su", "e1", {}, 81)
    uids = _prep(bm, ["m08"])
    bm.state["hp"][1] = 10
    bm.state["hp"][0] = 3
    bm.state["block"][0] = 7
    r = bm.play_card(uids[0])
    _eq(int(bm.state["winner"]), 0, "m08 击杀敌方 → winner=0")
    _eq(int(bm.state["hp"][0]), 3, "击杀后不结算 m08 的 lose_hp 3：玩家 hp 仍 3")
    _eq(int(bm.state["block"][0]), 7, "lose_hp 未执行也不动玩家护盾")
    _eq(_evs(r["events"], "lose_hp").size(), 0, "无 lose_hp 事件（后续效果已停止）")
    _eq((bm.state["discard_pile"][0] as Array).size(), 1, "已打出的 m08 仍正常进弃牌堆")
    _eq(int(bm.state["cards_played_this_turn"][0]), 1, "已打出的牌仍计入 cards_played_this_turn")

    # 失败：玩家 hp 5，吃 slash 7 → winner=1，game_over 后无后续事件
    bm = _new_ai("su", "e1", {}, 81)
    _prep(bm, [])
    bm.state["hp"][0] = 5
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["slash"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 0, "玩家 hp 5 吃 7 伤 → 0（不低于 0）")
    _eq(int(bm.state["winner"]), 1, "玩家 hp<=0 → winner=1")
    _eq(int(_ev(r["events"], "game_over").get("winner", -1)), 1, "game_over.winner=1")
    _eq(str(r["events"][r["events"].size() - 1]["type"]), "game_over", "失败时 game_over 是最后事件（不开始新回合）")
    _check(_has_log(bm, "你被刀疤三击败了。"), "失败战报：你被刀疤三击败了。")
    rt = bm.end_turn()
    _check(not bool(rt["ok"]) and str(rt["error"]) == "战斗已结束", "失败后 end_turn 失败：战斗已结束")

    # 玩家回合开始中毒致死
    bm = _new_ai("su", "e1", {}, 81)
    _prep(bm, [])
    bm.state["hp"][0] = 2
    bm.state["statuses"][0]["poison"] = 5
    bm.state["enemy_intent"] = (GameDataScript.ENEMIES["e1"]["intents"]["guard"] as Dictionary).duplicate(true)
    r = bm.end_turn()
    _eq(int(bm.state["winner"]), 1, "回合开始中毒致死 → winner=1")
    _eq(int(bm.state["round"]), 2, "本次新回合 round 已递增到 2")
    _eq(int(bm.state["active"]), 0, "玩家回合开始中毒致死：active=0")
    _eq(str(r["events"][r["events"].size() - 1]["type"]), "game_over", "中毒致死以 game_over 收尾")
    _check(_has_log(bm, "中毒发作"), "中毒致死有战报")

    # 敌方回合开始中毒致死：不执行敌人意图
    bm = _new_ai("su", "e1", {}, 81)
    _prep(bm, [])
    bm.state["hp"][1] = 3
    bm.state["statuses"][1]["poison"] = 5
    r = bm.end_turn()
    _eq(int(bm.state["winner"]), 0, "敌方回合开始中毒致死 → winner=0")
    _eq(_evs(r["events"], "enemy_action").size(), 0, "敌方中毒致死：不执行 enemy_action")
    _eq(int(_ev(r["events"], "game_over").get("winner", -1)), 0, "game_over.winner=0")
    _eq(int(bm.state["hp"][1]), 0, "敌方 hp 3 吃 5 毒 → 0")


# ------------------------------------------------------------
# J. LAN 模式
# ------------------------------------------------------------

func _t_lan() -> void:
    _section("J. LAN 模式：setup / active 切换 / public_state / 双方被动 / v2.0.0 loadout・丹药・三骰先手")

    var lbm = _new_lan("mo", "su", 7)
    _eq(str(lbm.state["mode"]), "lan", "LAN mode=lan")
    _eq(lbm.state["heroes"], ["mo", "su"], "LAN heroes=[房主英雄, 客人英雄]")
    _eq(lbm.state["names"], ["房主", "客人"], "LAN names=[player_name, opp_name]")
    _eq(str(lbm.state["enemy_id"]), "", "LAN enemy_id 为空串")
    _check((lbm.state["enemy_intent"] as Dictionary).is_empty(), "LAN enemy_intent 为 {}")
    _check(str(lbm.state["background"]).find("battle_bamboo") >= 0, "LAN background 用 battle_bamboo")
    _eq(lbm.state["hp"], [70, 62], "LAN hp=[mo 70, su 62]")
    _eq(lbm.state["max_hp"], [70, 62], "LAN max_hp=[70,62]")
    _eq(int(lbm.state["active"]), 0, "LAN 初始 active=0（房主先手）")
    _eq(int(lbm.state["round"]), 1, "LAN 初始 round=1")
    _eq(int(lbm.state["winner"]), -1, "LAN winner=-1")
    _eq((lbm.state["hands"][0] as Array).size(), 5, "LAN 房主初始已抽 5")
    _eq((lbm.state["hands"][1] as Array).size(), 0, "LAN 客人尚未到回合：初始手牌 0")
    _eq((lbm.state["draw_pile"][1] as Array).size(), 10, "LAN 客人抽牌堆 10")
    _eq((lbm.state["hands"][1] as Array).size() + (lbm.state["draw_pile"][1] as Array).size(), 10, "LAN 客人牌堆总数 10")
    _eq(lbm.state["faces"][0], (GameDataScript.HEROES["mo"] as Dictionary)["face"], "LAN faces[0]=mo face")
    _eq(lbm.state["faces"][1], (GameDataScript.HEROES["su"] as Dictionary)["face"], "LAN faces[1]=su face")
    _eq(int(lbm.state["qi"][0]), 3, "LAN 房主初始内力 3")
    _check((lbm.state["meta"] as Dictionary).is_empty(), "LAN state.meta 为空")

    # public_state：对客人隐藏房主手牌（setup 时房主手牌非空）
    var pg: Dictionary = lbm.get_public_state(1)
    _eq((pg["hands"][0] as Array).size(), 5, "public_state(1)：隐藏后仍保留 5 张占位")
    var hidden_ok: bool = true
    for raw_c in pg["hands"][0] as Array:
        var hc: Dictionary = raw_c as Dictionary
        if str(hc.get("id", "")) != "hidden" or not str(hc.get("uid", "")).begins_with("_hidden_"):
            hidden_ok = false
    _check(hidden_ok, "public_state(1)：对方手牌全为 {uid:_hidden_x, id:hidden}")
    _eq(pg["hand_counts"], [5, 0], "public_state：hand_counts 保留 [5,0]")
    _check(str((lbm.state["hands"][0] as Array)[0]["id"]) != "hidden", "public_state 不改原 state 手牌")
    var orig_hp: int = int(lbm.state["hp"][0])
    pg["hp"][0] = 1
    pg["hands"][0][0]["id"] = "tamper"
    _eq(int(lbm.state["hp"][0]), orig_hp, "public_state 是深拷贝：改 hp 不影响原 state")
    _check(str((lbm.state["hands"][0] as Array)[0]["id"]) != "tamper", "public_state 深拷贝：改占位不影响原手牌")
    var ph: Dictionary = lbm.get_public_state(0)
    _check((ph["hands"][0] as Array).size() == 5 and str((ph["hands"][0] as Array)[0]["id"]) != "hidden", "public_state(0)：自己的手牌保持原样")
    var pbad: Dictionary = lbm.get_public_state(9)
    _eq(JSON.stringify(pbad["hands"]), JSON.stringify(lbm.state["hands"]), "public_state(非法 for_side)：原样深拷贝，不隐藏")

    # end_turn：切 active 到 1，为对方开始回合（抽 5、内力 3），不自动结算对方
    var r: Dictionary = lbm.end_turn()
    _check(bool(r["ok"]), "LAN end_turn 成功")
    _eq(int(lbm.state["active"]), 1, "LAN end_turn 后 active=1（切到客人）")
    _eq(int(lbm.state["round"]), 1, "LAN 客人回合 round 不递增（仍 1）")
    _eq((lbm.state["hands"][1] as Array).size(), 5, "LAN 客人回合开始抽 5")
    _eq(int(lbm.state["qi"][1]), 3, "LAN 客人回合开始内力=3")
    _eq((lbm.state["hands"][0] as Array).size(), 0, "LAN 房主回合结束手牌已弃")
    _eq(_evs(r["events"], "enemy_action").size(), 0, "LAN end_turn 不自动执行敌方意图")
    _eq(_evs(r["events"], "damage").size(), 0, "LAN end_turn 不自动造成伤害")
    var ts1: bool = false
    for te in _evs(r["events"], "turn_start"):
        if int((te as Dictionary)["side"]) == 1: ts1 = true
    _check(ts1, "LAN end_turn 事件含 side1 turn_start")

    # 客人方手牌在房主视角应隐藏；客人自己视角可见
    var phost: Dictionary = lbm.get_public_state(0)
    _eq((phost["hands"][1] as Array).size(), 5, "LAN 回合中：房主视角看客人 5 张占位")
    var gh_ok: bool = true
    for raw_c in phost["hands"][1] as Array:
        if str((raw_c as Dictionary).get("id", "")) != "hidden":
            gh_ok = false
    _check(gh_ok, "LAN 房主视角：客人 5 张手牌全是 hidden")
    var pguest: Dictionary = lbm.get_public_state(1)
    var gid: String = str((pguest["hands"][1] as Array)[0]["id"])
    _check(gid != "hidden" and GameDataScript.CARDS.has(gid), "LAN 客人视角：自己的手牌可见且 id 合法")
    var g_uid: String = str((lbm.state["hands"][1] as Array)[0]["uid"])
    _eq(lbm.get_effective_cost(g_uid), int((GameDataScript.CARDS[gid] as Dictionary)["cost"]), "LAN get_effective_cost 对 active 方手牌生效")

    # 客人出牌（active=1）
    var suids: Array = _give(lbm, 1, ["n01"])
    var r2: Dictionary = lbm.play_card(suids[0])
    _check(bool(r2["ok"]), "LAN active=1 时客人可出牌")
    _eq(int(lbm.state["qi"][1]), 2, "LAN 客人出牌扣 1 内力")
    _eq(int(lbm.state["hp"][0]), 64, "LAN 客人 n01 打房主：70->64")
    _eq(int(lbm.state["active"]), 1, "LAN 出牌后 active 仍为 1")
    r = lbm.end_turn()
    _eq(int(lbm.state["active"]), 0, "LAN 客人 end_turn 后 active 回到 0")
    _eq(int(lbm.state["round"]), 2, "LAN 房主新回合 round=2")
    _eq((lbm.state["hands"][0] as Array).size(), 5, "LAN 房主新回合抽 5")
    _eq(int(lbm.state["qi"][0]), 3, "LAN 房主新回合内力=3")

    # v2.0.0：三骰定先手可能由客人先手；first_side=1 时客人先登场
    var lf = _new_lan("mo", "su", 7, {"first_side": 1})
    _eq(int(lf.state["first_side"]), 1, "LAN first_side=1 保存")
    _eq(int(lf.state["active"]), 1, "LAN first_side=1：客人先手 active=1")
    _eq(int(lf.state["round"]), 1, "LAN first_side=1：首回合 round=1")
    _eq((lf.state["hands"][1] as Array).size(), 5, "LAN 客人先手已抽 5")
    _eq((lf.state["hands"][0] as Array).size(), 0, "LAN 房主后手：初始手牌 0")
    var lfre: Dictionary = lf.end_turn()
    _check(bool(lfre["ok"]), "LAN 客人先手 end_turn 成功")
    _eq(int(lf.state["active"]), 0, "LAN 客人先手结束后轮房主")
    _eq(int(lf.state["round"]), 2, "LAN first_side=1 后房主回合 round=2")
    _eq((lf.state["hands"][0] as Array).size(), 5, "LAN 房主回合开始抽 5")

    # LAN 也受定身影响：被跳过的一方自动结束并切回
    var ls1 = _new_lan("mo", "su", 7)
    ls1.state["statuses"][1]["stun"] = 1
    r = ls1.end_turn()
    _eq(int(ls1.state["active"]), 0, "LAN 客人被定身：自动跳过并切回 active=0")
    _eq(int(ls1.state["round"]), 2, "LAN 客人被定身：切回后 round=2")
    _eq(int(ls1.state["statuses"][1]["stun"]), 0, "LAN 客人 stun 层数 -1 归 0")
    _eq(_evs(r["events"], "stun_skip").size(), 1, "LAN 产生 stun_skip 事件")
    _eq((ls1.state["hands"][1] as Array).size(), 0, "LAN 被定身客人未抽牌")
    _eq((ls1.state["hands"][0] as Array).size(), 5, "LAN 切回后房主重新抽 5")

    var ls2 = _new_lan("mo", "su", 7)
    ls2.end_turn()
    ls2.state["statuses"][0]["stun"] = 1
    r = ls2.end_turn()
    _eq(int(ls2.state["active"]), 1, "LAN 房主被定身：自动跳过并切回 active=1")
    _eq(int(ls2.state["round"]), 2, "LAN 房主被定身：round 已到 2")
    _eq(int(ls2.state["statuses"][0]["stun"]), 0, "LAN 房主 stun 归 0")
    _eq((ls2.state["hands"][1] as Array).size(), 5, "LAN 房主被跳过后客人重新抽 5")

    # v2.0.0 LAN：双方英雄被动都生效，并各自携带 loadout（升级后的属性/装备/灵宝/穴窍 + 丹囊）
    var host_lo := {"level": 3, "bonuses": {"max_hp": 8, "attack_bonus": 5, "first_attack_bonus": 4, "draw_bonus": 2, "start_block": 4, "start_strength": 2, "enemy_start_poison": 3, "start_regen": 2, "pill_heal": 3}, "pills": [{"uid": "h1", "id": "huichun", "quality": 0}, {"uid": "h2", "id": "ningshen", "quality": 1}]}
    var guest_lo := {"level": 2, "bonuses": {"max_hp": 4, "attack_bonus": 1, "draw_bonus": 1, "start_block": 2, "start_strength": 1, "pill_heal": 2}, "pills": [{"uid": "g1", "id": "huichun", "quality": 1}]}
    var bm2 = BattleModelScript.new()
    bm2.setup({"mode": "lan", "hero_id": "mo", "player_name": "房主", "opp_hero_id": "qing", "opp_name": "客人", "seed": 9,
        "host_loadout": host_lo, "guest_loadout": guest_lo})
    _eq(int(bm2.state["hp"][0]), 78, "LAN host loadout max_hp 8：hp=78")
    _eq(int(bm2.state["hp"][1]), 70, "LAN guest loadout max_hp 4：hp=70")
    _eq((bm2.state["hands"][0] as Array).size(), 7, "LAN host loadout draw_bonus 2：手牌 7")
    _eq(int(bm2.state["block"][0]), 4, "LAN host loadout start_block 4")
    _eq(int(bm2.state["statuses"][0]["strength"]), 2, "LAN host loadout start_strength 2")
    _eq(int(bm2.state["statuses"][0]["regen"]), 1, "LAN host loadout start_regen 2 首回合触发后余 1")
    _eq(int(bm2.state["statuses"][1]["poison"]), 3, "LAN host enemy_start_poison 3")
    _eq(int((bm2.state["metas"][0] as Dictionary).get("attack_bonus", 0)), 5, "LAN state.metas[0].attack_bonus 5")
    _eq((bm2.state["pill_bags"][0] as Array).size(), 2, "LAN host 丹囊快照 2 枚")
    _eq((bm2.state["pill_bags"][1] as Array).size(), 1, "LAN guest 丹囊快照 1 枚")
    var lu: Array = _give(bm2, 0, ["m01"])
    var lr: Dictionary = bm2.play_card(lu[0])
    _eq(int(_ev(lr["events"], "damage").get("amount", 0)), 23, "LAN host loadout 攻击加成：m01 9+3+5+4+2=23")
    _eq(int(bm2.state["hp"][1]), 70 - 23, "LAN guest 被 m01 打 23：70->47")
    bm2.state["hp"][0] = 20
    var up: Dictionary = bm2.use_pill("h1", "", 0, 0)
    _check(bool(up["ok"]), "LAN host 可服用自己丹囊中的回春丹")
    _eq(int(bm2.state["hp"][0]), 31, "LAN host 回春丹 q0 8 + pill_heal 3：20->31")
    _eq((bm2.state["pill_bags"][0] as Array).size(), 1, "LAN host 服用后丹囊 -1")
    _check(bool(bm2.state["pill_used_this_turn_sides"][0]), "LAN 每回合限一枚：host 已服丹")
    var after_pill: String = _snap(bm2)
    var up2: Dictionary = bm2.use_pill("h2", "", 0, 0)
    _check(not bool(up2["ok"]) and str(up2["error"]).find("本回合") >= 0, "LAN 同回合第二枚丹被拒")
    _eq(_snap(bm2), after_pill, "LAN 第二枚丹失败不改 state")
    var wrong: Dictionary = bm2.use_pill("g1", "", 0, 1)
    _check(not bool(wrong["ok"]) and str(wrong["error"]).find("当前不是你的回合") >= 0, "LAN 非 active 方不能服丹")
    _eq(_snap(bm2), after_pill, "LAN 非 active 方服丹失败不改 state")
    lr = bm2.end_turn()
    _eq(int(bm2.state["active"]), 1, "LAN 切到 qing 客人")
    _eq(int(bm2.state["round"]), 1, "LAN 客人首回合 round 仍 1")
    _eq(int(bm2.state["hp"][1]), 44, "LAN guest 首回合中毒 3：47->44")
    _eq((bm2.state["hands"][1] as Array).size(), 6, "LAN guest loadout draw_bonus 1：抽 6")
    _eq(int(bm2.state["block"][1]), 4, "LAN guest start_block 2 + qing 首盾 +2 = 4")
    _eq(int(bm2.state["statuses"][1]["strength"]), 1, "LAN guest start_strength 1")
    var gp: Dictionary = bm2.use_pill("g1", "", 0, 1)
    _check(bool(gp["ok"]), "LAN guest 可服用自己丹囊中的回春丹")
    _eq(int(bm2.state["hp"][1]), 57, "LAN guest 回春丹 q1 11 + pill_heal 2：44->57")
    _eq((bm2.state["pill_bags"][1] as Array).size(), 0, "LAN guest 服用后丹囊清空")
    _check(bool(bm2.state["pill_used_this_turn_sides"][1]), "LAN guest 本回合已服丹")
    var lq: Array = _give(bm2, 1, ["q02"])
    lr = bm2.play_card(lq[0])
    _check(bool(lr["ok"]), "LAN 客人 qing 可出牌 q02")
    _eq(int(bm2.state["block"][1]), 12, "LAN guest 出 q02：4+8=12 护盾")

    # 非 active 方手牌 uid 不能出（便利错误文案）
    var lc = _new_lan("mo", "su", 7)
    lc.end_turn()
    var guest_uid: String = str((lc.state["hands"][1] as Array)[0]["uid"])
    lc.state["active"] = 0
    var cc: Dictionary = lc.can_play_card(guest_uid)
    _check(not bool(cc["ok"]) and str(cc["reason"]) == "当前不是你的回合", "非 active 方手牌：can_play_card reason=当前不是你的回合")
    lc.state["active"] = 1
    _check(bool(lc.can_play_card(guest_uid)["ok"]), "恢复 active=1 后该手牌可出")

    # AI 模式 public_state 也可用（for_side=0 时自己手牌可见）
    var abm = _new_ai("mo", "e1", {}, 5)
    var apub: Dictionary = abm.get_public_state(0)
    _eq(JSON.stringify(apub["hands"][0]), JSON.stringify(abm.state["hands"][0]), "AI public_state(0) 自己手牌原样")


# ------------------------------------------------------------
# K. 杂项：日志上限 / get_state 引用 / 重复 setup / 内力无上限
# ------------------------------------------------------------

func _t_misc() -> void:
    _section("K. 杂项：日志上限、get_state 引用、重复 setup、内力无上限")

    var bm = _new_ai("mo", "e1", {}, 91)
    bm.state["hp"][0] = 9999
    bm.state["max_hp"][0] = 9999
    var ok_all: bool = true
    for i in range(30):
        var rr: Dictionary = bm.end_turn()
        if not bool(rr["ok"]):
            ok_all = false
            break
    _check(ok_all, "连续 30 次 end_turn 全部 ok（不崩溃）")
    _eq(int(bm.state["winner"]), -1, "hp 9999 时 30 回合后仍未分胜负")
    _eq(int(bm.state["round"]), 31, "side0 每回合 round+1：30 次 end_turn 后 round=31")
    _check((bm.state["log"] as Array).size() <= 40, "log 最多保留 40 条")
    _check((bm.state["log"] as Array).size() >= 30, "log 有足够条目（>=30）")
    var all_str: bool = true
    for ln in bm.state["log"] as Array:
        if typeof(ln) != TYPE_STRING:
            all_str = false
    _check(all_str, "log 元素全为 String")

    # get_state 返回 state 引用（UI 只读）
    var bm2 = _new_ai("mo", "e1", {}, 91)
    var st: Dictionary = bm2.get_state()
    st["_probe"] = 1
    _check(bm2.state.has("_probe"), "get_state() 返回 state 引用（同一对象）")
    bm2.state.erase("_probe")

    # 重复 setup：完整重置
    bm2 = _new_ai("mo", "e1", {}, 91)
    var u: Array = _prep(bm2, ["n01"])
    bm2.play_card(u[0])
    bm2.setup({"mode": "ai", "hero_id": "su", "enemy_id": "e2", "seed": 3})
    _eq(bm2.state["heroes"], ["su", "e2"], "重复 setup：heroes 更新")
    _eq(bm2.state["hp"], [62, 52], "重复 setup：hp 重置为 [su 62, e2 52]")
    _eq(int(bm2.state["round"]), 1, "重复 setup：round 重置 1")
    _eq(int(bm2.state["active"]), 0, "重复 setup：active 重置 0")
    _eq(int(bm2.state["winner"]), -1, "重复 setup：winner 重置 -1")
    _eq((bm2.state["hands"][0] as Array).size(), 5, "重复 setup：手牌 5")
    _eq(str(bm2.state["enemy_intent"]["id"]), "poison_hand", "重复 setup：新敌人初始意图=pattern[0]")

    # gain_qi 不设上限（超过 9 也保留）
    var bm3 = _new_ai("mo", "e1", {}, 91)
    _prep(bm3, [])
    bm3.state["qi"][0] = 9
    var r: Dictionary = bm3.use_pill("pn", "ningshen", 0)
    _check(bool(r["ok"]), "聚气/凝神丹可打出")
    _eq(int(bm3.state["qi"][0]), 10, "gain_qi 不设上限：9 -> 10")
    _check(_ev(r["events"], "qi").get("delta", 0) == 1, "gain_qi 产生 qi 事件 delta=1")

