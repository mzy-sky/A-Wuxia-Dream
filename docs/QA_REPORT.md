# QA 验收报告 · v2.0.0「三骰同袍」

项目：**《一个武侠梦》v2.0.0（Windows + Android 双端）** · 引擎：Godot 4.8.stable（GL Compatibility）· 验收：2026-12-23（Asia/Shanghai）

> v1.1.0 的完整验收记录归档于 [QA_REPORT_v1.1.0.md](QA_REPORT_v1.1.0.md)，v1.0.0 见 [QA_REPORT_v1.0.0.md](QA_REPORT_v1.0.0.md)。下面记录 v2.0.0 的本轮验收。

## 1. 最终结果总览

| 编号 | 测试 | 结果 |
|---|---|---|
| A | 战斗核心规则（`tests/test_battle_model.gd`，含 v2.0 LAN loadout / 丹药 / first_side=1） | **633 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| B | 扩展存档 / 经济 / 秘境 API（`tests/test_expansion.gd`，含 `get_lan_loadout`） | **84 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| C | 周目 / 先手 / 援手 / 敌方援手（`tests/test_expansion_battle.gd`） | **328 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| D | 局域网协议 / 发现 / 异常 / v2 三骰与 loadout（`tests/run_lan_test.ps1`） | **222 PASS / 0 FAIL** → `LAN TEST: PASS` |
| E | UI 全流程冒烟（`--qa=smoke`，独立存档） | **64 PASS / 0 FAIL** |
| F | 扩展 UI 端到端（`--qa=expansion`） | **34 PASS / 0 FAIL** |
| G | 真实鼠标事件路径（`--qa=clicktest`） | **16 PASS / 0 FAIL** |
| H | 双进程局域网 UI 联机（`--qa=lanhost` / `--qa=lanclient`，含三骰面板与 loadout） | host **18** + client **20** = **38 PASS / 0 FAIL** |
| I | 导出成品 `build/一个武侠梦.exe -- --qa=smoke`（v2.0.0） | **64 PASS / 0 FAIL** |
| J | 视觉验收 | 40 张 1280×720 截图；新增 `38_lan_dice_v2.png`、`39_lan_room_v2.png`、`40_lan_battle_v2.png`；另生成 1440×360 居中构图封面 `docs/cover_1440x360.png` |
| K | Android APK v2.0.0 静态验证 | 通过：v2+v3 签名、zipalign 4 通过、versionName 2.0.0 / versionCode 3、arm64；**未在设备启动** |

**合计 1483 条自动断言/检查**：A 633 + B 84 + C 328 + D 222 + E 64 + F 34 + G 16 + H 38 + I 64 = **1483**；另有 J 视觉验收与 K 的 APK 静态校验。

## 2. 复现命令

在工程根目录执行（`$godot` 为 Godot 4.8 可执行文件；`$proj` 为工程根目录）：

```powershell
$godot = 'godot'
$proj = (Get-Location).Path

# A. 战斗核心规则（633）
& $godot --headless --path $proj --script res://tests/test_battle_model.gd

# B/C. 扩展逻辑（84 + 328）
& $godot --headless --path $proj --script res://tests/test_expansion.gd
& $godot --headless --path $proj --script res://tests/test_expansion_battle.gd

# D. LAN 协议（222 条，5 个角色进程）
powershell -NoProfile -ExecutionPolicy Bypass -File tests/run_lan_test.ps1

# E. UI 全流程冒烟（64）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/smoke_save.json'
& $godot --path $proj -- --qa=smoke

# F. 扩展 UI 端到端（34）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/expansion_save.json'
& $godot --path $proj -- --qa=expansion

# G. 真实鼠标输入路径（16）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/clicktest_save.json'
& $godot --path $proj -- --qa=clicktest

# H. 双进程 LAN UI 联机（38：host 18 + client 20；脚本用 Net.lan_dice_override 固定 host 先手）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/lan_host_save.json'
$ph = Start-Process $godot -ArgumentList ('--path "' + $proj + '" -- --qa=lanhost') -PassThru
Start-Sleep -Milliseconds 1700
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/lan_client_save.json'
$pc = Start-Process $godot -ArgumentList ('--path "' + $proj + '" -- --qa=lanclient') -PassThru
# 等两进程退出后查看两进程日志中的 SUMMARY

# I. 导出成品复跑（在本地 export 后；64）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools/exported_smoke_save.json'
& "$proj/build/一个武侠梦.exe" --log-file "$proj/tools/exported_smoke.log" -- --qa=smoke
```

## 3. v2.0.0 新增覆盖

### A/D. 联机三骰定先手
- `Net.roll_lan_dice()` 30 次抽样：双方各 3 枚 1–6 d6；无平手；`host_total` / `guest_total` 正确；`first_side` 必为总点数更大者。
- 宿主 `battle_started.config` 与客人收到的一致：`host_dice` / `guest_dice` / `first_side` 经过 RPC 完整送达。
- `BattleModel` `first_side=1`：客人先手（active=1、手牌 5、房主手牌 0）；客人结束后轮房主，round 正常推进；stun 自动跳过仍正确。
- UI：进入 BattleScreen 先出现「三骰定先手」面板（双方各 3 颗、总点、先手结果）；确认「开始论剑」才进入正式回合；双方看到同一结果；先手只允许由三骰总点决定。
- 人机局行为未变：仍是双方各 1 颗骰；原有 605 → 633 断言中 AI 及旧规则全部通过。

