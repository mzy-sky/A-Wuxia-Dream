# 《一个武侠梦》· A Wuxia Dream

> 2D 像素风 · 暗黑中国风 · 武侠卡牌对战 · 炼丹修仙 · 秘境装备商肆奇遇 · 局域网同袍论剑

**「一纸江湖，半盏浮生。剑、丹、符，不过一场不愿醒的梦。」**

[![最新发行](https://img.shields.io/github/v/release/mzy-sky/A-Wuxia-Dream?display_name=tag&sort=semver)](https://github.com/mzy-sky/A-Wuxia-Dream/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Godot 4.8](https://img.shields.io/badge/Godot-4.8-478cbf)](https://godotengine.org)
[![CI](https://github.com/mzy-sky/A-Wuxia-Dream/actions/workflows/ci.yml/badge.svg)](https://github.com/mzy-sky/A-Wuxia-Dream/actions/workflows/ci.yml)

![《一个武侠梦》封面：红月下的孤剑侠客](docs/cover_1440x360.png)

![v1.1 江湖万象画面总览](screenshots/00_overview_v11.png)

![v2.0 同袍论剑 · 三骰定先手](screenshots/38_lan_dice_v2.png)

**《一个武侠梦》**是一部原创 2D 像素武侠卡牌对战游戏：从落雁镇出发，选择三命格之一，靠 36 张武学卡牌挑战六位悬赏强敌；炼丹、通穴、铸神兵、逛商肆、每周四闯秘境、应对 45 条江湖奇遇，掷骰定先手，走向没有尽头的周目。Windows / Android 双端同源，Godot 4.8 开源。

**v2.0.0「三骰同袍」**：局域网双方各掷三骰、总点大者先手；可携装备、丹药与升级后的属性入局，修炼等级差限制在 1 级以内。

- **一局能上手**：点击选牌、3 点内力、抽 5 打 5；敌方意图提前可见。
- **一条江湖路**：落雁镇 → 六道悬赏 → 血月崖终章；结局后仍可继续轮回。
- **一整个江湖**：炼丹、修炼等级、穴窍、装备、灵宝、商肆、秘境、随机事件、周目。
- **四种战场**：单机 AI 悬赏 / 每周四 2D 横版秘境试炼 / 局域网「同袍论剑」双人房间（三骰定先手 · 携修行入局）。

> **English:** *A Wuxia Dream* is an original 2D pixel-art wuxia deckbuilding roguelite for Windows and Android (Godot 4.8): 3 heroes, 36 cards, 6 bounty bosses, alchemy, cultivation, forging, a shop, weekly side-scrolling secret realms, 45 dialogue events, dice-rolled initiative and unlimited New Game+ cycles. Fully open source under MIT.

## 入梦 · 一场不愿醒的江湖

落雁镇的雨，总是在灯快燃尽的时候落下来。你推门进来，抖落肩上的水，把一柄旧剑靠在桌边。柜上压着一纸悬赏，酒壶还温着——江湖很大，而今晚，只够你翻开第一张牌。

《一个武侠梦》是一部原创 2D 像素武侠卡牌对战游戏。三名命格、三十六张武学卡牌、六位悬赏、九处穴窍、四十五桩奇遇、五处只在周四开启的秘境，再加一条通向登仙的修炼长路和无尽的周目。**Windows 与 Android 双端同源，Godot 4.8 + GDScript，MIT 开源。**

> 读完整的江湖故事：[**《一个武侠梦》· 一场不愿醒的江湖**](docs/INTRODUCTION.md)（含 1440×360 封面）。

### 开源与联动

- **本仓库**：完整游戏 —— Godot 4 源码、原创素材、内容数据、测试、文档与双端发布物。
- **通用开发框架**：[A Wuxia Dream · Turn-Based Card Battle Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework) —— 从本作通用战斗核心抽离出的纯逻辑框架，不含本游戏素材、内容或 UI；含 341 条测试、内容 schema、API 文档，方便开发者更低成本地制作自己的回合制卡牌对战游戏。
- 本作是这套框架的完整参考实现，框架是战斗规则的可复用底座；两个仓库互相链接，欢迎一起 Star / Issue。

---

## 立即开玩 · v2.0.0 双端

| 方式 | 说明 |
|---|---|
| **Windows 成品** | [下载 A-Wuxia-Dream_v2.0.0_Windows_x64.exe](<https://github.com/mzy-sky/A-Wuxia-Dream/releases/download/v2.0.0/A-Wuxia-Dream_v2.0.0_Windows_x64.exe>)（Windows x64，单文件约 110 MB，内嵌全部资源；无需安装 Godot）。**单端分发只需发这一个 exe。** |
| **Android 成品** | [下载 A-Wuxia-Dream_v2.0.0_Android_arm64.apk](<https://github.com/mzy-sky/A-Wuxia-Dream/releases/download/v2.0.0/A-Wuxia-Dream_v2.0.0_Android_arm64.apk>)（Android 7.0+ / arm64-v8a，约 35.7 MiB，横屏，已签名 v2/v3）。**单端分发只需发这一个 APK。** |
| **双端发布包** | [下载 A-Wuxia-Dream_v2.0.0_dual_release.zip](<https://github.com/mzy-sky/A-Wuxia-Dream/releases/download/v2.0.0/A-Wuxia-Dream_v2.0.0_dual_release.zip>)：Windows exe + Android APK + 40 张截图 + 文档 + 许可 + SHA-256 校验和。 |
| **从源码运行** | `git clone https://github.com/mzy-sky/A-Wuxia-Dream.git` → 用 Godot 4.8 导入 `project.godot` 按 F5；Windows 可双击 `run_game.bat`（读取 `GODOT` 环境变量或 PATH 里的 godot）。 |
| **全部发行** | [GitHub Releases](https://github.com/mzy-sky/A-Wuxia-Dream/releases) · [v2.0.0 发布说明](docs/RELEASE_NOTES_v2.0.0.md) |

Windows 端用鼠标/键盘；Android 端直接**点按**（触屏会映射为鼠标点击，本作没有悬停依赖），**Android 返回键等同 `Esc`**：先关闭弹窗，否则返回上一层。逻辑分辨率 1280×720；Android 锁定横屏（`sensor` 显示器上为横屏），16:9 画布居中、宽屏两侧留黑。

**Android 安装**：把下载的 `A-Wuxia-Dream_v2.0.0_Android_arm64.apk` 传到手机（数据线 / 网盘 / 聊天工具均可）→ 点开 APK 允许「安装未知应用」→ 安装 → 点「一个武侠梦」图标启动。仅支持 64 位 ARM 手机（`arm64-v8a`，Android 7.0 及以上）。首次安装可能遇到 Play Protect 的未知来源提示，需选择「仍要安装」。

**签名与发布**：Android APK 使用项目自建 release key 签名（v2/v3 校验通过）；**私钥、keystore 与签名密码不随源码发布**，`export_presets.cfg` 中的凭据字段已清空，重新构建时请使用你自己的签名配置（见 [`docs/MOBILE.md`](docs/MOBILE.md)）。Windows exe 未做 Authenticode 签名，首次运行 SmartScreen 可能提示未知发布者。发布清单、SHA-256 与已知边界见 [`docs/RELEASE_NOTES_v2.0.0.md`](docs/RELEASE_NOTES_v2.0.0.md)、[`docs/MOBILE.md`](docs/MOBILE.md)，公开版脱敏记录见 [`docs/PUBLIC_AUDIT.md`](docs/PUBLIC_AUDIT.md)。

存档写入 `user://wuxia_save.json`，每次关键操作后自动保存；Android 存档随应用沙盒保存，卸载应用会清除存档。

---

## v2.0「三骰同袍」· 联机新篇

> 2026-12-23：局域网「同袍论剑」不再只是基础命格的切磋——三骰定先手、携装备丹药与升级属性入局、修炼等级差限制。

| v2.0 联机规则 | 说明 |
|---|---|
| **三骰定先手** | 联机开局时**双方各掷三枚 d6**，累计点数大者先手；平手整组重掷。先手可能是房主（0 号位）或客人（1 号位）。**人机局仍是双方各一颗骰**。 |
| **携修行入局** | 双方各自携带 `GameState.get_lan_loadout()`：修炼等级、穴窍、灵宝、已装备装备（合并为 9 项战斗加成）、丹囊快照。开局加成在各自第一个回合开始生效；`attack_bonus` / `draw_bonus` / `pill_heal` 等也按行动方分别结算。 |
| **联机丹药** | 联机可用右下「丹囊」：不耗内力、每回合限一枚、用后消耗；苏青鸾首丹额外回血、`pill_heal` 等同样生效；房主权威结算，客人本地丹囊随状态同步扣除。 |
| **等级限制** | 联机大厅只允许**双方修炼等级差 ≤ 1 级**。客人加入时 `rpc_hello` 校验，房主开局时再校验；超出则不能同房开战。房间座位显示等级与丹囊枚数。 |
| **仍未联机化的内容** | 周目倍率、随机事件、秘境、援手等仍只属于单机 AI；联机无 AI 意图、无观战、无断线重连。 |

完整变更、协议增量与复现见 [docs/V2.0_NOTES.md](docs/V2.0_NOTES.md)。

---

## v1.1 江湖万象 · 新增内容

> 2026-12-17：在 v1.0 卡牌对战 / 炼丹 / 闭关 / 悬赏 / 局域网的基础上，新增一整套“修行百业”与随机江湖。

| 新系统 | 玩法 |
|---|---|
| **修炼等级 · 机缘** | 新增「机缘」进度：对战、秘境试炼、成功炼丹、打造装备、商肆买卖、随机事件都会增长机缘；机缘达到阈值自动晋升修炼等级：凡尘→炼气→筑基→金丹→元婴→化神→炼虚→合体→大乘→渡劫→羽化→登仙（12 级）。每级最大气血 +2；Lv.5 起开局护盾 +1；Lv.8 起开局力量 +1。机缘也可被事件扣除（会降级）；穴窍仍以修为点打通，两条成长线并存。 |
| **百炼工坊 · 装备打造** | 8 张装备图纸（兵器 3 / 护甲 2 / 佩饰 3），用 7 种矿物 + 银两打造；品质分凡/良/上/绝，加成随品质放大；3 个装备槽（兵器/护甲/佩饰），可装备、卸下、同槽替换；背包内装备一览；当前 9 项总加成；商肆「百炼锤」提高上品/绝品率。 |
| **江湖商肆** | 5 类货品 + 出售：百草矿物（12 药材 + 7 矿物）、百工器具（百炼锤/灵药碾/寻宝罗盘/商贾算盘）、神兵宝匣（凡铁/百炼/天工三档，开随机装备）、侠客装扮（3 称号/3 头像框/2 披风）、洞府装饰（4 件陈设）。每笔买卖得机缘；装扮可换装并显示在侠客帖、洞府陈设显示在落雁镇。 |
| **秘境试炼** | **每周四 00:00–24:00** 开放；5 处秘境按修炼等级区间限制：青萝灵谷 Lv.1–2、赤焰熔窟 Lv.3–4、玄冰寒渊 Lv.5–6、星陨古战 Lv.7–8、太虚古墟 Lv.9–12；**每处秘境每周仅可入一次**。2D 横版长卷剧场，5–6 幕从左向右推进，每幕随机为灵兽战 / 灵材拾遗 / 奇遇 / 宝匣 / 首领；每个秘境灵兽、灵宝、药材矿物与事件池不同；首通必得专属灵宝，圆满有额外机缘与银两。 |
| **随机事件** | 大厅、秘境、炼药后、人机对战中随机弹出 galgame 式对话（45 条事件，1–5 星）。四类：**对战**（大厅下战书：接战/拒绝，胜得随机奖励，败/拒扣机缘与资源；战斗中对手多一名援手构成 1v2，援手气血清零退出）、**求助**（卖药材/矿物/装备换银两+机缘；乞讨者只给机缘）、**援助**（战斗中队友＋1，每回合助战，胜后分你奖励；亦有欺骗者趁火打劫，需自行判断）、**剧情**（各试炼专属小故事与彩蛋，无奖励）。 |
| **周目 · 掷骰** | 人机对战前**掷骰定先手**（人机局双方各 1 颗、点数大者先手，平手重掷；秘境战斗同样掷骰；联机局为双方各 3 颗、累计总点大者先手）。本周目 6 悬赏全破后可在论剑台入下一周目；**周目无上限**：敌人最大气血 ×(1+0.12×(周目-1))、敌方攻击 ×(1+0.08×(周目-1))、悬赏奖励 ×(1+0.25×(周目-1))，并增加机缘/银两/矿物/随机装备掉率。 |
| **新素材** | 新增 3 张 1280×720 背景（百炼工坊、江湖商肆、秘境试炼）、7 矿物、8 装备、4 工具、8 装扮、4 装饰、5 灵宝、5 灵兽立绘与头像、6 个 UI 图标；全部原创像素绘制，脚本 tools/art_expansion.py 可复现，见 docs/ART_EXPANSION.md 与联系表 docs/art_expansion_preview.png。 |

---

## 游戏内容

| 系统 | 已实现内容 |
|---|---|
| **命格（流派）** | 3 位可选英雄：墨无涯·孤鸿剑客、苏青鸾·青囊丹师、清尘子·玄门道士。各有独立初始牌组、气血/内力与被动。 |
| **卡牌对战** | 36 张原创卡牌（5 大类型 · 4 档稀有度）；回合抽 5、基础内力 3、手牌/牌堆/弃牌/消耗堆；伤害、护盾、易伤、虚弱、力量、中毒、回春、定身、条件效果、消耗牌。 |
| **AI 悬赏** | 6 位强敌（刀疤三→阿紫→铁山→玄清→夜枭→焰罗刹），各有循环招式与条件特殊意图；敌方意图提前显示；首胜解锁下一位并获得额外奖励。 |
| **奖励与牌组** | 每场胜利三选一获得新牌（可跳过）；首胜额外修为、药材；牌组可在落雁镇查看。 |
| **修炼等级 · 机缘** | 机缘进度推进 12 级修炼等级（详见上表）；对战/秘境/炼丹/打造/商肆/事件皆可得机缘，事件会扣除机缘。 |
| **百炼工坊** | 8 件装备图纸、7 种矿物、3 槽装备；品质四档、可强化 9 项战斗加成。 |
| **江湖商肆** | 5 类货品 + 出售；基础材料、工具、神兵宝匣、装扮、装饰。 |
| **秘境试炼** | 每周四 24h 开放，5 级秘境、横版剧场；每处每周一次；灵兽/灵宝/资源/事件差异化。 |
| **随机事件** | 45 条；对战/求助/援助/剧情；1v2 援手、队友＋1、欺骗者；事件等级 1–5 星。 |
| **周目与掷骰** | 人机对战前掷骰定先手；周目无上限，敌强赏厚；六悬赏全破可入轮回。 |
| **百草丹房** | 12 味药材、13 张丹方、3 种火候（文火/武火/文武火）、4 档品质（凡/良/上/绝）；可自由配药试验，支持一键按丹方填药；火候相合更易出高品，失败返还最后一味药材并得丹道经验；苏青鸾炼丹有品质加成。 |
| **丹囊** | 已炼丹药在 AI 悬赏战斗中可服用：不耗内力、每回合限一枚、用后消耗；三英雄被动（苏青鸾首丹额外回血）与经脉加成都会生效。 |
| **周天闭关** | 任脉/督脉/冲脉 3 条经脉、9 个穴窍（仍消耗修为点打通）；提供最大气血、开局护盾/回春/力量、攻击加成、首剑加成、丹药回复、开局施毒、额外抽牌等永久被动。另有由机缘进度自动推进的修炼等级（12 级，见上）。 |
| **江湖录** | 图鉴含 36 张武学卡牌、13 张丹方丹药、12 味药材、6 位强敌；卡牌与丹方可点选查看卷宗详情。 |
| **同袍论剑（局域网）** | ENet UDP 28777 双人房间；UDP 28778 局域网发现 + 手动 IP 加入；**v2.0 起：三骰定先手，携装备/丹药/升级属性，等级差 ≤ 1 级**；房主权威同步，客人看不到对方手牌；掉线/认输/返回房间已处理。 |
| **网络联机大厅** | **明确标注「未开放 · 暂未开发」的占位页面**；展示未来规划（跨域匹配/天梯段位/宗门争霸/江湖名帖），当前版本不提供跨网络匹配。 |
| **流程与结局** | 开场指引、悬赏解锁、血月崖终章、制作名单、结局后回到落雁镇继续挑战。 |
| **体验细节** | 像素 UI 全自绘、环境粒子、战斗飘字/震屏/受击闪光、剑光/卡牌/丹炉/语音式反馈音效、3 首原创循环 BGM、新手/战斗/炼丹/闭关/联机分主题指引、设置（音乐/音效/全屏/震屏）。 |

### 三大命格

| 命格 | 流派/定位 | 气血 | 被动 |
|---|---|---:|---|
| 墨无涯 · 孤鸿剑客 | 剑招连击、爆发；易上手 | 70 | 每回合第一张【剑招】牌伤害 +3 |
| 苏青鸾 · 青囊丹师 | 中毒、丹术、恢复；丹药联动 | 62 | 每回合首次服丹额外回复 2 气血；炼丹品质加成 |
| 清尘子 · 玄门道士 | 符法、护盾、易伤、定身 | 66 | 每回合首次获得护盾额外 +2 |

---

## 怎么玩（三分钟上手）

1. **择命格入江湖**：选一位英雄、取侠名 → 进入落雁镇。
2. **论剑台**：先在悬赏榜挑战刀疤三。每回合有 3 点内力、抽 5 张牌；点击手牌选中，再点敌人或按「出牌」施展；双击卡牌可快速出牌。按「结束回合」或空格结束本回合。
3. **战后三选一**：胜利后领取修为与药材，再择一张新牌加入牌组（也可跳过）。
4. **百草丹房**：点击药材放入丹炉（1–3 味），选火候，按「开炉炼丹」。点击丹方图谱可一键填入；炼成丹药自动进丹囊。
5. **周天闭关**：用修为点打通任脉/督脉/冲脉的九处穴窍；同时看顶部的「修炼等级」机缘进度条——达到阈值自动升级。
6. **秘境试炼**：每周四 00:00–24:00 进入；选等级相符的秘境 → 掷骰定先手 → 在横向长卷中逐幕推进（灵兽战 / 灵材 / 奇遇 / 宝匣 / 首领）。每处秘境每周只能进一次。
7. **百炼工坊**：用矿物和银两打造装备 → 装入兵器/护甲/佩饰槽 → 在「当前总加成」里查看生效。
8. **江湖商肆**：买药材矿物、工具、神兵宝匣、装扮与洞府装饰；也可「出售」多余资源。每笔交易都涨机缘。
9. **随机奇遇**：大厅拜访、秘境途中、炼药之后、人机对战中随机弹出对话；可接下战书、卖货给求助者、接受（或识破）援手、读一段江湖故事。
10. **周目与掷骰**：打悬赏前先掷骰定先手；击败本周目六道悬赏后，在论剑台右上点「入轮回」进入下一周目（无上限）。
11. **同袍论剑**：同一局域网内，一台创立房间，另一台输入房主 IP 或刷新附近房间加入；双方各选命格、准备，房主开始对局后先看三骰定先手，再携装备丹药与修炼加成入局。

### 战斗要点

- **护盾**会抵消伤害，但自己下回合开始时会清空。**力量**增加每段攻击伤害；**易伤** +50%；**虚弱** −25%；**中毒**在回合开始掉血（无视护盾）后减 1 层；**回春**在回合开始回复并减 1 层；**定身**跳过下一回合。
- 敌人意图气泡会先告诉你它下一步要做什么（普攻、多段、上盾、施毒、定身、无视护盾的重击……）。
- 每回合只能服一枚丹药；丹药是 0 内力的即时效用，用掉就没了。
- 快捷键：鼠标左键选牌/确认目标，右键取消，双击快速出牌，空格结束回合，`Esc` 取消选牌 / 打开离开确认 / 返回上一层。
- v1.1 战斗奇遇：每场人机对战最多一次随机事件；敌人可能多一名「敌方援手」（1v2，先打援手）；也可能有「战友」每回合结束时先替你出手（战后分奖励或行骗）。
- 周目越高，敌人气血与攻击越高，但悬赏掉落的修为、机缘、银两、矿物与随机装备也越好。

---

## 界面预览

| 论剑台 | 百草丹房 |
|---|---|
| ![战斗](screenshots/06_battle.png) | ![炼丹](screenshots/11_alchemy.png) |
| **周天闭关** | **江湖录** |
| ![闭关](screenshots/12_cultivation.png) | ![江湖录](screenshots/13_compendium_cards.png) |
| **同袍论剑房间** | **未开放的网络联机大厅** |
| ![房间](screenshots/18_lan_room.png) | ![网络大厅](screenshots/20_online_closed.png) |
| **百炼工坊** | **江湖商肆** |
| ![百炼工坊](screenshots/24_forge.png) | ![江湖商肆](screenshots/26_shop.png) |
| **秘境试炼 · 选择** | **秘境剧场 · 横版推进** |
| ![秘境选择](screenshots/28_secret_select.png) | ![秘境剧场](screenshots/29_secret_theater.png) |
| **江湖奇遇 · 剧情对话** | **掷骰定先手** |
| ![奇遇对话](screenshots/30_event_dialogue.png) | ![掷骰](screenshots/32_dice.png) |
| **援手助战** | **援手回礼** |
| ![援手](screenshots/34_helper_battle.png) | ![援手回礼](screenshots/36_helper_reward.png) |

更多截图见 [`screenshots/`](screenshots/)（40 张，总览 [`00_overview_v11.png`](screenshots/00_overview_v11.png)）：标题、选角、落雁镇、悬赏榜、战斗、奖励、炼丹、闭关、图鉴、联机、终幕、指引、设置，以及百炼工坊、江湖商肆、秘境选择/剧场、奇遇对话/抉择、掷骰、事件对战、援手/援手奖励；**v2.0 新图**：三骰定先手（38）、同袍房间（39）、联机战斗（40）。

---

## 同袍论剑 · 局域网联机怎么用

1. 两台电脑连到**同一 Wi-Fi / 局域网**（也可同一台电脑双开测试）。
2. **房主**：进入「同袍论剑」→ 填侠名 → 点「创立房间」；把顶部显示的局域网 IP（可点「复制 IP」）告诉对方。
3. **客人**：进入「同袍论剑」→ 填侠名 → 点「刷新附近房间」等待发现，或把房主 IP 填入「房主 IP」→「加入房间」。本机双开填 `127.0.0.1`。
4. 进入房间后，双方各点选自己的命格、点「准备」；房主点「开始对局」→ **三骰定先手**（双方各三枚 d6，累计总点大者先手；平手整组重掷）→ 双方确认骰面后开战。
5. **携修行入局**：双方各自携带修炼等级、穴窍、灵宝、已装备装备的合并加成和丹囊快照；丹药仍是每回合限一枚、用后消耗（房主权威结算，客人本地丹囊随状态同步扣除）。**等级限制：双方修炼等级差 ≤ 1 级**，超出会被拒绝加入 / 禁止开局。房主本地计算并同步权威状态；客人发送出牌 / 结束回合 / 用丹请求，看不到对方手牌。每局结束双方回到房间，ready 重置，可再战；离开房间或掉线会得到提示并清理状态。

**公平性 / 对局约定**：v2.0 起联机可携带装备、丹药、灵宝、穴窍与修炼等级加成（并以修炼等级差 ≤1 级限制）；登场的仍是你所选命格的基础牌组、初始内力与命格被动。周目 / 随机事件 / 秘境 / 援手仍只在单机 AI 生效，无 AI 意图。

**网络端口**：ENet 对局 UDP 28777；局域网发现 UDP 28778。若发现被防火墙拦，直接手动 IP 加入即可；Windows 首次运行时请允许 Godot / 游戏通过专用网络。发现端口只做同一局域网广播，不连接互联网。

**网络联机大厅**：当前**未开发**。大厅页面只说明规划，不会发起联网；「前往同袍论剑」才能进行局域网游戏。

---

## 存档、设置与开发入口

- 存档：`user://wuxia_save.json`（Windows 下通常在 `%APPDATA%\Godot\app_userdata\一个武侠梦\` 或对应 Steam 工程数据目录）；环境变量 `WUXIA_SAVE_PATH` 可指定存档文件，供测试隔离。
- 设置：音乐 0–100%、音效 0–100%、全屏、战斗震屏；即时生效并自动保存。
- 开发 QA 参数（不影响正常游玩）：`-- --qa=smoke` 等，详见 [`docs/QA_REPORT.md`](docs/QA_REPORT.md)；`scripts/dev/qa_runner.gd` 在正式构建中也存在，但只有带 `--qa` 参数才会加载。
- 导出：`export_presets.cfg` 预制了 Windows Desktop 与 Android 导出项（签名字段为空白，请填自己的 keystore）；`godot --headless --path . --export-release "Windows Desktop" "build/一个武侠梦.exe"`。构建产物 `build/`、`release/` 与 `release_signing/` 已加入 `.gitignore`，不入库。

---

## 工程结构

```
一个武侠梦/
├─ project.godot / export_presets.cfg / scenes/main.tscn
├─ .github/                    CI、安全扫描、Issue / PR 模板与社区健康文件
├─ run_game.bat                启动器（优先成品，其次本机 Godot 4.8）
├─ scripts/
│  ├─ main.gd                  屏幕切换、转场、弹窗、toast、联机全局接线
│  ├─ autoload/                GameState（存档/背包/经脉/机缘/装备/商肆/秘境）、Audio、Net、Events（随机事件）
│  ├─ data/game_data.gd        36 卡牌、3 英雄、6 敌人、12 药材、13 丹方、9 穴窍等基础数据；expansion_data.gd（装备/矿物/秘境/商肆/灵宝）、event_data.gd（45 条事件）
│  ├─ core/battle_model.gd     纯逻辑战斗模型（AI/LAN 共用、事件队列、丹药、状态）
│  ├─ core/enemy_ai.gd         敌人意图选择器
│  ├─ screens/                 title / hero_select / hub / encounter / battle / reward / alchemy / cultivation / compendium / lan / online / ending + forge / shop / secret_realm
│  ├─ ui/                      UIStyle、CardView、PixelBar、AmbientParticles、帮助、设置
│  └─ dev/qa_runner.gd         可选 UI 冒烟/鼠标点击/双进程联机/扩展流程自动化
├─ assets/art/                 backgrounds(13)、heroes(6)、enemies(22：含5灵兽立绘/脸)、cards(36)、items(25+新36)、ui(+6新)、fx
├─ assets/audio/               3 首 BGM + sfx/22 个 WAV
├─ assets/fonts/               Fusion Pixel 12px zh_hans（OFL）、Ma Shan Zheng（OFL）与许可文本
├─ tools/                      程序化美术/音频生成脚本（art_expansion.py、make_android_icons.py、make_overview_v11.py 等）与公共仓库扫描器
├─ art_src/                    Inkscape 纹章 SVG 原稿、Blender 丹炉工程/纹理
├─ audio_src/                  BGM 总谱、层数据与音频清单
├─ docs/                       设计总纲、卡表、核心/联机/扩展契约、事件与秘境说明、艺术/音频署名、QA 报告、移动端与发布说明、公开版审计
├─ tests/                      633 条战斗规则 + 84 条扩展存档 + 328 条周目/援手 + 222 条 ENet/UDP 断言
└─ screenshots/                v2.0 验收截图（00_overview_v11.png 为总览；38–40 为三骰 / 房间 / 联机战斗新图）

发行成品不藏在 Git 历史中（避免 100 MB 单文件上限）：全部由 GitHub Releases 提供下载。
```

---

## 原创素材与许可

- **背景 / 立绘 / 36 张卡图 / 丹药药材 / UI 图标 / 纹章 / 丹炉 / 配乐 / 音效** 全部为本项目原创：背景、角色立绘、卡图、物品与 UI 图标用项目内 Python + Pillow 像素绘制脚本逐张生成（保留 `tools/art_*.py` 可复现）；标题纹章与分隔符由 **Inkscape** 绘制并导出（原稿 `art_src/emblem/*.svg`）；炼丹炉由 **Blender** 低模渲染后再经 Python 像素化/调色（`art_src/blender/`）；3 首循环 BGM 与 22 个音效由 numpy 从零程序化合成（`tools/audio_gen.py`，总谱 `audio_src/scores.json`）。未使用外部商业图片/音频/采样。
- v1.1 新素材：3 新背景、7 矿物、8 装备、4 工具、8 装扮、4 装饰、5 灵宝、5 灵兽立绘/脸、6 新 UI 图标；由 tools/art_expansion.py 以固定种子程序化生成、可用 python tools/art_expansion.py verify 复核；详见 docs/ART_EXPANSION.md 与 docs/art_expansion_preview.png。
- 本机 GIMP 3.2.8 作为可用后期工具保留，但本版没有依赖其生成产物；像素管线的可复现源脚本已全部保留。
- Android 启动图标由同一纹章生成（`tools/make_android_icons.py` → `assets/art/ui/brand/android_*`：192×192 legacy 与 432×432 自适应前景/背景）。
- 字体：`assets/fonts/FusionPixel12.ttf`（Fusion Pixel Font / 缝合像素字体，TakWolf，SIL OFL 1.1，含上游字体许可）；`assets/fonts/MaShanZheng.ttf`（Ma Shan Zheng，Google Fonts，SIL OFL 1.1）。许可原文在 `assets/fonts/` 下。
- **开源许可**：本仓库的代码、原创美术与原创音频以 [MIT](LICENSE) 许可发布；字体 Fusion Pixel Font / Ma Shan Zheng 为 SIL OFL 1.1；Godot Engine 为 MIT。第三方声明见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
- 详细第三方声明：[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)；美术：[`docs/ART_BACKGROUNDS.md`](docs/ART_BACKGROUNDS.md)、[`docs/ART_PORTRAITS.md`](docs/ART_PORTRAITS.md)、[`docs/ART_CARDS.md`](docs/ART_CARDS.md)、[`docs/ART_ITEMS.md`](docs/ART_ITEMS.md)；音频：[`docs/AUDIO_CREDITS.md`](docs/AUDIO_CREDITS.md)。

---

## 自动化测试与验收

全部在 Godot 4.8.stable 下实际运行；详细命令、输出摘要与截图见 [`docs/QA_REPORT.md`](docs/QA_REPORT.md)。Windows 与 Android 双端同源、同版本号 **v2.0.0**；合计 **1483 条**自动断言/检查（另加 Android APK 静态校验）。

> 其中截图验收扩容至 40 张（原 37 张 + `38_lan_dice_v2.png` / `39_lan_room_v2.png` / `40_lan_battle_v2.png`）。

GitHub Actions 的 `ci.yml` 在 Linux 无头环境运行：公开仓库安全扫描 → `--import` → 3 组纯逻辑测试（633 + 84 + 328 条）；需要窗口/网络的 UI 冒烟、鼠标点击、LAN 协议/UI 与导出成品复跑在 Windows 上完成（本页下方与 QA 报告）。

| 测试 | 结果 |
|---|---|
| 战斗核心规则（`tests/test_battle_model.gd`） | **633 PASS / 0 FAIL** |
| v1.1 扩展存档/经济/秘境 API（`tests/test_expansion.gd`） | **84 PASS / 0 FAIL** |
| v1.1 周目/先手/援手/敌方援手（`tests/test_expansion_battle.gd`） | **328 PASS / 0 FAIL** |
| 局域网 ENet + UDP 协议（`tests/run_lan_test.ps1`，5 进程角色） | **222 PASS / 0 FAIL**，`LAN TEST: PASS` |
| UI 全流程冒烟（`--qa=smoke`，含 Android 返回键语义） | **64 PASS / 0 FAIL** |
| v1.1 扩展 UI 端到端（`--qa=expansion`：工坊/商肆/秘境/奇遇/援手/1v2） | **34 PASS / 0 FAIL** |
| 真实鼠标输入路径（`--qa=clicktest`，注入鼠标事件，非直接调函数） | **16 PASS / 0 FAIL** |
| 双窗口/双进程局域网 UI 联机（host 18 项 + client 20 项，含三骰面板/loadout/丹药） | **38 PASS / 0 FAIL** |
| 导出成品 `build/一个武侠梦.exe` 复跑 `--qa=smoke` | **64 PASS / 0 FAIL** |
| Android APK 静态验证 | `apksigner verify` v2/v3 通过 · `zipalign -c 4` 通过 · `aapt2` 包名/版本/权限/arm64 正确；**未在实体 Android 设备启动**（本机无设备/模拟器） |
| 视觉验收 | 全流程关键画面已逐张截图检查（见 `screenshots/`） |

测试覆盖：三英雄初始状态/被动、36 卡牌条件与效果、六大状态、9 个 meta 加成、13 方丹药品质量表与失败返还、6 敌 AI 循环/特殊意图、胜负、LAN public_state 隐藏手牌与回合切换、断线/房间满/连接超时/UDP 发现；**v2.0 新覆盖**：联机三骰（3 d6、无平手、总点大者先手、first_side=1）、双方 loadout（等级/9 项加成/丹囊）与等级限制、联机用丹（限次/消耗/苏青鸾首丹/丹药回复）、逐方 start bonus 与回合轮转、canonical loadout sanitize、UI 三骰面板与两进程 LAN 联机；**v1.1 新覆盖**：机缘进度/12 级修炼阈值/扣机缘降级、装备打造与品质/3 槽/灵宝/工具、商肆买入折扣/卖出入账/神兵匣/装扮自动穿戴、秘境周四窗口/等级区间/每周一次/5 幕节点/首通灵宝、周目缩放（HP/伤害/奖励）、first_side 先手、helper 每回合助战、enemy_ally 1v2 吸收/反击/退场、事件对话/战书/奖励/援手结算、扩展 UI 端到端流；UI 另覆盖 新游戏→选角→论剑→奖励→牌组→炼丹→丹囊→闭关→图鉴→指引/设置→联机入口→网络大厅占位→存读档→Android 返回键→LAN UI。

---

## 已知边界与后续路线

- **网络联机大厅未开发**（按需求延后）：无账号、无跨域匹配、无天梯服务；页面已明确标注未开放。
- **局域网只在单机双进程（127.0.0.1 与局域网 IP 发现回环）实测通过**；两台物理电脑跨路由器/Windows 防火墙放行未在本机实测。若遇连接失败，请先手动 IP 加入并允许 UDP 28777/28778 通过防火墙。
- 联网对局为房主权威模型，2 人房；房主断线则该局结束并返回 LAN 入口，客人断线则房主回到房间；无观战/断线重连/跨局战绩同步。
- 视觉/平衡为 v2.0.0：三命格共享 36 张牌池（含 6 张中立），每场胜利三选一；成长来自「机缘修炼等级 + 穴窍 + 装备 + 灵宝 + 工具」；没有卡牌升级/删牌商店。
- v2.0.0 的联机新增三骰定先手、携装备/丹药/升级属性、等级差 ≤1 限制；**周目倍率、随机事件、秘境、援手仍只属于单机 AI**，不进入局域网；网络大厅仍未开发。
- **联机等级限制为「双方修炼等级差 ≤ 1 级」**（`Net.LAN_LEVEL_SPREAD_LIMIT=1`）；当前没有跨等级房间选项，也没有联机天梯/匹配与战绩。
- **Android 版 v2.0.0 已重导但未在真机/模拟器运行**；v2 新联机三骰/loadout 等桌面端流程已测，移动端仅同源逻辑与 APK 静态验证（见 docs/MOBILE.md）。
- 部分 v1.1 平衡未经长线压测：周目缩放是线性无限增长，高周目下未做专项数值验证；秘境每周四窗口依系统本地时间（若系统时间不准会影响开放）。
- **Android 为 arm64-v8a 单 ABI APK（minSdk 24 / Android 7.0，targetSdk 36）**；本机没有连接 Android 真机，也没有安装模拟器（`adb devices` 为空），所以**实体 Android 设备上的启动、触屏、性能与局域网对局未运行验证**；已做 APK 签名/对齐/manifest/权限/资源静态验证，桌面端所有逻辑与 UI 检查均通过。
- **iOS 未导出**（Windows 环境无 macOS/Xcode 工具链）；Google Play 上架需 AAB、Play Console 账号与正式上传密钥，本包是本地自签名 APK，不是 Play 上架包。Windows exe 也未做 Authenticode 签名，首次运行可能被 SmartScreen 提示未知发布者。
- **Android ↔ Windows / Android ↔ Android 的 LAN 未实测**（APK 已声明 `INTERNET`/`ACCESS_NETWORK_STATE`/`ACCESS_WIFI_STATE`/`CHANGE_WIFI_MULTICAST_STATE`）；建议先用同版本 Windows↔Windows 验证，Android 端优先手动输入 IP，若发现被系统限制请允许本地网络权限。
- 后续可做：联机大厅（账号+匹配）、Android 真机/模拟器验收与触屏细节、AAB/Play 上架、iOS、新手引导动画、更多命格/悬赏、卡牌强化与牌组编辑、成就与多存档、Steam 成就/云存档、手柄适配等。

---

## 文档索引

- [`docs/INTRODUCTION.md`](docs/INTRODUCTION.md) — 生动版游戏介绍 · 1440×360 封面 [`docs/cover_1440x360.png`](docs/cover_1440x360.png)
- [`docs/CARD_LIST.md`](docs/CARD_LIST.md) — 36 张卡牌 + 13 丹药 + 12 药材 + 强敌视觉/内容清单
- [`docs/CORE_NOTES.md`](docs/CORE_NOTES.md) — 战斗模型/事件表/精确口径（633 断言）
- [`docs/NET_NOTES.md`](docs/NET_NOTES.md) — LAN 协议/信号/测试矩阵/双进程实测
- [`docs/QA_REPORT.md`](docs/QA_REPORT.md) — 最终验收与复现命令（含双端验收）
- [`docs/PUBLIC_AUDIT.md`](docs/PUBLIC_AUDIT.md) — 公开仓库脱敏与安全扫描记录
- [`SECURITY.md`](SECURITY.md) — 漏洞报告与安全策略
- 通用框架仓库：[https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework) · [其 README](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework#readme)
- [`docs/V1.1_NOTES.md`](docs/V1.1_NOTES.md) — 江湖万象版本说明、系统规则、版本数据与改动文件
- [`docs/V2.0_NOTES.md`](docs/V2.0_NOTES.md) — v2.0 三骰同袍：联机三骰、携装备丹药与升级属性、等级限制、协议与测试
- [`docs/RELEASE_NOTES_v2.0.0.md`](docs/RELEASE_NOTES_v2.0.0.md) — v2.0.0 双端发布说明、下载清单与 SHA-256
- [`docs/EXPANSION_CONTRACT.md`](docs/EXPANSION_CONTRACT.md) — v1.1 系统接口契约（文件所有权、数据字段、API）
- [`docs/EVENT_SYSTEM.md`](docs/EVENT_SYSTEM.md) — 随机事件 45 条清单、对话/结算/调试入口
- [`docs/SECRET_REALM.md`](docs/SECRET_REALM.md) — 秘境试炼状态机、场景、骰子/战斗衔接、QA hooks
- [`docs/ART_EXPANSION.md`](docs/ART_EXPANSION.md) — v1.1 新素材清单与复现
- [`docs/MOBILE.md`](docs/MOBILE.md) — Android 打包、安装、触屏/返回键适配、签名与 APK 静态校验
- [`docs/RELEASE_NOTES_v1.1.0.md`](docs/RELEASE_NOTES_v1.1.0.md) — v1.1.0 双端发布说明、发行清单、SHA-256 与签名信息
- [`docs/ART_BACKGROUNDS.md`](docs/ART_BACKGROUNDS.md) / [`ART_PORTRAITS.md`](docs/ART_PORTRAITS.md) / [`ART_CARDS.md`](docs/ART_CARDS.md) / [`ART_ITEMS.md`](docs/ART_ITEMS.md) — 美术来源与复现
- [`docs/AUDIO_CREDITS.md`](docs/AUDIO_CREDITS.md) — 原创音频、响度/峰值与总谱说明
- [`docs/BRIEF.md`](docs/BRIEF.md) — 设计总纲
- [`docs/FRAMEWORK.md`](docs/FRAMEWORK.md) — 与通用卡牌框架仓库的关系、如何互相借鉴
- [`CHANGELOG.md`](CHANGELOG.md) — 版本变更记录

---

**《一个武侠梦》v2.0.0 · 三骰同袍 · 双端发布** · Godot 4.8 · GDScript · 原创像素武侠卡牌 · 2026