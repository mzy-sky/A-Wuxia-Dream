# 随机事件系统（EVENT_SYSTEM · v1.1 江湖万象）

> Owner: event-dev。契约：`docs/EXPANSION_CONTRACT.md` §1/§5。
> 交付文件：`scripts/data/event_data.gd`（class_name EventData）、`scripts/autoload/events.gd`（autoload 名 Events）、
> `scripts/ui/event_dialog.gd`、`docs/EVENT_SYSTEM.md`。除这四个文件外未改他人文件。

## 1. 总览

- **EventData**：纯数据 + 纯静态查询，不依赖场景树 / autoload。45 条事件，每条含契约要求的
  `id, type, level, context, title, dialogue[], choices[]`。
- **Events**：autoload（`Events="*res://scripts/autoload/events.gd"`，lead 已加入 project.godot）。
  负责事件池抽取、概率/冷却、弹 EventDialog、结算奖罚、与 BattleScreen / SecretRealmScreen 对接。
- **EventDialog**：`extends PanelContainer`，由 `app.open_modal(panel)` 弹出的 galgame 式对话框：
  半透明幕布（app.open_modal 的 dim）、NPC 肖像 + 名号、逐段对话、选项、事件等级星（`star_on/star_off`）、
  「继续 / 离开」、结算「后话」页。

事件数量：**大厅 14 / 战斗 11 / 试炼 15（5 个试炼各 3）/ 炼药 5 = 45**。`EventData.validate()` 返回 `[]`。

## 2. 数据 schema（event_data.gd）

```gdscript
{
  "id": "hall_duel_1",              # 唯一
  "type": "duel",                   # duel|help|beggar|story|helper|scam|ally|trial（alchemy 池复用 help/story）
  "level": 1,                       # 事件等级 1..5 星（对话框星级；也对应对战奖励档）
  "context": "hall",                # hall|battle|trial|alchemy
  "title": "斗笠刀客 · 下战书",
  "npc": {"name": "斗笠刀客", "title": "江湖挑战者 · 下战书", "portrait": "res://...", "face": "res://...", "portrait_fallback": "res://..."},
  "dialogue": [{"who": "narrator"|"npc"|"you", "text": "..."}, ...],
  "choices": [{"text": "...", "hint": "...", "action": "...", ...}, ...],  # 可带 cost/give/lines/set_flag
  # 可选：
  "weight": 1.2,                    # 事件池权重（默认 1）
  "min_level": 2,                   # 需修炼等级 >= N（按 GameState.get_cultivation_level）
  "requires_flag": "story_teahouse",# event_flags 里须为真，才进池
  "once_flag": "story_well",        # event_flags 里为真后不再进池（通常配合选项 set_flag）
  "enemy_id": "duel_1",             # 大厅对战：ExpansionData duel_1..duel_4
  "trial_id": "trial_qingluo", "trial_key": "qingluo",   # 试炼事件专属池
  "helper": {"name": "...", "level": 1, "attack": 5, "scam": false, "share": 0.0, "kind": "swordsman"},
  "ally": {"name": "...", "hp": 14, "max_hp": 14, "attack": 4}
}
```

静态查询：`all_events() / get_event(id) / events_for_context(context) / hall_events() / battle_events() /
trial_events() / alchemy_events() / events_for_trial(trial_id_or_key) / duel_events() / helper_events() /
scam_events() / ally_events() / type_label(t) / context_label(c) / counts() / validate()`。

`TRIAL_IDS = ["trial_qingluo","trial_chiyan","trial_xuanbing","trial_xingyun","trial_taixu"]`，
与 `ExpansionData.TRIAL_ORDER` 一致；`validate()` 用它检查「每个试炼 >=2」。

### 2.1 choices 的 action / 字段（Events 解释）

