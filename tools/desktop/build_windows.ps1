# pepsynth 桌面版 Windows 构建脚本（阶段一）。
# 用法：powershell -ExecutionPolicy Bypass -File tools\desktop\build_windows.ps1
# 产物：dist\pepsynth\pepsynth.exe（onedir）与 dist\pepsynth-<version>-windows.zip。
# 前提：本机 Python 3.10+；需要联网安装 pyinstaller / pywebview / rdkit。
# 注意：zip 文件名中的版本号需与 pyproject.toml 的 version 同步更新。

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")

$version = "0.2.11"

python -m pip install "pyinstaller>=6.0" "pywebview>=5.0" "rdkit>=2024.9" "peptacular>=5.0" "PyYAML>=6.0"

python -m PyInstaller --noconfirm --clean tools/desktop/pepsynth.spec

if (-not (Test-Path "dist\pepsynth\pepsynth.exe")) {
    Write-Error "构建失败：未找到 dist\pepsynth\pepsynth.exe"
}

Compress-Archive -Path "dist\pepsynth\*" -DestinationPath "dist\pepsynth-$version-windows.zip" -Force

Write-Host "构建完成："
Write-Host "  dist\pepsynth\pepsynth.exe"
Write-Host "  dist\pepsynth-$version-windows.zip"
Write-Host "未验证项：需在无 Python 的干净 Windows 上双击 pepsynth.exe 验证 WebView2 Runtime 与窗口。"
