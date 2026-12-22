# v1.1 江湖万象 · 扩展系统集成契约（EXPANSION CONTRACT）

> 2026-12-17 新增系统的唯一接口契约。所有人以本文件为准；不破坏原 605 条 battle 测试与既有 UI。

## 0. 目标

- 装备打造（forge）、秘境试炼（secret_realm，周四 00:00–24:00，修为等级区间，每周每秘境一次，2D 横版剧场推进）、随机事件（大厅/秘境/炼药/人机对战，对话式）、商肆交易（基础材料/工具/装扮/装饰/神兵匣）。
- 修炼等级改为机缘（fate）进度条，不再仅靠消耗；机缘从对战、秘境、炼丹、打造、商城交易、随机事件累积，可被事件扣除。
- 人机对战（含秘境战斗）前掷骰定先手；周目 cycle 无上限，敌人难度与奖励随周目提高；击败本周目全部 6 悬赏后可入下一周目。
- 旧存档平滑升级（缺字段补默认）。

## 1. 文件所有权

| 模块 | 文件 | Owner |
|---|---|---|
| 扩展数据 | scripts/data/expansion_data.gd（新建，class_name ExpansionData） | lead |
| 存档/经济 API | scripts/autoload/game_state.gd | lead |
| 战斗核心增强 | scripts/core/battle_model.gd、scripts/core/enemy_ai.gd、tests/test_expansion_battle.gd（新） | battle-dev |
| 随机事件 | scripts/data/event_data.gd、scripts/autoload/events.gd（autoload 名 Events）、scripts/ui/event_dialog.gd、docs/EVENT_SYSTEM.md | event-dev |
| 秘境界面 | scripts/screens/secret_realm_screen.gd、docs/SECRET_REALM.md | secret-dev |
| 工坊+商肆界面 | scripts/screens/forge_screen.gd、scripts/screens/shop_screen.gd | forge-shop-dev |
| 新素材 | tools/art_expansion.py、assets/art/...（见 §7）、docs/ART_EXPANSION.md | art-dev |
| 集成 | main/hub/cultivation/encounter/battle_screen/alchemy_screen、project.godot、qa_runner、README、发布物 | lead |

不要修改别人所有权的文件；需要接口通过本契约的公开 API。

## 2. ExpansionData（lead 建，全部 const/static，无场景树依赖）