| action | 含义 / 必要字段 |
|---|---|
| `duel_accept` | 接受大厅战书：走骰子 → battle 事件对战（enemy_id 来自事件） |
| `duel_decline` | 拒战：扣机缘 + 随机资源 |
| `help_sell` | 动态生成求助售卖选项；`kinds: ["ingredient"|"mineral"|"equipment"]` |
| `help_sell_offer` | 上者为动态生成的独立选项（带 `offer {kind,id,uid,quality,name,coins,fate}`） |
| `help_decline` / `decline` | 拒绝：扣机缘 + 随机资源 |
| `battle_helper_accept` | 接受 helper → `battle.apply_battle_helper(helper)` |
| `battle_helper_decline` | 谢绝 helper |
| `battle_ally_accept` | 接受敌方援手 → `battle.apply_battle_ally(ally)` |
| `battle_ally_avoid` | 花代价让对方退场：`cost: {coins: 5}` 或 `{fate: 2}` |
| `generic`（或省略） | 通用：`cost {}` 扣除 → `give {}` 经 `GameState.add_loot` 发放 → `set_flag` → `lines` 文案 |

通用 choice 还支持：`cost`（`coins / fate / ingredients{id:n} / minerals{id:n}`，不够则该选项**禁用**并显示 hint）、
`give`（`fate/coins/ingredients/minerals/treasures/equipment/random_equipment`，直接喂 `GameState.add_loot`）、
`lines`（结算文案）、`set_flag`（写 `event_flags[flag]=true`）。

### 2.2 事件清单

**大厅（14）**

| id | type | 星 | 标题 | 备注 |
|---|---|---|---|---|
| hall_duel_1 | duel | 1 | 斗笠刀客 · 下战书 | enemy duel_1 |
| hall_duel_2 | duel | 2 | 青衣剑客 · 问剑 | enemy duel_2 · min_level 2 |
| hall_duel_3 | duel | 3 | 铁掌武师 · 铁掌开碑 | enemy duel_3 · min_level 3 |
| hall_duel_4 | duel | 4 | 血衣刺客 · 索命 | enemy duel_4 · min_level 5 |
| hall_help_herb | help | 1 | 回春堂的急单 | 卖药材（2 倍市价，机缘 +2） |
| hall_help_equip | help | 2 | 铁匠铺的托付 | 卖闲置装备（1.5 倍市价，机缘 +2） |
| hall_help_mineral | help | 2 | 铸剑师的寻矿启事 | 卖矿材（2 倍市价，机缘 +2） |
| hall_beggar_1 | beggar | 1 | 雪中老乞 | 施舍 5 银 → 机缘 +3；分干粮 → +2；得 flag beggar_kindness |
| hall_beggar_2 | beggar | 1 | 卖艺的小乞儿 | 给 3 银 → 机缘 +2；教把式 → +2；得 flag beggar_kindness |
| hall_story_1 | story | 1 | 听雨楼的说书人 | 一次；选完得 flag story_teahouse |
| hall_story_2 | story | 1 | 镇西古井 | 需 story_teahouse；一次；得 flag story_well |
| hall_story_3 | story | 2 | 井底剑灵 | 需 story_well；一次；得 flag story_sword |
| hall_story_4 | story | 1 | 老丐的谢礼 | 需 beggar_kindness；一次；得 flag beggar_gift |
| hall_story_5 | story | 1 | 老槐树下的无字碑 | 一次；得 flag story_tree |

**战斗（11）**

| id | type | 星 | 标题 | 基础 helper/ally |
|---|---|---|---|---|
| battle_helper_1 | helper | 1 | 白衣剑客 · 仗义援手 | 白衣剑客 L1 atk5 |
| battle_helper_2 | helper | 2 | 独臂老剑客 · 木剑相助 | 独臂老剑客 L2 atk7 |
| battle_helper_3 | helper | 1 | 青萝药童 · 药粉助阵 | 青萝药童 L1 atk4 |
| battle_helper_4 | helper | 3 | 慈航师太 · 拂尘援手 | 慈航师太 L3 atk10 |
| battle_scam_1 | scam | 2 | 笑面道人 · 黄雀在后 | 笑面道人 L2 atk8 · scam |
| battle_scam_2 | scam | 1 | 「剑仙」赵半仙 · 虚张声势 | 「剑仙」赵半仙 L1 atk6 · scam |
| battle_scam_3 | scam | 2 | 双面说客 · 口蜜腹剑 | 双面说客 L2 atk7 · scam |
| battle_ally_1 | ally | 1 | 山匪同伙 · 以一敌二 | 山匪同伙 hp14 atk4 |
| battle_ally_2 | ally | 2 | 驯狼人 · 苍狼啸野 | 苍狼 hp12 atk4 |
| battle_ally_3 | ally | 2 | 五毒童子 · 毒蛛噬心 | 毒蛛 hp16 atk5 |
| battle_ally_4 | ally | 3 | 铁掌帮众 · 群殴之约 | 铁掌帮众 hp18 atk5 |

