# QA 验收报告 · v1.1.0「江湖万象」

项目：**《一个武侠梦》v1.1.0（Windows + Android 双端）** · 引擎：Godot 4.8.stable（GL Compatibility）· 验收：2026-12-17 初验 / 2026-12-23 复验（Asia/Shanghai）

> v1.0.0 的详细验收记录归档于 [QA_REPORT_v1.0.0.md](QA_REPORT_v1.0.0.md)，这里记录 v1.1.0 的完整结果与新增覆盖。

## 1. 最终结果总览

| 编号 | 测试 | 结果 |
|---|---|---|
| A | 战斗核心规则单测（`tests/test_battle_model.gd`，v1.0 回归） | **605 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| B | v1.1 扩展数据 / 存档 / 经济 / 秘境 API（`tests/test_expansion.gd`） | **81 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| C | v1.1 周目缩放 / 掷骰先手 / 援手 / 敌方援手（`tests/test_expansion_battle.gd`） | **328 PASS / 0 FAIL** → `RESULT: ALL PASS` |
| D | 局域网协议 + 发现 + 异常（`tests/run_lan_test.ps1`） | **204 PASS / 0 FAIL** → `LAN TEST: PASS` |
| E | UI 全流程冒烟（`--qa=smoke`，独立存档；含 3 条 Android 返回键语义） | **64 PASS / 0 FAIL** |
| F | v1.1 扩展 UI 端到端（`--qa=expansion`：工坊/商肆/秘境/奇遇/援手/1v2） | **34 PASS / 0 FAIL** |
| G | 真实鼠标事件路径（`--qa=clicktest`） | **16 PASS / 0 FAIL** |
| H | 双进程局域网 UI 联机（`--qa=lanhost` / `--qa=lanclient`） | host **14** + client **15** = **29 PASS / 0 FAIL** |
| I | 导出成品 `build/一个武侠梦.exe -- --qa=smoke`（v1.1.0） | **64 PASS / 0 FAIL** |
| J | 视觉验收 | 37 张 1280×720 截图（`screenshots/`，总览 `00_overview_v11.png`）逐张检查并修正布局问题 |
| K | Android APK v1.1.0 静态验证（`apksigner` / `zipalign` / `aapt2`） | 通过：v2+v3 签名、zipalign 4 通过、versionName 1.1.0 / versionCode 2、arm64、横屏；**未在设备启动** |

**合计 1425 条自动断言/检查**：A 605 + B 81 + C 328 + D 204 + E 64 + F 34 + G 16 + H 29 + I 64 = **1425**；另有 J 视觉验收与 K 的 APK 静态校验。

## 2. 复现命令

在工程根目录执行（`$godot` 为本机 Godot 4.8 可执行文件）：

```powershell
$godot = "godot"
$proj = (Get-Location).Path

# A. 战斗核心规则（605）
& $godot --headless --path $proj --script res://tests/test_battle_model.gd

# B/C. v1.1 逻辑（81 + 328）
& $godot --headless --path $proj --script res://tests/test_expansion.gd
& $godot --headless --path $proj --script res://tests/test_expansion_battle.gd

# D. LAN 协议（204 条，5 个角色进程）
powershell -NoProfile -ExecutionPolicy Bypass -File tests/run_lan_test.ps1

# E. UI 全流程冒烟（独立存档）
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/smoke_save.json"
& $godot --path $proj -- --qa=smoke

# F. v1.1 扩展 UI 端到端（34 条）
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/expansion_save.json"
& $godot --path $proj -- --qa=expansion

# G. 真实鼠标输入路径（16 条）
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/clicktest_save.json"
& $godot --path $proj -- --qa=clicktest

# H. 双进程 LAN UI 联机（host / client）
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/lan_host_save.json"
$ph = Start-Process $godot -ArgumentList ("--path " + $proj + " -- --qa=lanhost") -PassThru
Start-Sleep -Milliseconds 1600
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/lan_client_save.json"
$pc = Start-Process $godot -ArgumentList ("--path " + $proj + " -- --qa=lanclient") -PassThru
# 等两进程退出后查看 tools/qa_lanhost.log / qa_lanclient.log 的 SUMMARY

# I. 导出成品复跑（导出版不支持 --path；在工程根目录直接运行）
$env:WUXIA_SAVE_PATH = Join-Path $proj "tools/exported_smoke_save.json"
& "$proj/build/一个武侠梦.exe" --log-file "$proj/tools/exported_smoke.log" -- --qa=smoke

# K. Android 静态校验
& "$env:ANDROID_HOME/build-tools/36.1.0/apksigner.bat" verify --verbose --print-certs build/一个武侠梦.apk
& "$env:ANDROID_HOME/build-tools/36.1.0/zipalign.exe" -c -v 4 build/一个武侠梦.apk
& "$env:ANDROID_HOME/build-tools/36.1.0/aapt2.exe" dump badging build/一个武侠梦.apk
```

