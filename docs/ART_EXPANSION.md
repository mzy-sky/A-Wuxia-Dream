# 美术文档 · v1.1 江湖万象扩展素材（ART_EXPANSION）

> 任务：task-9 · 画师：art-dev · 2026-12-17
> 全部素材为本项目原创、程序化绘制的像素画，未使用任何外部图片素材。
> 生成脚本：[tools/art_expansion.py](../tools/art_expansion.py)
> 联系表：[docs/art_expansion_preview.png](art_expansion_preview.png)（1600×2340，暗底）
> 路径基准：[scripts/data/expansion_data.gd](../scripts/data/expansion_data.gd) 中 MINERALS / EQUIPMENT / TOOLS / COSMETICS / DECOR / TREASURES / TRIALS / ENEMY_UNITS 的 art / portrait / face / bg 字段。

## 1. 交付清单（55 张 PNG + 脚本 + 文档 + 联系表）

| 类别 | 目录 | 数量 | 尺寸 / 模式 | 说明 |
|---|---|---:|---|---|
| 新背景 | `assets/art/backgrounds/` | 3 | 1280×720 RGB | shop / forge / secret_realm，640×360 逻辑画布 2× 最近邻放大 |
| 矿物 | `assets/art/items/minerals/` | 7 | 64×64 RGBA | tiemeng chitong xuantie hanyin lingyu xingyun longlin |
| 装备 | `assets/art/items/equipment/` | 8 | 96×96 RGBA | 3 剑 + 3 甲 + 2 佩饰 |
| 工具 | `assets/art/items/tools/` | 4 | 64×64 RGBA | 百炼锤 / 灵药碾 / 寻宝罗盘 / 商贾算盘 |
| 侠客装扮 | `assets/art/items/cosmetics/` | 8 | 64×64 RGBA | 称号 3 + 头像框 3 + 披风 2 |
| 洞府装饰 | `assets/art/items/decor/` | 4 | 64×64 RGBA | 青铜灯 / 寒江独钓图 / 博山香炉 / 壁上君子剑 |
| 灵宝 | `assets/art/items/treasures/` | 5 | 96×96 RGBA | 青木 / 赤焰 / 玄冰 / 星陨 / 太虚 |
| 灵兽立绘 | `assets/art/enemies/beast_{1..5}_portrait.png` | 5 | 360×420 RGBA | 与 beast_xb 共用（见 §10） |
| 灵兽头像 | `assets/art/enemies/beast_{1..5}_face.png` | 5 | 96×96 RGBA | 与立绘同主题的正面特写 |
| 新 UI 图标 | `assets/art/ui/` | 6 | 32×32 RGBA | anvil / shop / realm / coin / fate / dice |
| 生成脚本 | `tools/art_expansion.py` | 1 | Python | Pillow + numpy，固定种子，可一键重建 |
| 文档 | `docs/ART_EXPANSION.md` | 1 | Markdown | 本文件 |
| 联系表 | `docs/art_expansion_preview.png` | 1 | 1600×2340 RGB | 8 个分区 + 名称/id + 设计说明 |

没有覆盖原有素材：`assets/art/backgrounds/` 只新增 3 张、`assets/art/items/` 只新增 6 个子目录、`assets/art/ui/` 只新增 6 个图标、`assets/art/enemies/` 只新增 beast_1..5 的 10 张；未改动既有 e1..e6 / 英雄 / 卡牌 / 丹药 / 药材 / 旧背景 / 旧 UI。

## 2. 美术方向与工艺

