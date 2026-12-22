# 秘境试炼 · Secret Realm（v1.1）

> 模块：`scripts/screens/secret_realm_screen.gd`（本模块唯一新增代码；另新增本说明 `docs/SECRET_REALM.md`）。
> 契约：`docs/EXPANSION_CONTRACT.md` §1 / §3.6 / §6。路由名：`secret_realm`。

## 1. 概览

秘境试炼是「周四限时 · 修为分级 · 每周每境一次 · 横版长卷推进」的试炼玩法。
界面只有一个 `Control` 屏幕，在三种模式间切换：

| `_mode` | 页面 | 入口 |
|---|---|---|
| `select` | 选择页（5 张试炼卡 + 周四开放状态） | hub 进入 / 战斗失败返回 / 圆满后「再选他境」 |
| `theater` | 2D 横版长卷剧场（5–6 个场景节点） | `begin_secret_trial()` 成功 / 从 BattleScreen 胜利归来 |
| `summary` | 圆满总结页 | 最后节点完成后 `secret_finish_run()` 成功 |

`secret_realm_screen.gd` 不修改任何其他文件；它只调用公开 API：
`ExpansionData.TRIAL_ORDER / get_trial / get_enemy / get_treasure / get_mineral / get_equipment / get_cultivation_info`、
`GameState.get_secret_window / get_trial_status / get_secret_attempt_for / begin_secret_trial / get_secret_run /
secret_node_cleared / claim_secret_battle（由 BattleScreen 调） / secret_finish_run / abandon_secret_run / add_loot /
add_treasure / has_treasure / get_coins / get_fate / get_cultivation_level / get_cycle`，
以及 `app.show_screen / toast / confirm / open_modal / close_modal / has_modal / open_dice_roll`、
`Events.play_trial_event(app, trial_id, on_done)`（通过 `/root/Events` 动态取，autoload 缺失时安全降级）。

## 2. 进入参数与返回约定（lead 集成）

`var app: Control`、`var screen_params: Dictionary`，在 `_ready()` 里首行 `set_anchors_and_offsets_preset(PRESET_FULL_RECT)`。

| 场景 | `screen_params` | 本屏行为 |
|---|---|---|
| hub 入口 | `{}` | 读取 `GameState.get_secret_run()`；有 active run 则自动续上剧场（正常从 hub 进入时没有 run → 选择页） |
| 战斗胜利返回 | `{"trial_id": "..."}`（**不带 failed**） | 只读 `get_secret_run()` 恢复；`index >= nodes.size()` 时自动 `secret_finish_run()` 并显示圆满总结 |
| 战斗失败 / 中途离开 BattleScreen 返回 | `{"trial_id": "...", "failed": true}`（BattleScreen 已先 `abandon_secret_run()`） | 选择页 + 顶部提示条 + toast「试炼失利…」；不碰 run |
| 选择页「再选他境」 | 本屏内切换 | 不重建场景；设置成功 notice 后重画选择页 |

**奖励所有权**：战斗节点奖励完全由 BattleScreen 调 `GameState.claim_secret_battle(trial_id, enemy_id, node_index)` 发放并推进 index；
本屏返回后不再调用 `claim_victory` / 不重复发奖、只在 `get_secret_run()` 上恢复界面。
loot / event / treasure 节点由本屏发奖并 `secret_node_cleared()`。

## 3. 选择页

- 背景：`res://assets/art/backgrounds/secret_realm.png`（存在即用；否则 `trial.bg` → `hub.png`，最终 `UIStyle.add_bg` 的空路径兜底）。
- 顶栏：`‹ 返回落雁镇`；`秘境试炼` 题字 + 副题；右侧资源 chip：第 N 周目 / 银两 / 机缘 / `Lv.x · 境界名`（新图标 coin/fate/meditate 存在时自动附上）。
  - chip 行用右锚点 + `grow_horizontal = GROW_DIRECTION_BEGIN`，数字变宽时向左生长，不会顶出 1280 右边界。
