param([Parameter(Mandatory)][ValidateSet('install','uninstall')][string]$Action)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

function Get-Sha256([string]$Path) {
    if (![IO.File]::Exists($Path)) { throw "找不到文件：$Path" }
    $file = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($file)).Replace('-', '') }
    finally {
        $file.Dispose()
        $sha.Dispose()
    }
}

$config = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$root = Split-Path -Parent $PSScriptRoot
$target = Join-Path $root 'split_Windows\split.exe'
$originalBackup = "$target.original-v1.009.bak"
$staged = "$target.$([Guid]::NewGuid().ToString('N')).tmp"
$displaced = "$staged.previous"
try {
    $current = Get-Sha256 $target
    if (Get-Process -Name split -ErrorAction SilentlyContinue | Where-Object Path -EQ $target) {
        throw '请退出游戏后再运行补丁。'
    }
    if ($Action -eq 'uninstall' -and $current -eq $config.original) {
        Write-Host '游戏当前为原版。'
        exit 0
    }
    if ($current -ne $config.original -and $current -ne $config.patched -and
        $current -notin $config.previous) {
        throw '此补丁适用于 Windows Steam v1.009。当前游戏文件的版本不匹配。'
    }
    if ([IO.File]::Exists($originalBackup) -and (Get-Sha256 $originalBackup) -ne $config.original) {
        throw '原版备份校验失败。'
    }
    if ($current -ne $config.original -and ![IO.File]::Exists($originalBackup)) {
        throw '缺少原版备份，请在 Steam 验证游戏文件完整性后重新安装汉化。'
    }
    if ($Action -eq 'install' -and $current -eq $config.patched) {
        Write-Host '已安装当前版本。'
        exit 0
    }
    if ($Action -eq 'install') {
        $diff = Join-Path $root '汉化文件\split.hdiff'
        $decoder = Join-Path $PSScriptRoot 'hpatchz.exe'
        if ((Get-Sha256 $diff) -ne $config.delta -or (Get-Sha256 $decoder) -ne $config.decoder) {
            throw '补丁载荷校验失败。'
        }
        $inputExe = if ($current -eq $config.original) { $target } else { $originalBackup }
        & $decoder $inputExe $diff $staged
        if ($LASTEXITCODE -ne 0) { throw '生成汉化文件失败。' }
        $expected = $config.patched
    } else {
        [IO.File]::Copy($originalBackup, $staged)
        $expected = $config.original
    }
    if ((Get-Sha256 $staged) -ne $expected -or (Get-Sha256 $target) -ne $current) {
        throw '替换前校验失败。'
    }
    $backup = if ($current -eq $config.original -and ![IO.File]::Exists($originalBackup)) {
        $originalBackup
    } else { $displaced }
    [IO.File]::Replace($staged, $target, $backup)
    if ((Get-Sha256 $target) -ne $expected) { throw '替换后校验失败。' }
    if ([IO.File]::Exists($displaced)) { [IO.File]::Delete($displaced) }
    if ($Action -eq 'install') { Write-Host '安装完成，请从 Steam 启动游戏。' }
    else { Write-Host '已恢复原版。' }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    if ([IO.File]::Exists($staged)) { [IO.File]::Delete($staged) }
}
