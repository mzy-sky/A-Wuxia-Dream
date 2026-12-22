extends Node

## 全局存档、背包、经脉、丹道进度与设置。
signal state_changed

const SAVE_VERSION := 2
const DEFAULT_SAVE_PATH := "user://wuxia_save.json"
const ALCHEMY_LEVELS := [
    {"name": "初窥门径", "min": 0, "bonus": 0.0},
    {"name": "小有所成", "min": 36, "bonus": 0.04},
    {"name": "得心应手", "min": 90, "bonus": 0.08},
    {"name": "炉火纯青", "min": 160, "bonus": 0.12}
]
const BONUS_KEYS := ["max_hp", "start_block", "start_regen", "attack_bonus", "first_attack_bonus", "start_strength", "pill_heal", "enemy_start_poison", "draw_bonus"]

var save_path: String = DEFAULT_SAVE_PATH
var data: Dictionary = {}
var disk_loaded: bool = false
var loot_rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _debug_local_time: Dictionary = {}

func _ready() -> void:
    var env_path := OS.get_environment("WUXIA_SAVE_PATH")
    if env_path != "":
        save_path = env_path
    loot_rng.randomize()
    load_from_disk()

func _default_settings() -> Dictionary:
    return {"music": 0.65, "sfx": 0.8, "fullscreen": false, "screen_shake": true}

const STAT_KEYS := ["battles", "wins", "cards_played", "pills_brewed", "crafted", "secret_runs", "shop_trades", "events_seen", "cycle_clears"]

func _default_stats() -> Dictionary:
    var s: Dictionary = {}
    for k in STAT_KEYS:
        s[k] = 0
    return s

func _default_data() -> Dictionary:
    return {
        "version": SAVE_VERSION,
        "player_name": GameData.STARTING_PLAYER_NAME,
        "hero_id": "",
        "deck": [],
        "xp": 0,
        "unlocked_nodes": [],
        "ingredients": {},
        "pills": [],
        "next_pill_seq": 1,
        "defeated": [],
        "alchemy": {"discovered": [], "brewed": 0, "xp": 0},
        "stats": _default_stats(),
        "settings": _default_settings(),
        "tutorial_seen": false,
        "ending_seen": false,
        "created_at": "",
        "coins": ExpansionData.STARTING_COINS,
        "fate": ExpansionData.STARTING_FATE,
        "minerals": ExpansionData.STARTING_MINERALS.duplicate(true),
        "equipment": [],
        "equipped": {"weapon": "", "armor": "", "accessory": ""},
        "next_equipment_seq": 1,
        "tools": [],
        "cosmetics": [],
        "equipped_cosmetics": {"title": "", "frame": "", "cloak": ""},
        "decor": [],
        "treasures": [],
        "cycle": 1,
        "cycle_defeated": [],
        "secret_attempts": {},
        "secret_run": {},
        "event_flags": {}
    }

func _merge_dict(base: Dictionary, src: Dictionary) -> Dictionary:
    var out: Dictionary = base.duplicate(true)
    for k in src:
        out[k] = src[k]
    return out

func _clean_id_list(src, valid: Dictionary) -> Array:
    var out: Array = []
    if src is Array:
        for v in src:
            var s := str(v)
            if valid.has(s) and not out.has(s): out.append(s)
    return out

func _normalize(raw: Dictionary) -> Dictionary:
    var out: Dictionary = _default_data()
    for k in raw:
        if out.has(k):
            out[k] = raw[k]
    out["settings"] = _merge_dict(_default_settings(), raw.get("settings", {}) if raw.get("settings", {}) is Dictionary else {})
    out["alchemy"] = _merge_dict({"discovered": [], "brewed": 0, "xp": 0}, raw.get("alchemy", {}) if raw.get("alchemy", {}) is Dictionary else {})
    out["stats"] = _merge_dict(_default_stats(), raw.get("stats", {}) if raw.get("stats", {}) is Dictionary else {})
    out["xp"] = int(out.get("xp", 0))
    out["next_pill_seq"] = int(out.get("next_pill_seq", 1))
    out["alchemy"]["brewed"] = int(out["alchemy"].get("brewed", 0))
    out["alchemy"]["xp"] = int(out["alchemy"].get("xp", 0))
    for k in out["stats"]:
        out["stats"][k] = int(out["stats"][k])
    out["tutorial_seen"] = bool(out.get("tutorial_seen", false))
    out["ending_seen"] = bool(out.get("ending_seen", false))
    if not out.get("deck", []) is Array: out["deck"] = []
    if not out.get("unlocked_nodes", []) is Array: out["unlocked_nodes"] = []
    if not out.get("defeated", []) is Array: out["defeated"] = []
    if not out.get("pills", []) is Array: out["pills"] = []
    if not out.get("ingredients", {}) is Dictionary: out["ingredients"] = {}
    if not out["alchemy"].get("discovered", []) is Array: out["alchemy"]["discovered"] = []
    var clean_ing: Dictionary = {}
    for k in out["ingredients"]:
        var n := int(out["ingredients"][k])
        if n > 0: clean_ing[str(k)] = n
    out["ingredients"] = clean_ing
    var clean_pills: Array = []
    for p in out["pills"]:
        if p is Dictionary and GameData.PILLS.has(str(p.get("id", ""))):
            clean_pills.append({"uid": str(p.get("uid", "p0")), "id": str(p.get("id", "")), "quality": clampi(int(p.get("quality", 0)), 0, 3)})
    out["pills"] = clean_pills
    out["xp"] = maxi(0, out["xp"])

    # ---- v1.1 扩展字段归一化（旧存档平滑升级）----
    out["version"] = SAVE_VERSION
    out["coins"] = maxi(0, int(out.get("coins", ExpansionData.STARTING_COINS)))
    out["fate"] = maxi(0, int(out.get("fate", ExpansionData.STARTING_FATE)))
    out["cycle"] = maxi(1, int(out.get("cycle", 1)))
    if not out.get("cycle_defeated", []) is Array: out["cycle_defeated"] = []
    var clean_cd: Array = []
    for eid in out["cycle_defeated"]:
        if GameData.ENEMY_ORDER.has(str(eid)) and not clean_cd.has(str(eid)): clean_cd.append(str(eid))
    out["cycle_defeated"] = clean_cd
    if not raw.has("cycle_defeated") and (out["defeated"] as Array).size() >= 6:
        out["cycle_defeated"] = (out["defeated"] as Array).duplicate()
    if not out.get("minerals", {}) is Dictionary: out["minerals"] = {}
    var clean_min: Dictionary = {}
    for mk in out["minerals"]:
        if ExpansionData.MINERALS.has(str(mk)):
            var mn := int(out["minerals"][mk])
            if mn > 0: clean_min[str(mk)] = mn
    out["minerals"] = clean_min
    if not out.get("equipment", []) is Array: out["equipment"] = []
    var clean_eq: Array = []
    var seen_uids: Dictionary = {}
    for re in out["equipment"]:
        if re is Dictionary and ExpansionData.EQUIPMENT.has(str(re.get("id", ""))):
            var eid2 := str(re.get("id", ""))
            var uid2 := str(re.get("uid", ""))
            if uid2 == "" or seen_uids.has(uid2): uid2 = "eq_%06d" % (clean_eq.size() + 1)
            seen_uids[uid2] = true
            clean_eq.append({"uid": uid2, "id": eid2, "quality": clampi(int(re.get("quality", 0)), 0, 3)})
    out["equipment"] = clean_eq
    var max_seq := maxi(1, int(out.get("next_equipment_seq", 1)))
    for e in clean_eq:
        var u := str(e.get("uid", ""))
        if u.begins_with("eq_"):
            max_seq = maxi(max_seq, int(u.substr(3)) + 1)
    out["next_equipment_seq"] = max_seq
    if not out.get("equipped", {}) is Dictionary: out["equipped"] = {"weapon": "", "armor": "", "accessory": ""}
    var clean_equipped: Dictionary = {"weapon": "", "armor": "", "accessory": ""}
    var uph: Dictionary = out["equipped"]
    for slot in ExpansionData.SLOT_ORDER:
        var want_uid := str(uph.get(slot, ""))
        for e in clean_eq:
            if str(e.get("uid", "")) == want_uid and str((ExpansionData.EQUIPMENT[str(e.get("id", ""))] as Dictionary).get("slot", "")) == slot:
                clean_equipped[slot] = want_uid
    out["equipped"] = clean_equipped
    out["tools"] = _clean_id_list(out.get("tools", []), ExpansionData.TOOLS)
    out["cosmetics"] = _clean_id_list(out.get("cosmetics", []), ExpansionData.COSMETICS)
    out["decor"] = _clean_id_list(out.get("decor", []), ExpansionData.DECOR)
    out["treasures"] = _clean_id_list(out.get("treasures", []), ExpansionData.TREASURES)
    if not out.get("equipped_cosmetics", {}) is Dictionary: out["equipped_cosmetics"] = {"title": "", "frame": "", "cloak": ""}
    var ec: Dictionary = out["equipped_cosmetics"]
    for cslot in ["title", "frame", "cloak"]:
        var cid := str(ec.get(cslot, ""))
        if not out["cosmetics"].has(cid):
            ec[cslot] = ""
    out["equipped_cosmetics"] = ec
    if not out.get("secret_attempts", {}) is Dictionary: out["secret_attempts"] = {}
    var sa: Dictionary = {}
    for sk in out["secret_attempts"]:
        if ExpansionData.get_trial(str(sk)).size() > 0: sa[str(sk)] = str(out["secret_attempts"][sk])
    out["secret_attempts"] = sa
    if not out.get("secret_run", {}) is Dictionary: out["secret_run"] = {}
    if not out.get("event_flags", {}) is Dictionary: out["event_flags"] = {}
    return out

