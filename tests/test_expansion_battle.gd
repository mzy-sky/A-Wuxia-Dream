extends SceneTree

## 《一个武侠梦》v1.1 扩展战斗核心自动化测试。
## 覆盖：周目 cycle 缩放 / first_side=1 敌人先手 / add_helper 玩家援手 / add_enemy_ally 敌方援手 / enemy_data 覆盖与 get_enemy 查找 / 混合场景。
## 运行：godot --headless --path <project> --script res://tests/test_expansion_battle.gd
## 全部通过 exit 0；有 FAIL 则 exit 1。

const BattleModelScript = preload("res://scripts/core/battle_model.gd")
const EnemyAIScript = preload("res://scripts/core/enemy_ai.gd")
const GameDataScript = preload("res://scripts/data/game_data.gd")
const ExpansionDataScript = preload("res://scripts/data/expansion_data.gd")

const STATUS_KEYS: Array = ["strength", "poison", "vulnerable", "weak", "regen", "stun"]
const TYPE_KEYS: Array = ["剑招", "身法", "内功", "符法", "丹术"]

var passed: int = 0
var failed: int = 0
var _uid_seq: int = 0


func _init() -> void:
    print("============================================================")
    print("  《一个武侠梦》v1.1 扩展战斗核心自动化测试")
    print("============================================================")
    _t_state_defaults()
    _t_cycle_scaling()
    _t_first_side()
    _t_helper()
    _t_enemy_ally()
    _t_enemy_data()
    _t_mixed()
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
# 断言 / 辅助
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


func _new_ai(extra: Dictionary = {}):
    var cfg: Dictionary = {"mode": "ai", "hero_id": "su", "enemy_id": "e1", "seed": 20261217}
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
        var uid: String = "x%d_%d" % [side, _uid_seq]
        hand.append({"uid": uid, "id": str(cid)})
        uids.append(uid)
    bm.state["hands"][side] = hand
    bm.state["hand_counts"][side] = hand.size()
    return uids


## 清空双方状态/护盾/回合标记，设置 side0 手牌与内力（不动 hp / active / round / enemy_intent / helper / enemy_ally）。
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


func _ev_index(events: Array, etype: String) -> int:
    for i in range(events.size()):
        if str((events[i] as Dictionary).get("type", "")) == etype:
            return i
    return -1


func _has_log(bm, needle: String) -> bool:
    for line in bm.state["log"] as Array:
        if str(line).find(needle) >= 0:
            return true
    return false


# ------------------------------------------------------------
# A. 新 state 字段 / 旧行为基线
# ------------------------------------------------------------

func _t_state_defaults() -> void:
    _section("A. 新 state 字段默认值 / 旧行为基线")
    var bm = _new_ai()
    _eq(int(bm.state["cycle"]), 1, "默认 cycle=1")
    _eq(int(bm.state["first_side"]), 0, "默认 first_side=0")
    _check((bm.state["helper"] as Dictionary).is_empty(), "默认 state.helper 为空 dict")
    _check((bm.state["enemy_ally"] as Dictionary).is_empty(), "默认 state.enemy_ally 为空 dict")
    _eq(str(bm.get_enemy_data().get("id", "")), "e1", "get_enemy_data() 返回当前敌人数据")

    var a = _new_ai({"seed": 777})
    var b = _new_ai({"seed": 777, "cycle": 1, "first_side": 0})
    _eq(JSON.stringify(a.state), JSON.stringify(b.state), "cycle=1/first_side=0 与缺省 state 全等")
    _eq(int(GameDataScript.ENEMIES["e1"]["hp"]), 44, "旧数据未被修改：e1 hp=44")
    _eq(int(GameDataScript.ENEMIES["e1"]["intents"]["slash"]["effects"][0]["value"]), 7, "旧数据未被修改：slash value=7")

    var z = _new_ai({"cycle": 0})
    _eq(int(z.state["cycle"]), 1, "cycle<=0 钳制为 1")
    _eq(int(z.state["max_hp"][1]), 44, "cycle 钳制后 max_hp 与旧值一致")

    var lan = BattleModelScript.new()
    lan.setup({"mode": "lan", "hero_id": "mo", "opp_hero_id": "su", "seed": 3})
    _eq(int(lan.state["cycle"]), 1, "LAN 也有 cycle 默认 1")
    _eq(int(lan.state["first_side"]), 0, "LAN 也有 first_side 默认 0")
    _check((lan.state["helper"] as Dictionary).is_empty(), "LAN 也有 helper 默认空 dict")
    _check((lan.state["enemy_ally"] as Dictionary).is_empty(), "LAN 也有 enemy_ally 默认空 dict")

    _eq(str(ExpansionDataScript.get_enemy("e1").get("name", "")), "刀疤三", "ExpansionData.get_enemy(e1) 命中原有敌人")
    _eq(str(ExpansionDataScript.get_enemy("beast_1").get("name", "")), "青萝鹿灵", "ExpansionData.get_enemy(beast_1) 命中秘境灵兽")


# ------------------------------------------------------------
# B. 周目 cycle 缩放
# ------------------------------------------------------------

