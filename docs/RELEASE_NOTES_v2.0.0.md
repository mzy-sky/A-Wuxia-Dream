# 《一个武侠梦》v2.0.0「三骰同袍」双端发布说明

发布日期：2026-12-23 · 引擎：Godot 4.8.stable · Windows x64 + Android arm64 同源

下载页：<https://github.com/mzy-sky/A-Wuxia-Dream/releases/tag/v2.0.0>
相关开源框架：<https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework>

## 发行物

| 平台 | 文件 | 大小 | SHA-256 |
|---|---|---:|---|
| Windows x64 | `A-Wuxia-Dream_v2.0.0_Windows_x64.exe` | 115,596,608 B | `05BE5F603192D1073C73824031258F955ACE5E34DA57C2B83FF1A694F6AB7B83` |
| Android arm64 | `A-Wuxia-Dream_v2.0.0_Android_arm64.apk` | 37,434,206 B | `2732328A97995A06B452BAE8D900EB211BE98A5569A459AA4441865EDC730130` |
| 双端发布包 | `A-Wuxia-Dream_v2.0.0_dual_release.zip` | 见 Release 资产 | 见 `SHA256SUMS.txt` |

- Windows：双击 exe 即可，无需安装 Godot；单端分发只需这一个 exe。
- Android：传到手机点开安装（允许「安装未知应用」）。Android 7.0+ / arm64-v8a；`versionName 2.0.0` / `versionCode 3`，已用原项目 release key 签名（v2/v3 校验通过）。
- 双端发布包内含：`README.md`、完整 `docs/`、`THIRD_PARTY_NOTICES.md`、字体许可、40 张截图、`SHA256SUMS.txt`。

## v2.0.0 新增：三骰同袍

1. **联机三骰定先手**：双方各掷 3 枚 d6（1–6），三枚累计总点数大者先手；平手整组重掷。结果由房主权威生成并同时下发给双方，先在「三骰定先手」面板确认，再开始正式回合。**人机局仍是双方各 1 颗骰，大者先手**；客人也可能先手（`first_side=1`）。
2. **联机可携带装备、丹药与升级后的属性**：进入房间时各自生成 `GameState.get_lan_loadout()` 快照 —— 修炼等级、穴窍、灵宝、已装备装备（合并为 9 项战斗加成）、丹囊。整个 loadout 经 `host_room` / `join_room` → `rpc_hello` → 房间同步 → 开局 config → `BattleModel` 全程携带。
3. **联机丹药**：可点右下「丹囊」服用自己的丹药；不耗内力、每回合限一枚、用后消耗；苏青鸾首丹回血、`pill_heal` 等被动/加成都生效。房主权威结算，客人本地丹囊随状态同步扣除；回房间后刷新 loadout 快照。
4. **联机大厅等级限制**：双方修炼等级相差不得超过 1 级（`Net.LAN_LEVEL_SPREAD_LIMIT = 1`）。客人加入与房主开局各校验一次；超出时拒绝加入 / 禁止开战。房间座位显示 `Lv.X 境界 · 丹囊 N 枚`。
5. **开局加成逐方生效**：双端各自 `max_hp` 生效；`start_strength` / `start_regen` / `start_block` / `enemy_start_poison` 在各自首个回合开始时生效；`attack_bonus` / `first_attack_bonus` / `draw_bonus` / `pill_heal` 按行动方结算。
6. **界面与帮助**：新 `lan_dice_panel.gd` 三骰面板；`lan_screen.gd`、`battle_screen.gd`、帮助页、README 与契约同步更新；联机「同袍规则」已更新。

完整规则、协议增量与验证见 `docs/V2.0_NOTES.md`；截图新增 `screenshots/38_lan_dice_v2.png`、`39_lan_room_v2.png`、`40_lan_battle_v2.png`。

## 存档兼容与边界

- `SAVE_VERSION=2` 沿用；v1.1 存档可直接读取，不丢数据。
- 联机周目倍率、随机事件、秘境、援手不生效；仍无观战 / 断线重连 / 跨局战绩；网络联机大厅仍未开发。
- 联机等级限制固定「差 ≤ 1 级」，没有可调档位；三骰由房主权威 RNG 生成（非密码学承诺随机）；客人上报 loadout 仅做范围清洗，不防篡改客户端。
- **Android 真机/模拟器未运行**；跨物理电脑 LAN / Android↔Windows LAN 未实测；iOS 未导出；未做 AAB/Play 上架；Windows exe 未做 Authenticode 签名。

## 验收摘要

- 自动断言 **1483 条**：战斗 633 + 扩展存档 84 + 周目/援手 328 + LAN 协议 222 + UI 冒烟 64 + 扩展 UI 34 + 真实鼠标 16 + LAN UI 38 + 导出成品复跑 64；全部 0 FAIL。
- `tests/test_battle_model.gd` 与 `tests/run_lan_test.ps1` 已覆盖：三骰性质/平手重掷/客人先手、双方 loadout、联机用丹、等级限制、loadout sanitize。
- Android v2.0.0 APK：`apksigner verify` v2+v3 通过、`zipalign -c 4` 成功、`aapt2` versionCode 3 / versionName 2.0.0 / minSdk 24 / targetSdk 36 / arm64-v8a 正确；APK ZIP 585 条目。
- 详见 `docs/QA_REPORT.md`；v1.1 旧报告归档于 `docs/QA_REPORT_v1.1.0.md`。

## 许可证

本仓库代码、原创图像、音乐与音效以 MIT 许可发布（见 `LICENSE`）；字体 Fusion Pixel Font、Ma Shan Zheng 为 SIL OFL 1.1；Godot Engine 为 MIT。完整第三方许可见 `THIRD_PARTY_NOTICES.md` 与 `assets/fonts/` 下的许可文件。