- CULTIVATION_LEVELS：12 级，min = 0,20,50,90,140,200,280,380,500,650,830,1050；name = 凡尘/炼气/筑基/金丹/元婴/化神/炼虚/合体/大乘/渡劫/羽化/登仙；字段 level,name,min,subtitle,color。
- MINERALS（7，MINERAL_ORDER）：tiemeng铁矿石, chitong赤铜矿, xuantie玄铁矿, hanyin寒银矿, lingyu灵玉原石, xingyun星陨铁, longlin龙鳞石。字段 id,name,rarity,color,art,desc,price。art=res://assets/art/items/minerals/<id>.png。
- EQUIPMENT（8，EQUIPMENT_ORDER）：eq_qingfeng 青锋剑, eq_chitong 赤铜重剑, eq_xuantie 玄铁软甲, eq_hanyin 寒银护心镜, eq_xingyun 星陨剑, eq_lingyu 灵玉坠, eq_longlin 龙鳞甲, eq_zhaodan 照胆珠。字段 id,name,slot(weapon/armor/accessory),rarity(0-3),art,desc,flavor,effects:{bonus_key:int},recipe:{minerals:{id:n},coins:int}。art=.../items/equipment/<id>.png。
- TOOLS（4）：tool_hammer 百炼锤, tool_grind 灵药碾, tool_compass 寻宝罗盘, tool_ledger 商贾算盘。字段 id,name,art,desc,price,effect_key。art=.../items/tools/<id>.png。
- COSMETICS（8）：title 3 = cos_title_jianghu 江湖客 / cos_title_guhong 孤鸿客 / cos_title_zhaixing 摘星客；frame 3 = cos_frame_zhuying 竹影 / cos_frame_denglong 灯火 / cos_frame_xueyue 血月；cloak 2 = cos_cloak_qingshan 青衫 / cos_cloak_chixia 赤霞。字段 id,name,slot(title/frame/cloak),art,desc,price,color。art=.../items/cosmetics/<id>.png。
- DECOR（4）：decor_lantern 青铜灯, decor_scroll 寒江独钓图, decor_incense 博山香炉, decor_sword 壁上君子剑。字段 id,name,art,desc,price。art=.../items/decor/<id>.png。
- TREASURES（5）：treasure_qingmu 青木灵珠, treasure_chiyan 赤焰精魄, treasure_xuanbing 玄冰玉魄, treasure_xingyun 星陨残片, treasure_taixu 太虚剑意。字段 id,name,rarity,art,desc,effects。art=.../items/treasures/<id>.png。
- TRIALS（5）：trial_qingluo 青萝灵谷 Lv1-2, trial_chiyan 赤焰熔窟 Lv3-4, trial_xuanbing 玄冰寒渊 Lv5-6, trial_xingyun 星陨古战 Lv7-8, trial_taixu 太虚古墟 Lv9-12。字段 id,name,subtitle,level_min,level_max,color,bg,desc,beast_normal,beast_boss,treasure,resources:{ingredients:[],minerals:[],equipment_pool:[]},fate_range:[min,max],coins_range:[min,max],equipment_chance,treasure_chance,quality_cap,node_count,event_key。
- ENEMY_UNITS：10 只灵兽 beast_1..beast_5 + beast_1b..beast_5b（同 trial 两种，共用 beast_<n>_portrait.png / _face.png）；4 名事件对手 duel_1..duel_4（复用现有敌人立绘）。结构与 GameData.ENEMIES 相同：id,name,title,hp,portrait,face,background,quote,desc,intents,pattern,specials:[]。
- SHOP_ITEMS（SKU 列表）与 SHOP_CATEGORIES（materials 百草矿物 / tools 百工器具 / equipment 神兵宝匣 / cosmetics 侠客装扮 / decor 洞府装饰）。SKU 形如 herb:<id>, mineral:<id>, tool:<id>, cos:<id>, decor:<id>, chest:basic/mid/high。每项至少含 sku,category,kind,ref,name,price,desc,art, optional once:true。
- 静态函数：get_cultivation_info(fate) -> {level,name,subtitle,color,min,next_at,fate,progress(0..1),progress_value,progress_max,is_max}；get_cultivation_level(fate)。
- cycle_enemy_hp_mult(c)=1+0.12*(c-1)；cycle_enemy_damage_mult(c)=1+0.08*(c-1)；cycle_reward_mult(c)=1+0.25*(c-1)；cycle_eq_chance(c)=min(0.65, 0.18+0.05*(c-1))。
- equipment_bonuses(id,quality) 用 QUALITY_MULT=[1,1.25,1.5,1.8] 乘 effects 取整（>0 至少 1）；bonus_text(effects)；equipment_description(id,quality)。
- get_equipment/get_mineral/get_treasure/get_tool/get_cosmetic/get_decor/get_trial/get_enemy（get_enemy 先查 GameData.ENEMIES 再查 ENEMY_UNITS）、shop_items()、shop_item(sku)、shop_categories()、trial_by_level(level)、equipment_pool_for_tier(tier)、sell_price(kind,id,quality=0)、bonus_name(key)。

## 3. GameState 新增 API（lead 建，会 save + state_changed）

存档新增默认：coins=80、fate=0、minerals={tiemeng:2,chitong:1}、equipment=[]、equipped={weapon:"",armor:"",accessory:""}、next_equipment_seq=1、tools=[]、cosmetics=[]、equipped_cosmetics={title:"",frame:"",cloak:""}、decor=[]、treasures=[]、cycle=1、cycle_defeated=[]、secret_attempts={}（trial_id -> YYYY-MM-DD 周四日期）、secret_run={}、event_flags={}、stats 增加 crafted,secret_runs,shop_trades,events_seen,cycle_clears。旧存档自动补齐。

### 3.1 机缘 / 修炼
- get_fate()；add_fate(amount)->int 新值；lose_fate(amount)->int 实际扣减。
- get_cultivation_info()；get_cultivation_level()；get_realm() 改为返回修炼信息（name/color/level/subtitle，兼容旧 UI）；get_realm_progress()。

### 3.2 货币 / 矿物 / 战利品
- get_coins/add_coins/spend_coins。
- get_minerals/get_mineral_count/add_mineral/add_minerals/has_minerals/spend_minerals。
- add_loot(loot) 支持 ingredients{}、minerals{}、fate、coins、treasures[]、equipment[{id,quality}]、random_equipment:{pool,count,quality_cap}；返回汇总。
- grant_random_equipment(pool=[], quality_cap=3, quality_boost=0) -> {uid,id,quality}；空池→全部装备。