**试炼（每个试炼 3 条，共 15）**

| trial_id | 事件 id |
|---|---|
| trial_qingluo（青萝灵谷） | trial_qingluo_spring / trial_qingluo_deer / trial_qingluo_vine |
| trial_chiyan（赤焰熔窟） | trial_chiyan_forge / trial_chiyan_lizard / trial_chiyan_vein |
| trial_xuanbing（玄冰寒渊） | trial_xuanbing_coffin / trial_xuanbing_lotus / trial_xuanbing_mirror |
| trial_xingyun（星陨古战） | trial_xingyun_echo / trial_xingyun_meteor / trial_xingyun_wolf |
| trial_taixu（太虚古墟） | trial_taixu_intent / trial_taixu_stele / trial_taixu_illusion |

**炼药后（5）**

| id | type | 星 | 标题 | 备注 |
|---|---|---|---|---|
| alchemy_smoke_spirit | story | 1 | 炉烟化灵 | once: alchemy_smoke |
| alchemy_herb_merchant | help | 1 | 药商闻香 | 卖药材（2 倍） |
| alchemy_disciple | help | 2 | 药童求教 | 赠赤灵芝 → 机缘 +3；教丹诀 → +2 |
| alchemy_furnace_ash | story | 1 | 炉灰余温 | once: alchemy_ash |
| alchemy_night_raider | help | 2 | 夜半偷药人 | 三选一（机缘 / 银两） |

## 3. Events 公开 API（scripts/autoload/events.gd）

```gdscript
var auto_enabled: bool = true

func maybe_hall_event(app, force = false) -> bool
func maybe_alchemy_event(app, force = false) -> bool
func maybe_battle_event(battle, force_id: String = "") -> bool
func play_trial_event(app, trial_id: String, on_done: Callable, force_event_id: String = "") -> bool

func apply_duel_win(event_battle) -> Dictionary      # -> {lines: Array, loot: Dictionary}
func apply_duel_loss(event_battle) -> Dictionary     # -> {lines: Array, fate_lost, resources_lost}
func apply_helper_result(helper) -> Dictionary       # -> {lines: Array, ...}
func duel_reward_preview(level) -> Dictionary
```

- 四个 `maybe_* / play_trial_event` 都是**同步返回**：`true` = 已同步把 EventDialog 用 `app.open_modal` 打开（对话交互异步）；
  未弹窗返回 `false`。
- `app` 既可以是 main（有 `open_modal` + `show_screen`），也可以是 HubScreen / BattleScreen（有 `.app` 指向 main）——
  内部 `_get_app()` 会自动解成 main。**hub 现在传 `self`（HubScreen）没问题**。
- 返回值/自动语义：`auto_enabled=false` 只拦**自动掷骰**；`force=true` / `force="event_id"` / `force_id` /
  `debug_force_*` 一律忽略 `auto_enabled`、概率与冷却。
- 公开状态（QA 可读）：`last_event_id / last_event_context / last_event_choice / last_helper / last_duel_result /
  event_log (最近 60 条 {event_id, context, level, choice, choice_text, external, lines}) / get_active_dialog() / debug_state()`。
- 信号：`event_shown(event_id, context)`、`event_resolved(event_id, choice_index)`。

### 3.1 概率、冷却与事件池

| 入口 | 概率 | 冷却 | 备注 |
|---|---|---|---|
| maybe_hall_event | 45% | 触发后 `_hall_skip_left=2`（接下来 2 次调用必不自动出） | 不连续每次必出；权重 `weight`，避开上一次 id |
| maybe_alchemy_event | 30% | 触发后 `_alchemy_skip_left=1` | 炼药后调用（lead 在 _close_brew_modal 里 precheck auto_enabled） |
| maybe_battle_event | 55% | 每场最多一次（battle meta `events_battle_done`） | lead 在 `_maybe_trigger_battle_event` 调；`force_id` 绕过概率 |
| play_trial_event | 100%（节点触发） | 每条试炼 3 选 1 | 未见过的权重 ×3；避开上一次 |

