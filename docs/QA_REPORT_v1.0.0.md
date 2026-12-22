# QA 验收报告

项目：**《一个武侠梦》v1.0.0（Windows + Android 双端）** · 引擎：Godot 4.8.stable（GL Compatibility） · 日期：2026-12-15（Asia/Shanghai）

## 1. 最终结果总览

| 编号 | 测试 | 结果 |
|---|---|---|
| A | 战斗核心规则单元测试（`tests/test_battle_model.gd`） | **605 PASS / 0 FAIL** → `RESULT: ALL PASS`，exit 0 |
| B | 局域网协议 + 发现 + 异常（`tests/run_lan_test.ps1`） | **204 PASS / 0 FAIL**，5 个角色进程全部 exit 0 → `LAN TEST: PASS` |
| C | UI 全流程冒烟（`--qa=smoke`，独立存档；含 3 条 Android 返回键语义） | **64 PASS / 0 FAIL** |
| D | 真实鼠标事件路径（`--qa=clicktest`） | **16 PASS / 0 FAIL** |
| E | 双进程局域网 UI 联机（`--qa=lanhost` / `--qa=lanclient`） | host **14 PASS** + client **15 PASS** = **29 PASS / 0 FAIL** |
| F | 导出成品 `build/一个武侠梦.exe -- --qa=smoke` | **64 PASS / 0 FAIL** |
| G | 视觉检查 | 24 张 1280×720 验收截图逐张检查（见 `screenshots/`） |
| H | Android APK 静态验证（`apksigner` / `zipalign` / `aapt2`） | 通过：v2+v3 签名、zipalign 4 成功、manifest/权限/arm64/横屏正确（未在设备启动） |

合计 **982 条自动断言/检查**（A+B+C+D+E+F = 605+204+64+16+29+64）；另有 H 的 Android APK 静态校验。

## 2. 复现命令

在工程根目录（本文件上一级）执行。`$godot` 指向本机 Godot 4.8：

```powershell
$godot = 'godot'
$proj = (Get-Location).Path

# A. 战斗核心规则（605 条）
& $godot --headless --path $proj --script res://tests/test_battle_model.gd

# B. LAN 协议（204 条，自动起 5 个 headless 进程）
powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_lan_test.ps1

# C. UI 全流程冒烟（独立存档，避免污染正常存档）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools\smoke_save.json'
& $godot --path $proj -- --qa=smoke

# D. 真实鼠标输入路径
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools\clicktest_save.json'
& $godot --path $proj -- --qa=clicktest

# E. 双进程 LAN UI 联机（两个 PowerShell 会话/后台进程，见下）
#    先清空 tools\lan_host_save.json / lan_client_save.json
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools\lan_host_save.json'
$ph = Start-Process $godot -ArgumentList ('--path "' + $proj + '" -- --qa=lanhost') -PassThru
Start-Sleep -Milliseconds 1600
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools\lan_client_save.json'
$pc = Start-Process $godot -ArgumentList ('--path "' + $proj + '" -- --qa=lanclient') -PassThru
# 等待两个窗口退出；检查 qa_lanhost.log / qa_lanclient.log 的 SUMMARY

# F. 导出复跑（Windows）
$env:WUXIA_SAVE_PATH = Join-Path $proj 'tools\exported_smoke_save.json'
& (Join-Path $proj 'build\一个武侠梦.exe') --log-file (Join-Path $proj 'tools\qa_exported_smoke.log') -- --qa=smoke

# H. Android 静态校验（APK 已随包提供）
& "$env:ANDROID_HOME\build-tools\36.1.0\apksigner.bat" verify --verbose --print-certs build\一个武侠梦.apk
& "$env:ANDROID_HOME\build-tools\36.1.0\zipalign.exe" -c -v 4 build\一个武侠梦.apk
& "$env:ANDROID_HOME\build-tools\36.1.0\aapt2.exe" dump badging build\一个武侠梦.apk
```

## 3. 覆盖内容

