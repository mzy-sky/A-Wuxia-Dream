extends Node
## v1.1 江湖万象 · 随机事件系统 autoload（autoload 名：Events）。
## 对外 API：auto_enabled、maybe_hall_event(app, force=false)、maybe_alchemy_event(app, force=false)、
## maybe_battle_event(battle, force_id="")、play_trial_event(app, trial_id, on_done)、
## apply_duel_win(event_battle)、apply_duel_loss(event_battle)、apply_helper_result(helper)、
## duel_reward_preview(level)、debug_force_* / debug_force_event / get_active_dialog / set_debug_seed。
## 事件数据见 scripts/data/event_data.gd，对话界面见 scripts/ui/event_dialog.gd，说明见 docs/EVENT_SYSTEM.md。

signal event_shown(event_id: String, context: String)
signal event_resolved(event_id: String, choice_index: int)

const ED = preload("res://scripts/data/event_data.gd")
const EventDialogScript = preload("res://scripts/ui/event_dialog.gd")

const HALL_CHANCE: float = 0.45
const ALCHEMY_CHANCE: float = 0.30
const BATTLE_CHANCE: float = 0.55
const HALL_COOLDOWN: int = 2
const ALCHEMY_COOLDOWN: int = 1

## QA 模式由 main._ready 设为 false：阻止自动掷骰弹出的事件（force / debug_force_* 不受影响）。
var auto_enabled: bool = true

## QA / 测试可读的最近状态。
var last_event_id: String = ""
var last_event_context: String = ""
var last_event_choice: int = -1
var last_helper: Dictionary = {}
var last_duel_result: Dictionary = {}
var event_log: Array = []
var active_dialog: Control = null

var _rng: RandomNumberGenerator = null


func _ready() -> void:
    _ensure_rng()


func _ensure_rng() -> RandomNumberGenerator:
    if _rng == null:
        _rng = RandomNumberGenerator.new()
        _rng.randomize()
    return _rng


## QA：固定随机种子（影响事件池权重与奖励抽取）。
func set_debug_seed(seed_value: int) -> void:
    _ensure_rng()
    _rng.seed = seed_value


func get_active_dialog() -> Control:
    if active_dialog != null and is_instance_valid(active_dialog):
        return active_dialog
    return null


# ============================================================
# 存档字段小工具（event_flags / stats）
# ============================================================

func _flags() -> Dictionary:
    var f: Variant = GameState.data.get("event_flags", {})
    if not (f is Dictionary):
        f = {}
        GameState.data["event_flags"] = f
    return f as Dictionary


func _flag(key: String, default_value = false):
    var f: Dictionary = _flags()
    return f.get(key, default_value)


func _set_flag(key: String, value = true) -> void:
    var f: Dictionary = _flags()
    f[key] = value
    GameState.data["event_flags"] = f


func _bump_flag(key: String, amount: int = 1) -> int:
    var f: Dictionary = _flags()
    var n: int = int(f.get(key, 0)) + amount
    f[key] = n
    GameState.data["event_flags"] = f
    return n


func _bump_stat(key: String, amount: int = 1) -> void:
    var stats: Variant = GameState.data.get("stats", {})
    if not (stats is Dictionary):
        stats = {}
    var st: Dictionary = stats as Dictionary
    st[key] = int(st.get(key, 0)) + amount
    GameState.data["stats"] = st


func _save() -> void:
    if GameState.has_method("save_game"):
        GameState.save_game()
    if GameState.has_signal("state_changed"):
        GameState.state_changed.emit()


func _record_seen(ev: Dictionary) -> void:
    var id: String = str(ev.get("id", ""))
    _bump_stat("events_seen", 1)
    _bump_flag("seen_" + id, 1)
    last_event_id = id
    last_event_context = str(ev.get("context", ""))
    last_event_choice = -1
    _save()


## 把 HubScreen / BattleScreen 的 app 属性解成 main 根 app；main 自身原样返回。
func _get_app(app: Variant) -> Node:
    if app == null or not is_instance_valid(app):
        return null
    if app.has_method("open_modal") and app.has_method("show_screen"):
        return app as Node
    var inner: Variant = app.get("app")
    if inner != null and is_instance_valid(inner) and (inner as Object).has_method("open_modal"):
        return inner as Node
    return null


# ============================================================
# 事件池：资格过滤 / 权重抽取
# ============================================================

func _flags_allow(ev: Dictionary) -> bool:
    var minlv: int = int(ev.get("min_level", 0))
    if minlv > 0:
        var lv: int = 0
        if GameState.has_method("get_cultivation_level"):
            lv = int(GameState.get_cultivation_level())
        else:
            lv = int(ExpansionData.get_cultivation_level(int(GameState.get_fate())))
        if lv < minlv:
            return false
    var req: String = str(ev.get("requires_flag", ""))
    if req != "" and not bool(_flag(req, false)):
        return false
    var once: String = str(ev.get("once_flag", ""))
    if once != "" and bool(_flag(once, false)):
        return false
    return true


func _pick_weighted(list: Array, weight_key: String = "weight") -> Dictionary:
    if list.is_empty():
        return {}
    var total: float = 0.0
    for raw in list:
        total += maxf(0.01, float((raw as Dictionary).get(weight_key, 1.0)))
    var r: float = _ensure_rng().randf() * total
    var acc: float = 0.0
    for raw in list:
        acc += maxf(0.01, float((raw as Dictionary).get(weight_key, 1.0)))
        if r <= acc:
            return raw as Dictionary
    return list[list.size() - 1] as Dictionary


func _eligible_hall_events() -> Array:
    var pool: Array = []
    for raw in ED.hall_events():
        if _flags_allow(raw as Dictionary):
            pool.append(raw)
    return pool


func _pick_hall_event(forced_id: String = "") -> Dictionary:
    if forced_id != "":
        var f: Dictionary = ED.get_event(forced_id)
        if f.is_empty() or str(f.get("context", "")) != "hall":
            return {}
        return f
    var pool: Array = _eligible_hall_events()
    if pool.size() > 1:
        var last: String = str(_flag("_hall_last_id", ""))
        var filtered: Array = []
        for raw in pool:
            if str((raw as Dictionary).get("id", "")) != last:
                filtered.append(raw)
        if filtered.size() > 0:
            pool = filtered
    return _pick_weighted(pool)