### 3.3 装备 / 工具 / 装扮 / 装饰 / 灵宝
- get_equipment()、get_equipped()、get_equipped_uid(slot)、craft_equipment(equip_id) -> {ok,error,entry,quality,fate_gain,line}、equip_equipment(uid)、unequip_slot(slot)、get_equipment_bonuses()。
- craft 校验矿物+coins；扣料；roll 质量（百炼锤提高）；加装备；fate +3+quality*2；stats.crafted++。
- 工具：get_tools/has_tool/add_tool（唯一）。
- 装扮：get_cosmetics/get_equipped_cosmetic(slot)/equip_cosmetic(id)/get_cosmetic_name(slot)。
- 装饰：get_decor/add_decor/get_decor_names。
- 灵宝：get_treasures/has_treasure/add_treasure/get_treasure_bonuses。
- get_battle_bonuses() 合并 9 穴 + 已装备装备 + 灵宝 + 修炼等级加成（每级 max_hp +2，level-1 起算；level>=5 start_block+1；level>=8 start_strength+1）。所有 bonus_key 保持旧 BONUS_KEYS 的 9 个键。

### 3.4 商肆
- get_shop_price(sku)（算盘 -10%）；get_sell_price(kind,id,quality=0)（算盘 +10%）。
- buy_shop_item(sku) -> {ok,error,item,entry?,message,fate_gain}：扣币；发药材/矿物/工具/装扮/装饰/灵宝/chest 随机装备；每笔 fate +1（chest +2）；stats.shop_trades++。
- sell_item(kind,ref_id,uid="") -> {ok,error,coins,fate,message}：ingredient/mineral/equipment；装备用 uid；移除并加币+机缘1。
- 4 个必需类目（基础材料、工具、装扮、装饰）都能买，另有神兵宝匣。

### 3.5 周目
- get_cycle()；can_advance_cycle()（cycle_defeated 含全部 6 个悬赏）；advance_cycle() -> {ok,cycle}（cycle++、cycle_defeated=[]、stats.cycle_clears++）；get_cycle_summary()。
- claim_victory(enemy_id) 旧字段键保持、cycle=1 时旧数值不变；按 cycle_reward_mult 放大 xp；另加 fate、coins、随机矿物、按 cycle_eq_chance 概率随机装备；cycle_defeated.append(enemy_id)。
- 骰子：lead 的 scripts/ui/dice_panel.gd + app.open_dice_roll(title, subtitle, on_first_side)，first_side 0=玩家先手，1=敌方先手。

### 3.6 秘境（lead 的 GameState 方法）
- get_secret_window() -> {is_open,weekday,date_key,weekday_name,ends_text,next_text}；周四本地 00:00–24:00 开放（weekday==4）；测试可用 set_debug_local_time(dt)/clear_debug_local_time()。
- get_trial_status(trial_id) -> {trial,level,allowed,reason,attempted,attempted_today,open,run_in_progress,...}。
- begin_secret_trial(trial_id) -> {ok,error,run}：检查开放+等级区间+本周未入；成功 mark secret_attempts[trial_id]=date_key、stats.secret_runs++、secret_run={trial_id,date,index:0,nodes:[...],active:true}；nodes 每项 {kind:battle|loot|event|treasure|boss, enemy_id?, done:false}；顺序推进 index 0..n-1。
- get_secret_run()、secret_node_cleared(node_index)、secret_finish_run() -> summary（若 trial.treasure 未拥有必得，另 fate/coins；清 run）、abandon_secret_run()。
- claim_secret_battle(trial_id, enemy_id, node_index) -> summary：胜利发 trial 资源（ingredients/minerals/coins/fate/几率装备/灵宝）、mark node done、index++；不调用 claim_victory、不写 defeated。失败处理：abandon/clear secret_run 由 lead BattleScreen 调用。
- 约定：战斗胜利由 claim_secret_battle 全权发奖并 index++；SecretRealmScreen 返回后仅读 run。loot/event/treasure 节点由 SecretRealmScreen 发奖并 secret_node_cleared。

## 4. BattleModel 增强（battle-dev）

setup(config) AI 新增可选 cycle:int=1、first_side:int=0、enemy_data:Dictionary；state 新字段 cycle, first_side, helper:{}, enemy_ally:{}（空 dict 无）。