### A. 战斗规则（605）
- 三英雄初始气血/抽牌/内力、初始牌堆 10、seed 可复现；
- 出牌失败不改状态、扣费、攻击/护盾、多段、抽牌洗牌、手牌上限、exhaust、弃牌；
- 力量/虚弱/易伤/中毒/回春/定身/净化与顺序、条件 effect（played_at_least / played_type / status）；
- 三个英雄被动（墨首剑 +3、苏首丹 +2、清首盾 +2）；9 个 meta（最大气血、开局护盾/回春/力量、攻击 +1、首剑 +4、丹药回复、开局施毒、额外抽牌）；
- 13 方丹药四档 quality 数值、每回合限一枚、失败不改状态；
- 六敌 AI 循环与 specials（low_hp / player_block / turn_3 / synthetic player_poisoned）；
- 胜负与死亡立即停止、回合开始中毒致死、LAN 切换/stun 跳过/public_state 隐藏手牌；日志上限、重复 setup 等。

### B. LAN 协议（204）
- host_room → UDP 发现 → join → room 双向同步 → 双方准备 → start_battle → 动作转发 → state 转发 → battle_end → 回房间 → 再来一局；
- 客人对战中离开、房主断线、再次发现、房主重开；端口占用、满房拒绝、连接超时 5s 清理、连接中 leave_room；
- 以 peer id 校验发送者、非 guest 拒收、2 槽协调、UDP 发现与 127.0.0.1/局域网 IP 去重源等。

### C/D/E/F. UI 流程
- 新游戏（标题 → 选角 → 创建角色存档）→ 落雁镇 → 牌组弹窗 → 论剑台 → 选择悬赏 → 战斗 → 出牌 → 胜利结算 → 奖励三选一 → 回镇；
- 炼丹：按丹方一键填药（回春丹）→ 成丹入囊 → 丹道经验/发现记录 → 自由组合失败（返还最后一味、不产出）；
- 战斗丹囊：开丹囊 → 服用 → 扣库存 + `pill_used_this_turn` → 同回合二次服用被拒；
- 周天闭关：消耗 15 修为打通「气海」→ 解锁数/修为/最大气血 meta 验证；
- 江湖录四个页签切换、卡牌选中详情；
- 指引/设置弹窗开合；LAN 入口；网络大厅占位；
- **Android 返回键语义（3 条）**：调用 `NOTIFICATION_WM_GO_BACK_REQUEST` → help 弹窗关闭、settings 弹窗关闭、online 页返回 hub；重复投递两次也停在 hub（300ms 去抖，不跳两层/不弹确认）；
- 存盘 → 清空内存 → 读盘：hero/name/deck/xp/nodes/pills 完全恢复；
- 真实鼠标事件：点击标题按钮 → 点击命格 → 点击确认 → 点开入门卷 → 点「论剑台」→ 点「拔剑应战」→ 点手牌选中 → 点敌人出牌 → 点「结束回合」→ 第 2 回合；
- LAN UI：两进程通过 127.0.0.1 建房/加入/同步名字与命格/准备/开始 → 房主出牌 → 客人回合出牌并结束 → 房主击杀获胜 → 客人收到结算 → 双方返回房间 → ready 重置；
- 导出包：直接用 `build/一个武侠梦.exe -- --qa=smoke` 复跑完整 UI 冒烟，**64 项通过**。导出模式下 QA 截图路径 `res://screenshots` 只读，`_shot` 会出现两条无法写 PNG 的错误提示；不影响任何游戏逻辑与 64 项判定。
- 注：Android 返回键 3 条检查在 Windows 桌面测试中通过直接发送 `NOTIFICATION_WM_GO_BACK_REQUEST` 完成（与 Android 系统发出的通知同一入口）；Android 真机上的系统返回键未实际按过（无设备）。

## 4. 视觉验收截图（`screenshots/`）

