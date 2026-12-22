# 战斗核心接口契约（BattleModel / EnemyAI）

本文件是 `scripts/core/battle_model.gd`、`scripts/core/enemy_ai.gd` 与 UI 的接口约定。GameData 的数据结构见文件顶部注释与 `scripts/data/game_data.gd`。

## 1. BattleModel
`class_name BattleModel extends RefCounted`，纯逻辑，不依赖 UI 节点。可 preload `GameData`（`class_name GameData`）。不得调用 GameState/Audio/Net。

```gdscript
var state: Dictionary
var rng: RandomNumberGenerator
func setup(config: Dictionary) -> void
func get_state() -> Dictionary              # 返回 state 引用（UI 只读）
func get_public_state(for_side: int) -> Dictionary
func get_effective_cost(card_uid: String) -> int
func can_play_card(card_uid: String) -> Dictionary   # {ok:bool, reason:String}
func play_card(card_uid: String) -> Dictionary       # {ok:bool, error:String, events:Array, state:Dictionary}
func end_turn() -> Dictionary                        # {ok:bool, error:String, events:Array, state:Dictionary}
func use_pill(pill_uid: String, pill_id: String, quality: int, side: int = 0) -> Dictionary  # 同上；v2.0 LAN 可传 side=1
```

### setup(config)
AI 模式：`{mode:"ai", hero_id:"mo", player_name:"无名少侠", enemy_id:"e1", meta:{...}, seed: 123}`；`meta` 是已解锁经脉的累计战斗加成（缺省为 {}）。
LAN 模式（v2.0.0）：`{mode:"lan", hero_id:"mo", player_name:"房主名", opp_hero_id:"su", opp_name:"客人名", first_side: 0|1, host_loadout: {...}, guest_loadout: {...}, seed: 可选}`；side 0 恒为房主，side 1 为客人；无 AI 意图。v2 起双方各自应用 `host_loadout.bonuses` / `guest_loadout.bonuses` 的 9 项加成和 `pills` 丹囊；`first_side` 指定首个行动方（默认 0，三骰的累计大者）。
初始化后立刻是 `first_side` 的回合（已抽牌、有内力）；`state.active == first_side`。见 `docs/V2.0_NOTES.md`。

### meta 字段（AI 只对 side 0 生效；v2.0 LAN 用双方的 `state.metas[side]` / loadout.bonuses）
`max_hp` 加最大气血；`start_block` 首回合开始获得护盾；`start_regen` 开局获得回春层数；`attack_bonus` 每段攻击伤害 +N；`first_attack_bonus` 每回合第一张【剑招】牌伤害 +N；`start_strength` 开局获得力量；`pill_heal` 每次服用丹药额外回复 N 气血；`enemy_start_poison` 开局敌方获得 N 层中毒；`draw_bonus` 每回合抽牌数 +N（基础抽 5）。

### 英雄被动（AI 与 LAN 都生效，按 `state.heroes[side]` 判定英雄 id）
- `mo`（墨无涯）：每回合打出的第一张【剑招】牌，其第一次攻击效果伤害 +3（与 `first_attack_bonus` 叠加）。用 `first_sword_used[side]` 标记，每回合重置。
- `su`（苏青鸾）：每回合首次服用丹药时，额外回复 2 点气血。用 `first_pill_used[side]`。
- `qing`（清尘子）：每回合首次获得护盾时，额外获得 2 点护盾（含卡牌/丹药/开局护盾；与 `start_block` 可叠加）。用 `first_block_used[side]`。
- LAN 双方英雄被动都生效；AI 敌人 side1 没有英雄被动。

### state 必需字段（UI 会读取，可加内部字段）
```
mode: "ai" | "lan"
heroes: [hero_id, hero_or_enemy_id]
names: [String, String]
faces: [res://...png, res://...png]   # 英雄/敌人 face 图路径
enemy_id: String                      # AI 模式为 e1..e6；LAN 为 ""
background: String                    # 敌人对应背景路径；LAN 用 battle_bamboo
active: int                           # 0 或 1，当前行动方
round: int                            # 从 1 开始；side0 每次新回合 +1（仅展示用）
hp: [int, int]
max_hp: [int, int]
block: [int, int]
qi: [int, int]                        # 当前内力
max_qi: [int, int]                    # 3
statuses: [Dictionary, Dictionary]    # 每方：strength, poison, vulnerable, weak, regen, stun（全部有键，缺省 0）
hands: [[{uid,id}, ...], [...]]
draw_pile: [[{uid,id}, ...], [...]]
discard_pile: [[...], [...]]
exhaust_pile: [[...], [...]]
enemy_intent: Dictionary              # AI 模式当前意图 {id,name,desc,icon,effects}；LAN 为 {}
winner: int                           # -1 进行中；0 side0 胜；1 side1 胜
pill_used_this_turn: bool             # AI 模式 side0 丹药每回合限一次
first_sword_used: [bool,bool]
first_block_used: [bool,bool]
first_pill_used: [bool,bool]
cards_played_this_turn: [int,int]
types_played_this_turn: [{type:int}, {type:int}]
hand_counts: [int,int]                # 方便 UI 显示对方手牌数
log: [String,...]                     # 最近最多 40 条中文战报
```
`get_public_state(for_side)`：深拷贝 state，把对方手牌替换成同样数量、uid 加 `_hidden_` 前缀的 `{uid,id:"hidden"}` 占位（或为空但保留 hand_counts），保证联机不泄露对方手牌；其余字段不变。