func load_from_disk() -> void:
    data = _default_data()
    disk_loaded = false
    if not FileAccess.file_exists(save_path):
        return
    var f := FileAccess.open(save_path, FileAccess.READ)
    if f == null:
        return
    var text := f.get_as_text()
    f.close()
    var parsed = JSON.parse_string(text)
    if parsed is Dictionary:
        var raw: Dictionary = parsed
        raw = _normalize(raw)
        data = raw
        disk_loaded = true

func save_game() -> bool:
    var dir := save_path.get_base_dir()
    if dir != "" and not DirAccess.dir_exists_absolute(dir):
        DirAccess.make_dir_recursive_absolute(dir)
    var f := FileAccess.open(save_path, FileAccess.WRITE)
    if f == null:
        push_warning("无法写入存档: %s" % save_path)
        return false
    f.store_string(JSON.stringify(data, "\t"))
    f.close()
    disk_loaded = true
    return true

func has_profile() -> bool:
    return str(data.get("hero_id", "")) != "" and GameData.HEROES.has(str(data.get("hero_id", "")))

func has_save() -> bool:
    return has_profile()

func new_game(hero_id: String, player_name: String = "") -> bool:
    if not GameData.HEROES.has(hero_id):
        return false
    var hide_tutorial := bool(data.get("tutorial_seen", false))
    var old_settings := get_settings()
    data = _default_data()
    data["settings"] = old_settings
    data["tutorial_seen"] = hide_tutorial
    data["hero_id"] = hero_id
    data["player_name"] = clean_name(player_name)
    data["deck"] = GameData.hero_start_deck(hero_id)
    data["ingredients"] = GameData.STARTING_INGREDIENTS.duplicate(true)
    data["xp"] = GameData.STARTING_XP
    data["next_pill_seq"] = 1
    data["created_at"] = Time.get_datetime_string_from_system()
    save_game()
    state_changed.emit()
    return true

func clean_name(player_name: String) -> String:
    var s := player_name.strip_edges()
    if s == "":
        s = GameData.STARTING_PLAYER_NAME
    if s.length() > 12:
        s = s.substr(0, 12)
    return s

func get_player_name() -> String:
    return str(data.get("player_name", GameData.STARTING_PLAYER_NAME))

func set_player_name(player_name: String) -> void:
    data["player_name"] = clean_name(player_name)
    save_game()
    state_changed.emit()

func get_hero_id() -> String:
    return str(data.get("hero_id", ""))

func get_hero() -> Dictionary:
    return GameData.get_hero(get_hero_id())

func get_xp() -> int:
    return int(data.get("xp", 0))

func add_xp(amount: int) -> void:
    data["xp"] = maxi(0, get_xp() + amount)
    save_game()
    state_changed.emit()

func spend_xp(amount: int) -> bool:
    if amount < 0 or get_xp() < amount:
        return false
    data["xp"] = get_xp() - amount
    return true

# ---------- 经脉 / 闭关 ----------
func get_unlocked_nodes() -> Array:
    return (data.get("unlocked_nodes", []) as Array).duplicate()

func is_node_unlocked(node_id: String) -> bool:
    return (data.get("unlocked_nodes", []) as Array).has(node_id)

func is_node_available(node_id: String) -> bool:
    var n: Dictionary = GameData.get_node(node_id)
    if n.is_empty() or is_node_unlocked(node_id):
        return false
    var req := str(n.get("requires", ""))
    return req == "" or is_node_unlocked(req)

func get_node_status(node_id: String) -> String:
    if is_node_unlocked(node_id):
        return "unlocked"
    if is_node_available(node_id):
        return "available"
    return "locked"

func unlock_node(node_id: String) -> Dictionary:
    var n: Dictionary = GameData.get_node(node_id)
    if n.is_empty():
        return {"ok": false, "reason": "穴窍不存在"}
    if is_node_unlocked(node_id):
        return {"ok": false, "reason": "此穴窍已打通"}
    if not is_node_available(node_id):
        return {"ok": false, "reason": "需先打通前一穴窍"}
    var cost := int(n.get("cost", 0))
    if get_xp() < cost:
        return {"ok": false, "reason": "修为不足，还差 %d" % (cost - get_xp())}
    data["xp"] = get_xp() - cost
    (data["unlocked_nodes"] as Array).append(node_id)
    save_game()
    state_changed.emit()
    return {"ok": true, "reason": "", "node_id": node_id}

func get_unlocked_count() -> int:
    return (data.get("unlocked_nodes", []) as Array).size()

func get_realm() -> Dictionary:
    return ExpansionData.get_cultivation_info(get_fate())

func get_realm_progress() -> Dictionary:
    var info: Dictionary = ExpansionData.get_cultivation_info(get_fate())
    var out: Dictionary = info.duplicate(true)
    out["realm"] = info
    out["unlocked"] = get_unlocked_count()
    out["next_min"] = int(info.get("next_at", -1))
    return out

## v2.0.0：联机 loadout 快照 —— 含修炼等级、全部战斗加成（穴窍/装备/灵宝/修炼等级）与丹囊。
func get_lan_loadout() -> Dictionary:
    var info: Dictionary = get_cultivation_info()
    return {
        "level": int(info.get("level", get_cultivation_level())),
        "bonuses": get_battle_bonuses(),
        "pills": get_pills(),
    }


