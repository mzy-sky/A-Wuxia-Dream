class_name BattleModel
extends RefCounted

## 《一个武侠梦》战斗核心模型（纯逻辑：不依赖场景树、autoload、UI）。
## 接口契约：docs/CORE_CONTRACT.md；实现说明与歧义记录：docs/CORE_NOTES.md。
##
## 约定速览：
## - 抽牌堆顶 = 数组末尾（pop_back）；洗牌用本实例 rng（setup 的 seed 可复现）。
## - events 只描述已经发生的事，state 是最终真相；所有操作失败时 state 不变。
## - 每回合标记/计数只属于该回合的行动方；side0 新回合时 round += 1。

const GameDataScript = preload("res://scripts/data/game_data.gd")
const EnemyAIScript = preload("res://scripts/core/enemy_ai.gd")
const ExpansionDataScript = preload("res://scripts/data/expansion_data.gd")

const BASE_DRAW: int = 5
const HAND_LIMIT: int = 10
const MAX_LOG: int = 40
const DEFAULT_MAX_QI: int = 3
const LAN_BACKGROUND: String = "res://assets/art/backgrounds/battle_bamboo.png"

const STATUS_KEYS: Array = ["strength", "poison", "vulnerable", "weak", "regen", "stun"]
const CARD_TYPE_KEYS: Array = ["剑招", "身法", "内功", "符法", "丹术"]
const CLEANSE_KEYS: Array = ["weak", "vulnerable", "poison"]
const LAN_BONUS_KEYS: Array = ["max_hp", "start_block", "start_regen", "attack_bonus", "first_attack_bonus", "start_strength", "pill_heal", "enemy_start_poison", "draw_bonus"]

var state: Dictionary = {}
var rng: RandomNumberGenerator = RandomNumberGenerator.new()

var _meta: Dictionary = {}
## v2.0.0：LAN 双方各自的开局 meta（AI 只用下标 0，与旧 _meta 完全兼容）。
var _metas: Array = [{}, {}]
## 本场敌人数据快照（已合并 enemy_data 覆盖 / ExpansionData.get_enemy 查找）。
var _enemy_data_cache: Dictionary = {}


# ============================================================
# 初始化
# ============================================================

func setup(config: Dictionary) -> void:
    var cfg: Dictionary = config
    var mode: String = str(cfg.get("mode", "ai")).strip_edges().to_lower()
    if mode != "lan":
        mode = "ai"
    _meta = {}
    _metas = [{}, {}]
    _enemy_data_cache = {}
    if mode == "ai":
        var raw_meta: Variant = cfg.get("meta", {})
        if typeof(raw_meta) == TYPE_DICTIONARY:
            _meta = (raw_meta as Dictionary).duplicate(true)
        _metas[0] = _meta.duplicate(true)
    else:
        # v2.0.0：LAN 携带各自「升级后的属性 / 装备 / 灵宝 / 穴窍」的合并加成。
        # 兼容直接传 meta（旧测试/调试）：host_loadout 缺失时以 cfg.meta 作为房主加成。
        var host_lo_raw: Variant = cfg.get("host_loadout", null)
        var host_bonus_raw: Variant = null
        if typeof(host_lo_raw) == TYPE_DICTIONARY:
            host_bonus_raw = (host_lo_raw as Dictionary).get("bonuses", {})
        else:
            host_bonus_raw = cfg.get("meta", {})
        var guest_lo_raw: Variant = cfg.get("guest_loadout", null)
        var guest_bonus_raw: Variant = null
        if typeof(guest_lo_raw) == TYPE_DICTIONARY:
            guest_bonus_raw = (guest_lo_raw as Dictionary).get("bonuses", {})
        _metas[0] = _sanitize_lan_bonus(host_bonus_raw)
        _metas[1] = _sanitize_lan_bonus(guest_bonus_raw)
        _meta = (_metas[0] as Dictionary).duplicate(true)
    rng = RandomNumberGenerator.new()
    if cfg.has("seed") and cfg["seed"] != null:
        rng.seed = int(cfg["seed"])
    else:
        rng.randomize()
    state = _blank_state(mode)
    if mode == "lan":
        _setup_lan(cfg)
    else:
        _setup_ai(cfg)
    _sync_hand_counts()


func _empty_statuses() -> Dictionary:
    return {"strength": 0, "poison": 0, "vulnerable": 0, "weak": 0, "regen": 0, "stun": 0}


func _empty_type_counts() -> Dictionary:
    var d: Dictionary = {}
    for t in CARD_TYPE_KEYS:
        d[t] = 0
    return d


func _blank_state(mode: String) -> Dictionary:
    return {
        "mode": mode,
        "heroes": ["", ""],
        "names": ["", ""],
        "faces": ["", ""],
        "enemy_id": "",
        "background": LAN_BACKGROUND,
        "active": 0,
        "round": 0,
        "hp": [0, 0],
        "max_hp": [0, 0],
        "block": [0, 0],
        "qi": [0, 0],
        "max_qi": [DEFAULT_MAX_QI, DEFAULT_MAX_QI],
        "statuses": [_empty_statuses(), _empty_statuses()],
        "hands": [[], []],
        "draw_pile": [[], []],
        "discard_pile": [[], []],
        "exhaust_pile": [[], []],
        "enemy_intent": {},
        "winner": -1,
        "pill_used_this_turn": false,
        "pill_used_this_turn_sides": [false, false],
        "pill_bags": [[], []],
        "first_sword_used": [false, false],
        "first_block_used": [false, false],
        "first_pill_used": [false, false],
        "cards_played_this_turn": [0, 0],
        "types_played_this_turn": [_empty_type_counts(), _empty_type_counts()],
        "hand_counts": [0, 0],
        "log": [],
        # v1.1 扩展字段（空 dict = 没有援手 / 没有敌方援手）
        "cycle": 1,
        "first_side": 0,
        "helper": {},
        "enemy_ally": {},
        # 额外内部字段（AI 意图选择用；公开状态里也保留，不含秘密）
        "enemy_pattern_index": -1,
        "enemy_last_intent_id": "",
        "meta": _meta.duplicate(true),
        "metas": [(_metas[0] as Dictionary).duplicate(true), (_metas[1] as Dictionary).duplicate(true)],
        "lan_start_bonus_pending": [false, false],
    }


## v2.0.0：双方各自读取 meta；AI 调用保持默认 side=0，与旧逻辑完全一致。
func _meta_int(key: String, side: int = 0) -> int:
    if side < 0 or side >= _metas.size():
        return 0
    return int((_metas[side] as Dictionary).get(key, 0))


func _sanitize_lan_bonus(raw: Variant) -> Dictionary:
    var out: Dictionary = {}
    if typeof(raw) != TYPE_DICTIONARY:
        return out
    var d: Dictionary = raw
    for k in LAN_BONUS_KEYS:
        var val := clampi(int(d.get(str(k), 0)), -999, 999)
        if val != 0:
            out[str(k)] = val
    return out