func _eligible_alchemy_events() -> Array:
    var pool: Array = []
    for raw in ED.alchemy_events():
        if _flags_allow(raw as Dictionary):
            pool.append(raw)
    return pool


func _pick_alchemy_event(forced_id: String = "") -> Dictionary:
    if forced_id != "":
        var f: Dictionary = ED.get_event(forced_id)
        if f.is_empty() or str(f.get("context", "")) != "alchemy":
            return {}
        return f
    var pool: Array = _eligible_alchemy_events()
    if pool.size() > 1:
        var last: String = str(_flag("_alchemy_last_id", ""))
        var filtered: Array = []
        for raw in pool:
            if str((raw as Dictionary).get("id", "")) != last:
                filtered.append(raw)
        if filtered.size() > 0:
            pool = filtered
    return _pick_weighted(pool)


func _pick_battle_event() -> Dictionary:
    var pool: Array = ED.battle_events().duplicate()
    if pool.size() > 1:
        var last: String = str(_flag("_battle_last_id", ""))
        var filtered: Array = []
        for raw in pool:
            if str((raw as Dictionary).get("id", "")) != last:
                filtered.append(raw)
        if filtered.size() > 0:
            pool = filtered
    return _pick_weighted(pool)


func _pick_trial_event(trial_id: String, pool: Array) -> Dictionary:
    if pool.is_empty():
        return {}
    var last: String = str(_flag("_trial_last_" + trial_id, ""))
    var weights: Array = []
    var total: float = 0.0
    for raw in pool:
        var ev: Dictionary = raw as Dictionary
        var id: String = str(ev.get("id", ""))
        var w: float = maxf(0.01, float(ev.get("weight", 1.0)))
        if int(_flag("seen_" + id, 0)) == 0:
            w *= 3.0
        if id == last:
            w *= 0.3
        weights.append(w)
        total += w
    var r: float = _ensure_rng().randf() * total
    var acc: float = 0.0
    for i in range(pool.size()):
        acc += float(weights[i])
        if r <= acc:
            return pool[i] as Dictionary
    return pool[pool.size() - 1] as Dictionary

# ============================================================
# 公开 API · 大厅 / 炼药 / 试炼 / 战斗
# ============================================================

## 大厅事件。约 45% 概率，触发后进入 2 次冷却，不会连续每次都出。
## force: true → 无视概率/冷却/auto_enabled 随机抽一条合资格事件；
##        String → 强制指定 event id（无视 min_level / flag 等条件，供 QA）。
## 返回 true 表示已同步打开 EventDialog（对话框本身异步）。
func maybe_hall_event(app, force = false) -> bool:
    var root: Node = _get_app(app)
    if root == null:
        return false
    var forced_id: String = ""
    var is_forced: bool = false
    if typeof(force) == TYPE_STRING and str(force) != "":
        forced_id = str(force)
        is_forced = true
    elif typeof(force) == TYPE_BOOL and bool(force):
        is_forced = true
    if not is_forced:
        if not auto_enabled:
            return false
        if root.has_method("has_modal") and root.has_modal():
            return false
        var skip: int = int(_flag("_hall_skip_left", 0))
        if skip > 0:
            _set_flag("_hall_skip_left", skip - 1)
            _save()
            return false
        if _ensure_rng().randf() >= HALL_CHANCE:
            return false
    var ev: Dictionary = _pick_hall_event(forced_id)
    if ev.is_empty():
        return false
    if root.has_method("has_modal") and root.has_modal():
        return false
    var session: Dictionary = {"app": root, "ev": ev, "context": "hall"}
    _set_flag("_hall_skip_left", HALL_COOLDOWN)
    _set_flag("_hall_last_id", str(ev.get("id", "")))
    _open_dialog(root, session, true)
    return true


## 炼药后小事件。约 30% 概率；触发后下一炉不再连续出。force 语义同 maybe_hall_event。
func maybe_alchemy_event(app, force = false) -> bool:
    var root: Node = _get_app(app)
    if root == null:
        return false
    var forced_id: String = ""
    var is_forced: bool = false
    if typeof(force) == TYPE_STRING and str(force) != "":
        forced_id = str(force)
        is_forced = true
    elif typeof(force) == TYPE_BOOL and bool(force):
        is_forced = true
    if not is_forced:
        if not auto_enabled:
            return false
        if root.has_method("has_modal") and root.has_modal():
            return false
        var skip: int = int(_flag("_alchemy_skip_left", 0))
        if skip > 0:
            _set_flag("_alchemy_skip_left", skip - 1)
            _save()
            return false
        if _ensure_rng().randf() >= ALCHEMY_CHANCE:
            return false
    var ev: Dictionary = _pick_alchemy_event(forced_id)
    if ev.is_empty():
        return false
    if root.has_method("has_modal") and root.has_modal():
        return false
    var session: Dictionary = {"app": root, "ev": ev, "context": "alchemy"}
    _set_flag("_alchemy_skip_left", ALCHEMY_COOLDOWN)
    _set_flag("_alchemy_last_id", str(ev.get("id", "")))
    _open_dialog(root, session, true)
    return true


## 秘境试炼专属事件：打开试炼事件池里的一条事件。
## 选完选项即发奖（GameState.add_loot）；用户点「继续」关闭对话时同步 on_done.call()；
## 无该试炼 / 无事件 / 无效 trial 返回 false（调用方回退 loot）。
## force_event_id 可指定 trial 池内的某条事件（QA）。
func play_trial_event(app, trial_id: String, on_done: Callable, force_event_id: String = "") -> bool:
    var root: Node = _get_app(app)
    if root == null:
        return false
    var trial: Dictionary = ExpansionData.get_trial(trial_id)
    if trial.is_empty():
        return false
    var pool: Array = ED.events_for_trial(trial_id)
    if pool.is_empty():
        return false
    var ev: Dictionary = {}
    if force_event_id != "":
        for raw in pool:
            if str((raw as Dictionary).get("id", "")) == force_event_id:
                ev = raw as Dictionary
                break
        if ev.is_empty():
            return false
    else:
        ev = _pick_trial_event(trial_id, pool)
    if ev.is_empty():
        return false
    var session: Dictionary = {"app": root, "ev": ev, "context": "trial", "trial_id": trial_id}
    session["trial_on_done"] = on_done
    session["trial_done"] = false
    _set_flag("_trial_last_" + trial_id, str(ev.get("id", "")))
    _open_dialog(root, session, false)
    return true