- 开放状态带（`get_secret_window()`）：`is_open / weekday_name / ends_text / next_text`。
  - 周四：绿色「秘境开放中 · 今日 周四 · 开放至今日 24:00」+ 右「今日 24:00 关闭」。
  - 非周四：金色「秘境未开 · … · 每周四 00:00–24:00 开放」+ 右「下周四 00:00 再开」。
  - 有 `_notice_text` 时，右侧改为 notice：`warn`（失利，橙红）/ `success`（圆满，青绿）/ `info`。
- **5 张试炼卡**来自 `ExpansionData.TRIAL_ORDER`，整卡是可点的 `Button`（`TrialCard_<id>`），卡内全部子控件已设 `MOUSE_FILTER_IGNORE`。
  每卡展示：`试炼 · 壹/贰/…`、状态徽标、名称（trial.color）、`Lv.level_min–level_max` + 副题、`desc` 自动换行、灵兽名、灵宝名、机缘区间 / 银两区间、可入原因、底部 CTA 条。
  卡片状态映射（数据全部来自 `get_trial_status(trial_id)`）：

| 状态 | 条件 | 徽标 | CTA | 可点 |
|---|---|---|---|---|
| 可入 | `status.allowed == true`（且非 run_in_progress） | 可入（青） | 入 境 探 险 › | 是（`primary` 红底） |
| 进行中 | `status.run_in_progress == true` | 进行中 | 继 续 试 炼 › | 是 |
| 本周已入 | `status.attempted/attempted_today` 或 `_attempted_this_week(trial_id)`，且不可入 | 本周已入（金） | 本 周 已 入 | 否（disabled） |
| 未开 | `not status.open` | 未开（灰） | 秘 境 未 开 | 否 |
| 其他不可入 | 等级不足 / 超出等级区间 / 另一处未结束 | 未可入 | 尚 不 可 入 | 否 |

  - `reason` 始终显示：`allowed` 时显示「可入 · 本周尚未入此境。」；否则显示 `status.reason`（如「修炼等级不足（需 Lv.3–4）」「已超出此秘境修为区间（需 Lv.1–2）」「本周已入此秘境，下周四再来」「另一处秘境尚未结束，先了结它再来」「秘境仅在每周四 00:00–24:00 开启」）。
  - 「本周已入」不只依赖 `attempted_today`：`_attempted_this_week()` 以**周一为一周之始**把今日折算到本周四，与 `get_secret_attempt_for(trial_id)` 对比（周日算本周四已过）。这样周四以外也能看到「本周已入」。
- 点击可入卡片 → `app.confirm("入 境 · <试炼名>", …, "踏 入 此 境", Callable(self,"_enter_trial").bind(tid), "再 想 想", false)`。
  确认后 `begin_secret_trial(tid)`：`ok` → 进剧场；`ok=false` → toast + 重建选择页（不 change mode）。
- 底部「行路之诀」：五境 5–6 幕、战/拾/缘/宝/魁、每周四 00:00–24:00；「未竟而退视为放弃，本周不可再入」。
- 布局（1280×720 基准）：顶栏 0–78；状态带 (28, 96, 1224, 56)；卡片行 (28, 166, 1224, 462)，5 列、卡最小宽 232、间距 14；页脚 (30, 638)。
- `on_escape()` → hub；`‹ 返回落雁镇` → hub。

## 4. 剧场页（2D 横版长卷）

### 4.1 结构