func get_battle_bonuses() -> Dictionary:
    var out: Dictionary = {}
    for k in BONUS_KEYS:
        out[k] = 0
    for nid in get_unlocked_nodes():
        var n: Dictionary = GameData.get_node(str(nid))
        var eff: Dictionary = n.get("effects", {})
        for k in eff:
            out[k] = int(out.get(k, 0)) + int(eff[k])
    # 已装备的装备（质量缩放）
    for slot in ExpansionData.SLOT_ORDER:
        var uid := str(get_equipped().get(slot, ""))
        if uid == "":
            continue
        var entry := _find_equipment_by_uid(uid)
        if entry.is_empty():
            continue
        var eb: Dictionary = ExpansionData.equipment_bonuses(str(entry.get("id", "")), int(entry.get("quality", 0)))
        for k in eb:
            out[k] = int(out.get(k, 0)) + int(eb[k])
    # 已拥有的灵宝
    var tb: Dictionary = get_treasure_bonuses()
    for k in tb:
        out[k] = int(out.get(k, 0)) + int(tb[k])
    # 修炼等级加成（每级 +2 气血；Lv5 起 +1 开局护盾；Lv8 起 +1 开局力量）
    var lv := get_cultivation_level()
    out["max_hp"] = int(out.get("max_hp", 0)) + maxi(0, lv - 1) * 2
    if lv >= 5:
        out["start_block"] = int(out.get("start_block", 0)) + 1
    if lv >= 8:
        out["start_strength"] = int(out.get("start_strength", 0)) + 1
    return out

# ---------- 牌组 ----------
func get_deck() -> Array:
    return (data.get("deck", []) as Array).duplicate()

func get_deck_counts() -> Dictionary:
    var out: Dictionary = {}
    for cid in data.get("deck", []):
        out[cid] = int(out.get(cid, 0)) + 1
    return out

func get_deck_size() -> int:
    return (data.get("deck", []) as Array).size()

func claim_card_reward(card_id: String) -> bool:
    if not GameData.CARDS.has(card_id):
        return false
    (data["deck"] as Array).append(card_id)
    save_game()
    state_changed.emit()
    return true

# ---------- 药材 / 丹药 / 丹道 ----------
func get_ingredients() -> Dictionary:
    return (data.get("ingredients", {}) as Dictionary).duplicate(true)

func get_ingredient_count(id: String) -> int:
    return int((data.get("ingredients", {}) as Dictionary).get(id, 0))

func add_ingredient(id: String, amount: int) -> void:
    if not GameData.INGREDIENTS.has(id) or amount <= 0:
        return
    var ing: Dictionary = data.get("ingredients", {})
    ing[id] = int(ing.get(id, 0)) + amount
    data["ingredients"] = ing
    save_game()
    state_changed.emit()

func add_ingredients(drops: Dictionary) -> void:
    var ing: Dictionary = data.get("ingredients", {})
    for k in drops:
        if GameData.INGREDIENTS.has(str(k)):
            ing[str(k)] = int(ing.get(str(k), 0)) + int(drops[k])
    data["ingredients"] = ing
    save_game()
    state_changed.emit()

func can_afford_ingredients(ids: Array) -> bool:
    var need: Dictionary = {}
    for iid in ids:
        need[iid] = int(need.get(iid, 0)) + 1
    for k in need:
        if get_ingredient_count(str(k)) < int(need[k]):
            return false
    return true

func spend_ingredients(ids: Array) -> bool:
    if not can_afford_ingredients(ids):
        return false
    var ing: Dictionary = data.get("ingredients", {})
    for iid in ids:
        var key := str(iid)
        ing[key] = int(ing.get(key, 0)) - 1
        if int(ing[key]) <= 0:
            ing.erase(key)
    data["ingredients"] = ing
    save_game()
    state_changed.emit()
    return true

func get_pills() -> Array:
    return (data.get("pills", []) as Array).duplicate(true)

func get_pill_count() -> int:
    return (data.get("pills", []) as Array).size()

func add_pill(pill_id: String, quality: int = 0) -> Dictionary:
    if not GameData.PILLS.has(pill_id):
        return {}
    var seq := int(data.get("next_pill_seq", 1))
    data["next_pill_seq"] = seq + 1
    var entry := {"uid": "p%06d" % seq, "id": pill_id, "quality": clampi(quality, 0, 3)}
    (data["pills"] as Array).append(entry)
    save_game()
    state_changed.emit()
    return entry.duplicate(true)

func consume_pill(uid: String) -> bool:
    var arr: Array = data.get("pills", [])
    for i in range(arr.size()):
        if str(arr[i].get("uid", "")) == uid:
            arr.remove_at(i)
            data["pills"] = arr
            save_game()
            state_changed.emit()
            return true
    return false

func get_alchemy() -> Dictionary:
    return (data.get("alchemy", {}) as Dictionary).duplicate(true)

func get_alchemy_info() -> Dictionary:
    var a: Dictionary = data.get("alchemy", {})
    var xp := int(a.get("xp", 0))
    var idx := 0
    for i in range(ALCHEMY_LEVELS.size()):
        if xp >= int(ALCHEMY_LEVELS[i]["min"]):
            idx = i
    var nxt := -1
    if idx + 1 < ALCHEMY_LEVELS.size():
        nxt = int(ALCHEMY_LEVELS[idx + 1]["min"])
    return {"name": ALCHEMY_LEVELS[idx]["name"], "level": idx + 1, "bonus": float(ALCHEMY_LEVELS[idx]["bonus"]), "xp": xp, "next_at": nxt}

func record_brew(recipe_id: String, quality: int, success: bool) -> void:
    var a: Dictionary = data.get("alchemy", {"discovered": [], "brewed": 0, "xp": 0})
    var fate_gain := 0
    if success:
        a["brewed"] = int(a.get("brewed", 0)) + 1
        if not (a.get("discovered", []) as Array).has(recipe_id):
            (a["discovered"] as Array).append(recipe_id)
        a["xp"] = int(a.get("xp", 0)) + 5 + quality * 2
        data["stats"]["pills_brewed"] = int(data["stats"].get("pills_brewed", 0)) + 1
        fate_gain = 2 + clampi(quality, 0, 3) + (1 if has_tool("tool_grind") else 0)
        data["fate"] = get_fate() + fate_gain
        data["stats"]["alchemy_fate"] = int(data["stats"].get("alchemy_fate", 0)) + fate_gain
    else:
        a["xp"] = int(a.get("xp", 0)) + 1
    data["alchemy"] = a
    save_game()
    state_changed.emit()

# ---------- 悬赏 / 战绩 ----------
func get_defeated() -> Array:
    return (data.get("defeated", []) as Array).duplicate()

func is_enemy_defeated(enemy_id: String) -> bool:
    return (data.get("defeated", []) as Array).has(enemy_id)

func is_enemy_unlocked(enemy_id: String) -> bool:
    var idx := GameData.ENEMY_ORDER.find(enemy_id)
    if idx < 0:
        return false
    if idx == 0:
        return true
    return is_enemy_defeated(str(GameData.ENEMY_ORDER[idx - 1]))