func _t_cycle_scaling() -> void:
    _section("B. 周目 cycle 缩放：HP / 伤害缩放，block-status 不缩放")

    # B1 e1 cycle=2：HP、slash 伤害缩放；block/status 不缩放
    var bm = _new_ai({"enemy_id": "e1", "cycle": 2, "seed": 101})
    _eq(int(bm.state["cycle"]), 2, "state.cycle=2")
    _eq(int(bm.state["max_hp"][1]), 50, "e1 cycle2 max_hp=ceil(44*1.12)=50")
    _eq(int(bm.state["hp"][1]), 50, "e1 cycle2 初始 hp=50")
    _eq(int(bm.state["max_hp"][0]), 62, "玩家 HP 不随周目缩放")
    var it: Dictionary = bm.state["enemy_intent"]
    _eq(str(it.get("id", "")), "slash", "cycle2 初始意图仍为 slash")
    _eq(int((it["effects"] as Array)[0]["value"]), 8, "cycle2 slash value=ceil(7*1.08)=8")
    _eq(int(it.get("damage_estimate", -1)), 8, "cycle2 slash damage_estimate=8")
    _check(str(it.get("desc", "")).find("当前约 8 点") >= 0, "cycle2 slash desc 标出 当前约 8 点")
    _eq(int(GameDataScript.ENEMIES["e1"]["intents"]["slash"]["effects"][0]["value"]), 7, "缩放不修改 GameData 源数据")

    var r: Dictionary = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 54, "cycle2 slash 实际伤害 8：62→54")
    it = bm.state["enemy_intent"]
    _eq(str(it.get("id", "")), "double", "slash 后意图 double")
    _eq(int((it["effects"] as Array)[0]["value"]), 4, "cycle2 double 每段 ceil(3*1.08)=4")
    _eq(int((it["effects"] as Array)[1]["value"]), 4, "cycle2 double 第 2 段 4")
    _eq(int(it.get("damage_estimate", -1)), 8, "cycle2 double damage_estimate=8")
    r = bm.end_turn()
    _eq(int(bm.state["hp"][0]), 46, "cycle2 double 4+4=8：54→46")
    _eq(str(bm.state["enemy_intent"].get("id", "")), "guard", "double 后 guard")
    r = bm.end_turn()
    _eq(int(bm.state["block"][1]), 6, "cycle2 guard block 不缩放（6）")
    _eq(int(bm.state["statuses"][1]["strength"]), 1, "cycle2 guard strength 不缩放（1）")
    _eq(int(bm.state["hp"][0]), 46, "guard 不攻击：hp 仍 46")
    it = bm.state["enemy_intent"]
    _eq(str(it.get("id", "")), "slash", "guard 后回到 slash")
    _eq(int(it.get("damage_estimate", -1)), 9, "cycle2 力量1 后 slash 估算 8+1=9")
    _check(str(it.get("desc", "")).find("当前约 9 点") >= 0, "cycle2 力量1 后 desc 标出 当前约 9 点")

    # B2 e2 cycle=2：status 层数不缩放
    var e2 = _new_ai({"enemy_id": "e2", "cycle": 2, "seed": 102})
    _eq(int(e2.state["max_hp"][1]), 59, "e2 cycle2 max_hp=ceil(52*1.12)=59")
    it = e2.state["enemy_intent"]
    _eq(int((it["effects"] as Array)[0]["value"]), 6, "e2 cycle2 poison_hand 攻击 5→ceil(5.4)=6")
    _eq(int((it["effects"] as Array)[1]["value"]), 3, "e2 cycle2 中毒层数 3 不缩放")
    r = e2.end_turn()
    _eq(int(e2.state["hp"][0]), 53, "e2 cycle2：6 伤 + 3 毒 → 62-6-3=53")
    _eq(int(e2.state["statuses"][0]["poison"]), 2, "e2 cycle2 毒 3 层结算后剩 2 层")

    # B3 cycle3 / cycle10 用 ExpansionData 的倍率
    var e6 = _new_ai({"enemy_id": "e6", "cycle": 3, "seed": 103})
    _eq(int(e6.state["max_hp"][1]), 134, "e6 cycle3 max_hp=ceil(108*1.24)=134")
    _eq(int((e6.state["enemy_intent"]["effects"] as Array)[0]["value"]), 11, "e6 cycle3 claw 9→ceil(9*1.16)=11")
    var c10 = _new_ai({"enemy_id": "e1", "cycle": 10, "seed": 104})
    _eq(int(c10.state["max_hp"][1]), 92, "e1 cycle10 max_hp=ceil(44*2.08)=92")
    _eq(int((c10.state["enemy_intent"]["effects"] as Array)[0]["value"]), 13, "e1 cycle10 slash 7→ceil(7*1.72)=13")
    _eq(int(c10.state["max_hp"][1]), int(ceil(44.0 * ExpansionDataScript.cycle_enemy_hp_mult(10))), "cycle10 HP 与 ExpansionData.cycle_enemy_hp_mult 一致")
    _eq(int((c10.state["enemy_intent"]["effects"] as Array)[0]["value"]), int(ceil(7.0 * ExpansionDataScript.cycle_enemy_damage_mult(10))), "cycle10 伤害与 ExpansionData.cycle_enemy_damage_mult 一致")

    # B4 e5 cycle=2：lose_hp 也按倍率 ceil
    var e5 = _new_ai({"enemy_id": "e5", "cycle": 2, "seed": 105})
    _eq(int(e5.state["max_hp"][1]), 90, "e5 cycle2 max_hp=ceil(80*1.12)=90")
    it = e5.state["enemy_intent"]
    _eq(str(it.get("id", "")), "stab", "e5 cycle2 初始 stab")
    _eq(int((it["effects"] as Array)[0]["value"]), 5, "e5 cycle2 stab 每段 ceil(4*1.08)=5")
    _eq(int(it.get("damage_estimate", -1)), 10, "e5 cycle2 stab damage_estimate=10")
    e5.state["hp"][1] = 30
    r = e5.end_turn()
    _eq(int(e5.state["hp"][0]), 52, "e5 cycle2 stab 5+5=10：62→52")
    it = e5.state["enemy_intent"]
    _eq(str(it.get("id", "")), "blood_sacrifice", "低血触发 special blood_sacrifice")
    _eq(int((it["effects"] as Array)[0]["value"]), 5, "cycle2 blood_sacrifice lose_hp 4→ceil(4.32)=5")
    _eq(int((it["effects"] as Array)[1]["value"]), 3, "blood_sacrifice strength 3 不缩放")
    _check(str(it.get("desc", "")).find("当前约失去 5 点气血") >= 0, "cycle2 血祭 desc 标出 失去 5 点气血")
    r = e5.end_turn()
    _eq(int(e5.state["hp"][1]), 25, "cycle2 血祭自损 5：30→25")
    _eq(int(e5.state["statuses"][1]["strength"]), 3, "血祭仍获得 3 力量")
    var lh: Dictionary = _ev(r["events"], "lose_hp")
    _eq(int(lh.get("side", -1)), 1, "lose_hp 事件 side=1")
    _eq(int(lh.get("amount", -1)), 5, "lose_hp amount=5（周目缩放后）")

    # B5 EnemyAI.make_intent 的 value_scale 直测：只缩 attack/lose_hp，不改源数据
    var st: Dictionary = {"hp": [62, 44], "max_hp": [62, 44], "block": [0, 0], "statuses": [_zero_statuses(), _zero_statuses()], "round": 1}
    var before_src: String = JSON.stringify(GameDataScript.ENEMIES["e1"]["intents"])
    var scaled_slash: Dictionary = EnemyAIScript.make_intent("slash", GameDataScript.ENEMIES["e1"], st, 1, 1.08)
    _eq(int((scaled_slash["effects"] as Array)[0]["value"]), 8, "EnemyAI.make_intent(scale=1.08) slash→8")
    _eq(int(scaled_slash.get("damage_estimate", -1)), 8, "make_intent(scale) damage_estimate=8")
    var scaled_guard: Dictionary = EnemyAIScript.make_intent("guard", GameDataScript.ENEMIES["e1"], st, 1, 1.08)
    _eq(int((scaled_guard["effects"] as Array)[0]["value"]), 6, "make_intent(scale) block 不缩放=6")
    _eq(int((scaled_guard["effects"] as Array)[1]["value"]), 1, "make_intent(scale) strength 不缩放=1")
    _eq(JSON.stringify(GameDataScript.ENEMIES["e1"]["intents"]), before_src, "make_intent(scale) 不修改源数据")
    var unscaled_slash: Dictionary = EnemyAIScript.make_intent("slash", GameDataScript.ENEMIES["e1"], st, 1, 1.0)
    _eq(int((unscaled_slash["effects"] as Array)[0]["value"]), 7, "value_scale=1.0 与旧行为一致（slash 7）")
    _eq(str(unscaled_slash.get("desc", "")), "造成 7 点伤害。", "value_scale=1.0 时 desc 保持数据原文")

    # B6 重复 setup 后 cycle 重置
    bm.setup({"mode": "ai", "hero_id": "su", "enemy_id": "e1", "seed": 106})
    _eq(int(bm.state["cycle"]), 1, "重复 setup（未传 cycle）重置 cycle=1")
    _eq(int(bm.state["max_hp"][1]), 44, "重复 setup 后 max_hp 回到 44")
    _eq(int((bm.state["enemy_intent"]["effects"] as Array)[0]["value"]), 7, "重复 setup 后意图不再缩放（7）")


