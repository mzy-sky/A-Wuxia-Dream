@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "build\一个武侠梦.exe" (
  start "" "build\一个武侠梦.exe"
  exit /b 0
)
if defined GODOT (
  start "" "%GODOT%" --path "%~dp0"
  exit /b 0
)
where godot >nul 2>nul
if not errorlevel 1 (
  start "" godot --path "%~dp0"
  exit /b 0
)
echo 未找到 build\一个武侠梦.exe，也未找到 Godot 4.8。
echo 请安装 Godot 4.8 并加入 PATH，或把环境变量 GODOT 设为 Godot 可执行文件路径；
echo 也可直接用 Godot 4.8 打开 project.godot 后按 F5。
pause
exit /b 1