- 周目：敌人最大 HP = ceil(base * cycle_enemy_hp_mult(cycle))；敌方意图攻击/lose_hp 伤害 value * cycle_enemy_damage_mult(cycle) 向上取整；block/status 不缩放；cycle=1 完全同旧。
- first_side=1：玩家仍正常开局；敌人用已选初始意图先行动一次，然后 active=0 回到玩家回合（不双重抽牌、不额外 round，round=1）；若先手击杀玩家 winner=1；写日志。first_side=0 同旧。
- add_helper(helper:{name,attack,level,scam,share...}) -> 写入 state.helper；玩家每次 end_turn 时、敌人行动前，helper 先攻击敌方一次（_attack_one_hit(1, attack, false, events)），可击杀；发 helper_attack 事件+日志。scam 仅记录，后果由 Events/BattleScreen。
- add_enemy_ally(ally:{name,hp,max_hp,attack}) -> state.enemy_ally；ally.hp>0 时玩家对 target=1 的 _attack_one_hit / _apply_lose_hp 先打 ally（不走 block；damage 事件 target=1 + "ally":true），主敌 HP 不变；ally.hp 归零发 ally_defeated；之后攻击回到主敌。每个敌人回合（_run_enemy_phase 主敌行动后）ally 存活则攻击玩家一次（attack 走 _attack_one_hit(0,...)），另发日志。ally 不参与状态/意图。
- 既有 605 全过。新增 tests/test_expansion_battle.gd（headless）覆盖：周目缩放、first_side=1、helper、enemy_ally 吸收/攻击/死亡、混合场景；输出 SUMMARY: N PASS, 0 FAIL。不要动 BattleScreen。

## 5. 随机事件（event-dev）

新 autoload Events="*res://scripts/autoload/events.gd"（lead 会加 project.godot）。文件：scripts/data/event_data.gd（class_name EventData）、scripts/autoload/events.gd、scripts/ui/event_dialog.gd、docs/EVENT_SYSTEM.md。

公开方法：
- var auto_enabled: bool = true（lead 的 QA 模式设 false，阻止自动弹事件）
- maybe_hall_event(app, force=false)->bool：大厅事件；约 40-50% 概率，不要连续每次必出；支持对战事件（接受→app.show_screen("battle", {enemy_id, event_battle:{event_id,level,title}, cycle:GameState.get_cycle()})；lead BattleScreen 处理 event_battle 的骰子/奖励/失败）、求助（卖材料/装备得银两+机缘）、乞讨者（得机缘）、剧情（event_flags 彩蛋）。拒绝/失败扣机缘+随机资源。
- maybe_alchemy_event(app, force=false)->bool：炼药后 25-35% 剧情/求助小事件。
- maybe_battle_event(battle, force_id="")->bool：人机对战每场最多一次，lead 在回合 2+ 调用；类型为敌方援手 1v2（battle.apply_battle_ally(ally)）或玩家援助 helper（battle.apply_battle_helper(helper)）；援助有真实/欺骗者（helper.scam），胜利后由 lead 调 Events.apply_helper_result(helper)。支持强制 force_id。
- play_trial_event(app, trial_id, on_done: Callable)->bool：试炼专属事件池，结束发奖后 on_done.call()；无事件 return false。
- duel_reward_preview(level)；apply_duel_win(event_battle)->{lines,loot}；apply_duel_loss(event_battle)->{lines}。
- apply_helper_result(helper:Dictionary)->{lines}：真实助手按 level 发额外奖励；欺骗者扣银两/机缘。
- EventDialog：galgame 式（半透明幕布、NPC 肖像/名号、逐段对话、选项、事件等级星、继续/关闭）；用 app.open_modal(panel)。
- 事件定义必须含 id,type,level,context,title,dialogue[],choices[]。
- 必须覆盖：大厅对战/求助/乞讨/剧情；战斗援助+欺骗者；敌方援手；各试炼专属事件（不同 trial 池）；炼药小事件；最少：大厅 8 个、战斗 6 个、试炼每试炼≥2、炼药 3 个、剧情若干。可用现有 hero/enemy 立绘作 NPC 肖像。
- docs/EVENT_SYSTEM.md；可提供 debug_force_* 给 lead QA。

## 6. 新界面

