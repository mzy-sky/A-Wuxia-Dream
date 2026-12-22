# Android 移动端 · v2.0.0

本文档说明《一个武侠梦》Android 版的成品信息、安装方法、移动端适配、构建步骤、签名与验证边界。

## 1. 成品信息

| 项目 | 值 |
|---|---|
| 文件 | GitHub Release 资产 `A-Wuxia-Dream_v2.0.0_Android_arm64.apk`（本地构建为 `build/一个武侠梦.apk`） |
| 应用名 | 一个武侠梦 |
| 包名 | `com.wuxiadream.yigewuxiameng` |
| 版本 | versionName `2.0.0` / versionCode `3` |
| 大小 | 37,417,653 字节（约 35.7 MiB） |
| SHA-256 | `88DA23E50D2030E1820633434A50480329408BFE6BF1F294AF9FF643CBB769A5` |
| 架构 | `arm64-v8a`（64 位 ARM；APK 内含 `libgodot_android.so`、`libc++_shared.so`） |
| 系统要求 | minSdk 24 → Android 7.0 及以上；targetSdk / compileSdk 36（Android 16） |
| 方向 | 横屏锁定（manifest `screenOrientation=0`）；16:9 逻辑画布居中，宽屏两侧留黑 |
| 签名 | v2 + v3 scheme 验证通过；1 个签名者（自建 release key）；证书 SHA-256 `c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef` |
| 权限 | `INTERNET`、`ACCESS_NETWORK_STATE`、`ACCESS_WIFI_STATE`、`CHANGE_WIFI_MULTICAST_STATE` |
| 启动图标 | 由标题纹章生成：192×192 legacy + 432×432 adaptive foreground/background |
| 引擎 | Godot 4.8.stable Android 导出模板 · GL Compatibility |

> APK 已用 `apksigner verify --verbose --print-certs` 验证通过（v2: true，v3: true），并已用 `zipalign -c -v 4` 验证四字节对齐成功。

## 2. 安装到手机

1. 将 `build/一个武侠梦.apk` 复制到 Android 手机（数据线、网盘、聊天工具均可）。
2. 在手机上点开 APK；系统会提示「安装未知应用」——按提示允许当前文件管理器/浏览器安装未知来源应用。
3. 点「安装」→「打开」；桌面会出现「一个武侠梦」图标。首次启动若 Play Protect 提示未知来源应用，请选择「仍要安装」。
4. 建议横屏握持。存档自动保存；卸载应用或在系统设置里清除数据会删除存档。

**安装失败排查**：
- 提示「应用未安装 / 与已有应用冲突」：先卸载旧版一个武侠梦再装；
- 提示「无法安装此应用」：确认手机是 64 位 ARM 架构、Android 7.0 或更高；本 APK 仅 `arm64-v8a`，不适用于 32 位或 x86 设备/模拟器；
- `adb install -r build/一个武侠梦.apk` 可用于真机调试（需开启 USB 调试；本机目前没有连接的 Android 设备）。

## 3. 移动端适配

- **触屏**：项目显式启用 `input_devices/pointing/emulate_mouse_from_touch=true`。点击卡牌、按钮、敌人均为点按映射；无需悬停；双击卡牌可快速出牌（与桌面一致）。
- **方向/画布**：`display/window/handheld/orientation=0`（横屏），`window/stretch/mode=canvas_items`、`aspect=keep`，逻辑分辨率 1280×720 不变；宽屏手机两侧为黑色留边，16:9 平板/电视上完整显示。
- **返回键**：`application/config/quit_on_go_back=false` + `main.gd` 的 `NOTIFICATION_WM_GO_BACK_REQUEST` 处理，与 `Esc` 共用 `_handle_back()`：有弹窗先关弹窗，否则调用当前屏幕的 `on_escape()`（返回上一层/离开房间/退出战斗确认等），不会按一次就直接退出应用。另加 300ms 去抖：部分 Android 16 / targetSdk 36 设备会重复投递同一次返回通知，去抖确保一次返回只走一层。
- **屏幕常亮**：`display/window/energy_saving/keep_screen_on=true`，战斗中不会自动熄屏。
- **沉浸式**：导出预设 `screen/immersive_mode=true`，隐藏系统导航栏；系统返回手势/返回键仍由上述逻辑处理。
- **性能选项**：沿用 GL Compatibility 渲染器、`import_etc2_astc=true`（Android 压缩纹理）、无 3D/无 MSAA；未做真机帧率实测。
- **局域网权限**：APK 声明了网络/无线/组播权限以支持 ENet UDP 28777 与 UDP 发现 28778；Android↔Windows / Android↔Android 实际联机尚未实测（见边界）。

## 4. 重新构建