# ------------------------------------------------------------
# C. first_side=1 敌人先手
# ------------------------------------------------------------

func _t_first_side() -> void:
    _section("C. first_side=1 敌人先手：先用初始意图行动一次，再回到玩家回合")

    var bm = _new_ai({"hero_id": "su", "enemy_id": "e1", "first_side": 1, "seed": 201})
    _eq(int(bm.state["first_side"]), 1, "state.first_side=1")
    _eq(int(bm.state["active"]), 0, "first_side1 后 active=0（回到玩家回合）")
    _eq(int(bm.state["round"]), 1, "first_side1 不额外 round：round=1")
    _eq(int(bm.state["winner"]), -1, "未分胜负")
    _eq(int(bm.state["hp"][0]), 55, "e1 slash 7 先手命中：62→55")
    _eq(int(bm.state["hp"][1]), 44, "敌人 HP 不变")
    _eq((bm.state["hands"][0] as Array).size(), 5, "玩家仍 5 张手牌（不双重抽牌）")
    _eq((bm.state["draw_pile"][0] as Array).size(), 5, "玩家抽牌堆仍 5")
    _eq(int(bm.state["hand_counts"][0]), 5, "hand_counts[0]=5")
    _eq(int(bm.state["qi"][0]), 3, "玩家内力仍 3")
    _eq(str(bm.state["enemy_intent"].get("id", "")), "double", "先手后已选下一个意图 double")
    _eq(int(bm.state["enemy_pattern_index"]), 1, "先手后 enemy_pattern_index=1")
    _eq(str(bm.state["enemy_last_intent_id"]), "slash", "enemy_last_intent_id=slash")
    _check(_has_log(bm, "敌方先手"), "先手写日志：敌方先手")
    _check(_has_log(bm, "刀疤三使出【劈风刀】"), "先手写日志：enemy_action 战报")
    _check(_has_log(bm, "你受到 7 点伤害"), "先手战报含伤害数值")

    var base = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 201})
    _eq(int(base.state["hp"][0]), 62, "first_side=0 基线：玩家未受伤")
    _eq(str(base.state["enemy_intent"].get("id", "")), "slash", "first_side=0 基线初始意图仍是 slash")
    _eq(JSON.stringify(bm.state["hands"][0]), JSON.stringify(base.state["hands"][0]), "先手不改变玩家开局手牌")
    _eq(JSON.stringify(bm.state["draw_pile"][0]), JSON.stringify(base.state["draw_pile"][0]), "先手不改变玩家抽牌堆")
    _eq(int(bm.state["round"]), int(base.state["round"]), "先手与普通开局 round 相同（都为 1）")

    var uids: Array = _give(bm, 0, ["n01"])
    var pr: Dictionary = bm.play_card(uids[0])
    _check(bool(pr.get("ok", false)), "first_side1 后玩家可立即正常出牌")
    _eq(int(bm.state["hp"][1]), 38, "n01 6 伤害：44→38")
    _eq(int(bm.state["qi"][0]), 2, "出牌扣费 3→2")

    bm.end_turn()
    _eq(int(bm.state["round"]), 2, "之后 end_turn 正常推进 round=2")
    _eq(int(bm.state["hp"][0]), 49, "下一意图 double 3+3=6：55→49")
    _eq(str(bm.state["enemy_intent"].get("id", "")), "guard", "double 后意图 guard")

    # first_side=1 先手击杀：winner=1 + 日志（自定义必杀意图）
    var killer: Dictionary = {
        "id": "killer", "name": "夺命刺客", "hp": 10,
        "intents": {"kill": {"id": "kill", "name": "夺命一击", "icon": "sword", "desc": "造成 999 点伤害。", "effects": [{"type": "attack", "value": 999}]}},
        "pattern": ["kill"], "specials": []
    }
    var k = _new_ai({"hero_id": "su", "enemy_id": "killer", "enemy_data": killer, "first_side": 1, "seed": 202})
    _eq(int(k.state["winner"]), 1, "先手击杀玩家：winner=1")
    _eq(int(k.state["hp"][0]), 0, "玩家 hp 归零不为负")
    _eq(int(k.state["round"]), 1, "先手击杀仍 round=1")
    _eq((k.state["hands"][0] as Array).size(), 5, "先手击杀仍已正常开局（5 手牌）")
    _check(_has_log(k, "你被夺命刺客击败了。"), "先手击杀写失败战报")
    _check(_has_log(k, "夺命一击"), "先手击杀写 enemy_action 战报")
    _check(_has_log(k, "敌方先手"), "先手击杀写先手日志")
    var kt: Dictionary = k.end_turn()
    _check(not bool(kt.get("ok", true)), "先手击杀后 end_turn 被拒")
    _eq(int(k.state["winner"]), 1, "失败后 winner 保持 1")

    var k0 = _new_ai({"hero_id": "su", "enemy_id": "killer", "enemy_data": killer, "seed": 202})
    _eq(int(k0.state["winner"]), -1, "first_side=0 同敌人不先手")
    _eq(int(k0.state["hp"][0]), 62, "first_side=0 玩家满血")
    _eq(int(k0.state["active"]), 0, "first_side=0 玩家回合")
    _eq((k0.state["hands"][0] as Array).size(), 5, "first_side=0 正常 5 手牌")

    # 先手伤害吃开局护盾
    var sb = _new_ai({"hero_id": "mo", "enemy_id": "e1", "first_side": 1, "meta": {"start_block": 5}, "seed": 203})
    _eq(int(sb.state["hp"][0]), 68, "先手 7 伤害被开局 5 盾吸收 5：70→68")
    _eq(int(sb.state["block"][0]), 0, "先手后开局护盾已耗尽")
    _eq(int(sb.state["winner"]), -1, "有护盾时先手不致死")
    var sb0 = _new_ai({"hero_id": "mo", "enemy_id": "e1", "meta": {"start_block": 5}, "seed": 203})
    _eq(int(sb0.state["block"][0]), 5, "first_side=0 基线开局 block=5")
    _eq(int(sb0.state["hp"][0]), 70, "first_side=0 基线满血")

    # first_side=1 + cycle 2
    var c2 = _new_ai({"hero_id": "su", "enemy_id": "e1", "cycle": 2, "first_side": 1, "seed": 204})
    _eq(int(c2.state["max_hp"][1]), 50, "first_side1 + cycle2：max_hp=50")
    _eq(int(c2.state["hp"][0]), 54, "first_side1 + cycle2：slash 8 → 62-8=54")
    _eq(int(c2.state["round"]), 1, "first_side1 + cycle2：round=1")
    _eq(int(c2.state["active"]), 0, "first_side1 + cycle2：active=0")
    _eq((c2.state["hands"][0] as Array).size(), 5, "first_side1 + cycle2：手牌 5")
    _eq(str(c2.state["enemy_intent"].get("id", "")), "double", "first_side1 + cycle2：下一意图 double")
    _eq([int((c2.state["enemy_intent"]["effects"] as Array)[0]["value"]), int((c2.state["enemy_intent"]["effects"] as Array)[1]["value"])], [4, 4], "cycle2 double 缩放到 4+4")

    # 先手回合开始会正常结算敌方中毒（enemy_start_poison meta）
    var ep = _new_ai({"hero_id": "su", "enemy_id": "e1", "first_side": 1, "meta": {"enemy_start_poison": 5}, "seed": 205})
    _eq(int(ep.state["hp"][1]), 39, "先手回合开始先结算敌方中毒：44-5=39")
    _eq(int(ep.state["statuses"][1]["poison"]), 4, "中毒层数 5→4")
    _eq(int(ep.state["hp"][0]), 55, "先手仍 slash 7：62→55")