## 战斗事件（每场最多一次；lead 在回合 2+ 调）。返回 true 表示已打开 EventDialog。
## 类型：敌方援手 ally / 玩家援助 helper / 欺骗者 helper(scam=true)。
## force_id 指定战斗事件池中的 event id（无视 auto_enabled 与 55% 概率）。
func maybe_battle_event(battle, force_id: String = "") -> bool:
    if battle == null or not is_instance_valid(battle):
        return false
    if battle.has_meta("events_battle_done"):
        return false
    var root: Node = _get_app(battle)
    if root == null:
        return false
    var is_forced: bool = force_id != ""
    if not is_forced and not auto_enabled:
        return false
    if not is_forced and root.has_method("has_modal") and root.has_modal():
        return false
    var ev: Dictionary = {}
    if is_forced:
        ev = ED.get_event(force_id)
        if ev.is_empty() or str(ev.get("context", "")) != "battle":
            return false
    else:
        if _ensure_rng().randf() >= BATTLE_CHANCE:
            return false
        ev = _pick_battle_event()
    if ev.is_empty():
        return false
    var has_helper: bool = ev.has("helper")
    var has_ally: bool = ev.has("ally")
    if has_helper and not battle.has_method("apply_battle_helper"):
        return false
    if has_ally and not battle.has_method("apply_battle_ally"):
        return false
    var tier: int = _enemy_tier(battle)
    var session: Dictionary = {"app": root, "battle": battle, "ev": ev, "context": "battle", "tier": tier}
    if has_helper:
        session["helper"] = _scale_helper(ev.get("helper", {}) as Dictionary, tier)
    if has_ally:
        session["ally"] = _scale_ally(ev.get("ally", {}) as Dictionary, tier)
    battle.set_meta("events_battle_done", true)
    _set_flag("_battle_last_id", str(ev.get("id", "")))
    _open_dialog(root, session, true)
    return true


# ============================================================
# 对话框生命周期
# ============================================================

func _open_dialog(root: Node, session: Dictionary, allow_close: bool = true) -> Control:
    var ev: Dictionary = session.get("ev", {}) as Dictionary
    session["choices"] = _prepare_choices(ev, session)
    var dlg: Control = EventDialogScript.new()
    dlg.event_data = ev
    dlg.choices = session["choices"]
    dlg.allow_close = allow_close
    dlg.player_name = str(GameState.get_player_name()) if GameState.has_method("get_player_name") else "少侠"
    dlg.on_choice = func(i: int, ch: Dictionary) -> Dictionary: return _resolve_choice(session, i, ch)
    dlg.closed.connect(_on_dialog_closed.bind(session, dlg))
    dlg.tree_exiting.connect(_on_dialog_tree_exiting.bind(session, dlg))
    active_dialog = dlg
    session["dialog"] = dlg
    _record_seen(ev)
    event_shown.emit(str(ev.get("id", "")), str(session.get("context", "")))
    root.open_modal(dlg)
    return dlg


func _on_dialog_closed(session: Dictionary, dlg) -> void:
    active_dialog = null
    if session.get("trial_on_done", null) is Callable and not bool(session.get("trial_done", false)):
        session["trial_done"] = true
        # 先确保 modal 已关闭（app.open_modal 里的 close_modal 连接在我们之后，会再调用一次成为 no-op）。
        var root: Variant = session.get("app", null)
        if root != null and is_instance_valid(root) and (root as Object).has_method("close_modal"):
            (root as Object).call("close_modal", false)
        _invoke_trial_done(session)


func _on_dialog_tree_exiting(session: Dictionary, dlg) -> void:
    if active_dialog == dlg:
        active_dialog = null
    if session.get("trial_on_done", null) is Callable and not bool(session.get("trial_done", false)):
        session["trial_done"] = true
        call_deferred("_invoke_trial_done", session)


func _invoke_trial_done(session: Dictionary) -> void:
    var cb: Variant = session.get("trial_on_done", null)
    if cb is Callable and (cb as Callable).is_valid():
        (cb as Callable).call()


# ============================================================
# 战斗事件数值缩放
# ============================================================

func _enemy_tier(battle) -> int:
    var eid: String = ""
    if battle != null and is_instance_valid(battle):
        var v: Variant = battle.get("_enemy_id")
        if v != null:
            eid = str(v)
    if eid == "":
        return 1
    if GameData.ENEMIES.has(eid):
        return clampi(int((GameData.ENEMIES[eid] as Dictionary).get("order", 1)), 1, 6)
    var ed: Dictionary = ExpansionData.get_enemy(eid)
    if not ed.is_empty():
        if ed.has("order"):
            return maxi(1, int(ed.get("order", 1)))
        if eid.begins_with("duel_"):
            return clampi(int(eid.substr(5)), 1, 4)
    return 1


## helper 缩放：level = 基础 + (tier-1)/2（上限 5）；attack = 基础 + (tier-1)。
func _scale_helper(t: Dictionary, tier: int) -> Dictionary:
    var base_level: int = int(t.get("level", 1))
    var level: int = clampi(base_level + int((tier - 1) / 2), 1, 5)
    var attack: int = int(t.get("attack", 5)) + maxi(0, tier - 1)
    return {"name": str(t.get("name", "江湖援手")), "level": level, "attack": attack,
        "scam": bool(t.get("scam", false)), "share": float(t.get("share", 0.0)), "kind": str(t.get("kind", "helper"))}


## ally 缩放：hp = 基础 + (tier-1)*3；attack = 基础 + (tier-1)/2。
func _scale_ally(t: Dictionary, tier: int) -> Dictionary:
    var hp: int = int(t.get("hp", 12)) + maxi(0, tier - 1) * 3
    var atk: int = int(t.get("attack", 4)) + int((tier - 1) / 2)
    return {"name": str(t.get("name", "敌方援手")), "hp": hp, "max_hp": hp, "attack": atk}

# ============================================================
# 选项准备（动态文案 / 禁用态）
# ============================================================

