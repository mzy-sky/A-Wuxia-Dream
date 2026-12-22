# 物品 / UI / 丹炉 / 特效 像素美术 — ART_ITEMS

> 任务：task-4 · 画师：item-artist · 2026-12-15
> 全部素材为程序化原创绘制，未使用任何外部商业图片。
> 主生成脚本：[tools/art_items.py](../tools/art_items.py)
> Blender 场景：[art_src/blender/cauldron_scene.py](../art_src/blender/cauldron_scene.py)
> 纹饰贴图：[art_src/blender/make_cauldron_texture.py](../art_src/blender/make_cauldron_texture.py)
> 联系表：[docs/art_items_preview.png](art_items_preview.png)（1600×1500，暗底）

## 1. 交付清单

共 **58** 张 PNG（全部 RGBA、透明底）：

| 类别 | 目录 | 数量 | 尺寸 | 备注 |
|---|---|---:|---|---|
| 丹药 | `assets/art/items/pills/` | 13 | 96×96 | 统一墨线 + 抖动球体 + 光晕 + 专属主题 |
| 药材 | `assets/art/items/ingredients/` | 12 | 64×64 | 每味一种可辨轮廓、主色按 CARD_LIST |
| UI 图标 | `assets/art/ui/` | 29 | 32×32 | 白/金主体 + 墨线 + 状态色 |
| 大丹炉 | `assets/art/ui/big_cauldron.png` | 1 | 420×360 | Blender 低模渲染 → 像素化 → 炉火/热气 |
| 特效 | `assets/art/fx/` | 3 | 256×128 / 8×8 / 8×8 | slash / petal / ember |

没有改动 `assets/art/ui/brand/`、`assets/art/backgrounds/`、`assets/art/cards/` 等他人目录。

### 丹药 13（`assets/art/items/pills/{id}.png`）

| id | 名称 | 画面 / 设计要点 |
|---|---|---|
| huichun | 回春丹 | 翠绿丹丸，破壳嫩芽、两片叶、暖金光晕与金色光弧 |
| tiegu | 铁骨丹 | 古铜丹丸，弧形甲片接缝、中心护心镜、铆钉、金色护体弧光 |
| ningshen | 凝神丹 | 青蓝丹丸，四重凝神叠弧、露珠、内芯星芒 |
| cuidu | 淬毒丹 | 紫黑丹丸，绿色裂纹、毒烟团、毒泡、绿毒滴 |
| lieyang | 烈阳丹 | 赤金火丹，15 道火焰日冠、内部火焰纹、飞灰 |
| qingxin | 清心丹 | 冰白丹丸，八瓣背莲 + 三瓣前莲托丹、清泉涟漪、露滴 |
| juqi | 聚气丹 | 青色丹丸，倾斜气旋双带、内旋气纹、风丝 |
| wudu | 五毒丹 | 紫黑丹丸，五芒阵 + 五颗毒珠（蛇/蝎/蜈蚣/壁虎/蟾蜍小符），绿蛇盘纹 |
| longxue | 龙血丹 | 赤红丹丸，龙鳞海、竖瞳龙目、金角、血气飘带 |
| pozhan | 破障丹 | 金色丹丸，裂纹透光、断链环身、碎金飞散、放射光 |
| xuanyuan | 玄元丹 | 黑/白/金三色，昼白夜黑的 S 形分割、北斗七星、金弯月、金环 |
| jiuzhuan | 九转还魂丹 | 金红仙丹，九重光环、绕身凤凰羽、金心火纹、九颗光珠 |
| taiyi | 太乙金丹 | 璀璨金丹，太极双鱼内纹、紫青星云旋臂、八卦刻线、星尘 |

### 药材 12（`assets/art/items/ingredients/{id}.png`）

| id | 名称 | 画面 / 设计要点 |
|---|---|---|
| chilingzhi | 赤灵芝 | 云头状赤红灵芝盖 + 金色云纹卷、金棕菌柄、基叶 |
| hantanlian | 寒潭莲 | 冰蓝白莲，金蕊、荷叶、潭水涟漪、三滴清露 |
| zhusha | 朱砂 | 瓷罐（朱砂红带 + 金印）、赤红粉堆、矿石晶块、散粒 |
| leijimu | 雷击木 | 斜置焦黑雷击木段，年轮切口、青白电纹贯穿、炸裂电光 |
| xuejiecao | 血竭草 | 八片暗红血草叶，叶尖垂血珠、根土、暗红微光 |
| shedacao | 蛇涎草 | S 形盘蛇状草叶 + 蛇头吐信、鳞带、紫露、露滴 |
| xuantiesha | 玄铁砂 | 多面体玄铁矿岩（冷蓝高光 + 铁脉）、砂砾堆、蓝色星芒 |
| wugenshui | 无根水 | 青玉瓶（金口、红穗、水纹），口上悬浮大水滴 + 小水珠 |
| jiaogu | 蛟骨 | 弯曲象牙色蛟骨脊，四根肋骨、椎节凸起、青色灵息 |
| yuehualu | 月华露 | 弯月（月白→金边），月牙抱一颗发光露珠，星点与夜云 |
| dimai | 地脉根 | 盘结古根（主根 + 5 条侧根）、根瘤、双叶草芽、金色地气光点 |
| fenghuangjin | 凤凰烬 | 锯齿羽枝金红凤羽（羽眼为青玉色）、羽根火焰、飞散余烬 |

