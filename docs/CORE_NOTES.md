> **v2.0.0 增补**：局域网现在支持三骰定先手（双方各 3 枚 d6，总点大者先手）与双方 loadout（按方 `metas`、`pill_bags`；`use_pill` 支持 side 0/1）。下文 v1.1 中「LAN 忽略 meta / 禁用丹药」等描述已被 v2 取代；请以 `docs/V2.0_NOTES.md` 与 `docs/CORE_CONTRACT.md` 为准。

# 战斗核心 BattleModel / EnemyAI 实现说明（CORE_NOTES）

> 对应契约：`docs/CORE_CONTRACT.md`。本文记录实现、事件语义、测试结果，以及契约里没有钉死、
> 由实现选定的口径——UI 与联机请以本文为准对齐。

## 1. 交付文件

| 文件 | 内容 |
|---|---|
| `scripts/core/battle_model.gd` | `class_name BattleModel extends RefCounted`，全部战斗规则、状态、被动、meta、丹药、AI 流程、LAN 切换、public_state、战报 |
| `scripts/core/enemy_ai.gd` | `class_name EnemyAI extends RefCounted`，纯静态意图选择器（不依赖 GameData / BattleModel） |
| `tests/test_battle_model.gd` | 无头自动化测试，605 条断言，覆盖 A–K 共 11 组 |
| `docs/CORE_NOTES.md` | 本文件 |

未修改 `scripts/data/game_data.gd`、`project.godot` 以及任何他人文件。GameData 的字段与契约描述一致，
未发现缺字段，无需兼容补丁：HEROES 用 `hp/qi/face/name/start_deck`；ENEMIES 用 `hp/face/background/name/intents/pattern/specials`；
CARDS 用 `name/type/cost/effects/exhaust`；PILLS 只用 `name` + `GameData.get_pill_effects/get_pill_description`；
状态中文名用 `STATUS_INFO[name]`，品质名用 `QUALITY_NAMES`。`BattleModel` 用 `preload(...)` 别名（`GameDataScript` / `EnemyAIScript`）
而不是靠全局 `class_name`，不依赖任何 autoload，命令行 `--script` 直接可跑。

运行过一次 `godot --headless --path <proj> --import` 让 `.godot/global_script_class_cache.cfg` 收录 `BattleModel` / `EnemyAI`，
因此 UI 里可以直接写 `BattleModel.new()` / `EnemyAI.condition_met(...)`。

## 2. 测试命令与结果

```powershell
& godot --headless --path . `
  --script res://tests/test_battle_model.gd