### A/D. 联机 loadout：装备 / 丹药 / 升级后的属性
- `GameState.get_lan_loadout()` 返回 `level`、`bonuses`（与 `get_battle_bonuses()` 相同）与 `pills` 快照。
- 双方 loadout 在 `host_room` / `join_room` → `rpc_hello` → room sync → `start_battle config` → `BattleModel._setup_lan` 全链路传递。
- 战斗结算：`max_hp` 双端生效；每方在自己第一个回合收到 start 加成（`start_strength` / `start_regen` / `start_block` / `enemy_start_poison`）；`attack_bonus` / `first_attack_bonus` / `draw_bonus` / `pill_heal` 按 side 结算。
- 联机用丹：LAN 可从 `pill_bags[side]` 服丹；每回合限一枚、用后消耗；host 直接结算并扣本地丹囊，guest 发 `use_pill` 动作，收到权威状态后扣本地 `GameState`。同回合第二枚 / 非 active 方用丹 / 错误 uid 均被拒且不改 state。
- 测试中 host=mo Lv3 + 装备/穴窍式加成、guest=qing Lv2；验证 78→70 气血、7→6 抽牌、23 伤害、12 护盾、回春丹 + pill_heal 等。

### D. 等级限制
- `Net.LAN_LEVEL_SPREAD_LIMIT = 1`：3 vs 2 允许；3 vs 5 拒绝；`level_limit_error` 返回中文说明。
- 客人加入 `rpc_hello` 与房主 `start_battle` 两次校验；房间 UI 显示双方等级与「等级限制：修炼等级差 ≤ 1 级」。
- 房间 UI 已更新：去掉旧「房主先手」「不携带丹药/不启用周天」文案；中英标题、帮助页与 README 同步。

### UI/QA 产物
- QA LAN host/client 流程现在从三骰面板开始（截图 `38_lan_dice_v2.png`）；房间（`39_lan_room_v2.png`）显示 Lv.2/Lv.3、丹囊与等级限制；战斗（`40_lan_battle_v2.png`）显示 loadout 后的气血/丹囊。
- 导出成品 `--qa=smoke` 64 PASS。

## 4. v2.0.0 双端成品

| 项目 | 值 |
|---|---|
| Windows `build/一个武侠梦.exe` | 115,596,608 字节 · SHA-256 `05BE5F603192D1073C73824031258F955ACE5E34DA57C2B83FF1A694F6AB7B83` |
| Android `build/一个武侠梦.apk` | 37,434,206 字节 · SHA-256 `2732328A97995A06B452BAE8D900EB211BE98A5569A459AA4441865EDC730130` |
| 版本 | v2.0.0；Android versionCode 3 / versionName 2.0.0；Windows file/product version 2.0.0.0 |
| Android 包名 / SDK | `com.wuxiadream.yigewuxiameng` · minSdk 24（Android 7.0）· targetSdk/compileSdk 36 · arm64-v8a |
| Android 签名 | v2 + v3 验证通过；同一张自建 release 证书（SHA-256 `c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef`） |
| Android 对齐 | `zipalign -c -v 4` → Verification successful；APK ZIP 585 条目；aapt2 versionCode 3 / versionName 2.0.0 / arm64 |
| 四项权限 | INTERNET / ACCESS_NETWORK_STATE / ACCESS_WIFI_STATE / CHANGE_WIFI_MULTICAST_STATE（联机所需，与 v1.1 相同） |
| 哈希清单 | 双端发布 zip 与 `SHA256SUMS.txt` 见 GitHub Release 资产 |

## 5. 已知未验证 / 边界

- **Android 真机/模拟器未运行**（本机无设备/模拟器）：安装启动、触屏、系统返回键、帧率、LAN 均未实机验证；仅做同源桌面回归与 APK 静态验证（apksigner/zipalign/aapt2）。
- 局域网只在单机双进程 (`127.0.0.1`) 实测通过；两台物理电脑跨路由器/Windows 防火墙未实测，Android ↔ Windows / Android ↔ Android 未实测。
- **联机等级限制固定为「修炼等级差 ≤ 1 级」**，没有可调档位或跨级房间；联机无周目倍率 / 随机事件 / 秘境 / 援手，无观战/断线重连/跨局战绩，网络联机大厅仍未开发。
- 联机三骰由房主权威 RNG 生成，房间内双方展示一致；未做反作弊/密码学承诺随机。loadout 由客人端上报并做范围清洗，不能防止已篡改客户端伪造数值。
- 周目为无上限线性缩放，未做高周目长线数值压测；修炼等级/事件/商肆平衡可能需后续调参；秘境以本地周四日期判断是否开放。
- iOS 未导出；未做 AAB / Play 上架；Windows exe 未做 Authenticode 签名。