**资格过滤**（hall / alchemy）：`min_level`（修炼等级）、`requires_flag` 为真、`once_flag` 尚未置真。
**force id** 会绕过以上过滤（QA 任意调历史剧情事件）。
**战斗事件**不设 flag 过滤；`helper` 与 `ally` 按 `_enemy_tier` 缩放。

`_enemy_tier(battle)`：优先读 `battle.get("_enemy_id")`；`e1..e6` 用 `GameData.ENEMIES[*].order`（1..6）；
`duel_N` → N；其余 → 1。

**helper 缩放**：`level = clamp(base_level + (tier-1)/2, 1, 5)`；`attack = base_attack + (tier-1)`。
`helper` 字段：`{name, level, attack, scam, share, kind}`（`share` 预留分成，目前事件为 0/0.25/0.3，仅记录；
实际扣款由 `scam` 走 `apply_helper_result`）。
**ally 缩放**：`hp = max_hp = base_hp + (tier-1)*3`；`attack = base_attack + (tier-1)/2`。
`ally` 字段：`{name, hp, max_hp, attack}`。

例：e3（tier 3）下 battle_helper_1 → level 2, attack 7；e1（tier 1）下 battle_ally_1 → 14/14/4。

### 3.2 大厅对战（事件对战）

接受选项（`duel_accept`）时 Events 会：

```gdscript
# 已 app.close_modal(false) 关闭事件对话框
var eb := {"event_id": "hall_duel_1", "level": 1, "title": "斗笠刀客 · 下战书"}
var params := {"enemy_id": "duel_1", "event_battle": eb, "cycle": GameState.get_cycle()}
if app.has_method("open_dice_roll"):
    app.open_dice_roll("掷骰定先手", "江湖战书 · 事件等级 1", func(first_side: int):
        params["first_side"] = first_side
        app.show_screen("battle", params))
else:
    params["first_side"] = 0
    app.show_screen("battle", params)
```

即 `params = {enemy_id, event_battle:{event_id,level,title}, cycle, first_side}`；与 lead 的 BattleScreen 已对齐。

**胜利**：lead 的 BattleScreen 调用 `Events.apply_duel_win(event_battle)`（不要再 `claim_victory`）。
返回 `{lines, loot}`；`loot` 是 `GameState.add_loot` 的汇总再加 `xp` 字段。
**失败**：lead 调 `Events.apply_duel_loss(event_battle)`（不要 `record_defeat`），返回 `{lines, fate_lost, resources_lost}`。
两者都不写 `defeated` / `cycle_defeated`；会 `stats.battles += 1`（胜还 `stats.wins += 1`），并写 `event_flags[duel_won_/duel_lost_+event_id]`。

**duel_reward_preview(level)**（纯计算，不改存档；level 会 clamp 1..5）返回：
`{level, fate, coins, xp, ingredient_count, mineral_count, equipment_chance, text, short, lines}`。

| level | fate | coins | xp | 药材 | 矿物 | 装备概率 |
|---|---|---|---|---|---|---|
| 1 | 4 | 20 | 22 | ×1 | ×1 | 15% |
| 2 | 6 | 26 | 30 | ×1 | ×1 | 20% |
| 3 | 8 | 32 | 38 | ×2 | ×1 | 25% |
| 4 | 10 | 38 | 46 | ×2 | ×2 | 30% |
| 5 | 12 | 44 | 54 | ×2 | ×2 | 35% |

公式：`fate = 2 + lv*2`；`coins = 14 + lv*6`；`xp = 14 + lv*8`；`equip_chance = 0.10 + 0.05*lv`。
药材/矿物随机：lv<=2 用低阶药/铁矿石·赤铜矿；lv3 起中高阶；lv>=4 另可掉 灵玉/星陨铁。
装备：`tier = clamp((lv-1)/2, 0, 2)` → `ExpansionData.equipment_pool_for_tier(tier)`，`quality_cap = min(3, tier+1)`。

