param(
    [Parameter(Mandatory)]
    [string]$BuildDirectory,
    [string]$PreviousBuildManifest
)

$ErrorActionPreference = 'Stop'
$build = (Resolve-Path -LiteralPath $BuildDirectory).Path
$manifest = Get-Content -LiteralPath (Join-Path $build 'build_manifest.json') -Raw -Encoding utf8 | ConvertFrom-Json
$payload = Join-Path $build 'split.exe'
$game = Get-Item -LiteralPath (Join-Path $PSScriptRoot 'Game')
$target = (Resolve-Path -LiteralPath (Join-Path $game.Target 'split_Windows/split.exe')).Path
$backup = "$target.original-v1.009.bak"

if ((Get-FileHash -LiteralPath $payload).Hash -ne $manifest.patched_sha256) {
    throw 'Build executable does not match the manifest.'
}
if (Get-Process -Name split -ErrorAction SilentlyContinue | Where-Object Path -EQ $target) {
    throw 'Close the running Steam game before installing the patch.'
}
$installedHash = (Get-FileHash -LiteralPath $target).Hash
if ($installedHash -eq $manifest.patched_sha256) {
    if (!(Test-Path -LiteralPath $backup) -or (Get-FileHash -LiteralPath $backup).Hash -ne $manifest.original_sha256) {
        throw 'Installed patch matches, but the expected original backup is unavailable.'
    }
    Write-Output "Already installed and verified: $target"
    return
}
if ((Test-Path -LiteralPath $backup) -and (Get-FileHash -LiteralPath $backup).Hash -ne $manifest.original_sha256) {
    throw 'Existing original backup has a different hash.'
}
$replacementBackup = $backup
if ($installedHash -ne $manifest.original_sha256) {
    if (!$PreviousBuildManifest -or !(Test-Path -LiteralPath $backup -PathType Leaf)) {
        throw 'Upgrading requires the known previous build manifest and a verified original backup.'
    }
    $previous = Get-Content -LiteralPath $PreviousBuildManifest -Raw -Encoding utf8 | ConvertFrom-Json
    if ($previous.original_sha256 -ne $manifest.original_sha256 -or
        $previous.patched_sha256 -ne $installedHash) {
        throw 'Installed executable does not match the declared previous build.'
    }
    $replacementBackup = "$target.previous-$($installedHash.Substring(0, 12).ToLowerInvariant()).bak"
    if ((Test-Path -LiteralPath $replacementBackup) -and
        (Get-FileHash -LiteralPath $replacementBackup).Hash -ne $installedHash) {
        throw 'Existing previous-build backup has a different hash.'
    }
}

$temp = "$target.$([Guid]::NewGuid().ToString('N')).tmp"
try {
    [IO.File]::Copy($payload, $temp, $false)
    if ((Get-FileHash -LiteralPath $temp).Hash -ne $manifest.patched_sha256) {
        throw 'Staged executable does not match the verified build.'
    }
    [IO.File]::Replace($temp, $target, $replacementBackup)
    if ((Get-FileHash -LiteralPath $target).Hash -ne $manifest.patched_sha256 -or
        (Get-FileHash -LiteralPath $backup).Hash -ne $manifest.original_sha256 -or
        (Get-FileHash -LiteralPath $replacementBackup).Hash -ne $installedHash) {
        throw 'Installed executable or backup does not match the expected hash.'
    }
    Write-Output "Installed and verified: $target"
    Write-Output "Verified original backup: $backup"
} finally {
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp
    }
}