func _sanitize_lan_pills(raw_loadout: Variant) -> Array:
    var out: Array = []
    if typeof(raw_loadout) != TYPE_DICTIONARY:
        return out
    var raw: Variant = (raw_loadout as Dictionary).get("pills", [])
    if typeof(raw) != TYPE_ARRAY:
        return out
    var used_uids: Dictionary = {}
    for raw_e in (raw as Array):
        if typeof(raw_e) != TYPE_DICTIONARY:
            continue
        var e: Dictionary = raw_e
        var pid := str(e.get("id", ""))
        if not GameDataScript.PILLS.has(pid):
            continue
        var uid := str(e.get("uid", ""))
        if uid == "" or used_uids.has(uid):
            uid = "lanp%d_%s" % [out.size(), pid]
        used_uids[uid] = true
        out.append({"uid": uid, "id": pid, "quality": clampi(int(e.get("quality", 0)), 0, 3)})
        if out.size() >= 60:
            break
    return out


func _build_deck(side: int, hero: Dictionary) -> Array:
    var out: Array = []
    var deck: Array = hero.get("start_deck", []) as Array
    for i in range(deck.size()):
        var cid: String = str(deck[i])
        if not GameDataScript.CARDS.has(cid):
            continue
        out.append({"uid": "s%d_%d" % [side, i], "id": cid})
    return out


func _shuffle_array(arr: Array) -> void:
    for i in range(arr.size() - 1, 0, -1):
        var j: int = rng.randi_range(0, i)
        var tmp: Variant = arr[i]
        arr[i] = arr[j]
        arr[j] = tmp


func _lookup_enemy_data(enemy_id: String) -> Dictionary:
    if enemy_id == "":
        return {}
    if GameDataScript.ENEMIES.has(enemy_id):
        return GameDataScript.ENEMIES[enemy_id] as Dictionary
    var found: Variant = ExpansionDataScript.get_enemy(enemy_id)
    if typeof(found) == TYPE_DICTIONARY and not (found as Dictionary).is_empty():
        return found as Dictionary
    return {}


## enemy_data（可选）覆盖：以同 id 查找结果为底逐键覆盖；找不到底时直接使用 override。
func _resolve_enemy_data(enemy_id: String, override: Dictionary) -> Dictionary:
    var base: Dictionary = _lookup_enemy_data(enemy_id)
    if override.is_empty():
        return base
    if base.is_empty():
        return override.duplicate(true)
    var merged: Dictionary = base.duplicate(true)
    merged.merge(override.duplicate(true), true)
    return merged


func _cycle_damage_mult() -> float:
    return ExpansionDataScript.cycle_enemy_damage_mult(int(state.get("cycle", 1)))


## 当前敌人数据（含 enemy_data 覆盖 / ExpansionData.get_enemy 查找），供 UI / 调试查询。
func get_enemy_data() -> Dictionary:
    return _enemy_data()


func _setup_ai(cfg: Dictionary) -> void:
    var hero_id: String = str(cfg.get("hero_id", "mo"))
    if not GameDataScript.HEROES.has(hero_id):
        hero_id = "mo"
    var enemy_id: String = str(cfg.get("enemy_id", "e1"))
    var raw_override: Variant = cfg.get("enemy_data", {})
    var override: Dictionary = {}
    if typeof(raw_override) == TYPE_DICTIONARY:
        override = raw_override as Dictionary
    var enemy: Dictionary = _resolve_enemy_data(enemy_id, override)
    if enemy.is_empty():
        enemy_id = "e1"
        enemy = GameDataScript.ENEMIES["e1"] as Dictionary
    elif enemy_id == "":
        enemy_id = str(enemy.get("id", "e1"))
    var cycle: int = maxi(1, int(cfg.get("cycle", 1)))
    var first_side: int = 1 if int(cfg.get("first_side", 0)) == 1 else 0
    var hero: Dictionary = GameDataScript.HEROES[hero_id] as Dictionary
    var pname: String = str(cfg.get("player_name", ""))
    if pname == "":
        pname = str(GameDataScript.STARTING_PLAYER_NAME)
    var hmax: int = int(hero.get("hp", 70)) + _meta_int("max_hp")
    if hmax < 1:
        hmax = 1
    # 周目：敌人最大气血 = ceil(base_hp * cycle_enemy_hp_mult(cycle))；cycle=1 与旧值完全一致。
    var emax: int = maxi(1, int(ceil(float(int(enemy.get("hp", 40))) * ExpansionDataScript.cycle_enemy_hp_mult(cycle))))
    var hqi: int = int(hero.get("qi", DEFAULT_MAX_QI))
    _enemy_data_cache = enemy
    state["mode"] = "ai"
    state["cycle"] = cycle
    state["first_side"] = first_side
    state["heroes"] = [hero_id, enemy_id]
    state["names"] = [pname, str(enemy.get("name", enemy_id))]
    state["faces"] = [str(hero.get("face", "")), str(enemy.get("face", ""))]
    state["enemy_id"] = enemy_id
    state["background"] = str(enemy.get("background", LAN_BACKGROUND))
    state["hp"] = [hmax, emax]
    state["max_hp"] = [hmax, emax]
    state["max_qi"] = [hqi, DEFAULT_MAX_QI]
    state["draw_pile"][0] = _build_deck(0, hero)
    _shuffle_array(state["draw_pile"][0] as Array)
    var ev: Array = []
    _begin_turn(0, ev)
    _apply_start_bonuses(ev)
    state["enemy_pattern_index"] = -1
    state["enemy_last_intent_id"] = ""
    # 周目伤害缩放写进意图快照（effects.value / damage_estimate / desc），执行时不再二次缩放。
    state["enemy_intent"] = EnemyAIScript.choose_initial(_enemy_data(), state, _cycle_damage_mult())
    _sync_hand_counts()
    if first_side == 1:
        _run_enemy_first_strike(ev)
    _sync_hand_counts()


func _setup_lan(cfg: Dictionary) -> void:
    var hero_id: String = str(cfg.get("hero_id", "mo"))
    if not GameDataScript.HEROES.has(hero_id):
        hero_id = "mo"
    var opp_id: String = str(cfg.get("opp_hero_id", "su"))
    if not GameDataScript.HEROES.has(opp_id):
        opp_id = "su" if hero_id != "su" else "mo"
    var hero: Dictionary = GameDataScript.HEROES[hero_id] as Dictionary
    var opp: Dictionary = GameDataScript.HEROES[opp_id] as Dictionary
    var pname: String = str(cfg.get("player_name", ""))
    if pname == "":
        pname = str(hero.get("name", hero_id))
    var oname: String = str(cfg.get("opp_name", ""))
    if oname == "":
        oname = str(opp.get("name", opp_id))
    var hqi: int = int(hero.get("qi", DEFAULT_MAX_QI))
    var oqi: int = int(opp.get("qi", DEFAULT_MAX_QI))
    var first_side: int = 1 if int(cfg.get("first_side", 0)) == 1 else 0
    state["mode"] = "lan"
    state["heroes"] = [hero_id, opp_id]
    state["names"] = [pname, oname]
    state["faces"] = [str(hero.get("face", "")), str(opp.get("face", ""))]
    state["enemy_id"] = ""
    state["background"] = LAN_BACKGROUND
    state["first_side"] = first_side
    state["hp"] = [maxi(1, int(hero.get("hp", 70)) + _meta_int("max_hp", 0)), maxi(1, int(opp.get("hp", 70)) + _meta_int("max_hp", 1))]
    state["max_hp"] = (state["hp"] as Array).duplicate()
    state["max_qi"] = [hqi, oqi]
    state["pill_bags"] = [_sanitize_lan_pills(cfg.get("host_loadout", {})), _sanitize_lan_pills(cfg.get("guest_loadout", {}))]
    state["draw_pile"][0] = _build_deck(0, hero)
    state["draw_pile"][1] = _build_deck(1, opp)
    _shuffle_array(state["draw_pile"][0] as Array)
    _shuffle_array(state["draw_pile"][1] as Array)
    var ev: Array = []
    state["lan_start_bonus_pending"] = [true, true]
    if first_side == 1:
        state["round"] = 1
    _begin_turn(first_side, ev)
    _append_log("三骰已定：%s 先手。" % str(state["names"][first_side]))
    _sync_hand_counts()


