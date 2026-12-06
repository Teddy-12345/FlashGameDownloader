# 使用已有依赖启动固定窗口，不安装依赖或打包。
$ErrorActionPreference='Stop'
$toolRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Push-Location $toolRoot
try {
    Get-Command node.exe,npm.cmd,cargo.exe -ErrorAction Stop | Out-Null
    if (!(Test-Path -LiteralPath '.venv/Scripts/python.exe')) { throw '缺少既有 Python 环境 .venv' }
    if (!(Test-Path -LiteralPath 'node_modules/.bin/tauri.cmd') -and !(Test-Path -LiteralPath '../node_modules/.bin/tauri.cmd')) { throw '缺少前端依赖，请恢复项目依赖。' }
    if (!$env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR=[IO.Path]::GetFullPath((Join-Path $toolRoot '../src-tauri/target')) }
    $env:CARGO_NET_OFFLINE='true'
    & npm.cmd run tauri -- dev
    if ($LASTEXITCODE -ne 0) { throw "启动失败，退出码 $LASTEXITCODE" }
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }
finally { Pop-Location }