- 顶栏：`‹ 离开秘境`（= 尝试放弃，走确认）、试炼名（46 brush）、`秘境试炼 · <subtitle>`、资源 chip + `第 x / n 幕`。
- 长卷提示条：「秘境长卷 · 第 x 幕」「← 拖动长卷 / 滚动条，查看全程 →」「已过 a 幕 · 尚余 b 幕」。
- **横向 `ScrollContainer`** `RealmScroll`：`position=(0,102)`，`size=(1280,378)`，`horizontal_scroll_mode=AUTO`，`vertical_scroll_mode=DISABLED`。
  内部 `ScrollCanvas`（`custom_minimum_size = (canvas_w, 360)`），宽度：`max(1280, 72*2 + n*236 + (n-1)*52)`（5 幕=1532，6 幕=1820，必定可滚）。
  - 背景长卷：铺满 canvas 的 `TextureRect`，`texture=trial.bg`，`STRETCH_KEEP_ASPECT_COVERED`；再叠 trial 色 16% 提色 + 深色 62% 压暗。
  - `RoutePainter`（本文件内部类 `extends Control`）在卡片下层用 `draw_line / draw_dashed_line / draw_circle` 画路径：已过=青实线、当前→下一=金虚线、未至=灰虚线；不拦截鼠标。
  - `NodeRow`（HBoxContainer）放 `n` 张 `SceneCard_i` 按钮；卡片 236×286，间距 52，左起 72、上 36；当前卡 `disabled=false`，已过/未至 `disabled=true`。
  - 滚动层外有左右 8.5% 渐隐 + 上沿金线；底部是 `HScrollBar`（8px 高，金 grabber，已加样式）。
  - 构建完成后 `_scroll_to_current()`（等 2 帧布局后）把当前卡中心滚到视口中线并 clamp；切节点重画后再滚。
- 底部「当前场景」面板（y=486，宽 1224，高随内容）：「当前场景 · 第 x / n 幕 · 类型 · 气血(战斗类)」、`brush` 标题、剧情一行、`◇ 最近结果`（有则显示）、退出提示、右侧 `进 入 此 景`（primary 56 高）+ `放弃试炼 · 离开`（ghost，走同一确认）。
- 对话/骰子/确认框都会把屏幕压暗但本屏仍在；`app.has_modal()` 时 main 的 Esc 先关 modal，不走 `on_escape()`。

### 4.2 节点类型（node.kind）与标识

| kind | 卡面类型 | 字 | 色 | 标题 / 说明 | 点击「进入」后的行为 |
|---|---|---|---|---|---|
| `battle` | 拦路灵兽 | 战 | #e47b54 | 灵兽名（`enemy_id`） | 掷骰 → BattleScreen |
| `boss` | 镇关之兽 | 魁 | #e8a34a | 首领名（`enemy_id`） | 掷骰 → BattleScreen（最后节点，胜后总结） |
| `loot` | 灵材拾遗 | 拾 | #7fbf8e | 山野遗珍 | 立即 `add_loot` + `secret_node_cleared` |
| `event` | 山野奇遇 | 缘 | #b8a4ea | 缘法一问 | `Events.play_trial_event`，false 回退 loot |
| `treasure` | 灵宝秘匣 | 宝 | #eccf8a | trial.treasure 名 | `Events.play_trial_event`；false 时发灵宝（已拥有→loot） |

卡片有天生的卡片图（battle/boss 用 `ExpansionData.get_enemy(enemy_id).face`；treasure 用 `get_treasure(tid).art`；存在时显示图，缺失回退到字盒），不会因新素材没导入而挂掉。

### 4.3 点击当前节点：`_enter_current_node()` 分派

```
battle / boss : _begin_battle_flow → app.open_dice_roll(title, subtitle, cb)
                 → cb(first_side) → _on_dice_resolved(first_side)
                 → app.show_screen("battle", {enemy_id, first_side, secret:{trial_id, node_index}, cycle})
loot          : _roll_simple_loot → GameState.add_loot → toast → _clear_node_and_continue
event         : Events.play_trial_event(app, trial_id, on_done)
                 true  → 等 on_done → _on_trial_event_done → secret_node_cleared
                 false → 回退 loot（add_loot + cleared）
treasure      : Events.play_trial_event(app, trial_id, on_done)
                 true  → 等 on_done → secret_node_cleared（Events 已发奖，本屏不再给 treasure）
                 false → 未拥有 trial.treasure → add_treasure；已拥有 → _roll_simple_loot + add_loot；然后 cleared
```