# ------------------------------------------------------------
# D. 玩家援手 helper
# ------------------------------------------------------------

func _t_helper() -> void:
    _section("D. 玩家援手 helper：add_helper / 先手攻击 / 击杀 / scam")

    var bm = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 301})
    var added: Dictionary = bm.add_helper({"name": "柳三刀", "attack": 5, "level": 2, "scam": false, "share": 0.2})
    _check(bool(added.get("ok", false)), "add_helper 返回 ok=true")
    _eq(str(bm.state["helper"].get("name", "")), "柳三刀", "state.helper.name 写入")
    _eq(int(bm.state["helper"].get("attack", -1)), 5, "state.helper.attack=5")
    _eq(int(bm.state["helper"].get("level", -1)), 2, "state.helper.level=2")
    _eq(bool(bm.state["helper"].get("scam", true)), false, "state.helper.scam=false 记录")
    _eq(float(bm.state["helper"].get("share", -1.0)), 0.2, "state.helper.share 保留")
    _check(_has_log(bm, "援手柳三刀前来相助"), "add_helper 写日志")

    var r: Dictionary = bm.end_turn()
    _eq(int(bm.state["hp"][1]), 39, "helper 先攻 5：44→39")
    _eq(int(bm.state["hp"][0]), 55, "之后敌人 slash 7：62→55")
    var he: Dictionary = _ev(r["events"], "helper_attack")
    _eq(str(he.get("name", "")), "柳三刀", "helper_attack.name")
    _eq(int(he.get("attack", -1)), 5, "helper_attack.attack=5")
    _eq(int(he.get("side", -1)), 0, "helper_attack.side=0")
    _eq(int(he.get("target", -1)), 1, "helper_attack.target=1")
    var hi: int = _ev_index(r["events"], "helper_attack")
    var ei: int = _ev_index(r["events"], "enemy_action")
    var first_dmg: int = _ev_index(r["events"], "damage")
    _check(hi >= 0 and ei > hi, "helper_attack 事件先于 enemy_action")
    _check(first_dmg > hi and first_dmg < ei, "helper 的 damage 事件在 enemy_action 之前")
    if first_dmg >= 0:
        _eq(int((r["events"][first_dmg] as Dictionary).get("hp_loss", -1)), 5, "helper 第一段伤害 hp_loss=5")
    _check(_has_log(bm, "援手柳三刀出手相助"), "helper 攻击写日志")
    _check(_has_log(bm, "造成 5 点伤害"), "helper 攻击日志含伤害数值")

    var r2: Dictionary = bm.end_turn()
    _eq(int(bm.state["hp"][1]), 34, "第 2 次 end_turn：helper 再打 5 → 39→34")
    _eq(int(bm.state["hp"][0]), 49, "第 2 次：enemy double 3+3 → 55→49")
    _eq(_evs(r2["events"], "helper_attack").size(), 1, "每次 end_turn helper 恰好攻击一次")

    # helper 的伤害吃敌人护盾
    var hb = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 302})
    hb.add_helper({"name": "柳三刀", "attack": 5})
    hb.state["block"][1] = 10
    var rb: Dictionary = hb.end_turn()
    _eq(int(hb.state["hp"][1]), 44, "helper 5 伤害被敌 block 10 挡住，hp 不变")
    var hd: Dictionary = _ev(rb["events"], "damage")
    _eq(int(hd.get("blocked", -1)), 5, "helper damage.blocked=5")
    _eq(int(hd.get("hp_loss", -1)), 0, "helper damage.hp_loss=0")
    _eq(int(hb.state["block"][1]), 0, "敌人回合开始清空其 block")

    # helper 击杀：不再进入敌人回合
    var hk = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 303})
    hk.add_helper({"name": "柳三刀", "attack": 5})
    hk.state["hp"][1] = 5
    var rk: Dictionary = hk.end_turn()
    _eq(int(hk.state["hp"][1]), 0, "helper 击杀：敌方 hp 5→0")
    _eq(int(hk.state["winner"]), 0, "helper 击杀 → winner=0")
    _eq(_evs(rk["events"], "enemy_action").size(), 0, "helper 击杀后敌人不行动")
    _eq(_evs(rk["events"], "turn_start").size(), 0, "helper 击杀后不进入敌人回合")
    _eq(str((rk["events"][rk["events"].size() - 1] as Dictionary).get("type", "")), "game_over", "helper 击杀以 game_over 收尾")
    _check(_has_log(hk, "你击败了刀疤三！"), "helper 击杀写胜利战报")
    _eq(int(hk.state["hp"][0]), 62, "helper 击杀时玩家未受伤")

    # scam 仅记录，不影响攻击
    var hs = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 304})
    hs.add_helper({"name": "伪君子", "attack": 3, "level": 1, "scam": true})
    _eq(bool(hs.state["helper"].get("scam", false)), true, "scam=true 被记录")
    var rs: Dictionary = hs.end_turn()
    _eq(int(hs.state["hp"][1]), 41, "scam 帮手照样攻击 3：44→41")
    _eq(bool(_ev(rs["events"], "helper_attack").get("scam", false)), true, "helper_attack 事件带 scam 标记")
    _eq(int(hs.state["hp"][0]), 55, "scam 帮手仍会让敌人行动")

    # 深拷贝：外部修改传入 dict 不影响 state
    var src: Dictionary = {"name": "替身", "attack": 2, "level": 1, "scam": false}
    var hc = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 305})
    hc.add_helper(src)
    src["attack"] = 999
    src["name"] = "被改"
    _eq(int(hc.state["helper"]["attack"]), 2, "add_helper 深拷贝：外部改 attack 不影响 state")
    _eq(str(hc.state["helper"]["name"]), "替身", "add_helper 深拷贝：外部改 name 不影响 state")

    # 缺省字段 / 空 helper 拒绝
    var hdef = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 306})
    hdef.add_helper({"name": "无名援手"})
    _eq(int(hdef.state["helper"]["attack"]), 0, "helper 缺省 attack=0")
    _eq(int(hdef.state["helper"]["level"]), 1, "helper 缺省 level=1")
    _eq(bool(hdef.state["helper"]["scam"]), false, "helper 缺省 scam=false")
    var hbad = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 307})
    var badret: Dictionary = hbad.add_helper({})
    _check(not bool(badret.get("ok", true)), "空 helper 被拒 ok=false")
    _check((hbad.state["helper"] as Dictionary).is_empty(), "空 helper 不写入 state.helper")