## 开局 meta 状态：在初始 turn_start 结算之后、首回合可操作前发放。
## （避免 start_block 被「回合开始清空 block」清掉；start_regen 也不在满血时白白消耗一层。）
func _apply_start_bonuses(events: Array, sides: Array = [0]) -> void:
    for side in sides:
        var st: int = _meta_int("start_strength", side)
        if st > 0:
            _add_status(side, "strength", st, events)
        var rg: int = _meta_int("start_regen", side)
        if rg > 0:
            _add_status(side, "regen", rg, events)
        var sb: int = _meta_int("start_block", side)
        if sb > 0:
            _gain_block(side, sb, events, "start_block")
        var ep: int = _meta_int("enemy_start_poison", side)
        if ep > 0:
            _add_status(1 - side, "poison", ep, events)


# ============================================================
# 只读接口
# ============================================================

func get_state() -> Dictionary:
    return state


func get_public_state(for_side: int) -> Dictionary:
    if state.is_empty():
        return {}
    var out: Dictionary = state.duplicate(true)
    if for_side != 0 and for_side != 1:
        return out
    var opp: int = 1 - for_side
    var hidden: Array = []
    for raw_c in state["hands"][opp] as Array:
        var c: Dictionary = raw_c as Dictionary
        hidden.append({"uid": "_hidden_" + str(c.get("uid", "")), "id": "hidden"})
    out["hands"][opp] = hidden
    out["hand_counts"] = [(out["hands"][0] as Array).size(), (out["hands"][1] as Array).size()]
    return out


func _find_card_by_uid(card_uid: String) -> Dictionary:
    for side in [0, 1]:
        for raw_c in state["hands"][side] as Array:
            if str((raw_c as Dictionary).get("uid", "")) == card_uid:
                return raw_c as Dictionary
    for key in ["draw_pile", "discard_pile", "exhaust_pile"]:
        for side in [0, 1]:
            for raw_c in state[key][side] as Array:
                if str((raw_c as Dictionary).get("uid", "")) == card_uid:
                    return raw_c as Dictionary
    return {}


## 目前没有费用修正状态/效果，effective cost 即卡牌数据 cost。
## 找不到 uid 时：若传入的是卡牌 id 则回退到该卡 cost，否则返回 0。
func get_effective_cost(card_uid: String) -> int:
    if state.is_empty():
        return 0
    var inst: Dictionary = _find_card_by_uid(card_uid)
    if inst.is_empty():
        if GameDataScript.CARDS.has(card_uid):
            return int((GameDataScript.CARDS[card_uid] as Dictionary).get("cost", 0))
        return 0
    var data: Dictionary = GameDataScript.CARDS.get(str(inst.get("id", "")), {}) as Dictionary
    return int(data.get("cost", 0))


func _sync_hand_counts() -> void:
    state["hand_counts"] = [(state["hands"][0] as Array).size(), (state["hands"][1] as Array).size()]


# ============================================================
# 出牌 / 结束回合 / 丹药
# ============================================================

func can_play_card(card_uid: String) -> Dictionary:
    if state.is_empty():
        return {"ok": false, "reason": "尚未开始战斗", "cost": 0}
    if int(state["winner"]) != -1:
        return {"ok": false, "reason": "战斗已结束", "cost": 0}
    var active: int = int(state["active"])
    var inst: Dictionary = {}
    for raw_c in state["hands"][active] as Array:
        var c: Dictionary = raw_c as Dictionary
        if str(c.get("uid", "")) == card_uid:
            inst = c
            break
    if inst.is_empty():
        for raw_c in state["hands"][1 - active] as Array:
            if str((raw_c as Dictionary).get("uid", "")) == card_uid:
                return {"ok": false, "reason": "当前不是你的回合", "cost": 0}
        return {"ok": false, "reason": "手牌中没有这张牌", "cost": 0}
    var data: Dictionary = GameDataScript.CARDS.get(str(inst.get("id", "")), {}) as Dictionary
    if data.is_empty():
        return {"ok": false, "reason": "卡牌数据不存在", "cost": 0}
    var cost: int = int(data.get("cost", 0))
    if cost > int(state["qi"][active]):
        return {"ok": false, "reason": "内力不足", "cost": cost}
    return {"ok": true, "reason": "", "cost": cost}


func _fail(reason: String) -> Dictionary:
    return {"ok": false, "error": reason, "events": [], "state": state}


func play_card(card_uid: String) -> Dictionary:
    var check: Dictionary = can_play_card(card_uid)
    if not bool(check.get("ok", false)):
        return _fail(str(check.get("reason", "无法出牌")))
    var side: int = int(state["active"])
    var hand: Array = state["hands"][side] as Array
    var hand_index: int = -1
    for i in range(hand.size()):
        if str((hand[i] as Dictionary).get("uid", "")) == card_uid:
            hand_index = i
            break
    var card_inst: Dictionary = (hand[hand_index] as Dictionary).duplicate(true)
    var card_id: String = str(card_inst.get("id", ""))
    var card: Dictionary = GameDataScript.CARDS[card_id] as Dictionary
    var card_name: String = str(card.get("name", card_id))
    var card_type: String = str(card.get("type", ""))
    var cost: int = int(card.get("cost", 0))
    var events: Array = []
    # 牌离手：结算过程中手牌数不含本牌（抽牌上限按离手后的手牌算），结束再进弃牌/消耗堆。
    hand.remove_at(hand_index)
    _sync_hand_counts()
    state["qi"][side] = int(state["qi"][side]) - cost
    events.append({"type": "play_card", "side": side, "card_id": card_id, "name": card_name, "uid": card_uid, "cost": cost, "card_type": card_type})
    if cost != 0:
        events.append({"type": "qi", "side": side, "delta": -cost, "value": int(state["qi"][side])})
    var effect_start: int = events.size()
    var first_sword_now: bool = false
    if card_type == "剑招" and not bool(state["first_sword_used"][side]):
        state["first_sword_used"][side] = true
        first_sword_now = true
    var ctx: Dictionary = {"first_attack_pending": first_sword_now, "source": "card", "card_id": card_id}
    _apply_effects(card.get("effects", []) as Array, side, events, ctx)
    # 即使效果结算中途分出胜负，也完成牌堆归属与计数（只停止后续 effect，不吞掉打出的牌）。
    var exhausted: bool = bool(card.get("exhaust", false))
    if exhausted:
        (state["exhaust_pile"][side] as Array).append(card_inst)
        events.append({"type": "exhaust", "side": side, "card_id": card_id, "uid": card_uid})
    else:
        (state["discard_pile"][side] as Array).append(card_inst)
    state["cards_played_this_turn"][side] = int(state["cards_played_this_turn"][side]) + 1
    var type_counts: Dictionary = state["types_played_this_turn"][side] as Dictionary
    type_counts[card_type] = int(type_counts.get(card_type, 0)) + 1
    _sync_hand_counts()
    var summary: String = _summary_from_events(events.slice(effect_start), side)
    var log_line: String = "%s打出【%s】" % [_side_label(side), card_name]
    if summary != "":
        log_line += "，" + summary
    _append_log(log_line + "。")
    if int(state["winner"]) != -1:
        _append_log(_game_over_text(int(state["winner"])))
    return {"ok": true, "error": "", "events": events, "state": state}