func _prepare_choices(ev: Dictionary, session: Dictionary) -> Array:
    var out: Array = []
    var raw_choices: Array = ev.get("choices", []) if ev.get("choices", []) is Array else []
    for raw in raw_choices:
        if not (raw is Dictionary):
            continue
        var ch: Dictionary = (raw as Dictionary).duplicate(true)
        var action: String = str(ch.get("action", "generic"))
        if action == "help_sell":
            var kinds: Array = ch.get("kinds", ["ingredient"]) if ch.get("kinds", []) is Array else ["ingredient"]
            var offers: Array = _help_sell_offers(kinds)
            if offers.is_empty():
                out.append({"text": "（囊中并无可卖之物）", "hint": "先攒些药材、矿材或闲置装备再来", "enabled": false, "action": "_noop"})
            for o in offers:
                out.append(o)
            continue
        ch["enabled"] = _choice_enabled(ch)
        if action == "duel_accept":
            var pv: Dictionary = duel_reward_preview(int(ev.get("level", 1)))
            ch["hint"] = "掷骰定先手 · 胜得机缘 %d、银两 %d、修为 %d 及药材矿物；败则折机缘与资源" % [int(pv.get("fate", 0)), int(pv.get("coins", 0)), int(pv.get("xp", 0))]
        elif action == "battle_helper_accept":
            var h: Dictionary = session.get("helper", {}) if session.get("helper", {}) is Dictionary else {}
            if not h.is_empty():
                ch["hint"] = "此后你每次结束回合时，他先出手，造成 %d 点伤害" % int(h.get("attack", 0))
        elif action == "battle_ally_accept":
            var a: Dictionary = session.get("ally", {}) if session.get("ally", {}) is Dictionary else {}
            if not a.is_empty():
                ch["hint"] = "敌方多一名援手：%s（气血 %d · 每回合 %d 伤）" % [str(a.get("name", "援手")), int(a.get("hp", 0)), int(a.get("attack", 0))]
        out.append(ch)
    return out


func _choice_enabled(ch: Dictionary) -> bool:
    if ch.has("cost") and ch["cost"] is Dictionary:
        return _can_pay_cost(ch["cost"] as Dictionary)
    return true


func _help_sell_offers(kinds: Array) -> Array:
    var out: Array = []
    if kinds.has("ingredient"):
        var ing: Dictionary = _best_ingredient_offer()
        if not ing.is_empty():
            out.append(ing)
    if kinds.has("mineral"):
        var mn: Dictionary = _best_mineral_offer()
        if not mn.is_empty():
            out.append(mn)
    if kinds.has("equipment"):
        var eq: Dictionary = _best_equipment_offer()
        if not eq.is_empty():
            out.append(eq)
    return out


func _best_ingredient_offer() -> Dictionary:
    var best_id: String = ""
    var best_price: int = 0
    var ings: Dictionary = GameState.get_ingredients()
    for id in ings:
        if int(ings[id]) <= 0:
            continue
        var p: int = int(GameState.get_sell_price("ingredient", str(id)))
        if p > best_price:
            best_price = p
            best_id = str(id)
    if best_id == "":
        return {}
    var nm: String = str(GameData.get_ingredient(best_id).get("name", best_id))
    var total: int = maxi(2, best_price * 2)
    return {"text": "卖出【%s】×1 —— 银两 +%d、机缘 +2" % [nm, total], "hint": "按市价两倍收 · 机缘 +2", "action": "help_sell_offer", "enabled": true,
        "offer": {"kind": "ingredient", "id": best_id, "uid": "", "quality": 0, "name": nm, "coins": total, "fate": 2}}


func _best_mineral_offer() -> Dictionary:
    var best_id: String = ""
    var best_price: int = 0
    var mins: Dictionary = GameState.get_minerals()
    for id in mins:
        if int(mins[id]) <= 0:
            continue
        var p: int = int(GameState.get_sell_price("mineral", str(id)))
        if p > best_price:
            best_price = p
            best_id = str(id)
    if best_id == "":
        return {}
    var nm: String = str(ExpansionData.get_mineral(best_id).get("name", best_id))
    var total: int = maxi(2, best_price * 2)
    return {"text": "卖出【%s】×1 —— 银两 +%d、机缘 +2" % [nm, total], "hint": "按市价两倍收 · 机缘 +2", "action": "help_sell_offer", "enabled": true,
        "offer": {"kind": "mineral", "id": best_id, "uid": "", "quality": 0, "name": nm, "coins": total, "fate": 2}}


func _best_equipment_offer() -> Dictionary:
    var equipped: Dictionary = GameState.get_equipped()
    var used: Dictionary = {}
    for slot in ["weapon", "armor", "accessory"]:
        var u: String = str(equipped.get(slot, ""))
        if u != "":
            used[u] = true
    var best: Dictionary = {}
    var best_price: int = -1
    for raw in GameState.get_equipment():
        if not (raw is Dictionary):
            continue
        var e: Dictionary = raw as Dictionary
        var uid: String = str(e.get("uid", ""))
        if uid == "" or used.has(uid):
            continue
        var eid: String = str(e.get("id", ""))
        var q: int = int(e.get("quality", 0))
        var p: int = int(GameState.get_sell_price("equipment", eid, q))
        if best.is_empty() or p < best_price:
            best_price = p
            best = e
    if best.is_empty():
        return {}
    var eid2: String = str(best.get("id", ""))
    var q2: int = int(best.get("quality", 0))
    var nm2: String = str(ExpansionData.get_equipment(eid2).get("name", eid2))
    var qname: String = str(GameData.QUALITY_NAMES[clampi(q2, 0, 3)])
    var total: int = maxi(best_price + 1, int(round(float(best_price) * 1.5)))
    return {"text": "售出【%s】（%s）—— 银两 +%d、机缘 +2" % [nm2, qname, total], "hint": "按市价一倍半收 · 机缘 +2", "action": "help_sell_offer", "enabled": true,
        "offer": {"kind": "equipment", "id": eid2, "uid": str(best.get("uid", "")), "quality": q2, "name": nm2, "coins": total, "fate": 2}}


# ============================================================
# 选项结算
# ============================================================