### 规则
- 每回合开始：清空自身 block；回春回复并减 1；中毒掉血（无视护盾）并减 1；自身 stun>0 则跳过本回合（stun-1）；抽 5（+meta.draw_bonus，仅 AI side0）张；内力恢复到 3（先清零再设为 3，可被青囊/丹药增加，无上限，但 UI 最多显示 9 个）。每回合重置 per-turn 计数/标记与 `pill_used_this_turn`。
- 回合结束：弃掉手牌（进弃牌堆）；weak/vulnerable 各减 1；清空回合内标记。敌人 AI 模式在 side0 结束回合后自动执行：开始 side1 回合→执行意图→结束→选下一个意图→side0 新回合。`end_turn()` 返回包含整段敌人行动的全部 events，且只调用一次即可回到 active=0。若中途有人死亡立即置 winner 并停止。
- LAN 模式 `end_turn()`：结束当前 active 方的回合，直接切换 active 到另一方（不自动结算对方），抽牌/开始效果为对方执行。若 `stun` 导致跳过，应自动结束并切回。
- 出牌：必须 active 方拥有该 uid 手牌；`cost <= qi[active]`；扣除内力；按 effects 顺序结算；`type` 为 剑招/身法/内功/符法/丹术；每次出牌结束把牌放入 discard_pile，`exhaust:true` 的牌放入 exhaust_pile；`cards_played_this_turn[side] += 1`、`types_played_this_turn[side][type] += 1`（在 effects 结算后，这样“本回合已打出 N 张”不计当前牌）。
- `exhaust` 字段在卡牌数据上；出牌后按它处理。
- 伤害：攻击每段基础 `value + strength[attacker]`；若 attacker.weak>0 则 `floor(x*0.75)`；若 target.vulnerable>0 则 `floor(x*1.5)`；再加 `attack_bonus`（仅 AI side0）；第一张【剑招】加英雄被动与 first_attack_bonus（只加在该牌第一个 attack 效果的每段上，一次）。先扣 block 再扣 hp；block 不足时扣血。`lose_hp` 直接扣自身 hp 无视 block。非攻击的来源（中毒）无视 block。hp 不低于 0。
- 获得护盾先加 value，再触发 qing 被动（每回合首次 +2）。开局/丹药给的护盾同理。
- `status` effect：target 为 `self` 或 `opponent`（相对当前行动方），status 为 strength/poison/vulnerable/weak/regen/stun，value 加到对应状态（poison 等层数累计）。
- `cleanse`：把自身 weak、vulnerable、poison 归零（stun 不动）。

### 条件 effect（`cond`）
卡牌 effects 里每个 effect 可带 `cond` 字典；条件不满足则跳过该 effect，不影响其他效果：
- `{"type":"played_at_least","value":2}`：本回合此前已打出的牌数 >= value（不含当前牌）。
- `{"type":"played_type","value":"剑招","min":1}`：本回合此前已打出的该类型牌数 >= min。
- `{"type":"status","target":"opponent"|"self","status":"poison","min":1}`：相对行动方，目标对应状态层数 >= min。
示例：m06 的 effects 为 attack7、attack7、{cond: played_at_least 3, type: attack, value: 5}；s03 为 attack5、{cond: status opponent poison >=1, type: status, target: opponent, status: poison, value: 3}。条件必须逐个 effect 检查，并在 effect 执行当下检查（例如先施加毒再判断毒的条件时，顺序决定结果；数据已按语义排好）。

### 附：GameData 数据结构（以文件为准）
- `CARDS[id]`：`id,name,type,rarity(0..3),cost,target("enemy"|"self"),desc,flavor,art,hero("mo"|"su"|"qing"|"neutral"),effects:Array,exhaust:bool`。
- `PILLS[id]`：`id,name,tier,art,desc(带 {placeholders}),params:Dictionary(key→[4个品质值]),effects:Array(其中 value 可为参数字符串 key 或常数),flavor`。统一用 `GameData.get_pill_effects(pill_id, quality)` 取已解析为 int 的 effects 数组，用 `GameData.get_pill_description(pill_id, quality)` 取描述。
- `ENEMIES[id]`：`id,name,title,hp,portrait,face,quote,desc,background,difficulty,order,rewards:{xp_first,xp_repeat,ingredients:{},first_extra:{}},intents:{id→{id,name,desc,icon,effects}},pattern:[id...],specials:[{intent,when}]`。
- `CULTIVATION_NODES` 的 effects 只被 GameState 汇总成 meta；BattleModel 只用传入 meta。