func claim_victory(enemy_id: String) -> Dictionary:
    var enemy: Dictionary = GameData.get_enemy(enemy_id)
    if enemy.is_empty():
        return {}
    var first := not is_enemy_defeated(enemy_id)
    if first:
        (data["defeated"] as Array).append(enemy_id)
    var st: Dictionary = data["stats"]
    st["battles"] = int(st.get("battles", 0)) + 1
    st["wins"] = int(st.get("wins", 0)) + 1
    data["stats"] = st
    var cycle := get_cycle()
    var rm := ExpansionData.cycle_reward_mult(cycle)
    var rw: Dictionary = enemy.get("rewards", {})
    var base_xp: int = int(rw.get("xp_first", 0)) if first else int(rw.get("xp_repeat", 0))
    var xp: int = int(round(float(base_xp) * rm))
    data["xp"] = get_xp() + xp
    var drops: Dictionary = {}
    for k in rw.get("ingredients", {}):
        drops[str(k)] = int(drops.get(str(k), 0)) + int(rw["ingredients"][k])
    var extra: Dictionary = {}
    if first:
        for k in rw.get("first_extra", {}):
            extra[str(k)] = int(extra.get(str(k), 0)) + int(rw["first_extra"][k])
            drops[str(k)] = int(drops.get(str(k), 0)) + int(rw["first_extra"][k])
    var ing: Dictionary = data.get("ingredients", {})
    for k in drops:
        ing[k] = int(ing.get(k, 0)) + int(drops[k])
    data["ingredients"] = ing
    # v1.1：周目奖励——机缘、银两、矿物、随机装备；并将敌人计入本周目已破
    var fate_gain: int = int(round(float(3 + (2 if first else 0)) * rm))
    data["fate"] = get_fate() + fate_gain
    var order: int = int(enemy.get("order", 1))
    var coins_gain: int = int(round(float(14 + order * 3 + (8 if first else 0)) * rm))
    data["coins"] = get_coins() + coins_gain
    var mineral_gain: Dictionary = _battle_mineral_drop(enemy_id, cycle)
    var min_map: Dictionary = data.get("minerals", {})
    for mk in mineral_gain:
        min_map[str(mk)] = int(min_map.get(str(mk), 0)) + int(mineral_gain[mk])
    data["minerals"] = min_map
    var cd: Array = data.get("cycle_defeated", [])
    if not cd.has(enemy_id):
        cd.append(enemy_id)
    data["cycle_defeated"] = cd
    var eq_entry: Dictionary = {}
    if loot_rng.randf() < ExpansionData.cycle_eq_chance(cycle):
        var tier: int = clampi(int((order - 1) / 2), 0, 2)
        eq_entry = grant_random_equipment(ExpansionData.equipment_pool_for_tier(tier), tier + 1, 0)
    save_game()
    state_changed.emit()
    return {
        "enemy_id": enemy_id, "first_clear": first, "xp": xp, "ingredients": drops,
        "first_extra": extra, "is_final_first": first and enemy_id == "e6",
        "total_ingredients": ing.duplicate(true),
        "cycle": cycle, "fate_gain": fate_gain, "coins_gain": coins_gain,
        "minerals_gain": mineral_gain, "equipment": eq_entry,
        "can_advance_cycle": can_advance_cycle()
    }

func record_defeat(enemy_id: String) -> void:
    var st: Dictionary = data["stats"]
    st["battles"] = int(st.get("battles", 0)) + 1
    data["stats"] = st
    save_game()
    state_changed.emit()

func get_stats() -> Dictionary:
    return (data.get("stats", {}) as Dictionary).duplicate(true)

func has_seen_ending() -> bool:
    return bool(data.get("ending_seen", false))

func mark_ending_seen() -> void:
    data["ending_seen"] = true
    save_game()
    state_changed.emit()

func has_seen_tutorial() -> bool:
    return bool(data.get("tutorial_seen", false))

func mark_tutorial_seen() -> void:
    data["tutorial_seen"] = true
    save_game()
    state_changed.emit()

# ---------- 设置 ----------
func get_settings() -> Dictionary:
    return (data.get("settings", _default_settings()) as Dictionary).duplicate(true)

func get_setting(key: String, fallback = null):
    var s: Dictionary = data.get("settings", {})
    return s.get(key, fallback)

func set_setting(key: String, value) -> void:
    var s: Dictionary = data.get("settings", _default_settings())
    s[key] = value
    data["settings"] = s
    save_game()
    state_changed.emit()

func apply_display_settings() -> void:
    if DisplayServer.get_name() == "headless":
        return
    var want_full := bool(get_setting("fullscreen", false))
    var mode := DisplayServer.window_get_mode()
    if want_full and mode != DisplayServer.WINDOW_MODE_FULLSCREEN:
        DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
    elif not want_full and mode == DisplayServer.WINDOW_MODE_FULLSCREEN:
        DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
        get_window().size = Vector2i(1280, 720)

func get_save_summary() -> Dictionary:
    if not has_profile():
        return {}
    var h := get_hero()
    var realm := get_realm()
    return {
        "player_name": get_player_name(), "hero_name": str(h.get("name", "")), "hero_title": str(h.get("title", "")),
        "realm": str(realm.get("name", "凡尘")), "defeated": get_defeated().size(), "xp": get_xp()
    }

# ============================================================
# v1.1 江湖万象：机缘、经济、装备、商肆、周目、秘境
# ============================================================

func set_loot_seed(seed_value: int) -> void:
    loot_rng.seed = seed_value

func get_fate() -> int:
    return int(data.get("fate", 0))

func add_fate(amount: int) -> int:
    if amount == 0:
        return get_fate()
    data["fate"] = maxi(0, get_fate() + amount)
    save_game()
    state_changed.emit()
    return get_fate()

func lose_fate(amount: int) -> int:
    if amount <= 0:
        return 0
    var old := get_fate()
    data["fate"] = maxi(0, old - amount)
    var lost := old - get_fate()
    save_game()
    state_changed.emit()
    return lost

func get_cultivation_info() -> Dictionary:
    return ExpansionData.get_cultivation_info(get_fate())

func get_cultivation_level() -> int:
    return ExpansionData.get_cultivation_level(get_fate())

func get_coins() -> int:
    return int(data.get("coins", 0))

func add_coins(amount: int) -> void:
    if amount == 0:
        return
    data["coins"] = maxi(0, get_coins() + amount)
    save_game()
    state_changed.emit()

func spend_coins(amount: int) -> bool:
    if amount < 0 or get_coins() < amount:
        return false
    data["coins"] = get_coins() - amount
    return true

func get_minerals() -> Dictionary:
    return (data.get("minerals", {}) as Dictionary).duplicate(true)

func get_mineral_count(id: String) -> int:
    return int((data.get("minerals", {}) as Dictionary).get(id, 0))

func add_mineral(id: String, amount: int) -> void:
    if not ExpansionData.MINERALS.has(id) or amount <= 0:
        return
    var m: Dictionary = data.get("minerals", {})
    m[id] = int(m.get(id, 0)) + amount
    data["minerals"] = m
    save_game()
    state_changed.emit()

func add_minerals(drops: Dictionary) -> void:
    var m: Dictionary = data.get("minerals", {})
    var changed := false
    for k in drops:
        if ExpansionData.MINERALS.has(str(k)) and int(drops[k]) > 0:
            m[str(k)] = int(m.get(str(k), 0)) + int(drops[k])
            changed = true
    if not changed:
        return
    data["minerals"] = m
    save_game()
    state_changed.emit()

func has_minerals(cost: Dictionary) -> bool:
    for k in cost:
        if get_mineral_count(str(k)) < int(cost[k]):
            return false
    return true

func spend_minerals(cost: Dictionary) -> bool:
    if not has_minerals(cost):
        return false
    var m: Dictionary = data.get("minerals", {})
    for k in cost:
        var key := str(k)
        m[key] = int(m.get(key, 0)) - int(cost[k])
        if int(m[key]) <= 0:
            m.erase(key)
    data["minerals"] = m
    save_game()
    state_changed.emit()
    return true

