# 《一个武侠梦》v1.0.0 · 双端发布说明

**发布日期**：2026-12-15 · **类型**：Windows x64 + Android arm64 双端发布

![画面总览](../screenshots/00_overview_v11.png)

## 发布物

| 平台 | 文件 | 大小 | SHA-256 |
|---|---|---:|---|
| Windows x64 | `Windows/一个武侠梦_v1.0.0_Windows_x64.exe` | 115,023,776 B（约 109.7 MiB） | `91211E6C4A446F39BFC2AAE96793843099F311FF0C27CC243FFEE4EB52B7AC15` |
| Android arm64 | `Android/一个武侠梦_v1.0.0_Android_arm64.apk` | 36,834,804 B（约 35.1 MiB） | `96d4db483b1782d26ff96ed8e59c0c9c86296c6b232893191ff48a7f35e1ee8d` |

- 完整双端包：`一个武侠梦_v1.0.0_双端发布.zip`（本目录的压缩包）；压缩包与全部文件的校验和以发布包根目录 `SHA256SUMS.txt` 为准。
- Windows 单端分发只需这一个 exe；Android 单端分发只需这一个 APK。两个都是自包含单文件，不依赖安装目录中的其他文件。
- Windows 版可执行文件内嵌 PCK；Android 版为单 ABI arm64-v8a APK，versionCode 1 / versionName 1.0.0，包名 `com.wuxiadream.yigewuxiameng`。

## 本版内容（v1.0.0）

- **Windows 端**：3 位命格英雄、36 张卡牌、6 位 AI 悬赏强敌、13 丹方 / 12 药材 / 4 品质 / 3 火候、9 个周天穴窍、江湖录、结局、设置、指引。
- **Android 端**：与 Windows 同源同版本的完整游戏；横屏 1280×720 画布（`canvas_items` + `keep`，宽屏两侧留黑）；触屏点击映射为鼠标点击（无悬停依赖）；Android 返回键与 Esc 语义一致（先关弹窗、否则返回上一层；300ms 去抖避免 Android 16/targetSdk 36 重复投递）；屏幕常亮；自定义启动图标；`arm64-v8a`，minSdk 24（Android 7.0），targetSdk 36。
- **本地局域网同袍论剑**：Windows 端已验证（同机双进程、127.0.0.1 与局域网地址发现回环）；Android 已声明 INTERNET / ACCESS_NETWORK_STATE / ACCESS_WIFI_STATE / CHANGE_WIFI_MULTICAST_STATE 权限，但 Android 端局域网尚未实测。
- **网络联机大厅**：依旧为明确标注「未开放 · 暂未开发」的占位页，不提供跨网络匹配。
- **版本/设置**：`application/config/version=1.0.0`；`application/config/quit_on_go_back=false`；`display/window/handheld/orientation=0`；`display/window/energy_saving/keep_screen_on=true`；`rendering/textures/vram_compression/import_etc2_astc=true`。

## 自上一份 Windows v1.0 试玩版的改动

1. 新增 Android 导出预设与 arm64 release APK（自建 release key 签名 v2/v3、zipalign 通过）。
2. 新增 Android 启动图标（legacy 192 + adaptive 432 前景/背景）与 `tools/make_android_icons.py`。
3. `main.gd` 新增 `NOTIFICATION_WM_GO_BACK_REQUEST` 处理，与 `Esc` 共用返回逻辑；加了 300ms 去抖，避免 Android 16 / targetSdk 36 重复投递同一次返回导致跳两层；新增 3 条自动化检查（含重复投递）。
4. 项目设置：横屏、屏幕常亮、触屏模拟鼠标、ETC2/ASTC、版本号 1.0.0、Android 返回键不直接退出。
5. 重新导出 Windows 版（含以上改动与 64 条 UI 冒烟）；新增双端发布包、`docs/MOBILE.md`、本说明与 SHA-256 清单。

## 安装

### Windows
双击 `Windows/一个武侠梦_v1.0.0_Windows_x64.exe`。无需 Godot 或其他文件；首次运行可能被 Windows SmartScreen 提示「未知发布者」（exe 未做 Authenticode 签名），选择「更多信息 → 仍要运行」。

### Android
把 `Android/一个武侠梦_v1.0.0_Android_arm64.apk` 传到手机 → 点开并允许「安装未知应用」→ 安装 → 从桌面「一个武侠梦」启动。需要 Android 7.0+ 的 64 位 ARM 手机。首次可能被 Play Protect 提示未知来源，选择「仍要安装」。详见 [`MOBILE.md`](MOBILE.md)。

## 校验

```powershell
Get-FileHash .\Windows\一个武侠梦_v1.0.0_Windows_x64.exe -Algorithm SHA256
Get-FileHash .\Android\一个武侠梦_v1.0.0_Android_arm64.apk -Algorithm SHA256
```
或查看同目录 `SHA256SUMS.txt`（相对路径）。APK 还可：`apksigner verify --verbose --print-certs <apk>` → v2/v3 签名通过；`zipalign -c -v 4 <apk>` → Verification successful。

## 已完成的测试与校验

- 战斗核心规则：**605 PASS / 0 FAIL**；
- 局域网协议（5 个角色进程）：**204 PASS / 0 FAIL**，`LAN TEST: PASS`；
- UI 全流程冒烟（含 3 条 Android 返回键语义）：**64 PASS / 0 FAIL**；
- 真实鼠标点击路径：**16 PASS / 0 FAIL**；
- 双进程 LAN UI（host 14 + client 15）：**29 PASS / 0 FAIL**；
- 导出 Windows 成品复跑冒烟：**64 PASS / 0 FAIL**；
- Android APK 静态验证：`apksigner` v2/v3 通过、`zipalign -c 4` 通过、`aapt2` 包名/版本/权限/ABI/横屏正确。

合计 **982 条自动断言/检查** + Android APK 静态校验。详情见 [`QA_REPORT.md`](QA_REPORT.md)、[`MOBILE.md`](MOBILE.md)。

## 签名信息

- Android 签名证书 DN：`CN=Wuxia Dream, OU=Game, O=Wuxia Dream, L=Jianghu, ST=Jianghu, C=CN`；证书 SHA-256：`c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef`（证书为公开信息）。
- 签名私钥（keystore）与密码**不随本仓库发布**；源码仓库已配置 `.gitignore` 并清理了所有签名凭据。本项目发布密钥为项目自建、非 Google Play 上传密钥。
- Windows exe 未做代码签名（无 Authenticode 证书）。

## 已知边界（请阅读）

- **未在 Android 真机或模拟器上实际安装启动**：本机 `adb devices` 无设备，未安装模拟器。APK 已做签名、对齐、manifest、权限、ABI 与 ZIP 内容静态验证；桌面端同源逻辑/UI 已全量回归。真机触屏、返回键、帧率与局域网联机请按 [`MOBILE.md`](MOBILE.md) §2 复验。
- **iOS 未导出**（Windows 无 macOS/Xcode）；**AAB 与 Google Play 上架材料未制作**；本包适用于直接分发 / 侧载。
- **Android↔Windows / Android↔Android 的局域网未实测**；Windows↔Windows 同机双进程 LAN UI 已通过。真实两台物理电脑跨路由器也没有实测，详见 README / QA 报告。
- 两个终端均未做代码签名外的商店签名；Windows SmartScreen 与 Android 的未知来源提示属于预期。
- 网络联机大厅仍是「未开放 · 暂未开发」占位，不提供跨网络匹配。