- `gain_qi`：qi += value（不设上限）。`draw`：从抽牌堆顶抽；抽牌堆空则洗弃牌堆；手牌上限 10，超过不抽；每抽到一张触发事件。
- 负血/死亡：hp<=0 立即 winner=对方；停止后续结算；生成 `game_over` 事件。
- 出牌/结束回合失败返回 `{ok:false, error:"中文原因"}`，不改 state。

### 血条与事件（UI 动画依赖）
每个成功操作返回 `{ok:true, events:Array, state:state}`。events 按发生顺序，至少包含这些：
`turn_start {side, round}`、`turn_end {side}`、`draw {side, cards:[card_id,...]}`、`play_card {side, card_id, name}`、`damage {target, amount, blocked, hp_loss, source:"attack"|"poison"|"lose_hp"}`、`block {target, amount}`、`heal {target, amount}`、`status {target, status, delta}`、`cleanse {side}`、`lose_hp {side, amount}`、`qi {side, delta}`、`enemy_action {side, intent_id, name}`、`intent {side, intent:{...}}`、`pill {side, pill_id, name, quality}`、`stun_skip {side}`、`game_over {winner}`。可加 `shuffle {side}`、`immediate_end {side}` 等。

### 敌人 AI（可放 `scripts/core/enemy_ai.gd`，class_name EnemyAI）
敌人数据在 `GameData.ENEMIES[enemy_id]`：`hp`、`intents`（id→{id,name,desc,icon,effects}）、`pattern`（intent id 数组）、`specials`（[{intent, when, ...}]）。
`when` 支持：`low_hp`（自身 hp <= max_hp*0.45）、`player_block`（对方 block >= 8）、`player_poisoned`（对方 poison >= 3）、`turn_3`（round % 3 == 0）。
选择下一个意图：按顺序检查 specials，若条件成立且该意图不是上一次用过的意图，则选它；否则按 `pattern` 顺序循环（保存 pattern_index）。初始选第一个 pattern 意图（同时可先检查 low_hp 等不会开局成立的条件）。每次敌人行动后立刻选择并存入 `enemy_intent`。
`enemy_intent` 至少包含 `id,name,desc,icon,effects`；`desc` 用数据中的中文描述（如果力量/易伤/虚弱会改变伤害，可在末尾附 `（当前约 X 点）` 保持准确；非必须）。

### 丹药（AI 模式 side0）
`use_pill(pill_uid, pill_id, quality)`：仅 `mode=="ai"`、`active==0`、`winner==-1`、`pill_used_this_turn==false`、`quality` 0..3；结算 `GameData.get_pill_effects(pill_id, quality)`（已把数值替换为 int）；`pill_used_this_turn=true`；触发 su 被动与 `meta.pill_heal` 额外回复（成功使用后自动额外 heal，至少 1 点 if bonus>0）；`first_pill_used[0]=true`；返回 pill 事件（含 pill_uid）。若已经用过返回 `{ok:false,error:"本回合已服用过丹药"}`。LAN 模式返回错误。

### 日志文本
每次成功出牌/敌人行动追加中文条目到 `state.log`（可保留最近 40 条），包含重要数值，例如 `你打出【破风斩】，造成 9 点伤害。`、`刀疤三使出【劈风刀】，你受到 7 点伤害。`。

## 2. 测试要求
写 `tests/test_battle_model.gd`（extends SceneTree 或作为场景脚本均可，能在 `godot --headless --path <project> --script res://tests/test_battle_model.gd` 中运行并 exit(code)），至少覆盖：
- 三个英雄 setup 的初始 HP、抽牌 5、内力 3、牌堆总数 10；
- 出牌扣费、伤害/护盾、抽牌、弃牌；
- 易伤/虚弱/力量/中毒/回春/定身状态结算；
- 三个英雄被动；
- meta 加成（至少 max_hp、start_block、attack_bonus、first_attack_bonus、pill_heal、enemy_start_poison、draw_bonus）；
- 丹药 quality 数值、每回合限一次、su 被动额外回复；
- 敌人意图循环与特殊意图；
- 胜利/失败；
- LAN 模式 end_turn 切换 active 与 public_state 隐藏对方手牌；
- 至少 20 条断言。输出 PASS/FAIL 摘要，全部通过 exit 0，失败 exit 1。
注意：命令行直接跑 `--script` 时 autoload 可能未加载，所以 BattleModel 不应依赖 autoload；GameData 用 `preload("res://scripts/data/game_data.gd")` 或 class_name 使用。测试脚本自己用 `load` 即可。

## 3. 交付文件
- `一个武侠梦/scripts/core/battle_model.gd`
- `一个武侠梦/scripts/core/enemy_ai.gd`（可选，但请保持职责清晰）
- `一个武侠梦/tests/test_battle_model.gd`
- `一个武侠梦/docs/CORE_NOTES.md`（简述内部实现、事件列表与测试结果）
不得修改 `scripts/data/game_data.gd`、`project.godot` 与其他人的文件；如发现 GameData 缺字段/有问题，汇报给 lead，不要直接大改。