- `Events.play_trial_event` 是通过 `get_node_or_null("/root/Events")` 动态调用的：**Events autoload 缺失时** `_try_play_trial_event()` 返回 false，自动走 loot/treasure 回退（本屏可独立跑）。
- `on_done` 由 `Callable(self, "_on_trial_event_done").bind(node_index)` 传入；`_on_trial_event_done` 会防重（node 已 done / index 不符 / trial 不符直接 return），只做 `secret_node_cleared`。
- 清节点统一走 `_clear_node_and_continue(node_index)` → `GameState.secret_node_cleared(node_index)` →
  `finished == true` ? `_finish_run()` : `_reload_from_run()`（重建剧场并滚到新当前节点）。
- 骰子：`app.open_dice_roll("掷 骰 定 先 手", "<灵兽名> · 第 N 幕 · <试炼名>", Callable(self,"_on_dice_resolved"))`；若 `app` 无 `open_dice_roll` 则回退直接 `dice_panel.gd` + `open_modal`。
- BattleScreen 返回约定：胜利 `app.show_screen("secret_realm", {"trial_id": tid})`；失败先 `abandon_secret_run()` 再 `{"trial_id": tid, "failed": true}`。本屏 `_ready` 只认 `get_secret_run()` 与 `failed`。
- **骰子弹窗被 Esc 关闭**（main 的 `_handle_back` 直接 `close_modal`，不会回调）：本屏保留 `_pending_battle` 且 `_battle_launched=false`；下次点「进入」时检测到 `has_modal()==false` 即清掉 pending 重新开骰。测试覆盖：关掉骰子弹窗 → 再点进入 → 骰子弹窗重新出现。
- 返回剧场后 `_last_result_text = "论剑得胜，前路已开。"`（由 `screen_params.trial_id` 判定为战斗归来），面板 `◇` 行显示。

### 4.4 收尾 / 总结 / 放弃

- 最后节点 cleared（或从最终 boss 胜利返回后 `index >= nodes.size()`）→ `_finish_run()`：
  1. 快照 `_summary_nodes`（清 run 前）；2. `GameState.secret_finish_run()`；3. `_summary = 返回结果`；4. `_mode="summary"`；5. 重建为总结页。
  - `secret_finish_run()` 返回 `{ok, loot:{ingredients,minerals,fate,coins,treasures,equipment}, treasure, fate, coins}`（本屏只在 `ok` 时进总结；`ok=false` → toast + `_notice_text` + 回选择页）。
- 总结页（900×660 面板，x=190,y=30）：
  - `秘 境 试 炼 · 圆 满` / 「试 炼 圆 满」 brush / `<试炼名> · <subtitle>` / 分隔线；
  - 行程轨迹：5–6 个小字盒（kind 字形 + 类型名）+ `—`；
  - `trial.desc`；「圆 满 结 算」框：`机缘 +N`、`银两 +N`、灵宝/药材/矿物/装备（来自 `_summary.loot`），若已拥有该试炼灵宝再显示「灵宝「X」已入囊中」；
  - 「行程 n / n 幕 · 皆已过 · 沿途战利已随时入囊 · 本周此境已入，下周四 00:00 后可再入」；
  - `再 选 他 境`（→ 选择页 + success notice「试炼已圆满 · 下周四 00:00 后可再入此境。」） / `返 回 落 雁 镇`（→ hub）。
  - 注：`圆满结算` 只列 `secret_finish_run()` 的**通关结算**（fate/coins/treasure）。沿途 loot、战斗 claim、奇遇奖励当时已入账，不再累加显示。
- 放弃：顶栏 `‹ 离开秘境`、底部 `放弃试炼 · 离开`、`on_escape()`（theater 模式）都会：
  `app.confirm("放弃试炼？", "此境尚未走完，此时离开将视为放弃。\n本次进度不保，此境本周也不可再入。\n\n当前进度：第 x / n 幕。", "放弃并离开", Callable(self,"_do_abandon_and_hub"), "继续试炼", true)` →
  确认后 `_do_abandon_and_hub()` → `GameState.abandon_secret_run()` → `app.show_screen("hub")`。取消则留在原页。
  - 无 run 时 `_on_leave_pressed()` 直接回 hub。
