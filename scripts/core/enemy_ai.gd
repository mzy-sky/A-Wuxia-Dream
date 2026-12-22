class_name EnemyAI
extends RefCounted

## 《一个武侠梦》敌人意图选择器（纯函数，不依赖 GameData / BattleModel）。
## 由 BattleModel 通过 preload 调用；也可单独用于条件判定预览。
## 状态字段约定见 docs/CORE_CONTRACT.md：enemy_pattern_index、enemy_last_intent_id。

const LOW_HP_RATIO: float = 0.45
const PLAYER_BLOCK_MIN: int = 8
const PLAYER_POISON_MIN: int = 3


## 初始意图：重置索引后按「special 优先、否则 pattern[0]」选择。
static func choose_initial(enemy: Dictionary, state: Dictionary, value_scale: float = 1.0) -> Dictionary:
    state["enemy_pattern_index"] = -1
    state["enemy_last_intent_id"] = ""
    return _choose(enemy, state, value_scale)


## 敌人行动后选择下一个意图（state["enemy_last_intent_id"] 须为刚刚用过的意图）。
static func choose_next(enemy: Dictionary, state: Dictionary, value_scale: float = 1.0) -> Dictionary:
    return _choose(enemy, state, value_scale)


static func _choose(enemy: Dictionary, state: Dictionary, value_scale: float = 1.0) -> Dictionary:
    var intents: Dictionary = enemy.get("intents", {}) as Dictionary
    var last_id: String = str(state.get("enemy_last_intent_id", ""))
    var specials: Array = enemy.get("specials", []) as Array
    for raw_sp in specials:
        if typeof(raw_sp) != TYPE_DICTIONARY:
            continue
        var sp: Dictionary = raw_sp as Dictionary
        var sid: String = str(sp.get("intent", ""))
        if sid == "" or sid == last_id:
            continue
        if not intents.has(sid):
            continue
        var when: String = str(sp.get("when", ""))
        if condition_met(when, state):
            return make_intent(sid, enemy, state, 1, value_scale)
    var pattern: Array = enemy.get("pattern", []) as Array
    var n: int = pattern.size()
    if n <= 0:
        return {}
    var idx: int = int(state.get("enemy_pattern_index", -1))
    for _i in range(n):
        idx = (idx + 1) % n
        var iid: String = str(pattern[idx])
        if intents.has(iid):
            state["enemy_pattern_index"] = idx
            return make_intent(iid, enemy, state, 1, value_scale)
    return {}


## when：low_hp（自身 hp <= max_hp*0.45）、player_block（对方 block >= 8）、
## player_poisoned（对方 poison >= 3）、turn_3（round % 3 == 0）。
static func condition_met(when: String, state: Dictionary, enemy_side: int = 1) -> bool:
    var w: String = when.strip_edges().to_lower()
    var player: int = 1 - enemy_side
    match w:
        "low_hp", "hp_low":
            var hp_arr: Array = state.get("hp", [0, 0]) as Array
            var max_arr: Array = state.get("max_hp", [1, 1]) as Array
            var hp: int = int(hp_arr[enemy_side])
            var max_hp: int = int(max_arr[enemy_side])
            return float(hp) <= float(max_hp) * LOW_HP_RATIO
        "player_block", "player_has_block":
            var block_arr: Array = state.get("block", [0, 0]) as Array
            return int(block_arr[player]) >= PLAYER_BLOCK_MIN
        "player_poisoned", "poisoned":
            var sts: Array = state.get("statuses", []) as Array
            if player < 0 or player >= sts.size():
                return false
            var st: Dictionary = sts[player] as Dictionary
            return int(st.get("poison", 0)) >= PLAYER_POISON_MIN
        "turn_3", "turn3":
            return int(state.get("round", 0)) % 3 == 0
        _:
            return false