# ------------------------------------------------------------
# E. 敌方援手 enemy_ally
# ------------------------------------------------------------

func _t_enemy_ally() -> void:
    _section("E. 敌方援手 enemy_ally：吸收伤害 / 反击 / 死亡")

    var bm = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 401})
    _check((bm.state["enemy_ally"] as Dictionary).is_empty(), "add 前 enemy_ally 为空 dict")
    var added: Dictionary = bm.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _check(bool(added.get("ok", false)), "add_enemy_ally 返回 ok=true")
    _eq(str(bm.state["enemy_ally"].get("name", "")), "毒蝎", "enemy_ally.name")
    _eq(int(bm.state["enemy_ally"].get("hp", -1)), 12, "enemy_ally.hp=12")
    _eq(int(bm.state["enemy_ally"].get("max_hp", -1)), 12, "enemy_ally.max_hp=12")
    _eq(int(bm.state["enemy_ally"].get("attack", -1)), 4, "enemy_ally.attack=4")

    var u: Array = _prep(bm, ["n01"])
    var r: Dictionary = bm.play_card(u[0])
    _eq(int(bm.state["hp"][1]), 44, "玩家打 target=1 先被 ally 吸收：主敌 HP 不变 44")
    _eq(int(bm.state["enemy_ally"]["hp"]), 6, "ally 12→6")
    var de: Dictionary = _ev(r["events"], "damage")
    _eq(int(de.get("target", -1)), 1, "吸收 damage.target=1")
    _eq(bool(de.get("ally", false)), true, "吸收 damage.ally=true")
    _eq(int(de.get("blocked", -1)), 0, "吸收 damage.blocked=0（不走 block）")
    _eq(int(de.get("hp_loss", -1)), 6, "吸收 damage.hp_loss=6")
    _eq(int(de.get("amount", -1)), 6, "吸收 damage.amount=6")
    _eq(str(de.get("source", "")), "attack", "吸收 damage.source=attack")
    _eq(int(bm.state["winner"]), -1, "只打掉 ally 不判胜")
    _eq(_evs(r["events"], "ally_defeated").size(), 0, "ally 未死不发 ally_defeated")

    # 不走 block：主敌护盾原样保留
    var bb = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 402})
    bb.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    u = _prep(bb, ["n01"])
    bb.state["block"][1] = 5
    var rb: Dictionary = bb.play_card(u[0])
    _eq(int(bb.state["block"][1]), 5, "ally 吸收不走主敌 block：block 仍 5")
    _eq(int(bb.state["hp"][1]), 44, "主敌 HP 仍 44")
    _eq(int(bb.state["enemy_ally"]["hp"]), 6, "ally 12→6")
    _eq(int(_ev(rb["events"], "damage").get("blocked", -1)), 0, "damage.blocked=0")

    # 死亡：ally_defeated + 后续攻击回到主敌
    var d = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 403})
    d.add_enemy_ally({"name": "毒蝎", "hp": 4, "max_hp": 4, "attack": 4})
    u = _prep(d, ["n01", "n01"])
    r = d.play_card(u[0])
    _eq(int(d.state["enemy_ally"]["hp"]), 0, "ally hp 4→0（不为负）")
    _eq(int(d.state["hp"][1]), 44, "击杀 ally 那一下不溢出到主敌")
    _eq(int(d.state["winner"]), -1, "ally 死不算胜利")
    var ad: Dictionary = _ev(r["events"], "ally_defeated")
    _eq(_evs(r["events"], "ally_defeated").size(), 1, "ally 归零发 1 个 ally_defeated")
    _eq(str(ad.get("name", "")), "毒蝎", "ally_defeated.name=毒蝎")
    _eq(int(ad.get("side", -1)), 1, "ally_defeated.side=1")
    _check(_has_log(d, "敌方援手毒蝎倒下了"), "ally 死亡写日志")
    r = d.play_card(u[1])
    _eq(int(d.state["hp"][1]), 38, "ally 死后攻击回到主敌：44→38")
    _eq(bool(_ev(r["events"], "damage").get("ally", false)), false, "回主敌的 damage 不带 ally 标记")
    _eq(_evs(r["events"], "ally_defeated").size(), 0, "不会重复发 ally_defeated")

    # 多段攻击中途击杀 ally：不溢出到主敌
    var mh = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 404})
    mh.add_enemy_ally({"name": "毒蝎", "hp": 5, "max_hp": 5, "attack": 4})
    u = _prep(mh, ["m02"])
    r = mh.play_card(u[0])
    _eq(int(mh.state["enemy_ally"]["hp"]), 0, "m02 4x2 中途击杀 ally")
    _eq(int(mh.state["hp"][1]), 44, "击杀 ally 的两段伤害都不溢出到主敌")
    var md: Array = _evs(r["events"], "damage")
    _eq(md.size(), 2, "m02 产生 2 个 damage 事件（都打 ally）")
    if md.size() == 2:
        _eq([int((md[0] as Dictionary)["hp_loss"]), int((md[1] as Dictionary)["hp_loss"])], [4, 1], "多段：4 点后 ally 剩 1，第二段只扣 1")
        _eq(bool((md[1] as Dictionary).get("ally", false)), true, "第二段仍是 ally 吸收")
    _eq(_evs(r["events"], "ally_defeated").size(), 1, "多段击杀只发 1 个 ally_defeated")

    # ally 每敌人回合反击（主敌行动后）
    var a = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 405})
    a.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(a, [])
    var ra: Dictionary = a.end_turn()
    _eq(int(a.state["hp"][0]), 51, "enemy slash 7 + ally 4：62→51")
    _eq(int(a.state["hp"][1]), 44, "主敌 HP 不变")
    var ae: Dictionary = _ev(ra["events"], "ally_attack")
    _eq(str(ae.get("name", "")), "毒蝎", "ally_attack.name")
    _eq(int(ae.get("attack", -1)), 4, "ally_attack.attack=4")
    _eq(int(ae.get("side", -1)), 1, "ally_attack.side=1")
    _eq(int(ae.get("target", -1)), 0, "ally_attack.target=0")
    var ai: int = _ev_index(ra["events"], "enemy_action")
    var ali: int = _ev_index(ra["events"], "ally_attack")
    _check(ai >= 0 and ali > ai, "ally_attack 在主敌 enemy_action 之后")
    _check(_has_log(a, "敌方援手毒蝎出手"), "ally 反击写日志")
    _check(_has_log(a, "你受到 4 点伤害"), "ally 反击日志含伤害")

    # ally 反击吃玩家护盾
    var ab = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 406})
    ab.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(ab, [])
    ab.state["block"][0] = 10
    var rab: Dictionary = ab.end_turn()
    _eq(int(ab.state["hp"][0]), 61, "10 盾：slash 7 全挡，ally 4 挡 3 掉 1：62→61")
    _eq(int(ab.state["block"][0]), 0, "新回合开始清空玩家 block")
    var ab_dmgs: Array = _evs(rab["events"], "damage")
    _eq(ab_dmgs.size(), 2, "主敌一击 + ally 一击 = 2 个 damage 事件")
    if ab_dmgs.size() == 2:
        _eq(int((ab_dmgs[0] as Dictionary).get("blocked", -1)), 7, "主敌 slash 被挡 7")
        _eq(int((ab_dmgs[1] as Dictionary).get("blocked", -1)), 3, "ally 被挡 3")
        _eq(int((ab_dmgs[1] as Dictionary).get("hp_loss", -1)), 1, "ally 实际 hp_loss=1")

    # ally 击杀玩家：winner=1
    var al = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 407})
    al.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(al, [])
    al.state["hp"][0] = 9
    var ral: Dictionary = al.end_turn()
    _eq(int(al.state["winner"]), 1, "ally 补刀击杀玩家 → winner=1")
    _eq(int(al.state["hp"][0]), 0, "玩家 hp 归零不为负")
    _eq(_evs(ral["events"], "ally_attack").size(), 1, "击杀前 ally 仍出手")
    _eq(str((ral["events"][ral["events"].size() - 1] as Dictionary).get("type", "")), "game_over", "ally 击杀以 game_over 收尾")
    _check(_has_log(al, "你被刀疤三击败了。"), "ally 击杀写失败战报")

    # 主敌已击杀玩家 → ally 不再攻击
    var mk = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 408})
    mk.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(mk, [])
    mk.state["hp"][0] = 5
    var rmk: Dictionary = mk.end_turn()
    _eq(int(mk.state["winner"]), 1, "主敌先击杀玩家 → winner=1")
    _eq(_evs(rmk["events"], "ally_attack").size(), 0, "主敌击杀后 ally 不再补刀")

    # ally 已死 → 不再反击
    var da = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 409})
    da.add_enemy_ally({"name": "毒蝎", "hp": 4, "max_hp": 4, "attack": 4})
    u = _prep(da, ["n01"])
    da.play_card(u[0])
    var rda: Dictionary = da.end_turn()
    _eq(int(da.state["hp"][0]), 55, "ally 已死：只吃 slash 7 → 62→55")
    _eq(_evs(rda["events"], "ally_attack").size(), 0, "ally 已死不再反击")

    # ally 不参与状态：毒只上主敌，回合开始也只扣主敌
    var po = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 410})
    po.add_enemy_ally({"name": "毒蝎", "hp": 20, "max_hp": 20, "attack": 4})
    u = _prep(po, ["s02"])
    po.play_card(u[0])
    _eq(int(po.state["statuses"][1]["poison"]), 4, "s02 的毒上主敌 statuses[1].poison=4")
    _eq(int(po.state["enemy_ally"]["hp"]), 20, "ally 不吃毒（不参与状态）")
    po.end_turn()
    _eq(int(po.state["hp"][1]), 40, "敌人回合开始毒发扣主敌 4：44→40")
    _eq(int(po.state["statuses"][1]["poison"]), 3, "主敌毒层 4→3")
    _eq(int(po.state["enemy_ally"]["hp"]), 20, "毒发后 ally 仍 20")
    _eq(int(po.state["hp"][0]), 51, "slash 7 + ally 4 → 62→51")

    # 敌人自己的 lose_hp（血祭）不吸到 ally 身上
    var e5 = _new_ai({"hero_id": "su", "enemy_id": "e5", "seed": 411})
    e5.add_enemy_ally({"name": "毒蝎", "hp": 20, "max_hp": 20, "attack": 4})
    _prep(e5, [])
    e5.state["hp"][1] = 30
    e5.end_turn()
    _eq(str(e5.state["enemy_intent"].get("id", "")), "blood_sacrifice", "e5 低血 → 下一意图 blood_sacrifice")
    _eq(int(e5.state["hp"][0]), 50, "stab 8 + ally 4 → 62→50")
    e5.end_turn()
    _eq(int(e5.state["hp"][1]), 26, "血祭自损 4 打主敌（不被 ally 吸收）：30→26")
    _eq(int(e5.state["enemy_ally"]["hp"]), 20, "ally 没替主敌吃血祭自损")
    _eq(int(e5.state["hp"][0]), 46, "血祭回合仅 ally 4 伤害：50→46")
    _eq(str(e5.state["enemy_intent"].get("id", "")), "throat", "血祭 used 后回 pattern：throat")

    # _apply_lose_hp：玩家方 target=1 的 lose_hp 也先打 ally
    var lh = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 412})
    lh.add_enemy_ally({"name": "毒蝎", "hp": 10, "max_hp": 10, "attack": 0})
    var evs: Array = []
    lh._apply_lose_hp(1, 6, evs, 0)
    _eq(int(lh.state["enemy_ally"]["hp"]), 4, "_apply_lose_hp(actor=0, target=1) 先打 ally：10→4")
    _eq(int(lh.state["hp"][1]), 44, "_apply_lose_hp 被吸收时主敌 hp 不变")
    _eq(bool(_ev(evs, "damage").get("ally", false)), true, "lose_hp 吸收 damage.ally=true")
    _eq(str(_ev(evs, "damage").get("source", "")), "lose_hp", "lose_hp 吸收 damage.source=lose_hp")
    _eq(int(_ev(evs, "damage").get("blocked", -1)), 0, "lose_hp 吸收 blocked=0")
    _eq(bool(_ev(evs, "lose_hp").get("ally", false)), true, "lose_hp 事件带 ally=true")
    _eq(int(_ev(evs, "lose_hp").get("amount", -1)), 6, "lose_hp 事件 amount=6")

    var lh2 = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 413})
    lh2.add_enemy_ally({"name": "毒蝎", "hp": 10, "max_hp": 10, "attack": 0})
    var evs2: Array = []
    lh2._apply_effects([{"type": "lose_hp", "target": "opponent", "value": 6}], 0, evs2, {"source": "test"})
    _eq(int(lh2.state["enemy_ally"]["hp"]), 4, "_apply_effects 玩家 lose_hp(target=opponent) 也被 ally 吸收")
    _eq(int(lh2.state["hp"][1]), 44, "该路径主敌 HP 不变")

    var lh3 = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 414})
    lh3.add_enemy_ally({"name": "毒蝎", "hp": 10, "max_hp": 10, "attack": 0})
    var evs3: Array = []
    lh3._apply_lose_hp(1, 4, evs3, 1)
    _eq(int(lh3.state["enemy_ally"]["hp"]), 10, "敌方 actor=1 的 lose_hp 不吸到 ally")
    _eq(int(lh3.state["hp"][1]), 40, "敌方 actor=1 的 lose_hp 扣主敌：44→40")

    # 缺省字段
    var df = _new_ai({"hero_id": "su", "enemy_id": "e1", "seed": 415})
    df.add_enemy_ally({"name": "木偶", "hp": 7})
    _eq(int(df.state["enemy_ally"]["max_hp"]), 7, "ally 缺省 max_hp=hp=7")
    _eq(int(df.state["enemy_ally"]["attack"]), 0, "ally 缺省 attack=0")
    _eq(str(df.state["enemy_ally"]["name"]), "木偶", "ally name 保留")


