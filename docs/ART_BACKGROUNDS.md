# 美术文档 · 背景与标题纹章（ART_BACKGROUNDS）

> 全部画面为本项目原创像素画，无外部图片素材。生成脚本：`tools/art_backgrounds.py`；源稿与导出中间件：`art_src/emblem/`；联系表：`docs/art_backgrounds_preview.png`。

## 1. 规格与工艺

- 最终尺寸：全部 **1280×720 PNG**（无文字，游戏内 UI 由引擎叠加）。
- 像素工艺：先在 **640×360** 逻辑画布绘制，再用最近邻（nearest）放大 2× 到 1280×720；有限色板（每张约 15–24 色）、硬边、Bayer 抖动；不使用抗锯齿模糊。
- 色板围绕墨黑/青墨/月白/朱砂/旧金，暗部留出面板空间；所有背景在 1280×720 下逐张检查了对比度与 UI 可读性。
- 矢量纹章：标题纹章与分隔符由 **Inkscape** 绘制并导出 1024/512 raster，再像素化到 512×512 / 512×24（原稿 `art_src/emblem/emblem.svg`、`divider.svg`；导出中间件 `art_src/emblem/*_inkscape_*.png`）。

## 2. 交付清单

| 文件 | 场景 | 设计要点 |
|---|---|---|
| `assets/art/backgrounds/title.png` | 标题 · 血月孤剑 | 左侧 ~390 px 深色留白给标题与菜单；右侧孤剑客、红月、远山、孤雁/古塔；朱砂围巾与剑光为视觉焦点。 |
| `assets/art/backgrounds/hub.png` | 落雁镇 · 夜 | 水乡石桥、灯笼倒影、飞檐楼阁、远塔、残月；中央和下部留出青墨水面，便于叠放半透明面板。 |
| `assets/art/backgrounds/hero_select.png` | 三命格 · 问心台 | 满月、三座石柱（对应剑 / 丹 / 道）、鹤与云；中央月下留白。 |
| `assets/art/backgrounds/battle_bamboo.png` | 月夜竹林 | 两侧高竹与竹叶、中央开阔月夜空地、残月、萤火/落叶；适合墨无涯、五毒门与所有 LAN 切磋。 |
| `assets/art/backgrounds/battle_temple.png` | 月夜古寺 | 残破殿宇、古松、月光与山门，为铁山、玄清、夜枭的战场。 |
| `assets/art/backgrounds/battle_cliff.png` | 云海山巅 | 弦月、星汉、山尖与孤旗；焰罗刹与终幕的战场。 |
| `assets/art/backgrounds/alchemy.png` | 百草丹房 | 药柜、悬壶、丹炉暖光；左上/中央暗区留给丹炉与药材面板。 |
| `assets/art/backgrounds/cultivation.png` | 山巅闭关 | 弦月、周天星环、打坐剪影、九宫星点；给三脉穴窍与右侧详情留空。 |
| `assets/art/backgrounds/lan.png` | 同袍论剑 | 云崖石桥、两人对坐仗剑（一红一青）、月与灯；用于联机入口、房间与 LAN 对战。 |
| `assets/art/backgrounds/online.png` | 云海天门 | 星汉、云海、浮岛与天门宫阙；紫色星云；用于「未开放」的网络联机大厅。 |
| `assets/art/ui/brand/emblem.png` | 标题纹章 | 512×512 RGBA：血月、孤剑、远山、孤雁与环纹；Inkscape 矢量稿导出后像素化。 |
| `assets/art/ui/brand/divider.png` | 纹饰分隔符 | 512×24 RGBA：云纹金线 + 中央朱砂菱印。 |

## 3. 参考与自检

- 总览联系表：`docs/art_backgrounds_preview.png`（1600×1120，含每张 320×180 缩略图与设计说明）。
- 全部背景无文字；UI 的标题/按钮/面板均由 GDScript 在运行时叠加。
- 主题统一：暗黑中国风、水墨山形、月色与灯火、朱砂旧金；竹林/古寺/山巅为三套战斗场景。

## 4. 来源声明

全部背景与纹章为本项目原创绘制（程序化像素画 + Inkscape 矢量纹章），不包含从互联网下载的图片。Inkscape 原稿与导出件保留在 `art_src/emblem/`；`tools/art_backgrounds.py` 为可重现生成脚本。