func end_turn() -> Dictionary:
    if state.is_empty():
        return _fail("尚未开始战斗")
    if int(state["winner"]) != -1:
        return _fail("战斗已结束")
    var side: int = int(state["active"])
    if str(state["mode"]) == "ai" and side != 0:
        return _fail("当前不是你的回合")
    var events: Array = []
    _finish_turn(side, events)
    if int(state["winner"]) == -1:
        if str(state["mode"]) == "lan":
            _run_lan_after_end(side, events)
        else:
            # 玩家 end_turn：先 helper 出手（可击杀），再进入敌人行动。
            _run_helper_attack(events)
            if int(state["winner"]) == -1:
                _run_enemy_phase(events)
    _sync_hand_counts()
    if int(state["winner"]) != -1:
        _append_log(_game_over_text(int(state["winner"])))
    return {"ok": true, "error": "", "events": events, "state": state}


## LAN：结束当前 active 方回合 -> 对方开始新回合。对方若被定身，自动跳过并切回（必要时继续轮转）。
func _run_lan_after_end(ended_side: int, events: Array) -> void:
    var next_side: int = 1 - ended_side
    while int(state["winner"]) == -1:
        var can_act: bool = _begin_turn(next_side, events)
        if int(state["winner"]) != -1:
            return
        if can_act:
            return
        next_side = 1 - next_side


## AI：side0 结束回合 -> side1 开始/行动/结束/选下一个意图 -> side0 新回合。
## 若某方被定身则跳过其回合继续轮转；中途死亡立刻停止。
func _run_enemy_phase(events: Array) -> void:
    var next_side: int = 1
    while int(state["winner"]) == -1:
        var can_act: bool = _begin_turn(next_side, events)
        if int(state["winner"]) != -1:
            return
        if not can_act:
            # 主敌被定身也照常轮转；敌方援手不参与状态，仍会出手。
            if next_side == 1:
                _run_enemy_ally_attack(events)
                if int(state["winner"]) != -1:
                    return
            next_side = 1 - next_side
            continue
        if next_side == 1:
            _execute_enemy_intent(events)
            if int(state["winner"]) != -1:
                return
            # 主敌行动后，敌方援手（若存活）攻击玩家一次。
            _run_enemy_ally_attack(events)
            if int(state["winner"]) != -1:
                return
            _finish_turn(1, events)
            _choose_next_intent(events)
            next_side = 0
        else:
            return


func _enemy_data() -> Dictionary:
    var eid: String = str(state.get("enemy_id", ""))
    if not _enemy_data_cache.is_empty():
        var cache_id: String = str(_enemy_data_cache.get("id", ""))
        if cache_id == "" or cache_id == eid:
            return _enemy_data_cache
    if eid == "":
        return {}
    return _lookup_enemy_data(eid)


func _execute_enemy_intent(events: Array) -> void:
    var intent: Dictionary = {}
    var raw_intent: Variant = state.get("enemy_intent", {})
    if typeof(raw_intent) == TYPE_DICTIONARY:
        intent = (raw_intent as Dictionary).duplicate(true)
    if intent.is_empty():
        return
    var iid: String = str(intent.get("id", ""))
    var iname: String = str(intent.get("name", iid))
    events.append({"type": "enemy_action", "side": 1, "intent_id": iid, "name": iname})
    state["enemy_last_intent_id"] = iid
    var before: int = events.size()
    _apply_effects(intent.get("effects", []) as Array, 1, events, {"source": "intent", "intent_id": iid})
    var summary: String = _summary_from_events(events.slice(before), 1)
    var log_line: String = "%s使出【%s】" % [_side_label(1), iname]
    if summary != "":
        log_line += "，" + summary
    _append_log(log_line + "。")


func _choose_next_intent(events: Array) -> void:
    var nxt: Dictionary = EnemyAIScript.choose_next(_enemy_data(), state, _cycle_damage_mult())
    state["enemy_intent"] = nxt
    events.append({"type": "intent", "side": 1, "intent": nxt.duplicate(true)})


# ============================================================
# v1.1 扩展：周目 / first_side 先手 / 援手 helper / 敌方援手 enemy_ally
# ============================================================

## first_side=1：玩家已在 setup 中正常开局（已抽牌 / 回内力 / round=1）。
## 这里让敌人用已选初始意图先行动一次并把 active 交还 0；不重开玩家回合（不二次抽牌、不额外 round）。
func _run_enemy_first_strike(events: Array) -> void:
    if int(state["winner"]) != -1:
        return
    _append_log("敌方先手，抢先出招！")
    var can_act: bool = _begin_turn(1, events)
    if int(state["winner"]) != -1:
        _append_log(_game_over_text(int(state["winner"])))
        return
    if can_act:
        _execute_enemy_intent(events)
        if int(state["winner"]) != -1:
            _append_log(_game_over_text(int(state["winner"])))
            return
        _finish_turn(1, events)
        _choose_next_intent(events)
    state["active"] = 0


func add_helper(helper: Dictionary) -> Dictionary:
    if state.is_empty():
        return {"ok": false, "error": "尚未开始战斗", "events": [], "state": state}
    if int(state["winner"]) != -1:
        return {"ok": false, "error": "战斗已结束", "events": [], "state": state}
    if helper.is_empty():
        return {"ok": false, "error": "援手数据为空", "events": [], "state": state}
    var h: Dictionary = helper.duplicate(true)
    h["name"] = str(h.get("name", "江湖援手"))
    h["attack"] = maxi(0, int(h.get("attack", 0)))
    h["level"] = maxi(1, int(h.get("level", 1)))
    h["scam"] = bool(h.get("scam", false))
    state["helper"] = h
    _append_log("援手%s前来相助！" % str(h["name"]))
    return {"ok": true, "error": "", "helper": h.duplicate(true), "events": [], "state": state}