### UI 图标 29（`assets/art/ui/{id}.png`，32×32）

资源/状态（战斗一眼辨）：`qi` 青金气旋、`hp` 朱红心、`block` 蓝金盾、`strength` 橙红上升箭头 + 白金星纹拳套、`poison` 毒绿骷髅、`vulnerable` 橙红裂盾、`weak` 紫罗兰下箭头 + 断剑、`regen` 绿心白十字 + 嫩叶、`stun` 金漩涡 + 星芒。

其余：`sword` 金柄长剑、`cauldron` 三足小鼎、`meditate` 盘坐人影 + 金环、`lantern` 红灯笼、`scroll` 卷轴、`lan` 三节点局域网、`online` 地球、`lock` 金锁、`check` 金对勾、`star_on` 实金星、`star_off` 空心暗星、`fire_wen` 小文火、`fire_wu` 大武火、`fire_wenwu` 双火并济、`arrow_left` 返回箭头、`help` 金环问号、`gear` 齿轮、`home` 小屋、`pill` 金丸、`herb` 药草。

> 状态图标不以文字代替：中毒=绿骷髅、易伤=裂盾、虚弱=紫色下箭头+断剑、力量=橙红上升箭头+拳、回复=绿心十字、眩晕=金色漩涡星。其余图标统一骨白/旧金 + 墨线描边。`UI_DEFS` 里另有中文标注，可用于 tooltip；联系表上的「眩晕」即数据里的「定身（stun）」。

### 丹炉 big_cauldron.png（420×360）