- `on_escape()` 路由：`select` → `hub`；`theater` → 放弃确认（同上）；`summary` → 选择页（`_on_summary_again`，带 success notice）。
- 背景：剧场/总结用 `_page_bg(trial)` = `secret_realm.png` → `trial.bg` → `hub.png`；舞台长卷本体用 `trial.bg` → `secret_realm.png` → `hub.png`。

## 5. QA 可调状态与方法

> 全部在 `app.current_screen` 上访问。进入界面后 `_ready()` 同步完成构建，等 2–3 帧让 `_scroll_to_current()` 滚完即可截图。

### 5.1 状态字段（只读观察）

| 名称 | 类型 | 含义 |
|---|---|---|
| `_mode` | String | `"select"` / `"theater"` / `"summary"` |
| `_trial_id` | String | 当前/最近试炼 id（选择页常为空；进入剧场后为 trial id） |
| `_nodes` | Array | 当前 run 的节点副本（`kind, done, enemy_id?, treasure?`；清节点后刷新） |
| `_current_index` | int | 当前节点 index（== `get_secret_run().index`；summary 时为 nodes.size()） |
| `_run` | Dictionary | 最近一次 `_adopt_run` 的 run 副本（summary 后为 `{}`） |
| `_window` | Dictionary | `get_secret_window()` 结果 |
| `_summary` | Dictionary | `secret_finish_run()` 返回（summary 时） |
| `_selected_trial_id` | String | 最近点击/进入的试炼 id |
| `_last_result_text` | String | 剧场底部 `◇` 行的最近结果文本 |
| `_notice_text` / `_notice_kind` | String | 选择页顶部提示 / `"warn"|"success"|"info"` |
| `_scroll` | ScrollContainer | 横向长卷（可查 `scroll_horizontal`） |
| `_node_controls` | Array[Button] | 各场景卡（`_node_controls[i]`） |
| `_enter_btn` | Button | 底部「进入此景」按钮 |

### 5.2 可调方法

| 方法 | 说明 |
|---|---|
| `_enter_current_node()` | **主入口**。等价点击当前节点：按 kind 分派（见 4.3）。只有在 `_mode=="theater"` 且无 `_busy` 时生效。 |
| `_enter_trial(trial_id) -> bool` | **跳过确认框**直接 `begin_secret_trial`（要周四 + 等级区间 + 未入）；成功 → 剧场。QA 最常用（`scr._enter_trial("trial_qingluo")`）。 |
| `_open_trial_confirm(trial_id)` | 打开 `app.confirm` 确认框（会检查 allowed）。 |
| `_on_dice_resolved(first_side)` | 骰子回调；QA 可在 `_enter_current_node()` 之后直接调用 `0/1` 跳过真实骰子（`0` 玩家先手、`1` 敌方先手）→ 进 BattleScreen。 |
| `_do_abandon_and_hub()` | 不做确认，直接 `abandon_secret_run()` → hub。 |
| `_go_select()` | 只切回选择页（**不** abandon run；正式流程只用于 summary 之后）。 |
| `_on_summary_again()` | summary → 选择页（并设置 success notice）。 |
| `_on_summary_home()` | summary → hub。 |
| `_debug_force_clear_current_node()` | QA 专用：调 `secret_node_cleared(current)` 推进 1 格，**不发奖**（即使当前是 battle/event）。用于快速走到目标节点。 |
| `_debug_force_clear_to_summary()` | QA 专用：循环 cleared 到结束 → `_finish_run()` 总结（**不发节点奖**；会发 `secret_finish_run` 通关结算）。 |
| `_current_node() -> Dictionary` | 当前节点 dict。 |
| `_scroll_to_current()` | async 把当前卡滚到视口中央（一般不必手动调）。 |
| `_refresh_*` 无 | 通过 `_reload_from_run()` / `_build_select()` 重建；直接改数据后调后者即可。 |

### 5.3 常用 QA 流程