**失败 / 拒绝的扣罚**：
- `apply_duel_loss`：`lose_fate(1 + (level>=3 ? 1 : 0))`，再随机扣 1 份**药材或矿物**（不是装备）。
- 选项「拒绝」（duel_decline / help_decline / 通用 decline，含试炼里“绕道而行”）：`lose_fate(1 + (level>=4 ? 1 : 0))` + 随机扣 1 份药材或矿物。
- 若身无长物：只扣机缘故 0 时给出「身无长物…」文案（不报错，不扣负）。

### 3.3 战斗事件：helper / 欺骗者 / 敌方援手

`maybe_battle_event(battle, force_id="")`：
- lead 在 `_maybe_trigger_battle_event` 调（回合 2+、非 LAN、非 secret、非 event duel、无 modal）。
- 返回 true 时已打开 EventDialog。成功进入选项时调：
  - helper → `battle.apply_battle_helper(helper)`，并 `battle.set_meta("event_helper", helper)`；
  - ally → `battle.apply_battle_ally(ally)`，并 `battle.set_meta("event_ally", ally)`。
- `battle.set_meta("events_battle_done", true)` 保证每场最多一次（lead 的 `_battle_event_done` 也会拦）。
- `helper.scam == true` 的「欺骗者」在战斗中**照常助战**（`scam` 只是记录，BattleModel 的 helper_attack 事件带 scam）。
  后果在胜利后：lead 用 `state.helper`（= meta event_helper）调 `Events.apply_helper_result(helper)` 一次。
- 选项：helper 事件 2 选（请其相助 / 谢绝）；ally 事件 3 选（迎战→apply_battle_ally、花 coins 化解、花 fate 化解；
  `cost` 不够时该选项禁用并显示「不可选：…」）。

**apply_helper_result(helper) → {lines, ...}**：
- 真助手（`scam=false`）：`fate + (1+level)`、`coins + (4+4*level)`；`level>=2` 另赠 1 味随机药材
  （chilingzhi/hantanlian/xuejiecao/zhusha）。返回 `{lines, loot}`。
- 欺骗者（`scam=true`）：偷走 `min(当前银两, 6+4*level)` 银两，`lose_fate(1 + floor(level/2))`；不会扣成负数。
  返回 `{lines, scam:true, coins_lost, fate_lost}`。
- 空 helper 返回 `{lines: []}`。

### 3.4 试炼专属事件：play_trial_event

```gdscript
Events.play_trial_event(app, trial_id, on_done: Callable) -> bool
```

- 每个 trial_id 专属事件池 3 条（`trial_id/trial_key`）；无效 trial / 无效 force id → false（调用方可回退 loot）。
- **选完选项即发奖**（`GameState.add_loot`），随后对话框进入「后话」页；玩家点「继续」时：
  先 `app.close_modal(false)` 再**同步** `on_done.call()`。
- 对话框 `allow_close=false`（不显示「离开」；Esc 被对话框 `_input` 吞掉），避免误关跳过 `on_done`；
  若被外部强关（如 Android 返回键），`tree_exiting` 兜底 `call_deferred(on_done)`，保证只调一次。
- 秘境节点的奖励与 `secret_node_cleared` 仍由 SecretRealmScreen 的 `on_done` 回调负责（现有接线已如此）。
- 试炼事件不设 once_flag（可跨周重复），但未见过的权重 ×3、避开上一次。
- 可选第 4 参数 `force_event_id` 供 QA 指定池内事件；`debug_force_trial_event(app, trial_id, on_done, event_id)`。

### 3.5 求助售卖（动态选项）

`help_sell` 在准备选项时动态替换：
- 药材/矿材：取库存中 `GameState.get_sell_price(...)` 最高的一种 → 报价 = **2 × 市价**，机缘 +2；
- 装备：取**未装备**装备中市价最低的一件 → 报价 = `max(base+1, round(base*1.5))`，机缘 +2；
  文本显示「售出【青锋剑】（凡品）—— 银两 +N、机缘 +2」；