三足青铜炼丹炉：32 段车削圆腹 + 卷沿、双立耳、三弯足（带蹄趾）、24+20 颗乳钉、上下凸弦纹；
1024×512 手绘纹饰贴图（UV 环绕）：回纹带、饕餮纹（大眼、眉、角、鼻梁、獠牙、颊卷）、云雷/夔龙卷、垂叶纹；
炉内是程序化熔岩池，上方悬浮金丹；材质带程序化铜绿/粗糙度噪声。
渲染为 EEVEE 840×720 透明 RGBA，再降采样、40 色中位切分量化 + FS 抖动、透明度硬阈值、1px 墨线，
最后由 PIL 画上炉底像素火焰（8 个高斯火峰 + 8 条舌焰 + 5 条前焰）、4 条热气卷、34 个余烬和 4 枚星芒。
详见 `3 丹炉 Blender 制作记录。

### 特效（`assets/art/fx/`）

- `slash.png` 256×128：倾斜剑光弧（外缘纯白→青→深青的抖动渐变），金色刃缘、拖尾残光、飞溅星火、两枚大星芒。
- `petal.png` 8×8：手点像的玫瑰花瓣（5 阶粉 + 高光/卷边），适合花瓣飘落粒子。
- `ember.png` 8×8：橙红火星核心，最亮 1px 奶白，适合上升余烬。

### 文档 / 脚本 / 预览

| 文件 | 说明 |
|---|---|
| [tools/art_items.py](../tools/art_items.py) | 全部 2D 生成逻辑 + 丹炉后处理 + 联系表 + verify + CLI（单入口） |
| [art_src/blender/cauldron_scene.py](../art_src/blender/cauldron_scene.py) | Blender 低模场景：建模、材质、贴图 UV、灯光、相机、渲染 |
| [art_src/blender/make_cauldron_texture.py](../art_src/blender/make_cauldron_texture.py) | 1024×512 饕餮纹 / 回纹 / 垂叶纹贴图（Pillow 绘制） |
| art_src/blender/cauldron_body_tex.png | 纹饰贴图产物 |
| art_src/blender/cauldron_render.png | 840×720 原始渲染（后处理输入） |
| [docs/art_items_preview.png](art_items_preview.png) | 全部素材联系表 1600×1500（暗底） |
| [docs/big_cauldron_render_raw.png](big_cauldron_render_raw.png) | Blender 原始渲染参考预览 |
| [docs/big_cauldron_preview.png](big_cauldron_preview.png) | 最终丹炉的暗底预览（便于查看透明+光晕） |
| [docs/big_cauldron_process.png](big_cauldron_process.png) | 丹炉「渲染 → 像素化」前后对比 900×500 |
| [docs/ART_ITEMS.md](ART_ITEMS.md) | 本文件 |

## 2. 美术规范

- **色板**：遵守 BRIEF 的墨黑夜、青墨、骨白、朱砂、旧金、丹青/玉、毒紫、焰橙；高光用同色系近白，阴影压向青黑/紫黑，避免纯灰。
- **像素纪律**：无抗锯齿模糊；球体明暗用 4×4 Bayer 有序抖动分阶（色带用 7–11 级 ramp）；轮廓统一 1px 墨线（偏冷 `#0a0c12`，暖色物体用暖墨）；高光 2 层椭圆 + 1 颗辅星；右下角反光/轮廓光用抖动。
- **光晕**：`glow_layer()` 的径向衰减按 4–5 级 + Bayer 抖动转成离散 alpha（透明底，不是不透明背景），保证叠在深色 UI 上也自然。丹药统一中心光晕 + 主题辅光晕 + 亮弧/星芒/余烬。
- **统一母题**：丹药全部为 — 1 颗带左上主光的球体（r=20–24，中心约 (48,51)），右下轮廓光、左上镜面高光、1px 墨线、右上 4 尖星芒 + 散点。主题差异靠：色相、环/弧结构、外挂主题物（芽/角/链/羽/莲…）、球内纹章。
- **品质梯度**：丹丸基础光晕→叠加光环/散点→（3 阶丹药）九重环、星云、双色球等高密度细节。高品级（jiuzhuan / taiyi / xuanyuan）用更密的外环与星尘。九转与太乙的星芒最多。
- **药材**：不套「球」模板，做具体物象；统一 1px 墨线 + 3–5 阶色带 + 顶部/左上高光 + 主题小光晕 + 2–3 枚星芒；基座/水面/根土保证物体落地，不漂浮。
- **UI 图标**：32×32 原生像素；1px 墨线 + 2–3 阶明暗 + 少量 1px 高光；主体骨白→旧金；只有资源/状态使用语义色（红心、蓝盾、绿毒、紫弱、橙易伤…）。图标无文字（`help` 用像素字形的「?」）。按 16px 也保留剪影可读性。
- **特效**：同样有限色 + 抖动光晕；slash 用斜向月牙避免「彩虹拱门」的呆板感。

## 3. 丹炉 Blender 制作记录

**环境**：Blender **5.3.1**（`$BLENDER` 或 `--blender <path>`，`-b --factory-startup -P art_src/blender/cauldron_scene.py`）；Python 3.12 + Pillow 12.3 + numpy 2.3.5。

尝试 / 迭代记录（不是兜底，Blender 路线成功）：

1. **探针**：`-b` 启动，读取引擎枚举 = `['BLENDER_EEVEE']`；256×256 球+灯+相机 EEVEE 透明渲染成功（确认 headless EEVEE 可用，未走 Cycles）。`scene.eevee.use_gtao` 在 5.3 已移除，仅属性警告；`Material.use_nodes` 有弃用警告，不影响出图。
2. **v1 白模**：32 段车削炉身（含翻沿与内壁）、三弯足 + 蹄趾、方框立耳、炉内发光池、悬浮金丹 → EEVEE 840×720。问题：炉身无纹饰、池面过曝、立耳生硬。
3. **v2 纹饰 + 造型**：绘制 1024×512 纹饰贴图（回纹 / 饕餮 / 夔龙卷 / 垂叶），UV 环绕炉腹；材质用贴图接 Base Color + 贴图亮度驱动 Bump + 噪声驱动 Roughness；加入上下凸弦纹环、24+20 颗乳钉、圆角拱形立耳（扫掠方截面）、熔岩噪声发光池；压暗金丹发光。见 [docs/big_cauldron_render_raw.png](big_cauldron_render_raw.png)。
4. **像素化后处理（[tools/art_items.py](../tools/art_items.py) → `build_cauldron_post`）**：
   - 840×720 → 0.47× LANCZOS（放到 420×360 画布，水平居中、y=-8 上移），颜色略饱和 + 对比；
   - `quantize(colors=40, MEDIANCUT, FLOYDSTEINBERG)`；alpha > 96 硬阈值成实心遮罩，外扩 1px `#0b0e14` 墨线；
   - 垫 4 层 Bayer 抖动径向光（暖金主晕、炉底橙晕、丹丸光晕、地面余烬光）；
   - 画 **火焰床**：8 个高斯火峰 + 8 条 `flame_tongue`（贝塞尔式弯舌、热区→红尖渐变），再叠 5 条前景小舌；
   - 4 条 `catmull` 热气卷（左右各一条主卷 + 两条细烟），alpha 抖动；
   - 34 个余烬、4 枚星芒（(178,32),(250,42),(128,64),(294,60)）。