```gdscript
# 1) 进选择页：必须先设周四调试时间（否则 5 张卡全不可入）
GameState.new_game("mo", "QA")
GameState.mark_tutorial_seen()
GameState.set_debug_local_time({"year": 2026, "month": 12, "day": 17, "weekday": 4})
app.show_screen("secret_realm", {}, false)
await get_tree().create_timer(0.9).timeout
var scr = app.current_screen            #->_mode == "select"

# 2) 直接入境（跳过确认）
scr._enter_trial("trial_qingluo")        # -> _mode == "theater", _nodes.size()==5, _current_index==0

# 3) 进入当前节点。若为 battle/boss：
scr._enter_current_node()                # -> app.has_modal()，app._dice_panel 出现
app._dice_panel._on_roll_pressed()        # 掷骰（平手再按一次）
app._dice_panel._on_roll_pressed()        # 非平手后：开始论剑 → BattleScreen
# 不想走真实骰子： scr._on_dice_resolved(0)
# BattleScreen 里： bs._claim_ai_victory() 会 claim_secret_battle → 奖励弹窗「继续探索」→ show_screen("secret_realm", {"trial_id": tid})

# 4) 快速到总结（跳过真实战斗，不发节点奖）：
scr._debug_force_clear_to_summary()      # -> _mode == "summary"，_summary.ok == true

# 5) 放弃：scr.on_escape() 或 _on_leave_pressed() → app.has_modal() 确认框 → 按「放弃并离开」；
#    或直接 scr._do_abandon_and_hub()
```

EventDialog 的 QA 驱动（event/treasure 节点会打开它）：`dlg = 找到 app._modal_root 下 has_method("debug_phase") 的面板`；
`dlg.debug_skip_dialogue()` → `dlg.debug_choose(第一个 enabled 的选项)` → 若 phase=="outcome" 则 `dlg.debug_continue_outcome()`；
关闭后 Events 会调用本屏 `_on_trial_event_done`，自动 cleared 并刷新剧场。

## 6. 自测记录（v1.1）

测试环境：Godot 4.8 stable，Windows，`--path <工程>`，实测 1280×720 截图（`get_viewport().get_texture().get_image()`）。

### 6.1 官方 QA 模式

```
godot --path . -- --qa=secret
```

- 结果：exit 0；`screenshots/qa_secret.png` 1280×720（周四、Lv.1 → 青萝灵谷可入，其他 4 境等级不足；五卡与页脚不溢出）。
- 补拍（临时探针，已删）覆盖：选择页 Lv.7、剧场 x1–x6、骰子、战斗、奖励弹窗、Events 对话/选项/后话、放弃确认、失败选择页、圆满总结。

### 6.2 临时自动化探针（`tests/_secret_dev_probe.*`，测试后已删除）

| 段落 | 结果 | 覆盖 |
|---|---|---|
| 全流程真实点击流（选择 → 卡片 confirm → 剧场 → loot → 骰子 → battle → claim → 奖励 → 继续 → event → … → boss → summary） | **34 PASS / 0 FAIL** | `_enter_current_node`；dice→battle `secret`/`first_side`/enemy params 正确；battle 胜利回屏恢复；`secret_finish_run`；run 清空；attempt 记录；滚动跟随（index≥3 时 scroll_h>0） |
| 选择页交互 / 骰子上手 / 失败 / 放弃 / summary 快捷路径 / 灵宝回退 | 全部产品检查通过（`13_failed_select` 的「本周已入」由截图确认；那 1 条 FAIL 是探针的 `_find_button` 跳过 disabled 卡） | 真实鼠标事件点卡→确认框；`on_escape` 放弃确认→abandon→hub；`failed:true`→选择页提示 + 本周已入；`_debug_force_clear_to_summary`；已拥有灵宝→loot 回退 |
| 骰子 Esc→重开；BattleScreen 中途离开→failed 选择页；总结按钮 | 15 PASS / 2 FAIL（2 条为探针文本写成「返 回 落 雁 镇」而选择页顶栏是「返回落雁镇」；修正后 5 PASS / 0 FAIL） | 骰子弹窗关掉再点「进入」可重开；`bs._leave_ai_battle()`→`failed:true`；`再选他境`→success notice；`返回落雁镇`→hub |