func _find_equipment_by_uid(uid: String) -> Dictionary:
    for e in (data.get("equipment", []) as Array):
        if typeof(e) == TYPE_DICTIONARY and str(e.get("uid", "")) == uid:
            return e as Dictionary
    return {}

func _append_equipment_raw(eid: String, quality: int) -> Dictionary:
    var seq := int(data.get("next_equipment_seq", 1))
    data["next_equipment_seq"] = seq + 1
    var entry := {"uid": "eq_%06d" % seq, "id": eid, "quality": clampi(quality, 0, 3)}
    (data["equipment"] as Array).append(entry)
    return entry

func _roll_equipment_quality(cap: int = 3, boost: float = 0.0) -> int:
    var r := loot_rng.randf()
    var q := 0
    if r < 0.02 + boost * 0.4:
        q = 3
    elif r < 0.14 + boost:
        q = 2
    elif r < 0.48 + boost:
        q = 1
    return mini(q, clampi(cap, 0, 3))

func grant_random_equipment(pool: Array = [], quality_cap: int = 3, quality_boost: float = 0.0) -> Dictionary:
    var ids: Array = []
    for id in pool:
        if ExpansionData.EQUIPMENT.has(str(id)):
            ids.append(str(id))
    if ids.is_empty():
        ids = ExpansionData.EQUIPMENT_ORDER.duplicate()
    if ids.is_empty():
        return {}
    var pick := str(ids[loot_rng.randi_range(0, ids.size() - 1)])
    var q := _roll_equipment_quality(quality_cap, quality_boost)
    var entry := _append_equipment_raw(pick, q)
    save_game()
    state_changed.emit()
    return entry.duplicate(true)

func _battle_mineral_drop(enemy_id: String, cycle: int) -> Dictionary:
    var order := int(GameData.get_enemy(enemy_id).get("order", 1))
    var pool: Array = ["tiemeng"]
    if order >= 5:
        pool = ["xuantie", "hanyin", "tiemeng"]
    elif order >= 3:
        pool = ["chitong", "xuantie", "tiemeng"]
    elif order >= 2:
        pool = ["chitong", "tiemeng"]
    var out: Dictionary = {}
    var n := 1
    if cycle >= 2 and loot_rng.randf() < 0.5:
        n = 2
    for _i in range(n):
        var pick := str(pool[loot_rng.randi_range(0, pool.size() - 1)])
        out[pick] = int(out.get(pick, 0)) + 1
    return out

func add_loot(loot: Dictionary) -> Dictionary:
    var summary := {"ingredients": {}, "minerals": {}, "fate": 0, "coins": 0, "treasures": [], "equipment": []}
    var ing_v: Variant = loot.get("ingredients", null)
    if ing_v is Dictionary:
        add_ingredients(ing_v as Dictionary)
        summary["ingredients"] = (ing_v as Dictionary).duplicate(true)
    var min_v: Variant = loot.get("minerals", null)
    if min_v is Dictionary:
        add_minerals(min_v as Dictionary)
        summary["minerals"] = (min_v as Dictionary).duplicate(true)
    if int(loot.get("fate", 0)) != 0:
        data["fate"] = maxi(0, get_fate() + int(loot["fate"]))
        summary["fate"] = int(loot["fate"])
    if int(loot.get("coins", 0)) != 0:
        data["coins"] = maxi(0, get_coins() + int(loot["coins"]))
        summary["coins"] = int(loot["coins"])
    var ts: Variant = loot.get("treasures", [])
    if ts is Array:
        for tid in ts:
            if add_treasure(str(tid)):
                (summary["treasures"] as Array).append(str(tid))
    var eqs: Variant = loot.get("equipment", [])
    if eqs is Array:
        for raw in eqs:
            if raw is Dictionary:
                var eid := str(raw.get("id", ""))
                if ExpansionData.EQUIPMENT.has(eid):
                    var entry := _append_equipment_raw(eid, clampi(int(raw.get("quality", 0)), 0, 3))
                    (summary["equipment"] as Array).append(entry.duplicate(true))
            elif typeof(raw) == TYPE_STRING and ExpansionData.EQUIPMENT.has(str(raw)):
                var entry2 := _append_equipment_raw(str(raw), 0)
                (summary["equipment"] as Array).append(entry2.duplicate(true))
    var re: Variant = loot.get("random_equipment", null)
    if re is Dictionary and int(re.get("count", 0)) > 0:
        for _i in range(int(re.get("count", 1))):
            var ent := grant_random_equipment(re.get("pool", []), int(re.get("quality_cap", 3)), float(re.get("quality_boost", 0.0)))
            if not ent.is_empty():
                (summary["equipment"] as Array).append(ent.duplicate(true))
    save_game()
    state_changed.emit()
    return summary

func get_equipment() -> Array:
    return (data.get("equipment", []) as Array).duplicate(true)

func get_equipped() -> Dictionary:
    return (data.get("equipped", {}) as Dictionary).duplicate(true)

func get_equipped_uid(slot: String) -> String:
    return str((data.get("equipped", {}) as Dictionary).get(slot, ""))

func get_equipment_bonuses() -> Dictionary:
    var out: Dictionary = {}
    for slot in ExpansionData.SLOT_ORDER:
        var uid := get_equipped_uid(slot)
        if uid == "":
            continue
        var entry := _find_equipment_by_uid(uid)
        if entry.is_empty():
            continue
        var eb := ExpansionData.equipment_bonuses(str(entry.get("id", "")), int(entry.get("quality", 0)))
        for k in eb:
            out[k] = int(out.get(k, 0)) + int(eb[k])
    return out

func craft_equipment(equip_id: String) -> Dictionary:
    var e: Dictionary = ExpansionData.get_equipment(equip_id)
    if e.is_empty():
        return {"ok": false, "error": "没有这张装备图纸", "entry": {}, "quality": -1, "fate_gain": 0, "line": ""}
    var rec: Dictionary = e.get("recipe", {})
    var mins: Dictionary = rec.get("minerals", {})
    var cost := int(rec.get("coins", 0))
    if not has_minerals(mins):
        return {"ok": false, "error": "矿物不足", "entry": {}, "quality": -1, "fate_gain": 0, "line": ""}
    if get_coins() < cost:
        return {"ok": false, "error": "银两不足（还差 %d）" % (cost - get_coins()), "entry": {}, "quality": -1, "fate_gain": 0, "line": ""}
    spend_minerals(mins)
    spend_coins(cost)
    var boost := 0.10 if has_tool("tool_hammer") else 0.0
    var q := _roll_equipment_quality(3, boost)
    var entry := _append_equipment_raw(equip_id, q)
    var fg := 3 + q * 2
    data["fate"] = get_fate() + fg
    data["stats"]["crafted"] = int(data["stats"].get("crafted", 0)) + 1
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "entry": entry.duplicate(true), "quality": q, "fate_gain": fg,
        "line": "打造出【%s】（%s），机缘 +%d" % [str(e.get("name", "")), str(GameData.QUALITY_NAMES[clampi(q, 0, 3)]), fg]}