func add_enemy_ally(ally: Dictionary) -> Dictionary:
    if state.is_empty():
        return {"ok": false, "error": "尚未开始战斗", "events": [], "state": state}
    if int(state["winner"]) != -1:
        return {"ok": false, "error": "战斗已结束", "events": [], "state": state}
    if ally.is_empty():
        return {"ok": false, "error": "敌方援手数据为空", "events": [], "state": state}
    var a: Dictionary = ally.duplicate(true)
    a["name"] = str(a.get("name", "敌方援手"))
    a["attack"] = maxi(0, int(a.get("attack", 0)))
    var mx: int = maxi(1, int(a.get("max_hp", a.get("hp", 1))))
    a["max_hp"] = mx
    a["hp"] = clampi(int(a.get("hp", mx)), 0, mx)
    state["enemy_ally"] = a
    _append_log("敌方援手%s现身！" % str(a["name"]))
    return {"ok": true, "error": "", "enemy_ally": a.duplicate(true), "events": [], "state": state}


func _ally_alive() -> bool:
    var raw: Variant = state.get("enemy_ally", {})
    if typeof(raw) != TYPE_DICTIONARY:
        return false
    return int((raw as Dictionary).get("hp", 0)) > 0


## 玩家每次 end_turn -> 先 helper 攻击敌方一次，再进入敌人行动。
func _run_helper_attack(events: Array) -> void:
    var raw: Variant = state.get("helper", {})
    if typeof(raw) != TYPE_DICTIONARY:
        return
    var helper: Dictionary = raw as Dictionary
    if helper.is_empty():
        return
    var helper_name: String = str(helper.get("name", "江湖援手"))
    var atk: int = maxi(0, int(helper.get("attack", 0)))
    events.append({"type": "helper_attack", "side": 0, "name": helper_name, "attack": atk, "target": 1, "level": int(helper.get("level", 1)), "scam": bool(helper.get("scam", false))})
    var before: int = events.size()
    _attack_one_hit(1, atk, false, events, 0)
    var summary: String = _summary_from_events(events.slice(before), 0)
    var line: String = "援手%s出手相助" % helper_name
    if summary != "":
        line += "，" + summary
    _append_log(line + "。")


## 敌方援手在每个敌人回合（主敌行动后）若存活，攻击玩家一次；伤害走正常 _attack_one_hit（吃玩家护盾）。
func _run_enemy_ally_attack(events: Array) -> void:
    if not _ally_alive():
        return
    var ally: Dictionary = state["enemy_ally"] as Dictionary
    var ally_name: String = str(ally.get("name", "敌方援手"))
    var atk: int = maxi(0, int(ally.get("attack", 0)))
    var before: int = events.size()
    events.append({"type": "ally_attack", "side": 1, "name": ally_name, "attack": atk, "target": 0})
    _attack_one_hit(0, atk, false, events)
    var summary: String = _summary_from_events(events.slice(before), 1)
    var line: String = "敌方援手%s出手" % ally_name
    if summary != "":
        line += "，" + summary
    _append_log(line + "。")


## 玩家方对 target=1 的攻击被敌方援手吸收：不走主敌 block，主敌 HP 不变。
func _attack_enemy_ally(amount: int, events: Array) -> bool:
    var ally: Dictionary = state["enemy_ally"] as Dictionary
    var dmg: int = maxi(0, amount)
    var old_hp: int = int(ally.get("hp", 0))
    var hp_loss: int = mini(old_hp, dmg)
    ally["hp"] = old_hp - hp_loss
    events.append({"type": "damage", "target": 1, "amount": dmg, "blocked": 0, "hp_loss": hp_loss, "source": "attack", "ally": true, "ally_hp": int(ally["hp"])})
    if int(ally["hp"]) <= 0:
        _defeat_enemy_ally(events)
    return false


func _apply_lose_hp_to_ally(amount: int, events: Array) -> void:
    var ally: Dictionary = state["enemy_ally"] as Dictionary
    var amt: int = maxi(0, amount)
    if amt <= 0:
        return
    var old_hp: int = int(ally.get("hp", 0))
    var hp_loss: int = mini(old_hp, amt)
    ally["hp"] = old_hp - hp_loss
    events.append({"type": "damage", "target": 1, "amount": amt, "blocked": 0, "hp_loss": hp_loss, "source": "lose_hp", "ally": true, "ally_hp": int(ally["hp"])})
    events.append({"type": "lose_hp", "side": 1, "amount": hp_loss, "requested": amt, "ally": true})
    if int(ally["hp"]) <= 0:
        _defeat_enemy_ally(events)


func _defeat_enemy_ally(events: Array) -> void:
    var raw: Variant = state.get("enemy_ally", {})
    if typeof(raw) != TYPE_DICTIONARY:
        return
    var ally: Dictionary = raw as Dictionary
    if ally.is_empty():
        return
    ally["hp"] = 0
    var ally_name: String = str(ally.get("name", "敌方援手"))
    events.append({"type": "ally_defeated", "side": 1, "name": ally_name, "ally": true})
    _append_log("敌方援手%s倒下了。" % ally_name)


func use_pill(pill_uid: String, pill_id: String, quality: int, side: int = 0) -> Dictionary:
    if state.is_empty():
        return _fail("尚未开始战斗")
    var mode: String = str(state["mode"])
    if mode != "ai" and mode != "lan":
        return _fail("当前模式不能使用丹药")
    if side < 0 or side > 1:
        return _fail("丹药服用者无效")
    if mode == "ai" and side != 0:
        return _fail("当前不是你的回合")
    if int(state["winner"]) != -1:
        return _fail("战斗已结束")
    if int(state["active"]) != side:
        return _fail("当前不是你的回合")
    if bool(state["pill_used_this_turn_sides"][side]):
        return _fail("本回合已服用过丹药")
    var q: int = int(quality)
    var use_uid: String = pill_uid
    var use_id: String = pill_id
    if mode == "lan":
        # v2.0.0：LAN 丹药来自各自 loadout 的丹囊快照；由 uid 查 id/品质，用后从快照移除。
        var bag: Array = (state.get("pill_bags", [[], []]) as Array)[side]
        var found: Dictionary = {}
        for raw_e in bag:
            if typeof(raw_e) == TYPE_DICTIONARY and str((raw_e as Dictionary).get("uid", "")) == pill_uid:
                found = (raw_e as Dictionary).duplicate(true)
                break
        if found.is_empty():
            return _fail("丹囊中没有这枚丹药")
        use_uid = str(found.get("uid", pill_uid))
        use_id = str(found.get("id", ""))
        q = int(found.get("quality", 0))
        var remain: Array = []
        for raw_e in bag:
            if typeof(raw_e) != TYPE_DICTIONARY or str((raw_e as Dictionary).get("uid", "")) != use_uid:
                remain.append(raw_e)
        (state["pill_bags"] as Array)[side] = remain
    else:
        if q < 0 or q > 3:
            return _fail("丹药品质无效")
    if not GameDataScript.PILLS.has(use_id):
        return _fail("丹药不存在")
    var pill: Dictionary = GameDataScript.PILLS[use_id] as Dictionary
    var pill_name: String = str(pill.get("name", use_id))
    var qnames: Array = GameDataScript.QUALITY_NAMES as Array
    var qname: String = str(qnames[q]) if q < qnames.size() else str(q)
    var events: Array = []
    events.append({"type": "pill", "side": side, "pill_uid": use_uid, "pill_id": use_id, "name": pill_name, "quality": q, "quality_name": qname})
    var was_first: bool = not bool(state["first_pill_used"][side])
    state["pill_used_this_turn_sides"][side] = true
    if side == 0:
        state["pill_used_this_turn"] = true
    state["first_pill_used"][side] = true
    var effect_start: int = events.size()
    var effects: Array = GameDataScript.get_pill_effects(use_id, q)
    _apply_effects(effects, side, events, {"source": "pill", "pill_id": use_id})
    if int(state["winner"]) == -1:
        if was_first and str(state["heroes"][side]) == "su":
            _heal(side, 2, events, "su_passive")
        var bonus: int = _meta_int("pill_heal", side)
        if bonus > 0:
            _heal(side, bonus, events, "pill_heal")
    var summary: String = _summary_from_events(events.slice(effect_start), side)
    var actor_label: String = "你" if (mode == "ai") else str(state["names"][side])
    var log_line: String = "%s服用【%s】（%s）" % [actor_label, pill_name, qname]
    if summary != "":
        log_line += "，" + summary
    _append_log(log_line + "。")
    if int(state["winner"]) != -1:
        _append_log(_game_over_text(int(state["winner"])))
    _sync_hand_counts()
    return {"ok": true, "error": "", "events": events, "state": state}