- 视觉语言对齐 BRIEF：暗黑中国风 × 像素风 × 水墨武侠；墨黑 / 青墨 / 骨白 / 朱砂 / 旧金 / 丹青玉 / 毒紫 / 焰橙为主色板，按题材略加同系深浅色。
- **背景**：640×360 逻辑画布硬边绘制 → 2× 最近邻放大到 1280×720（与既有 art_backgrounds 工艺一致）；Bayer 4×4 有序抖动做天空、光晕、雾、反光；无抗锯齿、无文字。
- **物品 / 灵兽 / 图标**：在最终分辨率直接像素绘制（64 / 96 / 360×420 / 96 / 32），统一 1–2px 墨线外描边（`#0a0c12`，暖色用 `#1a0f0c` 等同系墨），硬边高光、有限色阶、Bayer 抖动；非素材本体用半透明抖动光晕衬底。
- **统一构造**：物品 = 主体 → 外描边 → 背后光晕 → 星芒；立绘 = 主体 → 2px 墨线 → 地面半透明影 → 主题光晕 → 星芒；UI 图标 = 32×32 原生像素、墨线 + 2–3 阶明暗 + 1px 高光，缩到 16px 仍可读。
- **固定种子**：`SEED = 20261217`；随机只用于星点、碎屑、火星、草叶等装饰性细节，不参与轮廓。重复运行逐字节一致（已实测：全量重建两次 56 个产物的 SHA-256 全部相同）。
- 所有 PNG 的角部 alpha = 0（透明底）；背景为不透明 RGB 且 2×2 像素块一致（最近邻放大）。

## 3. 新背景（3 × 1280×720）

### 3.1 `shop.png` · 江湖商肆 · 夜市长街
- 右侧商肆木楼：青瓦双檐、金边黑漆匾额与铜钱纹、两扇暖光格窗、四盏红灯笼；檐下货架三层，陈设陶罐、卷轴、布匹、药瓶、香炉、毛笔、算盘、天平等；柜台上有秤、铜钱罐、算盘与卷轴。
- 左侧留暗：远山、塔影、屋脊灯点、小摊车与灯柱；前景大地缸与木箱。石板路带灯笼倒影抖动。
- 用途：ShopScreen 背景（顶栏 + 5 类目卡片覆盖其上），画面左半较暗、暖光集中在右侧店铺，UI 面板覆盖时文字仍清晰。

### 3.2 `forge.png` · 百炼工坊 · 炉火照夜
- 石砖工坊：左上格窗透月光（斜向月光束）、顶梁木柱、墙上挂锤 / 铁钳 / 链钩、左侧兵器架（四柄剑坯）与木桶、风箱；右侧大熔炉（烟罩 + 石砖炉体 + 拱形炉口），炉膛内三层火焰与熔金核心，炉体有金纹、裂纹、火星；中央铁砧 + 烧红剑坯 + 木桩；淬火桶（水面青蓝、热气）。
- 冷暖对比：月光青蓝 vs 炉火暖橙；地面有炉火反光与散煤。用途：ForgeScreen 背景，左侧暗区可放配方 / 装备面板。

### 3.3 `secret_realm.png` · 秘境试炼 · 太虚月门
- 星河夜空 + 满月 + 三层远山 + 浮空岛（带松树与垂根）。中央为巨型月门石环：环上 12 段划分缝、金 / 青刻纹，门内青紫旋涡、旋臂、星屑与中心白核；环上嵌 5 枚试炼色灵珠（绿 `#7fbf8e` / 橙 `#e47b54` / 冰蓝 `#8ccbe8` / 紫 `#9b94ef` / 粉 `#d9a8ef`，对应 TRIALS 的 color）；门前石阶、两侧残柱与冰晶、左侧古松与崖、飘浮萤火 / 雾。
- 用途：SecretRealmScreen 背景（选择页与横版剧场页均可作底），中央为视觉焦点，四周压暗。

## 4. 矿物 7（64×64）

| id | 名称 | 画面 |
|---|---|---|
| tiemeng | 铁矿石 | 蓝灰铁矿石块，亮面切角、铁脉线、锈斑 + 小碎矿 |
| chitong | 赤铜矿 | 橙红铜矿块，铜绿斑 + 两簇铜晶 |
| xuantie | 玄铁矿 | 深蓝黑晶簇（三根尖晶），冷蓝棱线与星芒 |
| hanyin | 寒银矿 | 冰银晶簇（白尖晶 + 侧晶 + 小晶），霜花与雪点 |
| lingyu | 灵玉原石 | 灰绿石壳开窗玉肉，金丝玉纹 + 嫩芽 + 碎玉 |
| xingyun | 星陨铁 | 靛紫陨铁核，陨坑、星纹裂隙与星点 |
| longlin | 龙鳞石 | 金鳞石，四排鳞弧、龙角石脊、金红光的鳞心 |