在装有 Android SDK、OpenJDK 21 与 Godot 4.8 的机器上（SDK / JDK 路径在 Godot 编辑器的 Android 导出设置中指定）：

```powershell
$proj = (Get-Location).Path
godot --headless --path $proj --import
godot --headless --path $proj --export-release 'Android' "$proj\build\一个武侠梦.apk"
```

- 预设：`export_presets.cfg` 的 `[preset.1]`（name = `Android`）；`gradle_build/use_gradle_build=false`，`export_format=0`（APK）；`arm64-v8a=true`。
- 依赖：Android SDK commandline-tools、`platform-tools`、`platforms;android-36`、`build-tools;36.1.0`（Godot 4.8 配置检查所需）与 `build-tools;36.0.0`（导出日志中实际调用的 apksigner）。缺少对应包时 sdkmanager 会提示缺失版本，按 Godot 报错安装即可。
- 修改 `project.godot` 的移动端设置（方向、纹理压缩、返回键）后需重新 `--import` 再导出。
- **签名密钥不在本仓库**：`export_presets.cfg` 的 keystore 路径 / 用户名 / 密码已清空为占位符。请在 Godot 的 Android 导出预设里配置你自建的 keystore、alias 与密码，并把密钥放在被 `.gitignore` 忽略的本地目录（例如 `release_signing/`）中，切勿提交。
- 导出必须使用与已安装版本相同的签名密钥，否则 Android 会拒绝覆盖安装（签名不一致）。

## 5. 签名材料与公开发布边界

- 随 GitHub Release 分发的 Android APK 由项目自建 release key 签名（v2/v3 验证通过）。公开的签名证书信息：DN `CN=Wuxia Dream, OU=Game, O=Wuxia Dream, L=Jianghu, ST=Jianghu, C=CN`，证书 SHA-256 `c9db7fbb442f1898f02951e18db4717273e63ff322b47d66ed955d0bf0ae64ef`（证书随 APK 公开，不是秘密）。
- **私钥（keystore）、签名密码、`release_signing/` 目录与本地导出配置中的明文密码不随源码发布**，也不在本仓库 Git 历史中；`.gitignore` 禁止提交 `*.keystore`、`*.p12`、`*.pem`、`*.key`、`.env*`、`release_signing/` 等敏感文件。
- 若要重新分发自己的构建，请自建新的签名密钥并记录证书指纹，不要复用或索取本项目的私钥。
- 如需 Google Play 上架：需注册 Play Console、用正式上传密钥、导出 Android App Bundle（AAB，需 Gradle 构建），本包没有制作 AAB；此外还需隐私政策/数据安全表单等商店资料。

## 6. 已完成的静态校验（2026-12-23）

| 检查 | 结果 |
|---|---|
| `apksigner verify --verbose --print-certs` | Verifies → v2 true、v3 true、1 signer、DN 为 Wuxia Dream |
| `zipalign -c -v 4` | Verification successful |
| `aapt2 dump badging` | package `com.wuxiadream.yigewuxiameng`，versionCode 3，versionName 2.0.0，label 一个武侠梦，minSdk 24，targetSdk 36，native-code `arm64-v8a`，uses-permission 四项正确 |
| Manifest xmltree | `screenOrientation=0`、`resizeableActivity=true` |
| APK ZIP 内容 | 585 条目；`assets/project.binary` + assets；`lib/arm64-v8a/libgodot_android.so` 等；压缩后约 37.4 MB |
| 桌面同源回归 | v2.0 全部 1483 条断言：633 规则 + 84 扩展存档 + 328 周目/援手 + 222 LAN 协议 + 64 UI 冒烟（含 3 条 Android 返回键）+ 34 扩展 UI + 16 真实鼠标 + 38 双进程 LAN UI + 64 导出复跑，全部通过 |

## 7. 尚未验证 / 边界

- **未在 Android 真机或模拟器上安装启动**：本机 `adb devices` 为空，也未安装 Android 模拟器。触屏、系统返回键、实际帧率、Wi-Fi 发现/对战等需要一台 Android 7.0+ 的 arm64 真机按 §2 复验。
- iOS 未导出（Windows 上无 macOS/Xcode 工具链）。
- 未制作 AAB，未上架应用商店。
- 刘海/挖孔屏未使用 `DisplayServer.get_display_safe_area()` 做动态安全区；16:9 画布居中留黑可在多数机型上避开切口。
- Android 版与 Windows 版版本号一致 `2.0.0`；如日后更新，请递增 `version/code` 与 `version/name`（当前 `export_presets.cfg` 的 Android 预设里为 `version/code=3` / `version/name="2.0.0"`）。v2.0 的联机三骰、联机 loadout/丹药与等级限制随同源构建进入 APK，但未在真机复验。