func equip_equipment(uid: String) -> Dictionary:
    var entry := _find_equipment_by_uid(uid)
    if entry.is_empty():
        return {"ok": false, "error": "装备不存在"}
    var e: Dictionary = ExpansionData.get_equipment(str(entry.get("id", "")))
    if e.is_empty():
        return {"ok": false, "error": "装备数据异常"}
    var slot := str(e.get("slot", ""))
    var prev := get_equipped_uid(slot)
    var eq: Dictionary = data.get("equipped", {})
    eq[slot] = uid
    data["equipped"] = eq
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "slot": slot, "previous": prev, "name": str(e.get("name", ""))}

func unequip_slot(slot: String) -> Dictionary:
    if not ExpansionData.SLOT_ORDER.has(slot):
        return {"ok": false, "error": "未知装备栏"}
    var eq: Dictionary = data.get("equipped", {})
    if str(eq.get(slot, "")) == "":
        return {"ok": false, "error": "此处未装备"}
    eq[slot] = ""
    data["equipped"] = eq
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "slot": slot}

func get_tools() -> Array:
    return (data.get("tools", []) as Array).duplicate()

func has_tool(id: String) -> bool:
    return (data.get("tools", []) as Array).has(id)

func add_tool(id: String) -> bool:
    if not ExpansionData.TOOLS.has(id) or has_tool(id):
        return false
    (data["tools"] as Array).append(id)
    save_game()
    state_changed.emit()
    return true

func get_cosmetics() -> Array:
    return (data.get("cosmetics", []) as Array).duplicate()

func get_equipped_cosmetic(slot: String) -> String:
    return str((data.get("equipped_cosmetics", {}) as Dictionary).get(slot, ""))

func get_cosmetic_name(slot: String) -> String:
    var cid := get_equipped_cosmetic(slot)
    if cid == "":
        return ""
    return str(ExpansionData.get_cosmetic(cid).get("name", ""))

func equip_cosmetic(id: String) -> Dictionary:
    if not ExpansionData.COSMETICS.has(id) or not get_cosmetics().has(id):
        return {"ok": false, "error": "尚未拥有这件装扮"}
    var c: Dictionary = ExpansionData.get_cosmetic(id)
    var slot := str(c.get("slot", "title"))
    var ec: Dictionary = data.get("equipped_cosmetics", {"title": "", "frame": "", "cloak": ""})
    ec[slot] = id
    data["equipped_cosmetics"] = ec
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "slot": slot, "name": str(c.get("name", ""))}

func get_decor() -> Array:
    return (data.get("decor", []) as Array).duplicate()

func add_decor(id: String) -> bool:
    if not ExpansionData.DECOR.has(id) or (data.get("decor", []) as Array).has(id):
        return false
    (data["decor"] as Array).append(id)
    save_game()
    state_changed.emit()
    return true

func get_decor_names() -> Array:
    var out: Array = []
    for did in (data.get("decor", []) as Array):
        var d: Dictionary = ExpansionData.get_decor(str(did))
        if not d.is_empty():
            out.append(str(d.get("name", did)))
    return out

func get_treasures() -> Array:
    return (data.get("treasures", []) as Array).duplicate()

func has_treasure(id: String) -> bool:
    return (data.get("treasures", []) as Array).has(id)

func add_treasure(id: String) -> bool:
    if not ExpansionData.TREASURES.has(id) or has_treasure(id):
        return false
    (data["treasures"] as Array).append(id)
    save_game()
    state_changed.emit()
    return true

func get_treasure_bonuses() -> Dictionary:
    var out: Dictionary = {}
    for tid in (data.get("treasures", []) as Array):
        var t: Dictionary = ExpansionData.get_treasure(str(tid))
        var eff: Dictionary = t.get("effects", {})
        for k in eff:
            out[k] = int(out.get(k, 0)) + int(eff[k])
    return out

func get_shop_price(sku: String) -> int:
    var item: Dictionary = ExpansionData.shop_item(sku)
    if item.is_empty():
        return 0
    var price := int(item.get("price", 0))
    if has_tool("tool_ledger"):
        price = maxi(1, int(floor(float(price) * 0.9)))
    return price

func get_sell_price(kind: String, id: String, quality: int = 0) -> int:
    var price := ExpansionData.sell_price(kind, id, quality)
    if has_tool("tool_ledger") and price > 0:
        price = maxi(1, int(ceil(float(price) * 1.1)))
    return price

func _owns_shop_item(item: Dictionary) -> bool:
    var kind := str(item.get("kind", ""))
    var ref := str(item.get("ref", ""))
    match kind:
        "tool":
            return has_tool(ref)
        "cosmetic":
            return get_cosmetics().has(ref)
        "decor":
            return get_decor().has(ref)
        _:
            return false

func buy_shop_item(sku: String) -> Dictionary:
    var item: Dictionary = ExpansionData.shop_item(sku)
    if item.is_empty():
        return {"ok": false, "error": "没有这件商品", "item": {}, "message": "", "fate_gain": 0}
    if bool(item.get("once", false)) and _owns_shop_item(item):
        return {"ok": false, "error": "已经拥有了", "item": item, "message": "", "fate_gain": 0}
    var price := get_shop_price(sku)
    if get_coins() < price:
        return {"ok": false, "error": "银两不足（还差 %d）" % (price - get_coins()), "item": item, "message": "", "fate_gain": 0}
    spend_coins(price)
    var kind := str(item.get("kind", ""))
    var ref := str(item.get("ref", ""))
    var entry: Dictionary = {}
    var msg := ""
    match kind:
        "ingredient":
            add_ingredient(ref, 1)
            msg = "购得【%s】×1" % str(item.get("name", ref))
        "mineral":
            add_mineral(ref, 1)
            msg = "购得【%s】×1" % str(item.get("name", ref))
        "tool":
            add_tool(ref)
            msg = "购得工具【%s】" % str(item.get("name", ref))
        "cosmetic":
            if not (data["cosmetics"] as Array).has(ref):
                (data["cosmetics"] as Array).append(ref)
            var c: Dictionary = ExpansionData.get_cosmetic(ref)
            var ec: Dictionary = data.get("equipped_cosmetics", {"title": "", "frame": "", "cloak": ""})
            ec[str(c.get("slot", "title"))] = ref
            data["equipped_cosmetics"] = ec
            msg = "购得装扮【%s】，已为你换上" % str(item.get("name", ref))
        "decor":
            add_decor(ref)
            msg = "购得洞府陈设【%s】" % str(item.get("name", ref))
        "chest":
            var tier := int(item.get("tier", 0))
            var qcap := int(item.get("quality_cap", 1))
            entry = grant_random_equipment(ExpansionData.equipment_pool_for_tier(tier), qcap, 0.05 * float(tier))
            if not entry.is_empty():
                var ee: Dictionary = ExpansionData.get_equipment(str(entry.get("id", "")))
                msg = "开匣得【%s】（%s）" % [str(ee.get("name", "")), str(GameData.QUALITY_NAMES[clampi(int(entry.get("quality", 0)), 0, 3)])]
            else:
                msg = "开匣空空如也……"
    var fate_gain := 2 if kind == "chest" else 1
    data["fate"] = get_fate() + fate_gain
    data["stats"]["shop_trades"] = int(data["stats"].get("shop_trades", 0)) + 1
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "item": item, "entry": entry, "message": msg, "fate_gain": fate_gain}

