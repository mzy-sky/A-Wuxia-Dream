# 第三方声明 / Third-Party Notices

《一个武侠梦》运行时使用的全部图片、卡牌插画、角色立绘、图标、背景、音乐、音效均为本项目原创，未内置任何外部商业素材或采样。以下仅列出第三方字体与所用工具。

## 字体（随项目分发）

### Fusion Pixel Font（缝合像素字体）— 12px proportional zh_hans
- 来源：<https://github.com/TakWolf/fusion-pixel-font>（2026.11.10 发布包）
- 文件：`assets/fonts/FusionPixel12.ttf`
- 许可：**SIL Open Font License 1.1**
- 许可原文：`assets/fonts/OFL-FusionPixel.txt` 与 `assets/fonts/licenses/` 下上游字体许可（ark-pixel、cubic-11、galmuri 等）。
- 用途：游戏内正文、标题、卡牌、按钮、提示等绝大多数文字。

### Ma Shan Zheng（马善政毛笔楷书）
- 来源：Google Fonts — <https://fonts.google.com/specimen/Ma+Shan+Zheng> / <https://github.com/google/fonts/tree/main/ofl/mashanzheng>
- 文件：`assets/fonts/MaShanZheng.ttf`
- 许可：**SIL Open Font License 1.1**
- 许可原文：`assets/fonts/OFL-MaShanZheng.txt`。
- 用途：游戏标题、章节大字、角色名、界面主标题等书法感文字。

## 工具（仅作为开发环境，不随工程再分发）

- **Godot Engine 4.8.stable** — MIT License — <https://godotengine.org/license>；发布包 `LICENSES/GODOT_LICENSE.txt` 与 `LICENSES/GODOT_COPYRIGHT.txt` 附完整许可与版权声明（来自本机 Godot 4.8 安装目录）。
- **Python 3.14 / Pillow / numpy** — 用于程序化生成原创美术与音频。
- **Inkscape** — GPL-3.0（工具）— 用于绘制并导出 title emblem / divider 矢量原稿。
- **Blender** — GPL（工具）— 用于丹炉低模渲染后再像素化。
- **GIMP 3.2.8** — GPL（工具，本机可用；本版未依赖其产物）。

## 原创内容范围

`assets/art/backgrounds`、`assets/art/heroes`、`assets/art/enemies`、`assets/art/cards`、`assets/art/items`、`assets/art/ui`、`assets/art/fx`、`assets/audio`、`scripts/`、`tools/art_*.py`、`tools/audio_gen.py` 以及文档内容均为本项目专门创作 / 生成，无第三方版权素材。

若需对外再分发字体，请随附对应的 SIL OFL 1.1 许可文本；OFL 允许免费商用与嵌入，但不允许单独出售字体本身。