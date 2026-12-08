<#
.SYNOPSIS
Installs, checks or removes the "unlearn anywhere" patch for Heroes of Might and Magic V: Tribes of the East
(GOG Polish edition, patch 3.1).

.DESCRIPTION
Downloads the patch description (exe-patches/unlearn_anywhere.json) from the repository and applies it to
bin\H5_Game.exe. The first run saves the untouched program as bin\H5_Game.exe.orig; that copy is never
overwritten. The patched program is always built from that backup, and its SHA-256 is checked before it's
written.

Run it straight from GitHub:
    Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/install.ps1 | Invoke-Expression

With options:
    & ([scriptblock]::Create((Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/install.ps1))) -Action Uninstall

.PARAMETER Action
Install (default), Uninstall or Status.

.PARAMETER GamePath
The game's folder, the one that contains bin\H5_Game.exe. By default it's read from the GOG registry entry,
falling back to the default GOG Galaxy folder.

.PARAMETER PatchFile
A local copy of unlearn_anywhere.json to use instead of downloading it.
#>
param(
    [ValidateSet('Install', 'Uninstall', 'Status')]
    [string]$Action = 'Install',
    [string]$GamePath,
    [string]$PatchFile,
    [string]$PatchUrl = 'https://raw.githubusercontent.com/Ofadiman/heroes-of-might-and-magic-5/main/exe-patches/unlearn_anywhere.json'
)

$ErrorActionPreference = 'Stop'
$GogGameId = '1207661193'

function Fail([string]$Message) {
    Write-Host $Message -ForegroundColor Red
    throw $Message
}

function Find-Game {
    if ($GamePath) { return $GamePath }
    foreach ($key in "HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games\$GogGameId", "HKLM:\SOFTWARE\GOG.com\Games\$GogGameId") {
        $entry = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($entry -and $entry.path) { return $entry.path }
    }
    return 'C:\Program Files (x86)\GOG Galaxy\Games\Heroes of Might and Magic V - Tribes of the East'
}

function Get-Sha256([byte[]]$Bytes) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([System.BitConverter]::ToString($sha.ComputeHash($Bytes)) -replace '-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function ConvertFrom-Hex([string]$Hex) {
    $bytes = New-Object byte[] ($Hex.Length / 2)
    for ($i = 0; $i -lt $bytes.Length; $i++) { $bytes[$i] = [Convert]::ToByte($Hex.Substring($i * 2, 2), 16) }
    return , $bytes
}

function Get-Patch {
    if ($PatchFile) { return Get-Content -Raw -Path $PatchFile | ConvertFrom-Json }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    return Invoke-RestMethod -Uri $PatchUrl
}

function Write-Program([string]$Path, [byte[]]$Bytes) {
    try { [System.IO.File]::WriteAllBytes($Path, $Bytes) }
    catch [System.UnauthorizedAccessException] {
        Fail "Windows refused to write $Path. Run PowerShell as administrator and try again."
    }
    catch [System.IO.IOException] {
        Fail "Can't write $Path. Close the game and try again."
    }
}

$game = Find-Game
$exe = Join-Path $game 'bin\H5_Game.exe'
$orig = "$exe.orig"
if (-not (Test-Path -LiteralPath $exe)) { Fail "Can't find $exe. Pass the game folder with -GamePath." }

$patch = Get-Patch

if ($Action -eq 'Status') {
    $hash = Get-Sha256 ([System.IO.File]::ReadAllBytes($exe))
    $state = if ($hash -eq $patch.original_sha256) { 'original' }
             elseif ($hash -eq $patch.patched_sha256) { 'patched (current version)' }
             else { 'modified (unknown or older patch version)' }
    Write-Host "H5_Game.exe: $state"
    Write-Host ("Backup H5_Game.exe.orig: " + $(if (Test-Path -LiteralPath $orig) { 'present' } else { 'missing' }))
    return
}

if (Get-Process -Name H5_Game -ErrorAction SilentlyContinue) { Fail 'The game is running. Close it and try again.' }

if ($Action -eq 'Uninstall') {
    if (-not (Test-Path -LiteralPath $orig)) { Fail "No backup at $orig; nothing to restore." }
    Write-Program $exe ([System.IO.File]::ReadAllBytes($orig))
    Write-Host "Restored the original H5_Game.exe from H5_Game.exe.orig." -ForegroundColor Green
    return
}

# Install
if (-not (Test-Path -LiteralPath $orig)) {
    $current = [System.IO.File]::ReadAllBytes($exe)
    if ((Get-Sha256 $current) -ne $patch.original_sha256) {
        Fail 'H5_Game.exe is not the GOG Polish 3.1 build this patch is made for, and there is no backup. Nothing was changed.'
    }
    try { Copy-Item -LiteralPath $exe -Destination $orig }
    catch { Fail "Can't create $orig. Run PowerShell as administrator and try again." }
    Write-Host 'Saved the original program as H5_Game.exe.orig.'
}

$original = [System.IO.File]::ReadAllBytes($orig)
if ((Get-Sha256 $original) -ne $patch.original_sha256 -or $original.Length -ne $patch.original_size) {
    Fail 'H5_Game.exe.orig is not the GOG Polish 3.1 build this patch is made for. Nothing was changed.'
}

$append = ConvertFrom-Hex $patch.append.hex
$result = New-Object byte[] ($original.Length + $append.Length + $patch.append.pad_count)
[Array]::Copy($original, $result, $original.Length)
foreach ($edit in $patch.edits) {
    $old = ConvertFrom-Hex $edit.old
    $new = ConvertFrom-Hex $edit.new
    for ($i = 0; $i -lt $old.Length; $i++) {
        if ($result[$edit.offset + $i] -ne $old[$i]) { Fail ("Unexpected bytes at offset 0x{0:x}. Nothing was changed." -f $edit.offset) }
    }
    [Array]::Copy($new, 0, $result, $edit.offset, $new.Length)
}
[Array]::Copy($append, 0, $result, $original.Length, $append.Length)
$pad = [Convert]::ToByte($patch.append.pad_byte, 16)
for ($i = $original.Length + $append.Length; $i -lt $result.Length; $i++) { $result[$i] = $pad }

if ((Get-Sha256 $result) -ne $patch.patched_sha256) { Fail 'The patched program has the wrong checksum. Nothing was changed.' }

Write-Program $exe $result
Write-Host 'Installed the unlearn-anywhere patch.' -ForegroundColor Green
Write-Host 'To undo it later, run this script with -Action Uninstall, or copy H5_Game.exe.orig back over H5_Game.exe.'