func sell_item(kind: String, ref_id: String, uid: String = "") -> Dictionary:
    var price := 0
    if kind == "ingredient":
        if get_ingredient_count(ref_id) <= 0:
            return {"ok": false, "error": "没有这种药材", "coins": 0, "fate": 0, "message": ""}
        price = get_sell_price("ingredient", ref_id)
        var ing: Dictionary = data.get("ingredients", {})
        ing[ref_id] = int(ing.get(ref_id, 0)) - 1
        if int(ing[ref_id]) <= 0:
            ing.erase(ref_id)
        data["ingredients"] = ing
    elif kind == "mineral":
        if get_mineral_count(ref_id) <= 0:
            return {"ok": false, "error": "没有这种矿物", "coins": 0, "fate": 0, "message": ""}
        price = get_sell_price("mineral", ref_id)
        var m: Dictionary = data.get("minerals", {})
        m[ref_id] = int(m.get(ref_id, 0)) - 1
        if int(m[ref_id]) <= 0:
            m.erase(ref_id)
        data["minerals"] = m
    elif kind == "equipment":
        var entry := _find_equipment_by_uid(uid)
        if entry.is_empty():
            return {"ok": false, "error": "没有这件装备", "coins": 0, "fate": 0, "message": ""}
        price = get_sell_price("equipment", str(entry.get("id", "")), int(entry.get("quality", 0)))
        var arr: Array = data.get("equipment", [])
        for i in range(arr.size() - 1, -1, -1):
            if str(arr[i].get("uid", "")) == uid:
                arr.remove_at(i)
        data["equipment"] = arr
        var eq: Dictionary = data.get("equipped", {})
        for slot in ExpansionData.SLOT_ORDER:
            if str(eq.get(slot, "")) == uid:
                eq[slot] = ""
        data["equipped"] = eq
    else:
        return {"ok": false, "error": "无法出售此类物品", "coins": 0, "fate": 0, "message": ""}
    data["coins"] = get_coins() + price
    data["fate"] = get_fate() + 1
    data["stats"]["shop_trades"] = int(data["stats"].get("shop_trades", 0)) + 1
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "coins": price, "fate": 1, "message": "售出，得银两 %d、机缘 +1" % price}

# ============================================================
# 周目
# ============================================================

func get_cycle() -> int:
    return maxi(1, int(data.get("cycle", 1)))

func get_cycle_defeated() -> Array:
    return (data.get("cycle_defeated", []) as Array).duplicate()

func can_advance_cycle() -> bool:
    var cd: Array = data.get("cycle_defeated", [])
    for eid in GameData.ENEMY_ORDER:
        if not cd.has(str(eid)):
            return false
    return true

func advance_cycle() -> Dictionary:
    if not can_advance_cycle():
        return {"ok": false, "error": "需先击破本周目全部六位悬赏强敌", "cycle": get_cycle()}
    data["cycle"] = get_cycle() + 1
    data["cycle_defeated"] = []
    data["stats"]["cycle_clears"] = int(data["stats"].get("cycle_clears", 0)) + 1
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "cycle": get_cycle()}

func get_cycle_summary() -> Dictionary:
    var c := get_cycle()
    return {"cycle": c, "can_advance": can_advance_cycle(), "cleared": (data.get("cycle_defeated", []) as Array).size(),
        "total": GameData.ENEMY_ORDER.size(), "hp_mult": ExpansionData.cycle_enemy_hp_mult(c),
        "damage_mult": ExpansionData.cycle_enemy_damage_mult(c), "reward_mult": ExpansionData.cycle_reward_mult(c),
        "eq_chance": ExpansionData.cycle_eq_chance(c)}

# ============================================================
# 秘境试炼（每周四 00:00–24:00；等级区间；每周每试炼一次）
# ============================================================

func set_debug_local_time(dt: Dictionary) -> void:
    _debug_local_time = dt.duplicate(true)

func clear_debug_local_time() -> void:
    _debug_local_time = {}

func _secret_now() -> Dictionary:
    if not _debug_local_time.is_empty():
        return _debug_local_time.duplicate(true)
    return Time.get_datetime_dict_from_system()

func _weekday_name(w: int) -> String:
    var names := ["周日", "周一", "周二", "周三", "周四", "周五", "周六"]
    return names[clampi(w, 0, 6)]

func get_secret_window() -> Dictionary:
    var d := _secret_now()
    var w := int(d.get("weekday", 0))
    var y := int(d.get("year", 2026))
    var mo := int(d.get("month", 1))
    var da := int(d.get("day", 1))
    var date_key := "%04d-%02d-%02d" % [y, mo, da]
    var is_open := w == 4
    var ends_text := "开放至今日 24:00" if is_open else "每周四 00:00–24:00 开放"
    var next_text := "下周四 00:00 再开" if not is_open else "今日 24:00 关闭"
    return {"is_open": is_open, "weekday": w, "weekday_name": _weekday_name(w), "date_key": date_key,
        "ends_text": ends_text, "next_text": next_text}

func get_secret_attempt_for(trial_id: String) -> String:
    return str((data.get("secret_attempts", {}) as Dictionary).get(trial_id, ""))

func get_trial_status(trial_id: String) -> Dictionary:
    var trial: Dictionary = ExpansionData.get_trial(trial_id)
    if trial.is_empty():
        return {"trial": {}, "level": get_cultivation_level(), "allowed": false, "reason": "没有这处秘境", "attempted": false, "attempted_today": false, "open": get_secret_window().is_open, "run_in_progress": false}
    var win := get_secret_window()
    var lv := get_cultivation_level()
    var attempt := get_secret_attempt_for(trial_id)
    var attempted_today: bool = bool(win.get("is_open", false)) and attempt == str(win.get("date_key", ""))
    var run: Dictionary = data.get("secret_run", {})
    var run_match := bool(run.get("active", false)) and str(run.get("trial_id", "")) == trial_id
    var reason := ""
    if not bool(win.get("is_open", false)):
        reason = "秘境仅在每周四 00:00–24:00 开启"
    elif lv < int(trial.get("level_min", 1)):
        reason = "修炼等级不足（需 Lv.%d–%d）" % [int(trial.get("level_min", 1)), int(trial.get("level_max", 1))]
    elif lv > int(trial.get("level_max", 1)):
        reason = "已超出此秘境修为区间（需 Lv.%d–%d）" % [int(trial.get("level_min", 1)), int(trial.get("level_max", 1))]
    elif attempted_today and not run_match:
        reason = "本周已入此秘境，下周四再来"
    elif bool(run.get("active", false)) and not run_match:
        reason = "另一处秘境尚未结束，先了结它再来"
    return {"trial": trial, "level": lv, "allowed": reason == "", "reason": reason,
        "attempted": attempted_today, "attempted_today": attempted_today, "open": bool(win.get("is_open", false)),
        "run_in_progress": run_match, "date_key": str(win.get("date_key", ""))}

func _secret_shuffle(arr: Array) -> void:
    for i in range(arr.size() - 1, 0, -1):
        var j := loot_rng.randi_range(0, i)
        var tmp: Variant = arr[i]
        arr[i] = arr[j]
        arr[j] = tmp

func _create_secret_nodes(trial: Dictionary) -> Array:
    var n := maxi(5, int(trial.get("node_count", 5)))
    var interior: Array = ["battle", "battle", "loot", "event"]
    if n >= 6:
        interior.append("treasure")
    _secret_shuffle(interior)
    var nodes: Array = []
    for raw in interior:
        var kind := str(raw)
        var node := {"kind": kind, "done": false}
        if kind == "battle":
            node["enemy_id"] = str(trial.get("beast_normal", "beast_1"))
        elif kind == "treasure":
            node["treasure"] = str(trial.get("treasure", ""))
        nodes.append(node)
    nodes.append({"kind": "boss", "enemy_id": str(trial.get("beast_boss", "beast_1b")), "done": false})
    return nodes

func get_secret_run() -> Dictionary:
    return (data.get("secret_run", {}) as Dictionary).duplicate(true)