`00_overview.png`（总览）、`01_title.png`、`02_title_continue.png`、`03_hero_select.png`、`04_hub.png`、`05_bounty_board.png`、`06_battle.png`、`07_battle_action.png`、`08_battle_victory.png`、`09_battle_pill.png`、`10_reward.png`、`11_alchemy.png`、`12_cultivation.png`、`13_compendium_cards.png`、`14_compendium_recipes.png`、`15_compendium_ingredients.png`、`16_compendium_enemies.png`、`17_lan_entry.png`、`18_lan_room.png`、`19_lan_battle.png`、`20_online_closed.png`、`21_ending.png`、`22_help.png`、`23_settings.png`。

验收关注点（均已修正）：长文案换行/裁切、滚动条可见性、悬赏详情与奖励换行、卡牌/立绘/敌人名与战斗面板不溢出、标题在读档/新档两种状态完整不裁切、炼丹丹方与提示不重叠、LAN 房间名字/命格徽章/血条对齐、在线大厅明确「未开放」、教学文本与按钮措辞一致。

## 5. Android 移动端 v1.0.0 构建与静态验证

- 产物：`build/一个武侠梦.apk`（36,834,804 字节，SHA-256 `96d4db483b1782d26ff96ed8e59c0c9c86296c6b232893191ff48a7f35e1ee8d`）；Android 包名 `com.wuxiadream.yigewuxiameng`，versionCode 1 / versionName 1.0.0。
- 架构：`arm64-v8a`（`libgodot_android.so` + `libc++_shared.so`），minSdk 24（Android 7.0），targetSdk 36 / compileSdk 36。
- 清单：`screenOrientation=0`（横屏）、`resizeableActivity=true`；权限 `INTERNET`、`ACCESS_NETWORK_STATE`、`ACCESS_WIFI_STATE`、`CHANGE_WIFI_MULTICAST_STATE`；370 个 assets 条目（含 36 卡图 / 立绘 / 字体 / 音频及压缩后的 GDScript）。
- 签名：`apksigner verify --verbose --print-certs` → **Verifies**；v2 scheme true、v3 scheme true；1 个签名者 DN `CN=Wuxia Dream, OU=Game, O=Wuxia Dream, L=Jianghu, ST=Jianghu, C=CN`，证书 SHA-256 `c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef`（自建 release key，非 Google Play 上传密钥）。
- 对齐：`zipalign -c -v 4 build/一个武侠梦.apk` → **Verification successful**；未被 `zipalign` 破坏签名。
- 构建环境：Godot 4.8.stable Android 导出模板；Android SDK commandline-tools + platform-tools 37.0.3 + platforms;android-36 + build-tools 36.1.0；OpenJDK 21。`display/window/handheld/orientation=0`、`textures/vram_compression/import_etc2_astc=true`、`screen/immersive_mode=true` 已生效；`config/version=1.0.0`、`config/quit_on_go_back=false`；`main.gd` 处理 Android 返回通知并做 300ms 重复投递去抖。
- **未验证项**：本机 `adb devices` 无设备、未安装 Android 模拟器，因此 APK 的**真机安装/启动/触屏/返回键/局域网/性能没有实机跑过**。上述均为 APK 静态与清单验证 + 同源桌面逻辑/UI 回归。

## 6. 已知未验证 / 边界

- 真实两台物理电脑跨路由器的 LAN 联机与 Windows 防火墙放行未在本机实测；本机用 127.0.0.1 与局域网地址完成了发现/连接往返测试；如真实网络失败，请按 README 手动 IP 与防火墙步骤处理。
- 网络联机大厅为产品需求中「暂时不开发」项，仅占位并明确标注；没有任何隐藏/伪造联网能力。
- **Android 真机/模拟器未运行**（本机无连接设备）；**iOS 未导出**（Windows 无 macOS/Xcode）；Google Play 所需 AAB 与正式上传密钥未制作；Windows exe 未做 Authenticode 签名。
- Android 与 Windows 的跨端 LAN 未实测；Android 已声明联网/本地网络相关权限，若系统拦截发现可手动输入房主 IP。
- 后续可做：Android 真机验收、AAB/Play 上架、iOS 导出、触屏手势/安全区/性能优化、联机大厅（账号+匹配）、新手引导、更多命格/悬赏等。