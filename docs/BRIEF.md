# 《一个武侠梦》制作总纲 / Team Brief

## 一句话
一款原创 2D 像素风暗黑武侠卡牌对战游戏。梦中入江湖，以剑、丹、符入道，在落雁镇与群雄论剑，炼丹合药，打通周天经脉，追寻一场未完的武侠梦。

## 核心体验
- 回合制 1v1 卡牌对战：内力（每回合 3 点）、手牌、护盾、意图、状态、牌堆循环；六位悬赏强敌，各有行动逻辑。
- 三个可选命格（流派）：墨无涯·孤鸿剑客（剑招连击）、苏青鸾·青囊丹师（毒与丹）、清尘子·玄门道士（符法与护盾）。
- 百草丹房：12 味药材、13 张丹方、3 枚丹炉火候（文火/武火/文武火）、四档品质（凡/良/上/绝），丹药在战斗中以丹囊使用，每回合限一枚。
- 周天闭关：任脉/督脉/冲脉共 9 个穴窍，消耗修为解锁，提供战斗被动；境界随穴窍提升。
- 江湖录：武学卡牌、丹方、药材、强敌的收集图鉴。
- 同袍论剑：局域网 ENet 双人房间，可两人各选命格、准备、开始对局、再战；支持 UDP 局域网房间发现与手动 IP 加入。
- 网络联机大厅：明确标注【暂未开放 / 尚未开发】的占位页面，展示未来规划。
- 本地存档、设置（音乐/音效/全屏/震屏）、新手指引。

## 视觉方向
暗黑中国风 × 像素风 × 水墨武侠。夜色、青蓝墨色、朱砂红、旧金、玉青。所有画面为原创绘制或程序生成，不使用外部商业图片。背景 1280×720；主体像素绘制在 640×360 后以最近邻放大 2 倍，边缘硬朗，有限色板，带抖动。可参考元素：残月、血月、竹影、古寺、远山、云雾、灯笼、松枝、飞檐、符纸、丹炉、仙鹤、孤雁。

### 色板（尽量遵守）
- 墨黑夜：`#080b11`, `#0d1219`, `#141d26`
- 青墨/远山：`#1b3036`, `#29474a`, `#436967`
- 雾白/骨白：`#b8c2b6`, `#d9d2bd`, `#efe6ce`
- 朱砂：`#8f2a27`, `#bf3a30`, `#e3543f`
- 旧金：`#9a7a3f`, `#c9a457`, `#ecd08a`
- 丹青/玉：`#2b6657`, `#4b9a7e`, `#87c7a6`
- 毒紫：`#44315f`, `#6f4c91`, `#a681c2`
- 焰橙：`#e1733d`, `#f2a451`

## 目录约定
- 工程根目录：仓库根目录
- 素材：`assets/art/...`，`assets/audio/...`，`assets/fonts/...`；源文件/生成脚本放 `tools/` 与 `art_src/`、`audio_src/`。
- 文档：`docs/`；截图：`screenshots/`；测试：`tests/`。
- 不要修改自己写入范围以外的文件；不要改 `project.godot` 和 `.import` 文件（除非任务明确要求）。Godot 会自动导入素材。

## 数据 ID（所有美术/内容按此命名）
英雄 hero id: `mo`（墨无涯·孤鸿剑客）, `su`（苏青鸾·青囊丹师）, `qing`（清尘子·玄门道士）
敌人 enemy id: `e1` 刀疤三·竹林劫匪, `e2` 阿紫·五毒门弟子, `e3` 铁山·铁掌帮护法, `e4` 玄清·青城叛徒, `e5` 夜枭·血衣楼刺客, `e6` 焰罗刹·魔教护法。
卡牌 card id: 见 `docs/CARD_LIST.md`（36 张，按 ID 输出 `assets/art/cards/{id}.png`）。
药材 ingredient id: `chilingzhi` 赤灵芝, `hantanlian` 寒潭莲, `zhusha` 朱砂, `leijimu` 雷击木, `xuejiecao` 血竭草, `shedacao` 蛇涎草, `xuantiesha` 玄铁砂, `wugenshui` 无根水, `jiaogu` 蛟骨, `yuehualu` 月华露, `dimai` 地脉根, `fenghuangjin` 凤凰烬。
丹药 pill id: `huichun` 回春丹, `tiegu` 铁骨丹, `ningshen` 凝神丹, `cuidu` 淬毒丹, `lieyang` 烈阳丹, `qingxin` 清心丹, `juqi` 聚气丹, `wudu` 五毒丹, `longxue` 龙血丹, `pozhan` 破障丹, `xuanyuan` 玄元丹, `jiuzhuan` 九转还魂丹, `taiyi` 太乙金丹。

## 代码接口（摘要，完整以对应脚本为准）
- `GameData`：纯数据静态类（`class_name GameData`）。
- `GameState` 自动加载：存档、背包、解锁、设置，发射 `state_changed`。
- `Audio` 自动加载：`play_sfx(name)`、`play_bgm(name)`、音量设置。
- `Net` 自动加载：局域网房间、发现、对战消息。
- 根场景 `res://scenes/main.tscn` → `scripts/main.gd`，用 `Main.show_screen("title"|"hero_select"|"hub"|"encounter"|"battle"|"reward"|"alchemy"|"cultivation"|"compendium"|"lan"|"online", params)` 切换。

## 工作纪律
- 先读 `docs/BRIEF.md` 与自己的任务说明，再动手。
- 交付前自测（图像用 read_image 查看；音频检查时长/峰值；脚本用 Godot headless 跑）。
- 完成后在任务板将任务标记 completed，并向 lead 汇报：改了哪些文件、验证结果、遗留问题。
- 不要使用任何未授权的商业素材或盗版字体；外部字体只使用已提供的 SIL OFL 字体。
- 所有图片用 PNG，像素画采用 nearest 缩放，避免抗锯齿与渐变模糊。