# ============================================================
# 回合流程
# ============================================================

func _reset_turn_state(side: int) -> void:
    state["first_sword_used"][side] = false
    state["first_block_used"][side] = false
    state["first_pill_used"][side] = false
    state["cards_played_this_turn"][side] = 0
    state["types_played_this_turn"][side] = _empty_type_counts()
    state["pill_used_this_turn_sides"][side] = false
    if side == 0:
        state["pill_used_this_turn"] = false


## 开始某一方的回合。返回 true 表示该方可正常行动；false 表示因定身/死亡已自动结束。
## 顺序严格按契约：清 block -> 回春 -> 中毒 -> 定身 -> 抽牌 -> 内力重置为 max_qi。
func _begin_turn(side: int, events: Array) -> bool:
    if side == 0:
        state["round"] = int(state["round"]) + 1
    state["active"] = side
    _reset_turn_state(side)
    events.append({"type": "turn_start", "side": side, "round": int(state["round"])})
    _append_log("—— 第 %d 回合 · %s的回合 ——" % [int(state["round"]), _side_label(side)])
    state["block"][side] = 0
    if str(state["mode"]) == "lan" and bool(state["lan_start_bonus_pending"][side]):
        state["lan_start_bonus_pending"][side] = false
        _apply_start_bonuses(events, [side])
    var regen: int = int(state["statuses"][side].get("regen", 0))
    if regen > 0:
        var healed: int = _heal(side, regen, events, "regen")
        _add_status(side, "regen", -1, events)
        if healed > 0:
            _append_log("回春生效，%s回复 %d 点气血。" % [_side_label(side), healed])
    var poison: int = int(state["statuses"][side].get("poison", 0))
    if poison > 0:
        var poison_loss: int = min(int(state["hp"][side]), poison)
        state["hp"][side] = int(state["hp"][side]) - poison_loss
        events.append({"type": "damage", "target": side, "amount": poison, "blocked": 0, "hp_loss": poison_loss, "source": "poison"})
        _append_log("中毒发作，%s失去 %d 点气血。" % [_side_label(side), poison_loss])
        if int(state["hp"][side]) <= 0:
            _declare_winner(1 - side, events)
            return false
        _add_status(side, "poison", -1, events)
    if int(state["statuses"][side].get("stun", 0)) > 0:
        events.append({"type": "stun_skip", "side": side, "stun": int(state["statuses"][side]["stun"])})
        _add_status(side, "stun", -1, events)
        _append_log("%s被定身，跳过本回合。" % _side_label(side))
        _finish_turn(side, events)
        return false
    var draw_count: int = BASE_DRAW
    if str(state["mode"]) == "ai":
        if side == 0:
            draw_count += _meta_int("draw_bonus", 0)
    else:
        draw_count += _meta_int("draw_bonus", side)
    _draw_cards(side, draw_count, events)
    var old_qi: int = int(state["qi"][side])
    var new_qi: int = int(state["max_qi"][side])
    state["qi"][side] = new_qi
    if old_qi != new_qi:
        events.append({"type": "qi", "side": side, "delta": new_qi - old_qi, "value": new_qi})
    _sync_hand_counts()
    return true


## 结束某一方的回合：turn_end -> 弃手牌 -> weak/vulnerable -1 -> 清空本回合标记。
func _finish_turn(side: int, events: Array) -> void:
    events.append({"type": "turn_end", "side": side})
    var hand: Array = state["hands"][side] as Array
    if hand.size() > 0:
        var ids: Array = []
        var uids: Array = []
        for raw_c in hand:
            var c: Dictionary = raw_c as Dictionary
            ids.append(str(c.get("id", "")))
            uids.append(str(c.get("uid", "")))
            (state["discard_pile"][side] as Array).append(c)
        hand.clear()
        events.append({"type": "discard", "side": side, "cards": ids, "uids": uids})
    if int(state["statuses"][side].get("weak", 0)) > 0:
        _add_status(side, "weak", -1, events)
    if int(state["statuses"][side].get("vulnerable", 0)) > 0:
        _add_status(side, "vulnerable", -1, events)
    _reset_turn_state(side)
    _sync_hand_counts()


func _declare_winner(winner_side: int, events: Array) -> void:
    if int(state["winner"]) != -1:
        return
    state["winner"] = winner_side
    events.append({"type": "game_over", "winner": winner_side})


# ============================================================
# 效果结算
# ============================================================

## 逐条结算 effects。cond 在每条 effect 执行当下检查（所以前一条施加的中毒/打出的计数会影响后一条）。
## first_attack_pending：本牌是否为「本回合首张剑招」，且尚未消耗其第一个 attack 效果加成。
func _apply_effects(effects: Array, actor: int, events: Array, ctx: Dictionary = {}) -> void:
    var first_attack_pending: bool = bool(ctx.get("first_attack_pending", false))
    var source: String = str(ctx.get("source", ""))
    for raw_ef in effects:
        if int(state["winner"]) != -1:
            return
        if typeof(raw_ef) != TYPE_DICTIONARY:
            continue
        var e: Dictionary = raw_ef as Dictionary
        var cond: Variant = e.get("cond", null)
        if typeof(cond) == TYPE_DICTIONARY and not (cond as Dictionary).is_empty():
            if not _cond_met(cond as Dictionary, actor):
                continue
        var typ: String = str(e.get("type", ""))
        match typ:
            "attack":
                var hits: int = int(e.get("hits", e.get("times", 1)))
                if hits < 1:
                    hits = 1
                var target: int = _resolve_target(str(e.get("target", "")), actor, 1 - actor)
                var dmg: int = _calc_attack_damage(int(e.get("value", 0)), actor, target, first_attack_pending)
                first_attack_pending = false
                var ignore_block: bool = bool(e.get("ignore_block", false))
                for _h in range(hits):
                    if int(state["winner"]) != -1:
                        return
                    if _attack_one_hit(target, dmg, ignore_block, events, actor):
                        return
            "block":
                var bt: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _gain_block(bt, int(e.get("value", 0)), events, source)
            "heal":
                var ht: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _heal(ht, int(e.get("value", 0)), events, source)
            "status":
                var stt: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _add_status(stt, str(e.get("status", "")), int(e.get("value", 0)), events)
            "cleanse":
                var ct: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _cleanse(ct, events)
            "gain_qi":
                var qt: int = _resolve_target(str(e.get("target", "")), actor, actor)
                var gv: int = int(e.get("value", 0))
                if gv != 0:
                    var oldq: int = int(state["qi"][qt])
                    var newq: int = max(0, oldq + gv)
                    state["qi"][qt] = newq
                    if newq != oldq:
                        events.append({"type": "qi", "side": qt, "delta": newq - oldq, "value": newq})
            "draw":
                var dt: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _draw_cards(dt, int(e.get("value", 0)), events)
            "lose_hp":
                var lt: int = _resolve_target(str(e.get("target", "")), actor, actor)
                _apply_lose_hp(lt, int(e.get("value", 0)), events, actor)
            _:
                pass


