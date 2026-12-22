# 《一个武侠梦》v1.1.0「江湖万象」双端发布说明

发布日期：2026-12-23 · 引擎：Godot 4.8.stable · Windows x64 + Android arm64 同源

下载页：<https://github.com/mzy-sky/A-Wuxia-Dream/releases/tag/v1.1.0>
相关开源框架：<https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework>

## 发行物

| 平台 | 文件 | 大小 | SHA-256 |
|---|---|---:|---|
| Windows x64 | `A-Wuxia-Dream_v1.1.0_Windows_x64.exe` | 115,577,664 B | `D45DD374475A168D16ABBE4011B81B0884071771D3455F72DBABAC7B85CE7A1A` |
| Android arm64 | `A-Wuxia-Dream_v1.1.0_Android_arm64.apk` | 37,417,653 B | `88DA23E50D2030E1820633434A50480329408BFE6BF1F294AF9FF643CBB769A5` |
| 双端发布包 | `A-Wuxia-Dream_v1.1.0_dual_release.zip` | 见 Release 资产 | 见 `SHA256SUMS.txt` |

- Windows：双击 exe 即可，无需安装 Godot；单端分发只需这一个 exe。
- Android：传到手机点开安装（允许「安装未知应用」）。Android 7.0+ / arm64-v8a；`versionCode 2` / `versionName 1.1.0`；已用项目自建 release key 签名（v2/v3）。
- 双端发布包内还包含：`README.md`、完整 `docs/`、`THIRD_PARTY_NOTICES.md`、字体许可、37 张截图、`SHA256SUMS.txt`。
- 发布物的 SHA-256 校验和文件同时作为 Release 资产提供。

## v1.1.0 新增内容

1. **修炼等级 · 机缘**：12 级成长线（凡尘→…→登仙），机缘来自对战、秘境、炼丹、打造、商肆、事件；事件会扣机缘。每级最大气血 +2，Lv.5 开局护盾 +1，Lv.8 开局力量 +1。
2. **百炼工坊**：8 图纸、7 矿物、3 槽装备、品质 4 档；百炼锤/灵药碾/寻宝罗盘/商贾算盘；5 件灵宝。
3. **江湖商肆**：5 类 38 SKU（药材矿物 / 器具 / 神兵宝匣 / 装扮 / 装饰）+ 出售；买卖得机缘；装扮可换、陈设可摆。
4. **秘境试炼**：每周四 00:00–24:00；5 处按 Lv.1–2 / 3–4 / 5–6 / 7–8 / 9–12 分级；每处每周一次；2D 横版 5–6 幕剧场；灵兽/灵宝/资源/事件各异。
5. **随机事件**：45 条 1–5 星事件，大厅 / 秘境 / 炼药后 / 人机对战触发；对战下战书、求助交易、乞讨者、援手队友＋1、欺骗者、1v2 敌方援手、试炼剧情彩蛋。
6. **周目 · 掷骰**：对战前掷骰定先手；六悬赏全破可入下一周目，无上限；敌 HP +12%/周目、伤害 +8%/周目、奖励 +25%/周目；新增机缘/银两/矿物/随机装备掉落。
7. **新素材**：3 张背景 + 36 件物品 + 5 灵兽立绘/头像 + 6 个 UI 图标（全部原创程序化像素绘制，`tools/art_expansion.py`）。

完整规则与文件清单见 `docs/V1.1_NOTES.md`；系统级细节见 `docs/EVENT_SYSTEM.md`、`docs/SECRET_REALM.md`、`docs/EXPANSION_CONTRACT.md`、`docs/ART_EXPANSION.md`。

本作的通用战斗核心已另行抽离成 [A Wuxia Dream · Turn-Based Card Battle Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework)，两个仓库互为参考实现与可复用底座。

## 存档兼容

- `SAVE_VERSION=2`：v1.0 存档可直接读取，自动补新字段（银两 80、机缘 0、初始矿物、装备/工具/装扮/周目/秘境/事件状态），旧六悬赏进度迁入周目 1 已破列表；原牌组、丹囊、修为、穴窍等保留。
- 回退版本不会识别 v1.1 新字段，建议升级前备份 `user://wuxia_save.json`。

## 验收摘要

- 自动断言/检查 **1425 条**：战斗 605 + 扩展存档 81 + 周目/先手/援手 328 + LAN 协议 204 + UI 冒烟 64 + 扩展 UI 端到端 34 + 真实鼠标 16 + LAN UI 29 + Windows 导出版复跑 64 = 1425；全部 0 FAIL。
- Android v1.1.0 APK：`apksigner verify` v2/v3 通过、`zipalign -c 4` 成功、`aapt2` 包名/versionCode 2/versionName 1.1.0/minSdk 24/targetSdk 36/arm64-v8a 正确。
- 37 张 1280×720 验收截图与总览 `screenshots/00_overview_v11.png`。
- 详见 `docs/QA_REPORT.md`（v1.0 旧报告归档于 `docs/QA_REPORT_v1.0.0.md`）。

## 已知边界

- **Android 真机/模拟器未运行**：本机无 Android 设备，未验证实体机启动、触屏、返回键与 LAN；仅做 APK 静态验证与同源桌面回归。
- 跨物理电脑的 LAN 与 Android ↔ Windows LAN 未实测；网络联机大厅仍未开发（占位）。
- 周目无上限为线性缩放，高周目未做长线平衡压测；随机事件/修炼/商肆数值可能后续调整。
- 秘境只认系统本地时间周四 00:00–24:00；系统时间不准会影响开放。
- iOS 未导出；未做 AAB/Play 上架；Windows exe 未做 Authenticode 签名。

## 许可

本仓库代码、原创图像、音乐与音效以 MIT 许可发布（见 `LICENSE`）；字体 Fusion Pixel Font、Ma Shan Zheng 为 SIL OFL 1.1；Godot Engine 为 MIT。完整第三方许可见 `THIRD_PARTY_NOTICES.md` 与 `assets/fonts/` 下的许可文件。