## 生成可存入 enemy_intent 的深拷贝快照（至少含 id/name/desc/icon/effects）。
## 力量/虚弱/易伤会改变攻击数值时，在 desc 末尾追加「（当前约 X 点）」。
## value_scale：周目伤害倍率（默认 1.0 = 旧行为）。只把意图里 attack / lose_hp 的 value 乘倍率后向上取整，
## block / status 等不缩放；缩放后的值直接写进快照，结算时不再二次缩放。
static func make_intent(intent_id: String, enemy: Dictionary, state: Dictionary, enemy_side: int = 1, value_scale: float = 1.0) -> Dictionary:
    var intents: Dictionary = enemy.get("intents", {}) as Dictionary
    if not intents.has(intent_id):
        return {}
    var raw: Dictionary = intents[intent_id] as Dictionary
    var effects: Array = (raw.get("effects", []) as Array).duplicate(true)
    var raw_attack_total: int = _base_attack_total({"effects": effects})
    var raw_lose_hp_total: int = _base_lose_hp_total(effects)
    if absf(value_scale - 1.0) > 0.000001:
        for raw_ef in effects:
            if typeof(raw_ef) != TYPE_DICTIONARY:
                continue
            var ef: Dictionary = raw_ef as Dictionary
            var etype: String = str(ef.get("type", ""))
            if etype == "attack" or etype == "lose_hp":
                ef["value"] = int(ceil(float(int(ef.get("value", 0))) * value_scale))
    var out: Dictionary = {
        "id": str(raw.get("id", intent_id)),
        "name": str(raw.get("name", intent_id)),
        "desc": str(raw.get("desc", "")),
        "icon": str(raw.get("icon", "")),
        "effects": effects,
    }
    if str(out["id"]) == "":
        out["id"] = intent_id
    var est: int = estimate_damage(out, state, enemy_side)
    var base_total: int = _base_attack_total(out)
    # est != raw_attack_total：周目倍率让攻击数值变化时也要把真实数值标出来。
    if est > 0 and (est != base_total or est != raw_attack_total):
        out["desc"] = str(out["desc"]) + "（当前约 %d 点）" % est
    if absf(value_scale - 1.0) > 0.000001 and raw_lose_hp_total > 0:
        var scaled_lose_hp: int = _base_lose_hp_total(effects)
        if scaled_lose_hp != raw_lose_hp_total:
            out["desc"] = str(out["desc"]) + "（当前约失去 %d 点气血）" % scaled_lose_hp
    out["damage_estimate"] = est
    return out


## 估算该意图当前对玩家造成的攻击总伤害（不含 cond；敌方意图数据无 cond）。
static func estimate_damage(intent: Dictionary, state: Dictionary, enemy_side: int = 1) -> int:
    var total: int = 0
    var effects: Array = intent.get("effects", []) as Array
    var own: Dictionary = _status(state, enemy_side)
    var foe: Dictionary = _status(state, 1 - enemy_side)
    for raw_e in effects:
        if typeof(raw_e) != TYPE_DICTIONARY:
            continue
        var e: Dictionary = raw_e as Dictionary
        if str(e.get("type", "")) != "attack":
            continue
        var x: int = int(e.get("value", 0)) + int(own.get("strength", 0))
        if int(own.get("weak", 0)) > 0:
            x = int(floor(float(x) * 0.75))
        if int(foe.get("vulnerable", 0)) > 0:
            x = int(floor(float(x) * 1.5))
        total += max(0, x)
    return total


static func _base_attack_total(intent: Dictionary) -> int:
    var total: int = 0
    for raw_e in intent.get("effects", []) as Array:
        if typeof(raw_e) == TYPE_DICTIONARY:
            var e: Dictionary = raw_e as Dictionary
            if str(e.get("type", "")) == "attack":
                total += int(e.get("value", 0))
    return total

static func _base_lose_hp_total(effects: Array) -> int:
    var total: int = 0
    for raw_e in effects:
        if typeof(raw_e) == TYPE_DICTIONARY:
            var e: Dictionary = raw_e as Dictionary
            if str(e.get("type", "")) == "lose_hp":
                total += int(e.get("value", 0))
    return total


static func _status(state: Dictionary, side: int) -> Dictionary:
    var arr: Array = state.get("statuses", []) as Array
    if side >= 0 and side < arr.size() and typeof(arr[side]) == TYPE_DICTIONARY:
        return arr[side] as Dictionary
    return {}