func _resolve_choice(session: Dictionary, idx: int, ch: Dictionary) -> Dictionary:
    var ev: Dictionary = session.get("ev", {}) as Dictionary
    var action: String = str(ch.get("action", "generic"))
    var out: Dictionary = {"lines": []}
    match action:
        "duel_accept":
            out = _resolve_duel_accept(session, ev)
        "duel_decline":
            out = _resolve_decline(session, ev, ch)
        "help_decline":
            out = _resolve_decline(session, ev, ch)
        "decline":
            out = _resolve_decline(session, ev, ch)
        "help_sell_offer":
            out = _resolve_help_sell(session, ev, ch)
        "battle_helper_accept":
            out = _resolve_battle_helper(session, ev)
        "battle_helper_decline":
            out = {"lines": ["你谢过他的好意，握紧了手中的兵刃。"]}
        "battle_ally_accept":
            out = _resolve_battle_ally(session, ev)
        "battle_ally_avoid":
            out = _resolve_battle_ally_avoid(session, ev, ch)
        _:
            out = _resolve_generic(session, ev, ch)
    _log_choice(session, idx, ch, out)
    return out


func _log_choice(session: Dictionary, idx: int, ch: Dictionary, out: Dictionary) -> void:
    var ev: Dictionary = session.get("ev", {}) as Dictionary
    var id: String = str(ev.get("id", ""))
    last_event_choice = idx
    var entry: Dictionary = {"event_id": id, "context": str(session.get("context", "")), "level": int(ev.get("level", 1)),
        "choice": idx, "choice_text": str(ch.get("text", "")), "external": bool(out.get("external", false)),
        "lines": (out.get("lines", []) as Array).duplicate() if out.get("lines", []) is Array else []}
    event_log.append(entry)
    while event_log.size() > 60:
        event_log.pop_front()
    event_resolved.emit(id, idx)


func _resolve_generic(session: Dictionary, ev: Dictionary, ch: Dictionary) -> Dictionary:
    var lines: Array = []
    if ch.has("cost") and ch["cost"] is Dictionary:
        var cost: Dictionary = ch["cost"] as Dictionary
        if not _take_cost(cost):
            return {"lines": ["……你摸遍全身，终究凑不出这一份代价。"]}
    var reward_lines: Array = []
    if ch.has("give") and ch["give"] is Dictionary:
        var give: Dictionary = ch["give"] as Dictionary
        if not give.is_empty():
            var summary: Dictionary = GameState.add_loot(give)
            reward_lines = _describe_loot(summary)
    if ch.has("lines") and ch["lines"] is Array:
        for ln in (ch["lines"] as Array):
            lines.append(str(ln))
    lines.append_array(reward_lines)
    var sf: String = str(ch.get("set_flag", ""))
    if sf != "":
        _set_flag(sf, true)
    _save()
    return {"lines": lines}


func _resolve_decline(session: Dictionary, ev: Dictionary, ch: Dictionary) -> Dictionary:
    var lines: Array = []
    var action: String = str(ch.get("action", "decline"))
    if action == "duel_decline":
        lines.append("你婉言推辞，转身离开了。")
    elif action == "help_decline":
        lines.append("你摇了摇头，婉言谢绝了这份买卖。")
    else:
        lines.append("你选择了回避，心头却掠过一丝不安。")
    lines.append_array(_apply_decline_penalty(int(ev.get("level", 1))))
    return {"lines": lines}


func _apply_decline_penalty(level: int = 1) -> Array:
    var out: Array = []
    var loss: int = 1 + (1 if level >= 4 else 0)
    var lost: int = GameState.lose_fate(loss)
    if lost > 0:
        out.append("机缘 -%d" % lost)
    var removed: Array = _remove_random_resources(1)
    for nm in removed:
        out.append("失去 %s ×1" % str(nm))
    if out.is_empty():
        out.append("身无长物，这一回只当是虚惊一场。")
    _save()
    return out


func _resolve_help_sell(session: Dictionary, ev: Dictionary, ch: Dictionary) -> Dictionary:
    var off: Dictionary = ch.get("offer", {}) if ch.get("offer", {}) is Dictionary else {}
    var kind: String = str(off.get("kind", ""))
    var id: String = str(off.get("id", ""))
    var uid: String = str(off.get("uid", ""))
    var r: Dictionary = GameState.sell_item(kind, id, uid)
    if not bool(r.get("ok", false)):
        return {"lines": ["……那人已经走远了，这笔买卖只好作罢。"]}
    var got_coins: int = int(r.get("coins", 0))
    var total: int = int(off.get("coins", got_coins))
    var extra_coins: int = maxi(0, total - got_coins)
    var extra_fate: int = maxi(0, 2 - int(r.get("fate", 1)))
    if extra_coins > 0 or extra_fate > 0:
        var add: Dictionary = {}
        if extra_coins > 0:
            add["coins"] = extra_coins
        if extra_fate > 0:
            add["fate"] = extra_fate
        GameState.add_loot(add)
    # 事件求助不算商肆交易：把 sell_item 自增的 shop_trades 抵消掉。
    var st: Dictionary = GameState.data.get("stats", {}) if GameState.data.get("stats", {}) is Dictionary else {}
    st["shop_trades"] = maxi(0, int(st.get("shop_trades", 0)) - 1)
    GameState.data["stats"] = st
    _save()
    var nm: String = str(off.get("name", id))
    var lines: Array = ["售出【%s】×1，得银两 +%d、机缘 +2。" % [nm, got_coins + extra_coins]]
    return {"lines": lines}


func _resolve_duel_accept(session: Dictionary, ev: Dictionary) -> Dictionary:
    var root: Variant = session.get("app", null)
    var eid: String = str(ev.get("enemy_id", ""))
    if eid == "":
        return {"lines": ["战书被一阵风吹跑了……"]}
    var level: int = int(ev.get("level", 1))
    var ev_id: String = str(ev.get("id", ""))
    _bump_flag("duel_accepted_" + ev_id, 1)
    _save()
    var eb: Dictionary = {"event_id": ev_id, "level": level, "title": str(ev.get("title", "江湖战书"))}
    var params: Dictionary = {"enemy_id": eid, "event_battle": eb, "cycle": GameState.get_cycle()}
    if root != null and is_instance_valid(root) and (root as Object).has_method("close_modal"):
        (root as Object).call("close_modal", false)
    if root != null and is_instance_valid(root) and (root as Object).has_method("open_dice_roll"):
        (root as Object).call("open_dice_roll", "掷骰定先手", "江湖战书 · 事件等级 %d" % level, func(first_side: int):
            params["first_side"] = first_side
            (root as Object).call("show_screen", "battle", params)
        )
    else:
        params["first_side"] = 0
        if root != null and is_instance_valid(root) and (root as Object).has_method("show_screen"):
            (root as Object).call("show_screen", "battle", params)
    return {"external": true}