> 说明：上面两处 FAIL 均为探针自身查找字符串/禁用按钮的问题，不是界面逻辑失败；对应截图 13/22 可见正确文案与状态。

### 6.3 关键实测数据

- 周四 Lv.1：`get_trial_status("trial_qingluo")` allowed=true；其他 4 境为等级不足。
- `_enter_trial("trial_qingluo")` → `_nodes` 5 项（loot/event/battle/battle/boss 随机序），`_current_index=0`。
- 某轮全流程：`nodes=[loot, battle, event, battle, boss]`；`first_side` 与骰面一致（2:1 → 0；3:4 → 1）；battle `_secret_ctx` 的 `trial_id`、`node_index`、`_enemy_id` 均正确；boss claim 后回屏自动 summary（`fate=8, coins=32`，灵宝已入囊）。
- 6 幕（星陨古战）：`_scroll.scroll_horizontal` 在 index 2 时为 126（居中），说明滚动跟随生效；`_nodes.size()==6`。
- 失败：`abandon_secret_run()` + `show_screen("secret_realm", {"trial_id": ..., "failed": true})` → `_mode=="select"`、`_notice_kind=="warn"`、`_notice_text` 含「试炼失利」、卡片显示「本周已入」且 CTA 禁用；`secret_run` 为空。
- 放弃确认：`on_escape()` → modal → 取消保持 run active；确认 → `abandon_secret_run()` → hub，`secret_run` 为空，attempt 日期保留。
- 真实鼠标 `push_input` 点击试炼卡中心 → confirm 弹出（通过）；`_enter_trial` 之后 `_mode=="theater"`。

## 7. 已知缺口 / 注意事项

1. **Events 依赖**：`scripts/autoload/events.gd` 的 `Events` autoload 由 lead 加在 `project.godot`；本屏用 `get_node_or_null("/root/Events")`，即使缺失也不会报错——event 节点回退 loot、treasure 节点回退灵宝/loot。`Events.auto_enabled=false` 时 `play_trial_event` 仍会打开试炼事件（Events 的实现如此），本屏不额外限制。
2. **treasure 经 Events 路径**：按 lead 约定，`play_trial_event` 返回 true 时它已发奖，本屏只 `secret_node_cleared`，不再补发 trial.treasure；该灵宝若仍未拥有，会在最终 `secret_finish_run()` 补发（`若未拥有必得`）。Events 返回 false 时本屏才直接发 trial.treasure；已拥有则 `_roll_simple_loot` + `add_loot` 回退。
3. **loot 数值**：优先调用 `GameState._roll_secret_loot(trial, false)`（与 claim 的普通战利同一套）；若该方法被重命名，本文件有本地 fallback（1 药材 + 1 矿物 + fate_range/coins_range 随机）仍能发奖。
4. **圆满结算**只列 `secret_finish_run()` 的最终结算（fate / coins / 宝藏）；沿途战斗、拾遗、奇遇所得已入账，不重复列。界面用「圆满结算 + 沿途战利已随时入囊」说明。
5. 本屏不监听 `GameState.state_changed` 自动刷新；页面切换/节点完成时自行重建。在屏内直接改 `GameState` 后若需刷新，调用 `_reload_from_run()` / `_build_select()`（QA 可用）。
6. 战斗胜利回屏的 `_last_result_text` 固定为「论剑得胜，前路已开。」；具体战利由 BattleScreen 的「试炼所得」弹窗展示，本屏不重列。
7. 选择页的「本周已入」除 `attempted_today` 外，用 `get_secret_attempt_for()` + 本地日期折算本周四（周一为一周之始）做辅助判断；跨周逻辑由 `get_trial_status` 的 date_key 为准（周四当天）。
8. 未改动 Hub / main / battle / project.godot 等任何他人文件；`screenshots/qa_secret.png` 是运行 lead 的 `--qa=secret` 产生的 QA 产物。