func begin_secret_trial(trial_id: String) -> Dictionary:
    var trial: Dictionary = ExpansionData.get_trial(trial_id)
    if trial.is_empty():
        return {"ok": false, "error": "没有这处秘境", "run": {}}
    var run: Dictionary = data.get("secret_run", {})
    if bool(run.get("active", false)) and str(run.get("trial_id", "")) == trial_id:
        return {"ok": true, "error": "", "run": run.duplicate(true)}
    var status := get_trial_status(trial_id)
    if not bool(status.get("allowed", false)):
        return {"ok": false, "error": str(status.get("reason", "尚不可入")), "run": {}}
    var win := get_secret_window()
    var attempts: Dictionary = data.get("secret_attempts", {})
    attempts[trial_id] = str(win.get("date_key", ""))
    data["secret_attempts"] = attempts
    var nr := {"trial_id": trial_id, "date": str(win.get("date_key", "")), "index": 0,
        "nodes": _create_secret_nodes(trial), "active": true}
    data["secret_run"] = nr
    data["stats"]["secret_runs"] = int(data["stats"].get("secret_runs", 0)) + 1
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "run": nr.duplicate(true)}

func secret_node_cleared(node_index: int) -> Dictionary:
    var run: Dictionary = data.get("secret_run", {})
    if not bool(run.get("active", false)):
        return {"ok": false, "error": "当前没有进行中的秘境"}
    if node_index != int(run.get("index", -1)):
        return {"ok": false, "error": "还没轮到这一处场景"}
    var nodes: Array = run.get("nodes", [])
    if node_index >= 0 and node_index < nodes.size():
        nodes[node_index]["done"] = true
    run["index"] = node_index + 1
    data["secret_run"] = run
    save_game()
    state_changed.emit()
    return {"ok": true, "error": "", "index": int(run["index"]), "finished": int(run["index"]) >= nodes.size()}

func abandon_secret_run() -> void:
    data["secret_run"] = {}
    save_game()
    state_changed.emit()

func _roll_secret_loot(trial: Dictionary, is_boss: bool) -> Dictionary:
    var res: Dictionary = trial.get("resources", {})
    var ing_pool: Array = res.get("ingredients", [])
    var min_pool: Array = res.get("minerals", [])
    var loot := {"ingredients": {}, "minerals": {}}
    var ing_count := 2 if is_boss else 1
    for _i in range(ing_count):
        if ing_pool.size() > 0:
            var iid := str(ing_pool[loot_rng.randi_range(0, ing_pool.size() - 1)])
            loot["ingredients"][iid] = int(loot["ingredients"].get(iid, 0)) + 1
    var min_count := 2 if is_boss else 1
    for _i in range(min_count):
        if min_pool.size() > 0:
            var mid := str(min_pool[loot_rng.randi_range(0, min_pool.size() - 1)])
            loot["minerals"][mid] = int(loot["minerals"].get(mid, 0)) + 1
    var fr: Array = trial.get("fate_range", [5, 10])
    var cr: Array = trial.get("coins_range", [15, 30])
    var fate_val := loot_rng.randi_range(int(fr[0]), int(fr[1])) + (5 if is_boss else 0)
    var coin_val := loot_rng.randi_range(int(cr[0]), int(cr[1])) + (10 if is_boss else 0)
    if has_tool("tool_compass"):
        fate_val = maxi(1, int(round(float(fate_val) * 1.2)))
        coin_val = maxi(1, int(round(float(coin_val) * 1.2)))
    loot["fate"] = fate_val
    loot["coins"] = coin_val
    return loot


func claim_secret_battle(trial_id: String, enemy_id: String, node_index: int) -> Dictionary:
    var trial: Dictionary = ExpansionData.get_trial(trial_id)
    if trial.is_empty():
        return {"ok": false, "error": "没有这处秘境"}
    var run: Dictionary = data.get("secret_run", {})
    if not bool(run.get("active", false)) or str(run.get("trial_id", "")) != trial_id:
        return {"ok": false, "error": "当前秘境试炼不存在"}
    if node_index != int(run.get("index", -1)):
        return {"ok": false, "error": "场景进度不符"}
    var nodes: Array = run.get("nodes", [])
    if node_index < 0 or node_index >= nodes.size():
        return {"ok": false, "error": "场景索引无效"}
    var node: Dictionary = nodes[node_index]
    var is_boss := str(node.get("kind", "")) == "boss"
    var loot := _roll_secret_loot(trial, is_boss)
    var summary := add_loot(loot)
    var eq_entry: Dictionary = {}
    var eq_chance := float(trial.get("equipment_chance", 0.25)) + (0.15 if is_boss else 0.0)
    if loot_rng.randf() < eq_chance:
        var pool: Array = trial.get("resources", {}).get("equipment_pool", [])
        eq_entry = grant_random_equipment(pool, int(trial.get("quality_cap", 1)), 0.0)
        if not eq_entry.is_empty():
            (summary["equipment"] as Array).append(eq_entry.duplicate(true))
    var got_treasure := false
    var treasure_id := str(trial.get("treasure", ""))
    if treasure_id != "" and not has_treasure(treasure_id):
        var must_treasure := is_boss or loot_rng.randf() < float(trial.get("treasure_chance", 0.3))
        if must_treasure:
            got_treasure = add_treasure(treasure_id)
            if got_treasure:
                (summary["treasures"] as Array).append(treasure_id)
    node["done"] = true
    nodes[node_index] = node
    run["nodes"] = nodes
    run["index"] = node_index + 1
    data["secret_run"] = run
    save_game()
    state_changed.emit()
    summary["ok"] = true
    summary["trial_id"] = trial_id
    summary["node_index"] = node_index
    summary["is_boss"] = is_boss
    summary["treasure"] = treasure_id if got_treasure else ""
    summary["next_index"] = int(run["index"])
    summary["finished"] = int(run["index"]) >= nodes.size()
    return summary

func secret_finish_run() -> Dictionary:
    var run: Dictionary = data.get("secret_run", {})
    if not bool(run.get("active", false)):
        return {"ok": false, "error": "当前没有进行中的秘境"}
    var trial: Dictionary = ExpansionData.get_trial(str(run.get("trial_id", "")))
    if trial.is_empty():
        data["secret_run"] = {}
        save_game()
        return {"ok": false, "error": "秘境数据不存在"}
    var nodes: Array = run.get("nodes", [])
    if int(run.get("index", 0)) < nodes.size():
        return {"ok": false, "error": "试炼尚未走到尽头"}
    var loot := {"fate": 0, "coins": 0}
    var treasure_id := str(trial.get("treasure", ""))
    if treasure_id != "" and not has_treasure(treasure_id):
        loot["treasures"] = [treasure_id]
    var lv := int(trial.get("level_min", 1))
    loot["fate"] = 6 + lv * 2
    loot["coins"] = 24 + lv * 8
    if has_tool("tool_compass"):
        loot["fate"] = maxi(1, int(round(float(loot["fate"]) * 1.2)))
        loot["coins"] = maxi(1, int(round(float(loot["coins"]) * 1.2)))
    var summary := add_loot(loot)
    var got_treasure := (summary.get("treasures", []) as Array).has(treasure_id)
    var out := {"ok": true, "error": "", "trial_id": str(run.get("trial_id", "")), "loot": summary,
        "treasure": treasure_id if got_treasure else "", "fate": int(loot["fate"]), "coins": int(loot["coins"])}
    data["secret_run"] = {}
    save_game()
    state_changed.emit()
    return out