所有矿物：独立轮廓 + 左上主光 + 1px 墨线 + 主题色光晕 + 2–3 枚星芒。

## 5. 装备 8（96×96）

| id | 名称 | 槽位 | 画面 |
|---|---|---|---|
| eq_qingfeng | 青锋剑 | weapon | 青绿轻灵长剑：玉青刃、金护手、青穗、绕剑清风 |
| eq_chitong | 赤铜重剑 | weapon | 宽刃铜剑：赤铜渐变刃、大护手、红穗、火星 |
| eq_xuantie | 玄铁软甲 | armor | 蓝黑胸甲：双肩甲、甲片纹、护心镜、金腰带与甲裙 |
| eq_hanyin | 寒银护心镜 | accessory | 银环冰镜：雪花冰纹、冰蓝镜心、红穗 |
| eq_xingyun | 星陨剑 | weapon | 紫蓝星刃：星点、月牙护手翼、星屑 |
| eq_lingyu | 灵玉坠 | accessory | 绿玉坠：红绳、金盖金托、云纹镂刻、流苏 |
| eq_longlin | 龙鳞甲 | armor | 红金鳞甲：龙首肩甲、龙纹圆徽、鳞片、红宝石腰带 |
| eq_zhaodan | 照胆珠 | accessory | 金焰宝珠：云气珠心、金焰托架、金扣红穗、放射光 |

## 6. 工具 4（64×64）

- `tool_hammer` 百炼锤：木柄缠红绳，斜置青铜锤头 + 中央青色符文 + 火星。
- `tool_grind` 灵药碾：铁碾轮 + 轮轴木柄 + 船形碾槽（药末、药草、药丸）。
- `tool_compass` 寻宝罗盘：金圈罗盘、刻盘八卦方位星、红金指北针（指向右上）、底部流苏。
- `tool_ledger` 商贾算盘：红木框五档算盘（上二下三珠，中一金珠）、右下铜钱与挂穗。

## 7. 侠客装扮 8（64×64）

| id | 名称 | 画面 |
|---|---|---|
| cos_title_jianghu | 称号「江湖客」 | 青玉圆章 + 竹编斗笠 + 斜剑 + 红穗 + 银边 |
| cos_title_guhong | 称号「孤鸿客」 | 朱红圆章 + 赤月 + 展翅孤鸿 + 金星 |
| cos_title_zhaixing | 称号「摘星客」 | 紫星圆章 + 大五角星 + 星河弧与摘星流光 |
| cos_frame_zhuying | 头像框「竹影」 | 竹环框（竹节 + 竹叶 + 露珠），中心透明 |
| cos_frame_denglong | 头像框「灯火」 | 金环框 + 四盏小红灯笼 + 金珠，中心透明 |
| cos_frame_xueyue | 头像框「血月」 | 赤血尖刺环 + 顶部血月 + 血珠，中心透明 |
| cos_cloak_qingshan | 披风「青衫」 | 青绿交领长衫：白领、金腰带、云纹下摆、袖口与飘叶 |
| cos_cloak_chixia | 披风「赤霞」 | 赤焰大披风：金边、高领金扣、火焰纹、流光飞屑 |

> 三枚头像框中心（32,32）alpha=0，可直接叠在头像上；`verify` 会检查。

## 8. 洞府装饰 4（64×64）

- `decor_lantern` 青铜灯：青铜屋顶 + 灯身格窗（暖光）+ 灯柱底座 + 侧流苏。
- `decor_scroll` 寒江独钓图：卷轴天杆 / 地杆、水墨远山、水纹、小舟蓑笠翁、钓线、芦苇、朱印。
- `decor_incense` 博山香炉：三峰山形炉盖（孔洞）、炉腹、双耳、底座、香烟。
- `decor_sword` 壁上君子剑：木壁板 + 横置古剑（银刃 / 金格 / 紫柄）+ 挂钉 + 垂穗。

## 9. 灵宝 5（96×96）