# ------------------------------------------------------------
# F. enemy_data 覆盖 / ExpansionData.get_enemy 查找
# ------------------------------------------------------------

func _t_enemy_data() -> void:
    _section("F. enemy_data 覆盖 / ExpansionData.get_enemy 查找")

    # 仅给 enemy_id：通过 ExpansionData.get_enemy 找到秘境的 ENEMY_UNITS
    var b = _new_ai({"hero_id": "su", "enemy_id": "beast_1", "seed": 501})
    _eq(str(b.state["names"][1]), "青萝鹿灵", "无 enemy_data 也能通过 get_enemy 找到 beast_1")
    _eq(str(b.state["enemy_id"]), "beast_1", "state.enemy_id=beast_1")
    _eq(str(b.state["heroes"][1]), "beast_1", "heroes[1]=beast_1")
    _eq(int(b.state["max_hp"][1]), 30, "beast_1 基础 hp=30")
    _eq(str(b.state["enemy_intent"].get("id", "")), "horn", "beast_1 初始意图 horn")
    _eq(int((b.state["enemy_intent"]["effects"] as Array)[0]["value"]), 5, "beast_1 horn 5 伤害")
    _eq(str(b.get_enemy_data().get("name", "")), "青萝鹿灵", "get_enemy_data() 返回查到数据")
    var r: Dictionary = b.end_turn()
    _eq(int(b.state["hp"][0]), 57, "beast_1 horn：62→57")

    var b2 = _new_ai({"hero_id": "su", "enemy_id": "beast_1", "cycle": 2, "seed": 502})
    _eq(int(b2.state["max_hp"][1]), 34, "beast_1 cycle2 max_hp=ceil(30*1.12)=34")
    _eq(int((b2.state["enemy_intent"]["effects"] as Array)[0]["value"]), 6, "beast_1 cycle2 horn 5→ceil(5.4)=6")
    r = b2.end_turn()
    _eq(int(b2.state["hp"][0]), 56, "beast_1 cycle2 horn：62→56")
    _eq(str(b2.state["enemy_intent"].get("id", "")), "guard", "beast_1 horn 后 guard")
    r = b2.end_turn()
    _eq(int(b2.state["statuses"][1]["strength"]), 1, "beast_1 guard 的 status value 字符串 1 能正常生效")
    _eq(int(b2.state["block"][1]), 5, "beast_1 guard block 5 不缩放")
    _eq(str(b2.state["enemy_intent"].get("id", "")), "leap", "guard 后 leap")
    _eq(int((b2.state["enemy_intent"]["effects"] as Array)[0]["value"]), 4, "beast_1 cycle2 leap 每段 3→ceil(3.24)=4")

    # 自定义 enemy_data 全量覆盖（enemy_id 不在 GameData）
    var custom: Dictionary = {
        "id": "custom_duel", "name": "试剑石人", "title": "测试", "hp": 33,
        "portrait": "res://assets/art/enemies/e1_portrait.png",
        "face": "res://assets/art/enemies/e1_face.png",
        "background": "res://assets/art/backgrounds/battle_bamboo.png",
        "intents": {
            "poke": {"id": "poke", "name": "轻击", "desc": "造成 2 点伤害。", "icon": "sword", "effects": [{"type": "attack", "value": 2}]},
            "ward": {"id": "ward", "name": "凝神", "desc": "获得 3 点护盾。", "icon": "block", "effects": [{"type": "block", "value": 3}]},
        },
        "pattern": ["poke", "ward"], "specials": []
    }
    var custom_before: String = JSON.stringify(custom)
    var c = _new_ai({"hero_id": "su", "enemy_id": "custom_duel", "enemy_data": custom, "cycle": 2, "seed": 503})
    _eq(str(c.state["names"][1]), "试剑石人", "enemy_data 覆盖 name")
    _eq(str(c.state["enemy_id"]), "custom_duel", "自定义 enemy_id 保留")
    _eq(int(c.state["max_hp"][1]), 37, "enemy_data.hp=33 cycle2 → ceil(36.96)=37")
    _eq(str(c.state["enemy_intent"].get("id", "")), "poke", "enemy_data.intents 生效")
    _eq(int((c.state["enemy_intent"]["effects"] as Array)[0]["value"]), 3, "enemy_data 攻击 2→ceil(2.16)=3")
    _eq(str(c.state["background"]), "res://assets/art/backgrounds/battle_bamboo.png", "enemy_data.background 生效")
    r = c.end_turn()
    _eq(int(c.state["hp"][0]), 59, "custom poke 3：62→59")
    _eq(str(c.state["enemy_intent"].get("id", "")), "ward", "custom pattern 推进到 ward")
    _eq(int((c.state["enemy_intent"]["effects"] as Array)[0]["value"]), 3, "custom ward block 3 不缩放")
    r = c.end_turn()
    _eq(int(c.state["block"][1]), 3, "custom ward 给 3 盾")
    _check(_has_log(c, "试剑石人使出【轻击】"), "custom 敌人战报用其名字")
    _eq(JSON.stringify(custom), custom_before, "enemy_data 传入 dict 未被修改（深拷贝）")

    # 部分 enemy_data 覆盖：只覆盖 name/hp，其余沿用 e1 的 intents/pattern
    var o = _new_ai({"hero_id": "su", "enemy_id": "e1", "enemy_data": {"name": "强化刀疤三", "hp": 90}, "cycle": 2, "seed": 504})
    _eq(str(o.state["names"][1]), "强化刀疤三", "部分 enemy_data 覆盖 name")
    _eq(int(o.state["max_hp"][1]), 101, "部分覆盖 hp=90 → cycle2 ceil(100.8)=101")
    _eq(int(o.state["hp"][1]), 101, "hp 同步 101")
    _eq(str(o.state["enemy_intent"].get("id", "")), "slash", "部分覆盖保留 e1 的 intents/pattern")
    _eq(int((o.state["enemy_intent"]["effects"] as Array)[0]["value"]), 8, "部分覆盖后仍按 cycle2 缩放 slash→8")

    # 部分覆盖整套 intents/pattern
    var oi = _new_ai({"hero_id": "su", "enemy_id": "e1", "enemy_data": {
        "intents": {"zap": {"id": "zap", "name": "雷击", "desc": "造成 2 点伤害。", "icon": "sword", "effects": [{"type": "attack", "value": 2}]}},
        "pattern": ["zap"], "specials": []
    }, "seed": 506})
    _eq(str(oi.state["enemy_intent"].get("id", "")), "zap", "覆盖 intents/pattern 后初始意图 zap")
    _eq(int((oi.state["enemy_intent"]["effects"] as Array)[0]["value"]), 2, "覆盖的 intents 在 cycle1 不缩放")
    _eq(str(oi.state["names"][1]), "刀疤三", "仅覆盖 intents 时 name 仍沿用 e1")

    # 未知 enemy_id 无 enemy_data：仍旧回退 e1
    var bad = _new_ai({"hero_id": "su", "enemy_id": "definitely_not_an_enemy_xyz", "seed": 505})
    _eq(str(bad.state["enemy_id"]), "e1", "未知 enemy_id 无 enemy_data → 回退 e1")
    _eq(str(bad.state["names"][1]), "刀疤三", "回退后 name=刀疤三")
    _eq(int(bad.state["max_hp"][1]), 44, "回退后 max_hp=44")