func _resolve_battle_helper(session: Dictionary, ev: Dictionary) -> Dictionary:
    var battle: Variant = session.get("battle", null)
    if battle == null or not is_instance_valid(battle) or not (battle as Object).has_method("apply_battle_helper"):
        return {"lines": ["……那人摇了摇头，转身走了。"]}
    var helper: Dictionary = (session.get("helper", {}) as Dictionary).duplicate(true)
    if helper.is_empty():
        return {"lines": ["……那人摇了摇头，转身走了。"]}
    (battle as Object).call("apply_battle_helper", helper)
    if battle.has_method("set_meta"):
        battle.set_meta("event_helper", helper.duplicate(true))
    last_helper = helper.duplicate(true)
    _bump_flag("battle_helper_taken", 1)
    _save()
    var nm: String = str(helper.get("name", "江湖援手"))
    var lines: Array = ["%s 与你并肩而立。" % nm, "此后你每次结束回合时，%s 会先出手，造成 %d 点伤害。" % [nm, int(helper.get("attack", 0))]]
    if bool(helper.get("scam", false)):
        lines.append("（他笑得格外殷勤。）")
    return {"lines": lines}


func _resolve_battle_ally(session: Dictionary, ev: Dictionary) -> Dictionary:
    var battle: Variant = session.get("battle", null)
    if battle == null or not is_instance_valid(battle) or not (battle as Object).has_method("apply_battle_ally"):
        return {"lines": ["……那人晃了晃，退回了暗处。"]}
    var ally: Dictionary = (session.get("ally", {}) as Dictionary).duplicate(true)
    if ally.is_empty():
        return {"lines": ["……那人晃了晃，退回了暗处。"]}
    (battle as Object).call("apply_battle_ally", ally)
    if battle.has_method("set_meta"):
        battle.set_meta("event_ally", ally.duplicate(true))
    _bump_flag("battle_ally_taken", 1)
    _save()
    var nm: String = str(ally.get("name", "敌方援手"))
    var lines: Array = ["%s 加入了战团！" % nm, "敌方援手 · 气血 %d · 每回合 %d 点伤害；先击倒援手，才能伤到主敌。" % [int(ally.get("hp", 0)), int(ally.get("attack", 0))]]
    return {"lines": lines}


func _resolve_battle_ally_avoid(session: Dictionary, ev: Dictionary, ch: Dictionary) -> Dictionary:
    var cost: Dictionary = ch.get("cost", {}) if ch.get("cost", {}) is Dictionary else {}
    if not _take_cost(cost):
        return {"lines": ["……你摸遍全身，终究凑不出这一份代价。"]}
    _save()
    var lines: Array = []
    if cost.has("coins"):
        lines.append("你数出 %d 两银子递过去。那人掂了掂，嘿嘿一笑，退入了暗处。" % int(cost.get("coins", 0)))
    if cost.has("fate"):
        lines.append("你散去 %d 点机缘。冥冥之中，那点因果就此断了。" % int(cost.get("fate", 0)))
    lines.append("敌方没有增援，眼前只剩原来的对手。")
    return {"lines": lines}

# ============================================================
# 奖励 / 代价 / 文本
# ============================================================

func _signed(v: int) -> String:
    if v > 0:
        return "+%d" % v
    return str(v)


func _describe_loot(summary: Dictionary) -> Array:
    var lines: Array = []
    var fate: int = int(summary.get("fate", 0))
    if fate != 0:
        lines.append("机缘 %s" % _signed(fate))
    var coins: int = int(summary.get("coins", 0))
    if coins != 0:
        lines.append("银两 %s" % _signed(coins))
    var ing: Variant = summary.get("ingredients", {})
    if ing is Dictionary:
        for iid in ing:
            lines.append("药材 · %s ×%d" % [str(GameData.get_ingredient(str(iid)).get("name", str(iid))), int(ing[iid])])
    var mn: Variant = summary.get("minerals", {})
    if mn is Dictionary:
        for mid in mn:
            lines.append("矿物 · %s ×%d" % [str(ExpansionData.get_mineral(str(mid)).get("name", str(mid))), int(mn[mid])])
    var ts: Variant = summary.get("treasures", [])
    if ts is Array:
        for tid in ts:
            lines.append("灵宝 · %s" % str(ExpansionData.get_treasure(str(tid)).get("name", str(tid))))
    var eqs: Variant = summary.get("equipment", [])
    if eqs is Array:
        for raw in eqs:
            if raw is Dictionary:
                var eid: String = str(raw.get("id", ""))
                var q: int = clampi(int(raw.get("quality", 0)), 0, 3)
                lines.append("装备 · %s（%s）" % [str(ExpansionData.get_equipment(eid).get("name", eid)), str(GameData.QUALITY_NAMES[q])])
    return lines


func _can_pay_cost(cost: Dictionary) -> bool:
    if cost.has("coins") and GameState.get_coins() < int(cost.get("coins", 0)):
        return false
    if cost.has("fate") and GameState.get_fate() < int(cost.get("fate", 0)):
        return false
    if cost.has("ingredients") and cost["ingredients"] is Dictionary:
        for k in cost["ingredients"]:
            if GameState.get_ingredient_count(str(k)) < int(cost["ingredients"][k]):
                return false
    if cost.has("minerals") and cost["minerals"] is Dictionary:
        if not GameState.has_minerals(cost["minerals"]):
            return false
    return true


func _take_cost(cost: Dictionary) -> bool:
    if not _can_pay_cost(cost):
        return false
    if cost.has("coins"):
        GameState.spend_coins(int(cost.get("coins", 0)))
    if cost.has("fate"):
        GameState.lose_fate(int(cost.get("fate", 0)))
    if cost.has("ingredients") and cost["ingredients"] is Dictionary:
        var ids: Array = []
        for k in cost["ingredients"]:
            for _i in range(int(cost["ingredients"][k])):
                ids.append(str(k))
        GameState.spend_ingredients(ids)
    if cost.has("minerals") and cost["minerals"] is Dictionary:
        GameState.spend_minerals(cost["minerals"])
    return true