- 没有可卖物 → 出现一个禁用的「（囊中并无可卖之物）」选项（仍可选婉拒）。
- 结算走 `GameState.sell_item` 后再补差价/补机缘；并抵消 `sell_item` 自增的 `stats.shop_trades`（**不算商肆交易**）。

### 3.6 事件 flags（彩蛋 / 剧情链）

全部在 `GameState.data.event_flags` 里（Events 读写并 save + state_changed）：

| flag | 写 | 读 |
|---|---|---|
| `beggar_kindness` | hall_beggar_1/2 的施舍/分粮/教把式选项 | 解锁 hall_story_4「老丐的谢礼」 |
| `beggar_gift` | hall_story_4 任一选项（once） | 该事件不再出现 |
| `story_teahouse` | hall_story_1 选 1/2 | 解锁 hall_story_2；同时 once 屏蔽 story_1 |
| `story_well` | hall_story_2 任一选项 | 解锁 hall_story_3；once 屏蔽 story_2 |
| `story_sword` | hall_story_3 任一选项 | once 屏蔽 story_3 |
| `story_tree` | hall_story_5 任一选项 | once 屏蔽 story_5 |
| `alchemy_smoke` / `alchemy_ash` | 对应炼药事件任一选项 | once 屏蔽对应事件 |
| `seen_<event_id>` | 每次弹出自动 +1 | 试炼未见权重；QA 统计 |
| `duel_accepted_<id>` / `duel_won_<id>` / `duel_lost_<id>` | 大厅对战各阶段 | QA / 履历 |
| `battle_helper_taken` / `battle_ally_taken` / `helper_true_count` / `helper_scam_count` | 战斗事件 | QA |
| `_hall_skip_left` / `_alchemy_skip_left` / `_hall_last_id` / `_alchemy_last_id` / `_battle_last_id` / `_trial_last_<trial>` | 冷却与去重 | Events 内部 |

`stats.events_seen` 在每次 EventDialog 弹出时 +1（hall / alchemy / trial / battle 都算）；
`stats.battles` / `stats.wins` 在事件对战胜/负时计入（不写 defeated），`stats.shop_trades` 不因求助售卖增加。

## 4. QA / Force 速查

```gdscript
var Events = get_node("/root/Events")
Events.auto_enabled = false          # main 在 --qa 时已自动设 false（只拦自动弹）
Events.debug_reset_auto()             # 清冷却/上一次记录
Events.debug_reset_flags()            # 清 event_flags（剧情链重置）
Events.debug_reset_flags("story_")    # 只清前缀
Events.set_debug_seed(1234)          # 固定随机（事件池权重 / 奖励抽）

# 大厅 / 炼药：force=true 随机一条合资格事件；传字符串强制指定 id（绕过 min_level / flag）
Events.maybe_hall_event(app, "hall_duel_1")
Events.debug_force_hall_event(app)                  # 随机一条
Events.debug_force_hall_event(app, "hall_story_2")  # 指定
Events.debug_force_event(app, "trial_qingluo_spring", func(): pass)   # 按 id 自动分派

# 试炼（on_done 回调在「继续」时同步触发）
Events.play_trial_event(app, "trial_qingluo", func(): pass)
Events.debug_force_trial_event(app, "trial_qingluo", func(): pass, "trial_qingluo_spring")

# 战斗（battle = BattleScreen；必须已 set app、_enemy_id）
Events.debug_force_battle_event(battle, "battle_helper_1")   # 清 meta 后强制
Events.debug_force_battle_event(battle, "battle_scam_1")
Events.debug_force_battle_event(battle, "battle_ally_1")
# 也可从 battle 入口：app.show_screen("battle", {"enemy_id":"e1", "force_battle_event":"battle_helper_1"})
#   → BattleScreen._battle_event_forced → Events.maybe_battle_event(self, force_id)
```

**对话框 QA 辅助**（`var dlg = Events.get_active_dialog()`）：

```gdscript
dlg.debug_phase()             # "dialogue" / "choices" / "outcome" / "done"
dlg.debug_text()              # 当前对话/后话文字
dlg.debug_skip_dialogue()    # 一路「继续」到选项页；返回 "choices"
dlg.debug_choose(i)          # 点第 i 个选项；返回新 phase（"outcome" / "done" / "choices"）
dlg.debug_continue_outcome() # 后话页点「继续」→ 关闭；试炼事件此时触发 on_done
dlg.debug_advance()          # 推进一步对话
```