| id | 名称 | 画面 |
|---|---|---|
| treasure_qingmu | 青木灵珠 | 绿珠含嫩芽，外绕木枝根须与五片灵叶，青绿光环 |
| treasure_chiyan | 赤焰精魄 | 金环 + 三重赤焰 + 四芒焰心宝石 + 飞火 |
| treasure_xuanbing | 玄冰玉魄 | 六棱冰晶主柱 + 两侧冰晶 + 冰魄核心 + 雪花冰台 |
| treasure_xingyun | 星陨残片 | 斜向陨星棱块（内部星野 / 星纹裂隙）+ 金轨星环 + 尾迹 |
| treasure_taixu | 太虚剑意 | 紫虚圆环 / 气旋 / 八卦刻度 + 纵向虚剑（金格红穗）+ 剑尖星芒 |

## 10. 灵兽 5（立绘 360×420 + 头像 96×96）

| 编号 | 名称（TRIALS） | 立绘设计 | 头像 |
|---|---|---|---|
| beast_1 | 青萝鹿灵（青萝灵谷） | 月白灵鹿：金枝鹿角 + 嫩叶灵光、青玉眼、白鬃、苔石底座、残月与灵叶 | 正面鹿首：金枝角、青玉大眼、额上叶纹、颊边叶 |
| beast_2 | 赤焰火蜥（赤焰熔窟） | 橙红火蜥：火焰背棘与焰冠、金瞳竖瞳、露齿、熔岩地台、火星飞散 | 正面火蜥首：火焰冠、金瞳、獠牙、颊鳞 |
| beast_3 | 玄冰霜蛟（玄冰寒渊） | 青蓝霜蛟：S 形蛟身、背鳍冰刺、冰晶长角、龙须、冰鬃、冰爪、满月与冰台 | 正面蛟首：冰角、冰鬃、青蓝眼、龙须、獠牙 |
| beast_4 | 星陨天狼（星陨古战） | 银蓝星狼：仰首啸月、金瞳、星纹银毛与星座线、额心大星、蓬尾、月牙 | 正面狼首：立耳、金瞳、额星、星点 |
| beast_5 | 太虚剑灵（太虚古墟） | 紫虚剑灵：金冠白面、燃光眼、长袍 / 云纹 / 金腰带、飘发、持巨剑、三柄浮剑、星环与灵雾 | 正面剑灵：金冠、燃光眼、额星、肩领与紫发 |

- **共用约定**：`beast_x` 与 `beast_xb` 共用 `beast_x_portrait.png` / `beast_x_face.png`，与 ENEMY_UNITS 的 portrait / face 字段一致。
- 立绘 360×420，透明底，底部有地台 / 冰座 / 影，四角 alpha=0；头像 96×96 为正面特写（与立绘同主题、非机械裁切）。

## 11. 新 UI 图标 6（32×32，透明底）

| id | 名称 | 画面 |
|---|---|---|
| anvil | 铁砧 | 蓝钢铁砧 + 金铆钉 + 上方金火星（亦用于 3 个神兵宝匣 SKU 的 art） |
| shop | 商肆 | 青瓦小店 + 金门 + 暖窗 + 门额铜钱 + 地面 |
| realm | 秘境 | 青紫月门环 + 涡心星光 + 金灵珠刻点 + 门前阶 |
| coin | 银两 | 银白方孔钱 + 金边高光 + 外圈刻纹 |
| fate | 机缘 | 紫金星轮 + 四芒大星 + 流金轨弧 + 小星 |
| dice | 骰子 | 立体骰（顶 1 / 左 3 / 右 2 红点）、骨白 + 青灰面 |

## 12. 数据绑定 / 路径核对