## 3. v1.1 覆盖内容

### B. 扩展存档/经济/秘境（81）
- 修炼等级 12 档阈值（0/20/50/90/140/200/280/380/500/650/830/1050）、加/扣机缘、降级；机缘来源：胜利 claim、炼丹成功、打造、商肆、秘境、事件；
- 商肆 38 SKU：药材/矿物、4 工具、3 神兵宝匣（随机装备/品质上限）、8 装扮（自动穿戴/换装）、4 装饰；算盘折扣、百炼锤效果、灵药碾、寻宝罗盘；
- 工坊：8 装备打造、材料与银两校验、品质 0–3、装备 3 槽/卸下/替换、装备加成与灵宝/修炼等级/穴窍叠加；百炼锤 +10% 上品/绝品率；灵宝 5 件；工具台账；
- 秘境：仅周四 00:00–24:00 开放（debug 本地时间可测）、5 秘境等级区间门槛、每周每处仅一次（进行中可继续、失败/放弃即锁）、5–6 幕节点、战斗 claim、灵宝首通、`secret_finish_run` 总结、下周四刷新；
- 周目：1→3 进阶、6 悬赏全破才可入轮回、HP/伤害/奖励倍率、周目无上限；
- 旧存档迁移：v1.0 存档补新字段、旧六敌进度迁入 `cycle_defeated`、不丢原数据。

### C. 周目/先手/援手（328）
- 周目：`max_hp = ceil(base_hp × cycle_enemy_hp_mult)`；敌方攻击意图/自损按 `cycle_enemy_damage_mult` 向上取整写入意图快照，block/status 不缩放；cycle=1 与 v1.0 全等；
- first_side=1：敌方先执行初始意图后回到玩家回合（round 仍 1、不二次抽牌、qi 3）；先手致死写 winner=1；
- 援手 helper：每次玩家结束回合先攻击（可击杀并跳过敌方回合）；胜利后按 level 发机缘银两（level 1：+2/+8）+ 药材（level 2+），欺骗者扣银两/机缘（不扣负）；
- 敌方援手 enemy_ally：玩家攻击先打 ally，不溢出，ally 血尽后不再吸收并发生 `ally_defeated`；每敌人回合 ally 反击一次；`ally_attack`/`helper_attack` 事件与状态日志正确。

### F. 扩展 UI 端到端（34 条断言）
- 落雁镇 6 tile（含秘境试炼/百炼工坊/江湖商肆）可发现；百炼工坊 `_craft_click` 成功 + `_equip_click` 装备生效；
- 江湖商肆购买药材扣银两/机缘 +1；购买称号自动换装；
- 秘境选择→进入青萝灵谷→剧场 5 幕→强制推进→圆满总结→run 清空；
- 大厅战书（hall_duel_1）：对话→选择接战→掷骰→事件战斗→击杀→`Events.last_duel_result`→奖励弹窗→回落雁镇；胜得机缘/银两；
- 战斗援手（battle_helper_1）：对话→接受→`state.helper` 白衣剑客→结束回合日志出现「援手白衣剑客」→胜利→奖励屏 helper_lines 与 fate_gain；
- 敌方援手（battle_ally_1）：对话→接受→`state.enemy_ally` 山匪同伙（1v2）。

### E/G/H. UI 冒烟 / 真实鼠标 / LAN UI
- v1.0 的 64 条 UI 冒烟全部保留并通过；新增掷骰后，QA 模式以固定种子使玩家先手，验证了从 `_on_fight_pressed` 掷骰→battle 的真实路径；clicktest 同步走真实鼠标点击（16 条）；
- LAN UI 29 条（host 14 / client 15）重新跑通，证明 BattleScreen 改造未破坏 LAN 路径；LAN 路径不启用周目/事件/掷骰。