func _cond_met(cond: Dictionary, actor: int) -> bool:
    var ctype: String = str(cond.get("type", ""))
    match ctype:
        "played_at_least":
            return int(state["cards_played_this_turn"][actor]) >= int(cond.get("value", 0))
        "played_type":
            var want: String = str(cond.get("value", ""))
            var counts: Dictionary = state["types_played_this_turn"][actor] as Dictionary
            return int(counts.get(want, 0)) >= int(cond.get("min", 1))
        "status":
            var cside: int = _resolve_target(str(cond.get("target", "opponent")), actor, 1 - actor)
            var sname: String = str(cond.get("status", ""))
            return int(state["statuses"][cside].get(sname, 0)) >= int(cond.get("min", 1))
        _:
            return false


func _resolve_target(raw_target: String, actor: int, fallback: int) -> int:
    match raw_target.strip_edges().to_lower():
        "self":
            return actor
        "opponent":
            return 1 - actor
        "player":
            return 0
        "enemy":
            return 1
        _:
            return fallback


## 每段伤害：value + strength -> 虚弱 x0.75 -> 易伤 x1.5 -> attack_bonus -> 首张剑招加成。
## 均用 floor；attack_bonus / first_attack_bonus 仅 AI side0 的 meta；英雄 mo 被动按 state.heroes[actor] 判定（LAN 双端都生效）。
func _calc_attack_damage(value: int, actor: int, target: int, first_attack: bool) -> int:
    var x: int = value + int(state["statuses"][actor].get("strength", 0))
    if int(state["statuses"][actor].get("weak", 0)) > 0:
        x = int(floor(float(x) * 0.75))
    if int(state["statuses"][target].get("vulnerable", 0)) > 0:
        x = int(floor(float(x) * 1.5))
    if str(state["mode"]) == "ai":
        if actor == 0:
            x += _meta_int("attack_bonus", 0)
    else:
        x += _meta_int("attack_bonus", actor)
    if first_attack:
        if str(state["heroes"][actor]) == "mo":
            x += 3
        if str(state["mode"]) == "ai":
            if actor == 0:
                x += _meta_int("first_attack_bonus", 0)
        else:
            x += _meta_int("first_attack_bonus", actor)
    return max(0, x)


## 单段攻击：先扣 block 再扣 hp；ignore_block 时完全跳过护盾（block 不减少）。返回是否分出胜负。
## attacker：攻击来源方（0=玩家方，1=敌方；-1=未指定，按玩家方处理）。
## 玩家方（含 helper）对 target=1 的攻击在 ally.hp>0 时先被敌方援手吸收（不走 block，主敌 HP 不变）。
func _attack_one_hit(target: int, amount: int, ignore_block: bool, events: Array, attacker: int = -1) -> bool:
    if target == 1 and _ally_alive() and (attacker == 0 or attacker == -1):
        return _attack_enemy_ally(amount, events)
    var dmg: int = max(0, amount)
    var blocked: int = 0
    if not ignore_block:
        blocked = min(int(state["block"][target]), dmg)
        state["block"][target] = int(state["block"][target]) - blocked
    var hp_loss: int = min(int(state["hp"][target]), dmg - blocked)
    state["hp"][target] = int(state["hp"][target]) - hp_loss
    events.append({"type": "damage", "target": target, "amount": dmg, "blocked": blocked, "hp_loss": hp_loss, "source": "attack"})
    if int(state["hp"][target]) <= 0:
        _declare_winner(1 - target, events)
        return true
    return false


## lose_hp：无视护盾直接扣目标 hp（默认目标为自身）。同时给 damage(source=lose_hp) 与 lose_hp 事件。
## attacker：同 _attack_one_hit；玩家方对 target=1 的 lose_hp 同样先被敌方援手吸收。
func _apply_lose_hp(target: int, value: int, events: Array, attacker: int = -1) -> void:
    var amt: int = max(0, value)
    if amt <= 0:
        return
    if target == 1 and _ally_alive() and (attacker == 0 or attacker == -1):
        _apply_lose_hp_to_ally(amt, events)
        return
    var hp_loss: int = min(int(state["hp"][target]), amt)
    state["hp"][target] = int(state["hp"][target]) - hp_loss
    events.append({"type": "damage", "target": target, "amount": amt, "blocked": 0, "hp_loss": hp_loss, "source": "lose_hp"})
    events.append({"type": "lose_hp", "side": target, "amount": hp_loss, "requested": amt})
    if int(state["hp"][target]) <= 0:
        _declare_winner(1 - target, events)


func _add_status(target: int, status: String, delta: int, events: Array) -> void:
    if not STATUS_KEYS.has(status) or delta == 0:
        return
    var old: int = int(state["statuses"][target].get(status, 0))
    var now: int = max(0, old + delta)
    if now == old:
        return
    state["statuses"][target][status] = now
    events.append({"type": "status", "target": target, "status": status, "delta": now - old, "value": now})


## 获得护盾：先加 value（block 事件），若为 qing 且本回合首次获得护盾则再 +2（第二个 block 事件，passive=true）。
func _gain_block(target: int, amount: int, events: Array, source: String = "") -> void:
    if amount <= 0:
        return
    state["block"][target] = int(state["block"][target]) + amount
    var ev: Dictionary = {"type": "block", "target": target, "amount": amount}
    if source != "":
        ev["source"] = source
    events.append(ev)
    if str(state["heroes"][target]) == "qing" and not bool(state["first_block_used"][target]):
        state["first_block_used"][target] = true
        state["block"][target] = int(state["block"][target]) + 2
        events.append({"type": "block", "target": target, "amount": 2, "passive": true, "source": "qing_passive"})


## 回复气血，封顶 max_hp；heal 事件的 amount 是实际回复量（可能为 0），返回实际回复量。
func _heal(target: int, amount: int, events: Array, source: String = "") -> int:
    if amount <= 0:
        return 0
    var old: int = int(state["hp"][target])
    var new_hp: int = min(int(state["max_hp"][target]), old + amount)
    state["hp"][target] = new_hp
    var actual: int = new_hp - old
    var ev: Dictionary = {"type": "heal", "target": target, "amount": actual}
    if source != "":
        ev["source"] = source
    events.append(ev)
    return actual