- 所有物品 `art` 字段 = `res://assets/art/items/<类别>/<id>.png`；矿物 7 / 装备 8 / 工具 4 / 装扮 8 / 装饰 4 / 灵宝 5，全部逐项对齐 EXPANSION_CONTRACT §2 与 expansion_data.gd。
- 新背景：`res://assets/art/backgrounds/{shop,forge,secret_realm}.png`，分别被 `shop_screen.gd` / `forge_screen.gd` / `secret_realm_screen.gd` 的 BG 常量引用。
- 灵兽：`ENEMY_UNITS.beast_1..5(b)` → `res://assets/art/enemies/beast_<n>_portrait.png` + `beast_<n>_face.png`；事件 NPC 肖像也复用这些立绘。
- 新 UI 图标：`assets/art/ui/{anvil,shop,realm,coin,fate,dice}.png`；3 个兵匣 SKU 的 `art` 已指向 `ui/anvil.png`。
- 未新增 / 未改名任何数据字段；本任务不改 code、不改 project.godot、不改既有 `.import`。

## 13. 复现 / 命令

```powershell
# 工程根目录：一个武侠梦/
python tools/art_expansion.py all          # 全量：3 背景 + 物品 + 灵兽/头像 + UI + 联系表 + verify
python tools/art_expansion.py backgrounds  # 只重画 3 张 1280×720 背景
python tools/art_expansion.py minerals | equipment | tools | cosmetics | decor | treasures
python tools/art_expansion.py beasts | faces | ui | preview | verify
```

- 依赖：Python 3 + Pillow + numpy（本机 Python 3.14.7 / Pillow 12.0.0 / numpy 2.4.0）。字体读取 `assets/fonts/MaShanZheng.ttf` 与 `FusionPixel12.ttf`（仅联系表用）。
- `python tools/art_expansion.py verify` → **PASS (55 asset files + preview)**：检查存在 / 尺寸 / RGBA / 角部 alpha=0 / 最大 alpha=255 / 覆盖率 / 背景 RGB + 2× 最近邻像素块 / 头像框中心透明 / 联系表存在。
- 可重生成：全量 `all` 连跑两遍，56 个产物 SHA-256 全部相同（固定种子；无时间戳）。
- 联系表可独立重绘：`python tools/art_expansion.py preview` → `docs/art_expansion_preview.png`（1600×2340）。

## 14. 自检记录（read_image 逐轮）

- 逐张 read_image 看过：3 张背景（1280×720 原图）、7 矿物 / 8 装备 / 4 工具 / 8 装扮 / 4 装饰 / 5 灵宝 / 6 UI 的暗底联系表（2× / 3× 放大）、5 张灵兽立绘、5 张头像 与最终 preview。
- 修正过的问题：
  - 商肆的远景塔 / 屋脊最初过窄且用大屋顶函数导致「金条堆叠」→ 换成专用远景楼阁 / 宝塔画法；
  - 火蜥尾被身体挡住过多 → 保留尾部卷曲火簇并加尾梢火；
  - 霜蛟 S 形躯干下方出现矩形透明空档 → 增加冰台 + 冰晶簇填住；并把远冰峰 / 冰面内收，保证四角 alpha=0；
  - 联系表 MaShanZheng 缺「·」字形出现方框 → 改中文标题文案，点号只在 FusionPixel 文本中使用；灵兽栏文字溢出 → 重排为「name / 地域 / beast_n / 与 beast_nb 共用 / 文件规格」并缩短；
  - `comp()` 返回只读数组导致 sparkle 报错 → 改为 `np.array(...)` 可写副本；`draw_sword` 固定 96 画布 → 改为读画布尺寸，供剑灵 360 画布复用；robe 蒙版类型错误已修。
- 最终：`verify PASS`、全量 `all` 退出码 0、`preview` 1600×2340 无文字溢出 / 缺字。

## 15. 来源声明与限制

- 全部 PNG 由 `tools/art_expansion.py` 以 Pillow + numpy 程序化原创绘制；未下载、未引用任何外部图片、字体或商素材。
- 联系表文字使用项目自带 OFL 字体（MaShanZheng / FusionPixel12）；游戏素材本身不含文字。
- 已知限制：立绘为静态单帧（无动画）；头像是独立的 96×96 正面特写而不是从 360×420 立绘自动裁切；64×64 物品在 24px 以下时细节会损失（建议 32px 以上显示 / 2× 展示）；背景在 1280×720 下按 2× 逻辑像素放大约为 640×360 像素密度，与既有背景一致（非高清重绘）。