```

最近一次（2026-12-15）：`SUMMARY: 605 PASS, 0 FAIL` → `RESULT: ALL PASS` → **exit 0**。
有断言失败时打印 `[FAIL] ... (expected=..., actual=...)` 并 `quit(1)`。
测试全程不读写存档 / 不触碰 autoload / 不依赖 UI。

覆盖分组：
- **A** setup：三英雄初始 HP、手牌 5、抽牌堆 5、总数 10、内力 3、状态六键、五类计数、state 必需字段、seed 可复现、默认/自定义名字。
- **B** 出牌：扣费、伤害/护盾、先扣 block、各类失败不改 state、抽牌（逐张 draw 事件）、手牌上限 10、洗牌、回合结束弃牌、exhaust。
- **C** 状态：力量、虚弱、易伤、回合结束 weak/vulnerable −1、中毒、回春先于中毒、定身（敌我双方）、净化（stun 不动）。
- **D** 三个英雄被动：mo 首剑 +3（只加第一个 attack 效果、非剑招不消耗、每回合重置）；su 首丹 +2（每回合重置）；qing 首盾 +2（与 start_block 叠加、每回合重置）。
- **E** 九个 meta：max_hp、start_strength、start_regen、enemy_start_poison、draw_bonus、attack_bonus、first_attack_bonus、pill_heal、start_block；含公式顺序、叠加、仅 AI side0。
- **F** 丹药：回春丹四档 quality（8/11/14/18）、每回合限一次、失败不改 state、铁骨/淬毒/凝神/清心各效果、用丹不计出牌数。
- **G** cond：played_at_least、played_type、status（含 s08 "先施毒后判毒" 的执行当下检查）。
- **H** 敌人 AI：6 敌初始 intent；e1 循环；e5 low_hp + 不连续重复；e3 player_block + pierce 无视护盾；e6 turn_3；四类 when 边界；合成敌人的 player_poisoned；desc 估算。
- **I** 胜负：击杀立即 game_over、致死一击后停止后续 effect、失败、回合开始中毒致死（双方）、死亡后拒绝操作。
- **J** LAN：setup、active 切换、双端抽牌/内力、public_state 隐藏与深拷贝、双端 mo/qing 被动、meta 不生效、丹药被拒、stun 自动跳过切回。
- **K** 杂项：40 条日志上限、get_state 引用、重复 setup、内力无上限。

## 3. setup 与 state 细节

- AI：`heroes=[hero_id, enemy_id]`、`names=[player_name 或 无名少侠, 敌人 name]`、`faces=[hero.face, enemy.face]`、
  `background=enemy.background`、`enemy_id=e1..e6`、`max_hp[0]=hero.hp+meta.max_hp`（hp 同步）。
- LAN：`heroes=[hero_id, opp_hero_id]`、`names=[player_name/opp_name，空则用英雄 name]`、`faces` 为两位英雄 face、
  `enemy_id=""`、`enemy_intent={}`、`background="res://assets/art/backgrounds/battle_bamboo.png"`。
- `max_qi=[hero.qi, hero.qi]`（当前数据均为 3）。
- **初始牌堆会先用 rng 洗牌**（Fisher-Yates）。给了 `seed` 同 seed 完全可复现；没给 `seed` 则 `rng.randomize()`。
  洗牌只洗自己的 start_deck，不改变总数 10。抽牌堆「顶」= 数组末尾（`pop_back`），洗弃牌堆也用同一个 rng。
- uid 规则：`s{side}_{start_deck 下标}`（如 `s0_4`），全局唯一；弃牌/消耗/手牌保留原 uid。
- `round` 初始 0，setup 的首次 `_begin_turn(0)` 把它加到 1；之后只有 side0 每次新回合 +1。侧1 回合不+。
- `qi` 初始 `[3, 0]`：side1 到它自己的回合开始才恢复为 3（`max_qi` 两侧都是 3）。UI 显示对方未回合内力为 0 属正常。
- 初始 `types_played_this_turn` 每侧都是含五个类型键、值为 0 的字典；`statuses` 六键齐全为 0。
- `hand_counts` 在每次手牌变化后同步。
- `log` 初始已有 `—— 第 1 回合 · 你的回合 ——` 一条；上限 40（超出 `pop_front`）。
- `meta` 在 state 里另存一份 `state.meta`（LAN 为 `{}`），方便调试；另有内部字段 `enemy_pattern_index`、`enemy_last_intent_id`（UI 忽略）。
- 非法 hero_id/enemy_id 不崩：AI 回退到 `mo`/`e1`，LAN 对手回退 `su`（与 hero 不同），hero 回退 `mo`。正常调用不会走到。
- 重复 `setup()` 会完整重建 state / rng。`get_state()` 返回 state 引用本身。

### 初始 meta 的发放时机（重要）

初始 `_begin_turn(0)` 先结算（清 block、回春/中毒、定身、抽牌、内力），**之后**才发放开局 meta：
`start_strength` → `start_regen` → `start_block`（触发 qing 被动，+2 也计入）→ `enemy_start_poison`；初始意图在此后选择。
原因：`start_block` 若在 turn_start 前发放会被「清空 block」清掉；`start_regen` 若在初始 turn_start 前发放，满血时会被立刻回复 0 并消耗 1 层。
所以 setup 返回后 `statuses[0].regen == start_regen`、`block[0] == start_block (+2 if qing)`，到下一个自己的回合才开始回春/扣层。

> `start_block` 按契约「首回合开始获得护盾」实现为**只有第 1 回合**发放一次（不是每回合）；新回合清空后不会重新获得。
> 若设计意图其实是「每回合开始获得」，请 lead 明确，改动点只有 `_apply_start_bonuses` / `_begin_turn`。

## 4. 回合流程（严格顺序）

`_begin_turn(side)`：
1. side==0 → `round += 1`；`active = side`；重置该方回合标记（`first_sword_used/first_block_used/first_pill_used=false`、`cards_played_this_turn=0`、`types_played_this_turn=全0`；side0 还重置 `pill_used_this_turn=false`）。
2. `turn_start {side, round}` + 一条回合标题战报。
3. `block[side] = 0`。
4. 回春：若有 N 层 → `heal` 实际回复（封顶 max_hp）→ `status regen -1`（heal 日志）。
5. 中毒：若有 N 层 → 直接扣 N 血（`damage.source="poison"`, `blocked=0`）→ 死亡则立即 `winner=对方` + `game_over` 并停止（不再减层/抽牌/回内力）；没死则 `status poison -1`。
6. 定身：若 stun>0 → `stun_skip {side, stun}` → `status stun -1` → 直接 `_finish_turn`（见下）→ 返回「本回合不能行动」。**不抽牌、不回内力**。
7. 抽牌：5 + `meta.draw_bonus`（仅 AI side0）。逐张 `draw`，抽牌堆空就洗弃牌堆（`shuffle`），手牌 10 上限多出不打。
8. 内力：设为 `max_qi[side]`，与旧值不同才发 `qi {side, delta: new-old}`（不先发清零事件）。「先清零再设为3」等价于最终置 3；无上限只对 `gain_qi` 生效。

`_finish_turn(side)`：`turn_end {side}` → 弃全部手牌（`discard {side, cards, uids}`）→ weak>0 则 -1、vulnerable>0 则 -1（各发 `status` delta=-1）→ 重置该方回合标记（side0 同时复位 pill 标记）。

AI `end_turn()`（side0 调用）循环：finish(0) → 开始 side1 → 结算意图 → finish(1) → **选下一个意图并发 `intent`** → 开始 side0（round+1）→ 返回。
若 side1 被 stun：`turn_start(1)` → `stun_skip` → `turn_end(1)` → 直接开始 side0（照常 round+1、抽牌、回内力）。
若 side0 被 stun：结束后会先跳过 side0 的下一回合，敌人**再行动一次**，然后进入下一个可行 side0 回合（round 会 +1 两次）。
中途任何 hp≤0 立刻 `winner` + `game_over` 且停止后续步骤（可能停在 active=1）。**game over 后请只读 `winner`，不要依赖 `active`。**

LAN `end_turn()`：结束当前 active 方 → `_begin_turn(1-active)` 直接执行对方的回合开始（抽牌、内力、回春/中毒、stun）。不自动结算「对方的一次攻击」。
若对方被 stun：它被跳过（turn_start→stun_skip→turn_end），然后再次 `_begin_turn(原方)`（若回到 side0 则 round+1）。
LAN 的 `round`：side0 结束后先到 side1，round 仍不变；只有 side0 新回合才 +1。

## 5. 出牌与效果结算

- `can_play_card(uid)` → `{ok, reason, cost}`。reason 取值：`""`、`战斗已结束`、`当前不是你的回合`（uid 在对方手里）、`手牌中没有这张牌`、`内力不足`、`卡牌数据不存在`、`尚未开始战斗`。
  — 注意：API 没有 for_side 参数，「当前不是你的回合」只在 uid 恰好在非 active 方手里时出现；否则是「手牌中没有这张牌」。
- `play_card(uid)` 校验同 `can_play_card`；失败 `{ok:false, error, events:[], state}` 且 state 原样不变。成功按序：
  1) 从手牌**移除**（所以 draw 的上限按移除后的手牌数算）→ 扣费（`qi` delta=-cost，若 cost!=0）→ 依次发事件与 effect。
     事件顺序：`play_card` → `qi`（扣费，cost!=0 时）→ 各 effect 事件 →（`exhaust`）→ `cards_played_this_turn += 1` / `types_played_this_turn[type] += 1` → 卡进 `discard_pile` 或 `exhaust_pile` → 战报。
  2) 若卡 type=剑招 且 `first_sword_used[side]==false`：置 true，本牌的第一个「实际执行」的 attack effect 获得首剑加成。
  3) 逐个 effect 结算，每个 effect 前先检查 `cond`（当下检查）；**effects 顺序不重排**。
  4) 中途死亡：立即 `game_over` 并结束后续 effect；但已打出的这张牌仍会进弃牌/消耗堆、计数仍 +1、战报仍写（「停止后续结算」只停 effect 与回合流程）。
- `exhaust:true` → `exhaust_pile`（+ `exhaust` 事件）；否则 `discard_pile`。消耗牌不进弃牌堆，不会被洗回。
- 手牌上限 10：draw 时若手牌已达 10 直接停，不弃牌；抽牌堆/弃牌堆都空时静默停（无 draw 事件）。
- `draw` 事件是**每张一个**：`{side, cards:[card_id], uids:[uid]}`（`cards` 长度为 1；`uids` 是附加字段）。

### 伤害公式（逐段）

```
x = effect.value + statuses[attacker].strength
if attacker.weak > 0:          x = floor(x * 0.75)
if target.vulnerable > 0:      x = floor(x * 1.5)
if actor == 0 and mode == "ai": x += meta.attack_bonus
if 该效果是「本回合首张剑招」的第一个 attack effect:
    if heroes[actor] == "mo":   x += 3
    if actor == 0 and mode == "ai": x += meta.first_attack_bonus