## 随机失去 1~N 份消耗类资源（药材 / 矿物）。返回失去的名字列表。
func _remove_random_resources(count: int) -> Array:
    var pool: Array = []
    var ings: Dictionary = GameState.get_ingredients()
    for id in ings:
        if int(ings[id]) > 0:
            pool.append({"kind": "ingredient", "id": str(id), "name": str(GameData.get_ingredient(str(id)).get("name", str(id)))})
    var mins: Dictionary = GameState.get_minerals()
    for id in mins:
        if int(mins[id]) > 0:
            pool.append({"kind": "mineral", "id": str(id), "name": str(ExpansionData.get_mineral(str(id)).get("name", str(id)))})
    var removed: Array = []
    var rng: RandomNumberGenerator = _ensure_rng()
    for _i in range(count):
        if pool.is_empty():
            break
        var idx: int = rng.randi_range(0, pool.size() - 1)
        var pick: Dictionary = pool[idx]
        pool.remove_at(idx)
        if str(pick.get("kind", "")) == "ingredient":
            if GameState.spend_ingredients([str(pick.get("id", ""))]):
                removed.append(str(pick.get("name", "")))
        else:
            if GameState.spend_minerals({str(pick.get("id", "")): 1}):
                removed.append(str(pick.get("name", "")))
    return removed


# ============================================================
# 对决事件：预览 / 胜利 / 失败
# ============================================================

## 事件对战奖励预览（纯计算，不改存档）。level 1..5。
## 返回：level, fate, coins, xp, ingredient_count, mineral_count, equipment_chance, text, short, lines
func duel_reward_preview(level) -> Dictionary:
    var lv: int = clampi(int(level), 1, 5)
    var fate: int = 2 + lv * 2
    var coins: int = 14 + lv * 6
    var xp: int = 14 + lv * 8
    var ing_n: int = 1 if lv <= 2 else 2
    var min_n: int = 1 if lv <= 3 else 2
    var eq: float = 0.10 + 0.05 * float(lv)
    var short: String = "机缘 +%d · 银两 +%d · 修为 +%d · 药材×%d · 矿物×%d · 装备 %d%%" % [fate, coins, xp, ing_n, min_n, int(round(eq * 100.0))]
    var lines: Array = ["机缘 +%d" % fate, "银两 +%d" % coins, "修为 +%d" % xp, "药材 ×%d（随机）" % ing_n, "矿物 ×%d（随机）" % min_n, "装备掉率 %d%%" % int(round(eq * 100.0))]
    return {"level": lv, "fate": fate, "coins": coins, "xp": xp, "ingredient_count": ing_n, "mineral_count": min_n,
        "equipment_chance": eq, "text": short, "short": short, "lines": lines}


## 大厅对战事件胜利结算（lead 的 BattleScreen 在事件对战胜利后调用；不要调 claim_victory）。
## 返回 {lines, loot}；loot 为 GameState.add_loot 的汇总（附 xp 字段）。
func apply_duel_win(event_battle) -> Dictionary:
    var eb: Dictionary = event_battle if event_battle is Dictionary else {}
    var ev_id: String = str(eb.get("event_id", ""))
    var ev: Dictionary = ED.get_event(ev_id)
    var level: int = int(ev.get("level", 1))
    if eb.has("level"):
        level = int(eb.get("level", level))
    level = clampi(level, 1, 5)
    var p: Dictionary = duel_reward_preview(level)
    var rng: RandomNumberGenerator = _ensure_rng()
    var ing_pool: Array = GameData.INGREDIENT_ORDER.slice(0, 6) if level <= 2 else GameData.INGREDIENT_ORDER.duplicate()
    var ing: Dictionary = {}
    for _i in range(int(p.get("ingredient_count", 1))):
        var iid: String = str(ing_pool[rng.randi_range(0, ing_pool.size() - 1)])
        ing[iid] = int(ing.get(iid, 0)) + 1
    var min_pool: Array = ["tiemeng", "chitong"]
    if level == 3:
        min_pool = ["chitong", "xuantie", "hanyin"]
    elif level >= 4:
        min_pool = ["xuantie", "hanyin", "lingyu", "xingyun"]
    var mins: Dictionary = {}
    for _i in range(int(p.get("mineral_count", 1))):
        var mid: String = str(min_pool[rng.randi_range(0, min_pool.size() - 1)])
        mins[mid] = int(mins.get(mid, 0)) + 1
    var loot: Dictionary = {"fate": int(p.get("fate", 0)), "coins": int(p.get("coins", 0)), "ingredients": ing, "minerals": mins}
    var tier: int = clampi(int((level - 1) / 2), 0, 2)
    if rng.randf() < float(p.get("equipment_chance", 0.0)):
        loot["random_equipment"] = {"pool": ExpansionData.equipment_pool_for_tier(tier), "count": 1, "quality_cap": mini(3, tier + 1)}
    var summary: Dictionary = GameState.add_loot(loot)
    GameState.add_xp(int(p.get("xp", 0)))
    _bump_stat("battles", 1)
    _bump_stat("wins", 1)
    _bump_flag("duel_won_" + ev_id, 1)
    _save()
    var title: String = str(eb.get("title", ev.get("title", "江湖战书")))
    var lines: Array = ["「%s」一战告捷。对手拱手认输，你收下了彩头。" % title]
    lines.append_array(_describe_loot(summary))
    lines.append("修为 +%d" % int(p.get("xp", 0)))
    var out_loot: Dictionary = summary.duplicate(true)
    out_loot["xp"] = int(p.get("xp", 0))
    last_duel_result = {"event_id": ev_id, "level": level, "lines": lines.duplicate(), "loot": out_loot.duplicate(true)}
    return {"lines": lines, "loot": out_loot}