### I. 导出成品复跑
- v1.1.0 导出版 exe 跑 `--qa=smoke`：**64 PASS / 0 FAIL**。
- 导出包不包含 `screenshots/`，`--qa` 的截图写入会出现 2 条 `Can't save PNG` ERROR；与 v1.0 相同，不影响 64 项判定和游戏逻辑。

## 4. 视觉验收与修复

截图 37 张：`00_overview_v11.png` 总览，`01–23` 为更新后的基础画面，`24–36` 为 v1.1 新增：工坊（24/25）、商肆（26/27）、秘境选择/剧场（28/29）、奇遇对话/抉择（30/31）、掷骰（32）、事件战（33）、援手战（34）、敌方援手 1v2（35）、援手回礼（36）。

本轮目检发现并修复的布局问题：
- 掷骰面板原先满屏锚定导致结果/按钮被截断 → 改为 `PanelContainer` 由 CenterContainer 居中，完整显示点数/先手/按钮；
- 战斗顶栏「周目 · 江湖悬赏 · 敌名 · 称号」过长压住回合标题 → 缩短为「周目 N · 敌名」；事件/秘境的敌名被长称号挤成单字 → 只显示称号尾段（如「下战书」）；
- 援手/敌方援手状态条折行错位 → 加显式换行「战友 · 白衣剑客 / 每回合助战 5 伤」「敌方援手 · 山匪同伙 / HP 14/14 · 每回合 4 伤」；
- 奖励屏加机缘/银两后内容把上方说明挤出面板 → 移除多余一行的「首胜已计入悬赏录」，恢复高度；helper lines 在底部 tip 中两行完整显示；
- 帮助面板新条目漏逗号导致整个帮助解析失败 → 修复；帮助页新增「新 篇」页签并有 v1.1 说明；
- 其他：新素材 55 PNG 已全部落地并被各屏引用（详见 docs/ART_EXPANSION.md）。

## 5. v1.1.0 双端成品

| 项目 | 值 |
|---|---|
| Windows `build/一个武侠梦.exe` | 115,577,664 字节 · SHA-256 `D45DD374475A168D16ABBE4011B81B0884071771D3455F72DBABAC7B85CE7A1A` |
| Android `build/一个武侠梦.apk` | 37,417,653 字节 · SHA-256 `88DA23E50D2030E1820633434A50480329408BFE6BF1F294AF9FF643CBB769A5` |
| 版本 | 双端同源 v1.1.0；Android versionCode 2 / versionName 1.1.0；Windows file/product version 1.1.0.0 |
| Android 包名 / SDK | `com.wuxiadream.yigewuxiameng` · minSdk 24（Android 7.0）· targetSdk/compileSdk 36 · arm64-v8a |
| Android 签名 | v2+v3 验证通过；证书 SHA-256 `c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef`（自建 release key） |
| Android 对齐 | `zipalign -c -v 4` → Verification successful；aapt2：versionCode 2 / 1.1.0、label 一个武侠梦、native-code arm64-v8a |
| APK 内容 | 583 ZIP 条目（496 assets）、37.4 MB；启动图标/权限/横屏与 v1.0 相同；新增 v1.1 素材与脚本 |
| 发布日期 | 2026-12-23 |

## 6. 已知未验证 / 边界

- **Android 真机/模拟器未运行**（本机无设备/模拟器）：安装启动、触屏、系统返回键、帧率、LAN 均未实机验证；本版仅做同源桌面回归与 APK 静态验证（apksigner/zipalign/aapt2）。
- 局域网只在单机双进程（127.0.0.1 与局域网 IP 发现回环）实测通过；两台物理电脑跨路由器/Windows 防火墙未实测，Android ↔ Windows 未实测。
- v1.1 的周目、随机事件、秘境与装备仅适用于单机 AI 模式；**局域网同袍论剑仍只使用基础规则**。网络大厅占位未开发。
- 周目为无上限线性缩放，未做高周目长线数值压测；修炼等级/事件/商肆平衡可能需后续调参。
- 秘境以系统本地时间判断周四 00:00–24:00；系统时间不准会影响可进入状态（可在 QA 用 `GameState.set_debug_local_time` 注入）。
- iOS 未导出；未制作 AAB、未上架 Google Play；Windows exe 无 Authenticode 签名。