# ------------------------------------------------------------
# G. 混合场景
# ------------------------------------------------------------

func _t_mixed() -> void:
    _section("G. 混合场景：cycle + helper + enemy_ally + first_side")

    # G1 cycle2 + helper + ally：helper 先打 ally，击杀 ally 后敌人行动，ally 不再反击
    var bm = _new_ai({"hero_id": "su", "enemy_id": "e1", "cycle": 2, "seed": 601})
    bm.add_helper({"name": "柳三刀", "attack": 5, "level": 2, "scam": false})
    bm.add_enemy_ally({"name": "毒蝎", "hp": 10, "max_hp": 10, "attack": 4})
    var u: Array = _prep(bm, ["n01"])
    bm.play_card(u[0])
    _eq(int(bm.state["enemy_ally"]["hp"]), 4, "n01 6 → ally 10→4")
    _eq(int(bm.state["hp"][1]), 50, "cycle2 主敌 hp 仍 50")
    var r2: Dictionary = bm.end_turn()
    _eq(int(bm.state["enemy_ally"]["hp"]), 0, "helper 5 击杀 ally（4→0）")
    _eq(int(bm.state["hp"][1]), 50, "helper 击杀 ally 的溢出不打主敌")
    _eq(int(bm.state["hp"][0]), 54, "cycle2 slash 8 → 62→54（ally 已死不反击）")
    _eq(_evs(r2["events"], "ally_defeated").size(), 1, "混合：ally_defeated 1 次")
    _eq(_evs(r2["events"], "ally_attack").size(), 0, "混合：ally 已死不出手")
    _eq(str(bm.state["enemy_intent"].get("id", "")), "double", "混合：下一意图 double")
    bm.end_turn()
    _eq(int(bm.state["hp"][1]), 45, "下一回合 helper 5 打主敌：50→45")
    _eq(int(bm.state["hp"][0]), 46, "cycle2 double 4+4=8 → 54→46")

    # G2 cycle2 + helper + ally 都存活：helper → 主敌 → ally 顺序
    var m = _new_ai({"hero_id": "su", "enemy_id": "e1", "cycle": 2, "seed": 602})
    m.add_helper({"name": "柳三刀", "attack": 5})
    m.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(m, [])
    var rm: Dictionary = m.end_turn()
    _eq(int(m.state["enemy_ally"]["hp"]), 7, "helper 5 → ally 12→7")
    _eq(int(m.state["hp"][1]), 50, "主敌 HP 仍 50")
    _eq(int(m.state["hp"][0]), 50, "62 - 8 slash - 4 ally = 50")
    var i_help: int = _ev_index(rm["events"], "helper_attack")
    var i_enemy: int = _ev_index(rm["events"], "enemy_action")
    var i_ally: int = _ev_index(rm["events"], "ally_attack")
    var i_intent: int = _ev_index(rm["events"], "intent")
    _check(i_help >= 0 and i_help < i_enemy and i_enemy < i_ally and i_ally < i_intent, "事件顺序 helper → 主敌 → ally → intent")
    var aidx: int = _ev_index(rm["events"], "ally_attack")
    if aidx >= 0:
        var nextdmg: Dictionary = _ev((rm["events"] as Array).slice(aidx + 1), "damage")
        _eq(int(nextdmg.get("target", -1)), 0, "ally_attack 后的 damage.target=0")
        _eq(int(nextdmg.get("amount", -1)), 4, "ally_attack 后的 damage.amount=4")
    _eq(int(m.state["enemy_ally"]["attack"]), 4, "ally 攻击不随周目缩放（仍 4）")

    # G3 first_side=1 之后再加 helper：下一回合 helper 照常先攻
    var f = _new_ai({"hero_id": "su", "enemy_id": "e1", "first_side": 1, "seed": 603})
    _eq(int(f.state["hp"][0]), 55, "first_side1 先手 slash 7：62→55")
    f.add_helper({"name": "柳三刀", "attack": 5})
    _prep(f, [])
    f.end_turn()
    _eq(int(f.state["hp"][1]), 39, "先手后 helper 5：44→39")
    _eq(int(f.state["hp"][0]), 49, "先手后的下一意图 double 6：55→49")
    _eq(int(f.state["round"]), 2, "first_side1 之后 round 正常到 2")

    # G4 cycle2 + first_side1 + ally：先手伤害缩放，后续 ally 反击不缩放
    var g = _new_ai({"hero_id": "su", "enemy_id": "e1", "cycle": 2, "first_side": 1, "seed": 604})
    _eq(int(g.state["hp"][0]), 54, "cycle2 first_side1：先手 slash 8 → 54")
    g.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    _prep(g, [])
    g.end_turn()
    _eq(int(g.state["hp"][0]), 42, "cycle2 first_side1 后 next double 8 + ally 4 → 54-12=42")
    _eq(int(g.state["hp"][1]), 50, "主敌 HP 仍 50")
    _eq(int(g.state["enemy_ally"]["hp"]), 12, "ally 仍 12（玩家未打它）")

    # G5 定身跳过主敌回合时，敌方援手仍按“敌方回合”出手一次（ally 不参与状态）
    var q = _new_ai({"hero_id": "qing", "enemy_id": "e1", "seed": 605})
    q.add_enemy_ally({"name": "毒蝎", "hp": 12, "max_hp": 12, "attack": 4})
    var uq: Array = _prep(q, ["q07"])
    _eq(int(q.state["max_hp"][0]), 66, "qing 初始 hp=66")
    var pq: Dictionary = q.play_card(uq[0])
    _check(bool(pq.get("ok", false)), "q07 定身咒可打出")
    _eq(int(q.state["statuses"][1]["stun"]), 1, "定身咒给主敌 stun=1")
    var rq: Dictionary = q.end_turn()
    _eq(_evs(rq["events"], "stun_skip").size(), 1, "主敌被定身跳过回合")
    _eq(_evs(rq["events"], "enemy_action").size(), 0, "被定身：主敌无 enemy_action")
    _eq(_evs(rq["events"], "ally_attack").size(), 1, "被定身：敌方援手仍出手一次")
    _eq(int(q.state["hp"][0]), 62, "qing 66 - ally 4 = 62（主敌没出手）")
    _eq(int(q.state["hp"][1]), 44, "主敌 hp 仍 44")