注意：接受大厅对战选项后对话框会被外部关闭（返回 phase "done"，`external=true`），随后 Events 调
`app.open_dice_roll(...)`；QA 可读 `app.dice_calls` / 自己实现 `open_dice_roll` 并 `cb.call(first_side)`。
试炼/大厅等普通选项走 `outcome` → `debug_continue_outcome()`。

`detail`: 对话框没有 `class_name`，由 `EventDialogScript = preload("res://scripts/ui/event_dialog.gd")` 创建；
事件数据引用 `EventData` 全局类名（class_name），events.gd 用 preload 别名 `ED`，不依赖 class cache 的先后。

## 5. 自检 / 测试

- `EventData.validate()` → `[]`（45 条，必填字段齐全，id 唯一，大厅>=8 / 战斗>=6 / 试炼各>=2 / 炼药>=3）。
- 无头联动探针（临时镜像工程，完整 autoload + 真 EventDialog + fake app/battle）：**181 PASS, 0 FAIL**。
  覆盖：数据校验、auto_enabled=false 不弹、force 指定/强制、大厅对战→骰子→battle params→apply_duel_win/loss、
  拒战惩罚、乞讨者、剧情 flags 链、等级门槛、求助卖药材/装备/矿材、试炼事件（on_done 同步 + 外部关闭兜底）、
  helper 缩放/apply_helper_result（真/欺骗者）、ally 缩放、ally 花钱化解、战斗事件每场一次、炼药事件、
  禁用选项、hall 自动概率（45% + 冷却 2，80 次触发 20 次且无连续）、events_seen 计数、event_log。
- 另外 `godot --headless --path <proj> --quit-after 20` 跑过真实 main 场景，Events autoload 正常加载、无脚本报错。
- 未改动他人文件；未改 project.godot（Events autoload 由 lead 加入）。

## 6. 口径与注意

- `event.level` 同时是 UI 星级与对战奖励档（1..5）；大厅战书等级即 duel_1..4 的 1..4。
- 自动概率是「每次调用」而非「每次进 hub」：lead 每次进入 hub 调一次 `maybe_hall_event`（hub `_ready` deferred +0.8s）。
  若同一屏幕重复调用会多掷一次（冷却仍会拦住）。
- 概率/冷却/上一场 id 持久化在 `event_flags` 的 `_…` 键里；`debug_reset_flags()` 也会清掉它们，之后请补 `debug_reset_auto()`（或直接调它）。
- 大厅 dialog 在对话阶段可「离开」(关闭，无副作用、不算拒绝)；进入选项页后不显示离开，必须选一个（选项的拒绝才扣罚）。
- 试炼 dialog 无「离开」；ESC 被拦截。若系统返回键仍强关，走 tree_exiting 兜底 on_done（此时未选选项、不发奖）。
- battle dialog 也可「离开」= 无视该次奇遇（不回退概率）；helper/ally 只有点接受才 apply。
- 战斗事件在 EventDialog 打开期间：modal 层挡住点击，BattleScreen 现有 `app.has_modal()` 检查会拦住别的 modal；无需额外暂停。
- 事件对战中 `maybe_battle_event` 不会被调用：lead 的 `_maybe_trigger_battle_event` 对 `_event_battle`/`_secret_ctx` 直接 return。
- `apply_helper_result` 没有内部防重入；lead 的 `_helper_reward_done` / `_reward_claimed` 已保证调用一次。
- `debug_force_battle_event` 会清本场 `events_battle_done` meta 后重新弹；`battle._battle_event_done` 仍由 lead 的 BattleScreen 逻辑管。
- 所有存盘写入走 `GameState.save_game()` + `state_changed.emit()`；测试用 `WUXIA_SAVE_PATH` 隔离。
- 未实现：事件内直接给装备展示图 / 声效（复用 UIStyle.button 的 ui_hover/ui_click）；`helper.share` 为预留字段（当前不参与结算）。