路由名：forge、shop、secret_realm（lead 加 main.gd SCREEN_PATHS/BGM）。每个 screen：extends Control，var app，var screen_params:Dictionary，_ready full rect + UIStyle 背景，on_escape()（forge/shop→hub；secret→选择页/hub，run 中需确认放弃）。

- ForgeScreen（forge_screen.gd）：8 件装备配方 + 所需矿物/硬币/现有数量；可打造；3 槽已装备 + 背包装备列表；装备/卸下；当前总加成；百炼锤提示。调用 GameState.craft_equipment/equip_equipment/unequip_slot/get_equipment/get_equipped/get_battle_bonuses/ExpansionData。背景 forge.png；返回落雁镇；有引导。
- ShopScreen（shop_screen.gd）：背景 shop.png；顶栏银两/机缘；5 类目基础材料（药材+矿物）、工具、神兵宝匣、侠客装扮、洞府装饰；购买按钮（价格/已拥有/余额不足）；出售模式（材料/矿物/装备，GameState.sell_item）；购买后刷新；能装备已拥有装扮；提示算盘折扣。调用 ExpansionData.shop_items()/shop_categories() + GameState.buy_shop_item/get_shop_price/sell_item。
- SecretRealmScreen（secret_realm_screen.gd）：选择页 + 横版剧场页。
  * 选择页：显示周四开放状态 get_secret_window()；5 个试炼卡片（名称/等级区间/描述/灵兽/灵宝/是否可入/本周已入）；get_trial_status；点击可入 → confirm → begin_secret_trial 成功进剧场；on_escape→hub。
  * 剧场页：2D 横版推进——横向 ScrollContainer/HBox 5-6 个场景节点（node.kind），横向长卷背景；显示试炼名/进度/退出提示；点当前节点“进入”：battle/boss→app.open_dice_roll(...) 得 first_side 后 app.show_screen("battle", {enemy_id, first_side, secret:{trial_id,node_index}})；loot→GameState.add_loot + secret_node_cleared；event/treasure→Events.play_trial_event(app,trial_id,on_done)，false 回退 loot；treasure 可给 trial.treasure（已拥有换 loot）。战斗胜利由 claim_secret_battle 全权发奖+index++，screen 返回后仅读 run；失败 params.failed=true 时提示并回选择（GameState 清 run 由 BattleScreen 做）。最后节点完成后 secret_finish_run() 发 final 奖励并显示圆满总结，回选择/hub。离开未完成 run：confirm 放弃→abandon_secret_run()→hub。
  * 给 lead QA 暴露可调方法/属性（_mode,_trial_id,_nodes,_enter_current_node 等）。
  * 1280×720 不溢出，按钮可点，文本可读。

## 7. 新素材（art-dev）

- assets/art/backgrounds/shop.png、forge.png、secret_realm.png，1280×720。
- assets/art/items/minerals/<7>.png 64；tools/<4> 64；cosmetics/<8> 64；decor/<4> 64；equipment/<8> 96；treasures/<5> 96。
- assets/art/enemies/beast_1..beast_5_portrait.png 360×420 与 _face.png 96×96（鹿灵/火蜥/霜蛟/天狼/剑灵）；beast_x 与 beast_xb 共用。
- assets/art/ui/{anvil,shop,realm,coin,fate,dice}.png 32–40 透明底。
- tools/art_expansion.py（固定种子可重生成）+ docs/ART_EXPANSION.md + docs/art_expansion_preview.png；用 read_image 自查。若时间不足至少 3 背景、7 矿物、8 装备、4 工具、5 灵宝、5 灵兽立绘+脸、6 UI 图标。

## 8. 集成约定（lead）

- Hub 加 3 入口（百炼工坊→forge、秘境试炼→secret_realm、江湖商肆→shop）；topbar 加银两/机缘/周目；装备/称号/装饰可见。Cultivation 加修炼等级进度条（机缘）。Encounter 加周目/dice/下一周目。BattleScreen 接受 first_side/cycle/secret/event_battle；调 Events.maybe_battle_event；实现 apply_battle_helper/apply_battle_ally；分支结算。Alchemy 弹窗关闭触发 Events.maybe_alchemy_event；record_brew 加机缘 + 灵药碾。project.godot 加 Events autoload，版本 1.1.0。QA 新测试与截图；最终双端重新导出（时间允许）。
- art-dev、battle-dev 可立即开工；其余等 lead 提交 expansion_data.gd / game_state.gd 后读实际 API 开工。完成回复列改动文件、测试命令与结果、已知缺口。