5. **最终 QA**：暗底预览 [docs/big_cauldron_preview.png](big_cauldron_preview.png)，前后对比 [docs/big_cauldron_process.png](big_cauldron_process.png)；`read_image` 逐轮检查后修了：炉底过曝、立耳方盒感、火焰过散、热气太细（加粗为烟卷）、丹丸死白（降发光 + 后处理补光）。

**未用 PIL 兜底**；纯 PIL 精绘只用于纹饰贴图（这是 Blender 的输入贴图）。

## 4. 复现 / 命令

```powershell
# 全流程（药材/丹药/UI/特效 → 纹饰贴图 → Blender 渲染 → 后处理 → 联系表）
python tools/art_items.py all

# 不重跑 Blender（已有 cauldron_render.png 时）
python tools/art_items.py all --no-blender

# 单步
python tools/art_items.py pills | ingredients | ui | fx
python tools/art_items.py cauldron-texture
python tools/art_items.py cauldron-post
python tools/art_items.py preview
python tools/art_items.py verify
```

- `--blender <path>` 或环境变量 `BLENDER` 可指定 Blender；未设置时跳过丹炉渲染。找不到 Blender 时 `all` 会跳过渲染但仍然生成其余素材（若已有旧渲染则照常后处理）。
- 所有随机（云纹、余烬位置、星尘）用固定 seed；重复运行产物一致（PNG 优化字节可能有差）。
- 依赖：Pillow、numpy；Blender 仅 `all` 的丹炉渲染步骤需要。
- Godot 自动生成的 `*.png.import` 未手改；`art_src/blender` 下贴图/渲染也进入了 Godot 导入缓存，属自动行为。

## 5. 自检结果

- `python tools/art_items.py verify` → **PASS**（58 文件：13 pills + 12 ingredients + 29 UI + 1 cauldron + 3 fx）。
  检查：存在、RGBA、尺寸精确、四角 alpha=0、最大 alpha=255、alpha 覆盖率 ≥5%。
- 视觉自检：`read_image` 看了联系表、3× 丹药图、4× 药材/UI 图、4× 放大单图、slash 暗底图、丹炉暗底图与前后对比。
  依据检查做过：清心丹莲瓣加宽、烈阳丹内部火焰纹加墨线并重排、凤凰烬重画为锯齿羽枝凤羽、联系表标题缺字（MaShanZheng 无 `·`）改手绘金菱、区块说明与分隔线重叠修复、UI 网格行距调整。
- 透明底确认：所有 PNG 为 RGBA；无黑底；光晕为半透明 alpha，不会在深色 UI 上出现白边。
- 文件列表（等价于 `verify` 覆盖的 58 文件）：
  - pills：huichun tiegu ningshen cuidu lieyang qingxin juqi wudu longxue pozhan xuanyuan jiuzhuan taiyi
  - ingredients：chilingzhi hantanlian zhusha leijimu xuejiecao shedacao xuantiesha wugenshui jiaogu yuehualu dimai fenghuangjin
  - ui：qi hp block strength poison vulnerable weak regen stun sword cauldron meditate lantern scroll lan online lock check star_on star_off fire_wen fire_wu fire_wenwu arrow_left help gear home pill herb + big_cauldron
  - fx：slash petal ember

## 6. 备注 / 已知限制

- 图标是 32×32 原生像素：在 16×16 等极小尺寸（缩 0.5）细节会损失，建议最小显示 24px 或用 2× 展示；联系表里 UI 以 2× 最近邻展示。
- 当前「眩晕」图标沿用了旧称标注；数据文件中 stun 的中文是「定身」，图标语义不变（金色漩涡 + 星，对应无法行动）。
- 大丹炉是静态透明 PNG，无分层；火焰/热气已经烘进图层（想单独调火光需改后处理参数重生成）。
- 丹炉后处理中的 40 色是自动中位切分（并未手工再压到 BRIEF 的 24 色主色板），但整体色相在暖铜/青绿/朱金范围内，与 palette 一致；其它 2D 图标均直接使用 BRIEF 色系手设 ramp。
- 联机/大厅等 UI 图标（`lan`、`online`）为中性图形，不含「未开放」字样；具体提示由界面文字负责。