## 清除 weak / vulnerable / poison（stun 不动）。逐项发 status 负 delta 事件，再发 cleanse 事件。
func _cleanse(target: int, events: Array) -> void:
    var removed: Dictionary = {}
    for st in CLEANSE_KEYS:
        var old: int = int(state["statuses"][target].get(st, 0))
        if old > 0:
            state["statuses"][target][st] = 0
            removed[st] = old
            events.append({"type": "status", "target": target, "status": st, "delta": -old, "value": 0})
    events.append({"type": "cleanse", "side": target, "removed": removed})


## 从抽牌堆顶（数组末尾）抽牌；空则把弃牌堆洗回抽牌堆（shuffle 事件）。手牌上限 10，超过不抽。
## 每抽到一张发一个 draw 事件：{side, cards:[card_id], uids:[uid]}。返回实际抽到的张数。
func _draw_cards(side: int, count: int, events: Array) -> int:
    var drawn: int = 0
    if count <= 0:
        return 0
    for _i in range(count):
        if (state["hands"][side] as Array).size() >= HAND_LIMIT:
            break
        if (state["draw_pile"][side] as Array).is_empty():
            var disc: Array = state["discard_pile"][side] as Array
            if disc.is_empty():
                break
            state["draw_pile"][side] = disc.duplicate(true)
            state["discard_pile"][side] = []
            _shuffle_array(state["draw_pile"][side] as Array)
            events.append({"type": "shuffle", "side": side, "count": (state["draw_pile"][side] as Array).size()})
        var pile: Array = state["draw_pile"][side] as Array
        if pile.is_empty():
            break
        var card: Dictionary = pile.pop_back() as Dictionary
        (state["hands"][side] as Array).append(card)
        drawn += 1
        events.append({"type": "draw", "side": side, "cards": [str(card.get("id", ""))], "uids": [str(card.get("uid", ""))]})
    _sync_hand_counts()
    return drawn


# ============================================================
# 战报 / 事件摘要
# ============================================================

func _status_name(st: String) -> String:
    var info: Dictionary = GameDataScript.STATUS_INFO.get(st, {}) as Dictionary
    return str(info.get("name", st))


## 模型内称呼：AI 模式 side0 恒为「你」、side1 为敌人名；LAN 用双方传入的昵称。
func _side_label(side: int) -> String:
    if str(state.get("mode", "ai")) == "ai" and side == 0:
        return "你"
    var names: Array = state.get("names", []) as Array
    if side >= 0 and side < names.size():
        return str(names[side])
    return "对手" if side == 1 else "你"


func _append_log(text: String) -> void:
    if text == "":
        return
    var log_arr: Array = state["log"] as Array
    log_arr.append(text)
    while log_arr.size() > MAX_LOG:
        log_arr.pop_front()


func _game_over_text(winner_side: int) -> String:
    if str(state.get("mode", "ai")) == "ai":
        if winner_side == 0:
            return "你击败了%s！" % str(state["names"][1])
        return "你被%s击败了。" % str(state["names"][1])
    return "%s击败了%s！" % [str(state["names"][winner_side]), str(state["names"][1 - winner_side])]


## 把一次出牌/敌人意图产生的事件切片压缩成中文短语（含重要数值）。
## 防御性写法：未知事件忽略；状态只汇总正 delta（减层由回合流程负责，不写进战报）。
func _summary_from_events(slice: Array, actor: int) -> String:
    var attacked: bool = false
    var attack_hp: int = 0
    var attack_blocked: int = 0
    var attack_target: int = 1 - actor
    var lose_hp_by_target: Dictionary = {}
    var block_total: int = 0
    var block_target: int = actor
    var heal_total: int = 0
    var heal_target: int = actor
    var draw_total: int = 0
    var qi_total: int = 0
    var qi_target: int = actor
    var status_by_target: Dictionary = {}
    var cleansed: bool = false
    for raw_ev in slice:
        if typeof(raw_ev) != TYPE_DICTIONARY:
            continue
        var e: Dictionary = raw_ev as Dictionary
        match str(e.get("type", "")):
            "damage":
                if str(e.get("source", "")) == "attack":
                    attacked = true
                    attack_hp += int(e.get("hp_loss", 0))
                    attack_blocked += int(e.get("blocked", 0))
                    attack_target = int(e.get("target", attack_target))
            "lose_hp":
                var ls: int = int(e.get("side", 0))
                lose_hp_by_target[ls] = int(lose_hp_by_target.get(ls, 0)) + int(e.get("amount", 0))
            "block":
                block_total += int(e.get("amount", 0))
                block_target = int(e.get("target", actor))
            "heal":
                heal_total += int(e.get("amount", 0))
                heal_target = int(e.get("target", actor))
            "draw":
                draw_total += (e.get("cards", []) as Array).size()
            "qi":
                qi_total += int(e.get("delta", 0))
                qi_target = int(e.get("side", actor))
            "status":
                var d: int = int(e.get("delta", 0))
                if d > 0:
                    var ts: int = int(e.get("target", actor))
                    if not status_by_target.has(ts):
                        status_by_target[ts] = {}
                    var sm: Dictionary = status_by_target[ts] as Dictionary
                    var sk: String = str(e.get("status", ""))
                    sm[sk] = int(sm.get(sk, 0)) + d
            "cleanse":
                cleansed = true
    var parts: Array = []
    if attacked:
        if actor == 0:
            var atk_text: String = "造成 %d 点伤害" % attack_hp
            if attack_blocked > 0:
                atk_text += "（护盾挡下 %d 点）" % attack_blocked
            parts.append(atk_text)
        else:
            if attack_hp > 0:
                var got: String = "%s受到 %d 点伤害" % [_side_label(attack_target), attack_hp]
                if attack_blocked > 0:
                    got += "（护盾挡下 %d 点）" % attack_blocked
                parts.append(got)
            elif attack_blocked > 0:
                parts.append("%s的护盾挡下 %d 点伤害" % [_side_label(attack_target), attack_blocked])
    for ts in lose_hp_by_target:
        parts.append("%s失去 %d 点气血" % [_side_label(int(ts)), int(lose_hp_by_target[ts])])
    for ts in status_by_target:
        var sm2: Dictionary = status_by_target[ts] as Dictionary
        for sk in sm2:
            var cnt: int = int(sm2[sk])
            var sname: String = _status_name(str(sk))
            if int(ts) == actor:
                if str(sk) == "strength":
                    parts.append("%s获得 %d 点%s" % [_side_label(int(ts)), cnt, sname])
                else:
                    parts.append("%s获得 %d 层%s" % [_side_label(int(ts)), cnt, sname])
            else:
                if str(sk) == "stun":
                    parts.append("使%s定身 %d 回合" % [_side_label(int(ts)), cnt])
                else:
                    parts.append("对%s施加 %d 层%s" % [_side_label(int(ts)), cnt, sname])
    if block_total > 0:
        parts.append("%s获得 %d 点护盾" % [_side_label(block_target), block_total])
    if heal_total > 0:
        parts.append("%s回复 %d 点气血" % [_side_label(heal_target), heal_total])
    if qi_total > 0:
        parts.append("%s获得 %d 点内力" % [_side_label(qi_target), qi_total])
    if draw_total > 0:
        parts.append("抽 %d 张牌" % draw_total)
    if cleansed:
        parts.append("清除自身负面状态")
    return "，".join(parts)