## 大厅对战事件失败结算（lead 的 BattleScreen 在事件对战失败后调用；不要 record_defeat）。
func apply_duel_loss(event_battle) -> Dictionary:
    var eb: Dictionary = event_battle if event_battle is Dictionary else {}
    var ev_id: String = str(eb.get("event_id", ""))
    var ev: Dictionary = ED.get_event(ev_id)
    var level: int = int(ev.get("level", 1))
    if eb.has("level"):
        level = int(eb.get("level", level))
    level = clampi(level, 1, 5)
    var title: String = str(eb.get("title", ev.get("title", "江湖战书")))
    var lines: Array = ["「%s」一战落败，你踉跄退走。" % title]
    _bump_stat("battles", 1)
    _bump_flag("duel_lost_" + ev_id, 1)
    var fate_loss: int = 1 + (1 if level >= 3 else 0)
    var lost: int = GameState.lose_fate(fate_loss)
    if lost > 0:
        lines.append("机缘 -%d" % lost)
    var removed: Array = _remove_random_resources(1)
    for nm in removed:
        lines.append("失去 %s ×1" % str(nm))
    if lost <= 0 and removed.is_empty():
        lines.append("你身无长物，这一败只余满心不甘。")
    _save()
    return {"lines": lines, "fate_lost": lost, "resources_lost": removed}


# ============================================================
# 援手 / 欺骗者的胜利后结算
# ============================================================

## lead 在胜利后对「该场用了 helper」调用一次（helper 来自 state.helper / meta event_helper）。
## 真助手：按 level 发机缘、银两（level>=2 另赠药材）；欺骗者：扣银两与机缘（不会扣成负数）。
func apply_helper_result(helper) -> Dictionary:
    if not (helper is Dictionary) or (helper as Dictionary).is_empty():
        return {"lines": []}
    var h: Dictionary = helper as Dictionary
    var nm: String = str(h.get("name", "江湖援手"))
    var level: int = clampi(int(h.get("level", 1)), 1, 5)
    var scam: bool = bool(h.get("scam", false))
    if scam:
        var before_coins: int = GameState.get_coins()
        var steal: int = mini(before_coins, 6 + level * 4)
        if steal > 0:
            GameState.add_loot({"coins": -steal})
        var coins_lost: int = before_coins - GameState.get_coins()
        var fate_lost: int = GameState.lose_fate(1 + int(level / 2))
        _bump_flag("helper_scam_count", 1)
        _save()
        var lines: Array = []
        if coins_lost > 0:
            lines.append("「%s」趁你收势之际，从你钱袋里摸走了 %d 两银子！" % [nm, coins_lost])
        else:
            lines.append("「%s」趁你收势之际，把你的钱袋翻了个底朝天——可惜里面空空如也。" % nm)
        if fate_lost > 0:
            lines.append("你这才明白，此人并非真心相助：机缘 -%d。" % fate_lost)
        else:
            lines.append("你这才明白，此人并非真心相助。")
        return {"lines": lines, "scam": true, "coins_lost": coins_lost, "fate_lost": fate_lost}
    var fate: int = 1 + level
    var coins: int = 4 + level * 4
    var loot: Dictionary = {"fate": fate, "coins": coins}
    if level >= 2:
        var pool: Array = ["chilingzhi", "hantanlian", "xuejiecao", "zhusha"]
        var pick: String = str(pool[_ensure_rng().randi_range(0, pool.size() - 1)])
        var ing: Dictionary = {}
        ing[pick] = 1
        loot["ingredients"] = ing
    var summary: Dictionary = GameState.add_loot(loot)
    _bump_flag("helper_true_count", 1)
    _save()
    var lines2: Array = ["%s 朝你抱拳一笑：「江湖路远，后会有期。」" % nm, "临别谢礼——"]
    lines2.append_array(_describe_loot(summary))
    return {"lines": lines2, "loot": summary}


# ============================================================
# QA / 调试快捷入口（均可绕过 auto_enabled 与概率冷却）
# ============================================================

## 强制弹一条大厅事件；event_id 为空则随机一条合资格事件。
func debug_force_hall_event(app, event_id: String = "") -> bool:
    return maybe_hall_event(app, event_id if event_id != "" else true)


func debug_force_alchemy_event(app, event_id: String = "") -> bool:
    return maybe_alchemy_event(app, event_id if event_id != "" else true)


func debug_force_trial_event(app, trial_id: String, on_done: Callable = Callable(), event_id: String = "") -> bool:
    return play_trial_event(app, trial_id, on_done, event_id)


## 战斗事件强制入口：会清掉本场的 events_battle_done 标记（QA 用）。
func debug_force_battle_event(battle, event_id: String = "") -> bool:
    if battle == null or not is_instance_valid(battle):
        return false
    if battle.has_meta("events_battle_done"):
        battle.remove_meta("events_battle_done")
    return maybe_battle_event(battle, event_id)


## 按 event id 自动分派到 hall / alchemy / trial 的强制入口（battle 事件请用 debug_force_battle_event）。
func debug_force_event(app, event_id: String, on_done: Callable = Callable()) -> bool:
    var ev: Dictionary = ED.get_event(event_id)
    if ev.is_empty():
        return false
    var ctx: String = str(ev.get("context", ""))
    if ctx == "hall":
        return maybe_hall_event(app, event_id)
    if ctx == "alchemy":
        return maybe_alchemy_event(app, event_id)
    if ctx == "trial":
        return play_trial_event(app, str(ev.get("trial_id", "")), on_done, event_id)
    return false


## 清掉概率冷却与「上一场」记录，便于重复 QA。
func debug_reset_auto() -> void:
    _set_flag("_hall_skip_left", 0)
    _set_flag("_alchemy_skip_left", 0)
    _set_flag("_hall_last_id", "")
    _set_flag("_alchemy_last_id", "")
    _set_flag("_battle_last_id", "")
    for tid in ED.TRIAL_IDS:
        _set_flag("_trial_last_" + str(tid), "")
    _save()


## 清 event_flags（prefix 为空 = 全清；否则清对应前缀）。
func debug_reset_flags(prefix: String = "") -> void:
    if prefix == "":
        GameState.data["event_flags"] = {}
    else:
        var f: Dictionary = _flags()
        for k in f.keys():
            if str(k).begins_with(prefix):
                f.erase(k)
        GameState.data["event_flags"] = f
    _save()


func debug_state() -> Dictionary:
    return {"auto_enabled": auto_enabled, "last_event_id": last_event_id, "last_event_context": last_event_context,
        "last_event_choice": last_event_choice, "active": get_active_dialog() != null, "event_log_size": event_log.size(),
        "flags": _flags().duplicate(true)}