x = max(0, x)
```
- 先扣 block 再扣 hp：`blocked = min(block, x)`；`hp_loss = min(hp, x-blocked)`；hp 不为负。每段单独结算（同一 attack effect 的 `hits/times` 也逐段；数据用重复 attack effect，`hits` 只是额外兼容）。
- `ignore_block:true`：完全跳过 block（block 不减少，blocked=0），其余加成/易伤/虚弱照常。e3 的 pierce 因此会吃它的 strength。
- `attack_bonus` 仅 AI side0（对 side0 的所有 attack effect，每段）；不作用于敌人；LAN 不生效。
- `first_attack_bonus` 只加在「首张剑招的第一个 attack effect」的每段上，一次；非剑招牌不消耗标记；若带 cond 的首个 attack 被跳过，由下一个实际执行的 attack effect 拿加成（现有数据无此情况）。
- 若首张剑招没有任何 attack effect，也会消耗 `first_sword_used`（「第一张剑招牌」的字面）。
- `lose_hp`：无视 block 直接扣目标 hp（默认目标=self；e5 blood_sacrifice 的 target 无字段 → 扣自己）。
- 中毒的回合开始扣血同样 `blocked=0`，不碰 block；用 `damage.source="poison"` 表示。

### 其他 effect / 状态

- `block`：先加 value 发一个 `block`，再判断 qing 被动：若 target 是 qing 且 `first_block_used[target]==false` → 置 true，再 +2 并发**第二个** `block {amount:2, passive:true, source:"qing_passive"}`。两个事件相加就是总护盾；`amount` 是本次增量，不是总值。
  开局 `start_block` 与丹药给的护盾同样走 `_gain_block`（所以也触发、也消耗 qing 被动）。
- `heal`：封顶 max_hp，`heal.amount` 是**实际**回复量（满血时可能为 0，但事件仍会发）。
- `status`：`delta` 是实际增减量（负数用于回合结束 -1 / clean），`value` 是变化后总层数（附加字段）。layers 不会低于 0。
- `cleanse`：把 `weak/vulnerable/poison` 清零（`stun`、`strength`、`regen` 不动）。会对被清掉的每项先发 `status delta=-n`，再发 `cleanse {side, removed:{weak:n,...}}`。
- `gain_qi`：`qi = max(0, qi + value)`，不设上限；与旧值不同才发 `qi {side, delta, value}`。回合开始会把 qi 重设为 3（超出部分丢失）。
- `weak/vulnerable` 在**该状态所在方自己的回合结束**时各 -1（只减行动方自己的）；回合开始不清。
- 回春 = 当前层数回复，然后 -1；中毒 = 当前层数掉血，然后 -1；定身 = 跳过下个自己的回合，然后 -1。

### cond（逐 effect 当下检查）

- `{"type":"played_at_least","value":N}` → `cards_played_this_turn[actor] >= N`（不含当前牌：计数在 effects 后才 +1）。
- `{"type":"played_type","value":"剑招","min":N}` → `types_played_this_turn[actor][value] >= min`。
- `{"type":"status","target":"opponent"|"self","status":"poison","min":N}` → 相对行动方目标当前层数 >= min（执行到该条时再读，所以 s08 施毒后第二条 cond 立刻成立）。
- 未知 cond 类型 → 视为不成立（跳过该 effect）。无 cond 或空字典 → 执行。敌人 intents 理论上也可带 cond（数据没有）。

### 英雄被动（AI 与 LAN 都生效，按 `state.heroes[side]`）

- `mo`：每回合第一张剑招 → 其第一个 attack effect 每段 +3（`first_sword_used[side]`）。
- `su`：每回合首次 `use_pill` 成功 → 结算完丹药效果后额外 `_heal(0,2)`（`source:"su_passive"`）。`first_pill_used[0]` 无论英雄都置 true。
- `qing`：每回合首次获得护盾 → 额外 +2（走 `_gain_block`，`first_block_used[side]`）。
- AI side1 的 heroes[1] 是敌人 id，不匹配任何英雄 id，所以没有英雄被动。

### meta（只在 `mode=="ai"` 的 side0 生效；LAN 即使传 meta 也完全忽略）

`max_hp`（max_hp 与初始 hp 同加）、`start_block`（仅首回合，见上）、`start_regen`、`attack_bonus`、`first_attack_bonus`、`start_strength`、`pill_heal`（每次用丹成功后额外 `_heal`；su 被动先 +2 再 +pill_heal；不足 1 的 int 当 0 忽略）、`enemy_start_poison`（对 side1 加 poison）、`draw_bonus`（每回合抽牌 5+N）。

### 丹药 `use_pill(pill_uid, pill_id, quality)`

校验顺序：AI 模式 → winner==-1 → active==0 → `pill_used_this_turn==false` → quality 0..3 → `PILLS.has(pill_id)`。
错误文案：`联机模式不能使用丹药`、`战斗已结束`、`当前不是你的回合`、`本回合已服用过丹药`（契约原文）、`丹药品质无效`、`丹药不存在`。
成功后：`pill` 事件（含 `pill_uid`、`pill_id`、`name`、`quality`、`quality_name`）→ 置 `pill_used_this_turn=true`、`first_pill_used[0]=true`（记下 was_first）→ `GameData.get_pill_effects(pill_id, quality)` 逐条走同一个 `_apply_effects` → 未因丹死亡时：若是 su 且 was_first → heal 2；若 meta.pill_heal>0 → heal N → 战报 → 若死亡补 `game_over`。
`use_pill` 不计 `cards_played_this_turn`，不触发 `first_sword`。

### 敌人 AI（enemy_ai.gd）

- 状态里保存 `enemy_pattern_index`（**上一个用过的 pattern 下标**，初始 -1）与 `enemy_last_intent_id`（**上一次实际用过的意图 id**，初始 ""）。
- `choose_initial`：把上面两个重置后走同一 `_choose`：先按顺序检查 specials（condition_met 且 intent != last_intent 且该 intent 存在）→ 命中即选；否则 `idx=(pattern_index+1)%n` 取下一个合法 pattern；初始即 pattern[0]。
- `choose_next`（敌人每次行动后调用）：特殊优先，同一 special 不会连续两次（因 `sid == last_id` 跳过）；选 special 时 `enemy_pattern_index` 不动 → 下次 fallback 从「上次 pattern 的下一项」继续。
- `when` 判定（enemy_side=1）：`low_hp` = hp <= max_hp*0.45（浮点）；`player_block` = block[0] >= 8；`player_poisoned` = statuses[0].poison >= 3；`turn_3` = round % 3 == 0。未知 when → false。
- `enemy_intent` 快照字段：`id,name,desc,icon,effects`（深拷贝）+ 附加 `damage_estimate`。
- `desc`：数据原文；若力量/虚弱/易伤使估算攻击总伤害 ≠ 各 attack 的 value 之和，则在末尾追加 `（当前约 X 点）`。估算只算 attack value+strength→weak→vuln，忽略 cond/attack_bonus（敌方无这些）。
- 敌人被 stun 跳过时**不行动、也不重新选意图**（`enemy_intent` 保持原样）；`last_intent_id` 也不变。
- `enemy_action {side:1, intent_id, name}` 在结算 effects 之前发；`intent {side:1, intent}` 在 finish(1) 之后、下一个 turn_start(0) 之前发。
- 若意图为空/敌人没有 pattern：照常过回合，不报错。
- 初始选择也会先检查 specials（契约允许）；目前数据开局不可能满足（start_block 叠 qing 最多 6 < 8）。

### LAN 与 public_state

- LAN setup 后：side0 已抽 5，**side1 手牌为 0、抽牌堆 10**（等 side1 回合开始才抽 5、qi 3）。双方牌堆总数各 10。
- `get_public_state(for_side)`：`state.duplicate(true)`，把 `hands[1-for_side]` 换成同数量 `{uid:"_hidden_"+原uid, id:"hidden"}` 占位；`hand_counts` 保留真实数量；其余字段（含 draw_pile / discard_pile / exhaust_pile / log / enemy_intent / enemy_pattern_index 等）原样。传非法 for_side 就原样深拷贝不隐藏。
- **LAN 提醒**：契约只要求隐藏手牌；`get_public_state` 没有隐藏抽牌堆/弃牌堆里的 id，也没隐藏 log。若 UI 会展示牌堆明细，联机时会泄露信息（当前契约口径如此，没有私自改）。另外 `end_turn()` 返回的 events 含下一位行动者的 `draw {cards:[id]}`（以及洗牌等）——**联机时不要把原始 events 原样广播/展示给对方**，只广播 `get_public_state(1)` 的 state（或过滤掉对方抽牌 id）。
- `LAN end_turn` 不检查 active；返回成功后 `active` 已切换为对方；调用者读完 `state.active` 即可。
- `use_pill` 在 LAN 一律返回 `{ok:false,error:"联机模式不能使用丹药"}` 且不改 state（因此 su 的「首次用丹 +2」在 LAN 没有可触发的路径——这是契约「LAN 不使用丹药」与「LAN 双方英雄被动都生效」之间的空档，已在下面记录）。
- 推荐房主权威模型：房主 `bm` 调 `setup(mode:"lan",...)`；房主 UI 看 `bm.get_public_state(0)`，网络发给客人 `bm.get_public_state(1)`。客人把收到的 state 存着渲染即可；若要把 state 塞给客人端本地的 `BattleModel.state` 来复用 `can_play_card`/`get_effective_cost` 也行（LAN 逻辑只看 state）。客人动作（`play_card(uid)` / `end_turn()`）交给房主执行后回传 public state。
- `get_public_state` 里 `hands[opp]` 仍有与手牌同数量的占位（id hidden）——显示对方手牌数请用 `hand_counts`。

## 6. events 一览（按字段）

| type | 字段 | 说明 |
|---|---|---|
| `turn_start` | `side, round` | 回合开始（含被 stun 的回合；先于状态结算） |
| `turn_end` | `side` | 回合结束（被 stun 跳过的回合也有） |
| `draw` | `side, cards:[id], uids:[uid]` | 每抽到一张发一个 |
| `shuffle` | `side, count` | 抽牌堆空、弃牌堆洗回时（随后才有 draw） |
| `play_card` | `side, card_id, name, uid, cost, card_type` | 出牌（在扣费 qi 事件之前） |
| `damage` | `target, amount, blocked, hp_loss, source` | source ∈ attack/poison/lose_hp；amount=结算的伤害（扣盾前），hp_loss=实际掉血（封顶） |
| `block` | `target, amount, source?`；qing 被动另有 `passive:true, source:"qing_passive"` | amount 是本次增量（多条相加得总护盾） |
| `heal` | `target, amount, source?` | amount=实际回复量（封顶后，可能 0） |
| `status` | `target, status, delta, value` | delta 可为负（回合结束 -1 / clean）；value=变化后层数 |
| `cleanse` | `side, removed:{weak,vulnerable,poison}` | 在被清项 status 负 delta 之后 |
| `lose_hp` | `side, amount, requested` | 只有 lose_hp 效果发；amount=实际扣血，requested=效果值；同时另有 damage(source=lose_hp) |
| `qi` | `side, delta, value` | 扣费/加气/回合开始改变量；无变化不发 |
| `enemy_action` | `side:1, intent_id, name` | 在意图 effects 之前 |
| `intent` | `side:1, intent:{...}` | 选好下一个意图之后（在 turn_end side1 之后、turn_start side0 之前） |
| `pill` | `side:0, pill_uid, pill_id, name, quality, quality_name` | 用丹：第一事件 |
| `stun_skip` | `side, stun`（跳过前层数） | 后面紧跟 `status stun -1`，随后 `turn_end` |
| `game_over` | `winner` | 一次操作最多一个，通常在最后 |
| `discard`（附加） | `side, cards:[id], uids:[uid]` | `turn_end` 之后；回合结束弃手牌 |
| `exhaust`（附加） | `side, card_id, uid` | 出牌进消耗堆时 |

UI 建议：血条/护盾/内力最终值一律以返回的 `state` 为准；`damage` 用 `hp_loss` 做血条动画、`amount` 做飘字、`blocked` 做护盾受击；`block` 事件 amount 是增量（qing 被动是第二条 `block`，不要当成把护盾「设为 2」）；`heal.amount` 是实际量。

## 7. 契约歧义 / 由实现选定的口径（请 lead 确认或知悉）

1. **`start_block` 仅首回合**（按「首回合开始」字面）；且所有开局 meta 在初始 turn_start 结算之后发放（见 §3）。若希望每回合都发，需要改 `_begin_turn`。
2. **`start_regen` 发放时机**：setup 完成后是 `regen=N`，不立即在满血时消耗；下个自己的回合开始才回血。
3. **初始牌堆洗牌**：setup 会用 seed 洗牌；牌堆顶是数组末尾。若 UI 假设初始手牌固定是 start_deck 前 5 张，需要以实际 state 为准。
4. **出牌离手时机**：进入 effects 前就从 hand 移除；effects 结束才进弃牌/消耗堆。所以 draw 按「离手后」的手牌数判断 10 上限。
5. **致命一击后的收尾**：effects 停止，但该牌仍进弃牌/消耗堆、`cards_played_this_turn` 仍 +1、战报仍写、`game_over` 是最后事件。
6. **`damage.amount`** = 伤害计算值（扣盾前、可大于剩余 hp）；**`blocked`** = 被护盾吸收；**`hp_loss`** = 实际掉血。**`heal.amount`** = 实际回复。**`lose_hp.amount`** = 实际扣血（另有 `requested`）。
7. **`lose_hp` 会同时发 `damage(source="lose_hp")` 和 `lose_hp` 两个事件**；`cleanse` 也会先发各状态负 delta 的 `status` 再发 `cleanse`。UI 做数值聚合时注意不要重复扣/重复算。
8. **weak/vulnerable 在各自回合结束时 -1**（不是回合开始）。被 stun 的跳过回合也会走 `turn_end`：weak/vuln 照减、标记照清、手牌照弃（此时手牌一般为空）。
9. **被 stun 的回合**：会发 `turn_start`，但**不抽牌、不回内力**（因为 stun 判定在抽牌/回内力之前），随后 `stun_skip` → `turn_end`。AI 模式下 side0 被跳过会让敌人额外再行动一次（同一 `end_turn` 调用内），round 也照常 +1。
10. **敌人被 stun 时不重选意图**（没有行动）；`enemy_intent` 保持原值。游戏结束时不选下一意图。
11. **特殊意图判定发生在敌人行动后、已经 finish(1) 之后**（所以敌人自己的 weak/vuln 已 -1 再算 desc）；`turn_3` 看的是这一次行动时的 `state.round`。e6 实测：round3 的 guard 后选 hell（下一回合用）。
12. **首剑加成的「第一个 attack effect」**：按实际执行的第一个 attack effect 算（被 cond 跳过的 attack 不吃加成、不消耗）；数据里首个 attack 都是无条件的。首剑即使没有 attack 也消耗标记。
13. **伤害公式顺序**：`+strength → ×0.75 floor → ×1.5 floor → +attack_bonus → +mo3/+first_attack_bonus`。即 attack_bonus 不吃虚弱/易伤倍率。
14. **ignored_block**：不扣 block（block 留在原处），只把 blocked 视为 0；`amount` 仍是含力量等加成的整段值。
15. **qi 回合开始**：只发最终变化量的 `qi` 事件（旧==新不发）；不单独发「清零」事件；旧值高于 3 会被压回 3，delta 为负。`gain_qi` 不设上限。
16. **LAN 下 su 被动不可达**：LAN 禁止丹药；`use_pill` 一律拒 → su 的用丹被动没有入口。代码里被动判定按 `heroes[side]`（非硬编码0），若未来放开 LAN 丹药即可用；目前契约在这一点自相矛盾（「LAN 双方英雄被动都生效」vs「LAN 不使用丹药」）。mo/qing 被动 LAN 双端已测。
17. **public_state 只隐藏手牌**：抽/弃/消耗堆与 log 的 id 不隐藏（契约「其余字段不变」）；且 LAN `end_turn()` 的 events 会带对方下回合的 draw 卡 id。请勿把原始 events 广播给对方。
18. **`round`** 只在 side0 开始新回合时 +1；LAN 里 guest 回合不 +。初始 1。
19. **初始 `qi[1]==0`**，side1 回合开始才变 3（max_qi 都是 3）。
20. **`can_play_card` 的「当前不是你的回合」** 只在 uid 属于非 active 方手牌时返回；其它找不到的 uid 返回「手牌中没有这张牌」。
21. **`get_effective_cost`** 无费用修正系统，等于数据 cost；找不到 uid 时若参数本身是卡牌 id 则回退该卡 cost，否则 0。
22. **`enemy_intent.desc`** 无修正时保持数据原文；有 strength/weak/vulnerable 影响时追加 `（当前约 X 点）`；另有 `damage_estimate` 字段。
23. **state 额外字段**：`meta`（AI 为 meta 副本，LAN {}）、`enemy_pattern_index`、`enemy_last_intent_id`；enemy_intent 有 `damage_estimate`。UI 可忽略。
24. **初始化 ids 非法时的回退**：静默回退（mo/e1/su），不是契约要求，只是防御。
25. **`get_state()` 返回引用**（契约要求）；请 UI 不要直接改。

## 8. 遗留 / 未做

- 没有实现「读档/网络 state 注入」的专门 API；LAN 客人可直接把收到的 public state 赋给 `bm.state`（LAN 分支只依赖 state）。
- 没有实现卡牌费用变化、洗牌触发效果等数据里不存在的机制。
- 没有独立校验「当前调用者是否本地玩家」——LAN 由 UI/房主权威流程保证 active 与实际行动方一致；模型自己只保证「active 方手牌才能出」。
- `EnemyAI.estimate_damage` 不考虑 cond（敌方意图数据没有 cond）也不含 side0 meta attack_bonus（它是给敌人估的）。
- 完整双窗口 UI 流程未由本任务验证（属 lead 的 battle_screen 集成范围）。
