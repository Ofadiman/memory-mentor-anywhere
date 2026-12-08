<#
.SYNOPSIS
Installs, checks or removes the "unlearn anywhere" patch for Heroes of Might and Magic V: Tribes of the East
(GOG Polish edition, patch 3.1) and for the base game (GOG Polish edition, without expansions).

.DESCRIPTION
Downloads the patch descriptions (exe-patches/unlearn_anywhere.json for Tribes of the East,
exe-patches/unlearn_anywhere_base.json for the base game) from the repository and applies the one that
matches each game it finds to bin\H5_Game.exe. The first run saves the untouched program as
bin\H5_Game.exe.orig; that copy is never overwritten. The patched program is always built from that backup,
and its SHA-256 is checked before it's written. For the base game it also writes a small mod archive with the
dialog texts, UserMODs\memory-mentor-anywhere-base.h5u.

Without -GamePath it looks for both games through their GOG registry entries, falling back to the default
GOG Galaxy folders, and handles every one it finds.

Run it straight from GitHub:
    Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/memory-mentor-anywhere/main/install.ps1 | Invoke-Expression

With options:
    & ([scriptblock]::Create((Invoke-RestMethod -Uri https://raw.githubusercontent.com/Ofadiman/memory-mentor-anywhere/main/install.ps1))) -Action Uninstall

.PARAMETER Action
Install (default), Uninstall or Status.

.PARAMETER Game
All (default): every supported game found. TotE: only Tribes of the East. Base: only the base game.

.PARAMETER GamePath
A game folder, the one that contains bin\H5_Game.exe. Which game it is comes from the program's checksum.

.PARAMETER PatchFile
Local copies of the patch descriptions to use instead of downloading them.
#>
param(
    [ValidateSet('Install', 'Uninstall', 'Status')]
    [string]$Action = 'Install',
    [ValidateSet('All', 'TotE', 'Base')]
    [string]$Game = 'All',
    [string]$GamePath,
    [string[]]$PatchFile,
    [string]$PatchBaseUrl = 'https://raw.githubusercontent.com/Ofadiman/memory-mentor-anywhere/main/exe-patches'
)

$ErrorActionPreference = 'Stop'

$Games = @(
    @{ Key = 'TotE'; Name = 'Tribes of the East'; GogId = '1207661193'; Patch = 'unlearn_anywhere.json'
       Folder = 'C:\Program Files (x86)\GOG Galaxy\Games\Heroes of Might and Magic V - Tribes of the East' },
    @{ Key = 'Base'; Name = 'Base game'; GogId = '1207661143'; Patch = 'unlearn_anywhere_base.json'
       Folder = 'C:\Program Files (x86)\GOG Galaxy\Games\Heroes of Might and Magic V' }
)

function Fail([string]$Message) {
    Write-Host $Message -ForegroundColor Red
    throw $Message
}

function Find-Folder($Entry) {
    foreach ($key in "HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games\$($Entry.GogId)", "HKLM:\SOFTWARE\GOG.com\Games\$($Entry.GogId)") {
        $item = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if ($item -and $item.path) { return $item.path }
    }
    return $Entry.Folder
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

function Get-Patches {
    if ($PatchFile) { return @($PatchFile | ForEach-Object { Get-Content -Raw -Path $_ | ConvertFrom-Json }) }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    return @($Games | Where-Object { $Game -eq 'All' -or $Game -eq $_.Key } |
        ForEach-Object { Invoke-RestMethod -Uri "$PatchBaseUrl/$($_.Patch)" })
}

function Write-File([string]$Path, [byte[]]$Bytes) {
    try { [System.IO.File]::WriteAllBytes($Path, $Bytes) }
    catch [System.UnauthorizedAccessException] {
        Fail "Windows refused to write $Path. Run PowerShell as administrator and try again."
    }
    catch [System.IO.IOException] {
        Fail "Can't write $Path. Close the game and try again."
    }
}

# The patch whose original or patched program this is, judged by the program and its backup.
function Find-Patch([string]$Exe, $Patches) {
    $orig = "$Exe.orig"
    $hashes = @(Get-Sha256 ([System.IO.File]::ReadAllBytes($Exe)))
    if (Test-Path -LiteralPath $orig) { $hashes += Get-Sha256 ([System.IO.File]::ReadAllBytes($orig)) }
    foreach ($patch in $Patches) {
        if ($hashes -contains $patch.original_sha256 -or $hashes -contains $patch.patched_sha256) { return $patch }
    }
    return $null
}

function Write-Mod([string]$Folder, $Mod) {
    Add-Type -AssemblyName System.IO.Compression
    $path = Join-Path $Folder $Mod.path
    $dir = Split-Path -Parent $path
    try { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    catch { Fail "Can't create $dir. Run PowerShell as administrator and try again." }
    try { $stream = [System.IO.File]::Open($path, [System.IO.FileMode]::Create) }
    catch { Fail "Windows refused to write $path. Run PowerShell as administrator and try again." }
    try {
        # Entries get the current time, so they win over the same paths in the game's own archives.
        $zip = New-Object System.IO.Compression.ZipArchive($stream, [System.IO.Compression.ZipArchiveMode]::Create)
        foreach ($file in $Mod.files) {
            $bytes = ConvertFrom-Hex $file.hex
            $entry = $zip.CreateEntry($file.name, [System.IO.Compression.CompressionLevel]::Optimal)
            $out = $entry.Open()
            $out.Write($bytes, 0, $bytes.Length)
            $out.Dispose()
        }
        $zip.Dispose()
    }
    finally { $stream.Dispose() }
    Write-Host "Wrote $path (dialog texts)."
}

function Invoke-Action([string]$Folder, $Patch, [string]$Name) {
    $exe = Join-Path $Folder 'bin\H5_Game.exe'
    $orig = "$exe.orig"
    $modPath = if ($Patch.mod) { Join-Path $Folder $Patch.mod.path } else { $null }
    Write-Host "${Name}: $Folder"

    if ($Action -eq 'Status') {
        $hash = Get-Sha256 ([System.IO.File]::ReadAllBytes($exe))
        $state = if ($hash -eq $Patch.original_sha256) { 'original' }
                 elseif ($hash -eq $Patch.patched_sha256) { 'patched (current version)' }
                 else { 'modified (unknown or older patch version)' }
        Write-Host "  H5_Game.exe: $state"
        Write-Host ("  Backup H5_Game.exe.orig: " + $(if (Test-Path -LiteralPath $orig) { 'present' } else { 'missing' }))
        if ($modPath) { Write-Host ("  Mod archive: " + $(if (Test-Path -LiteralPath $modPath) { 'present' } else { 'missing' })) }
        return
    }

    if ($Action -eq 'Uninstall') {
        if (-not (Test-Path -LiteralPath $orig)) {
            Write-Host "  No backup H5_Game.exe.orig, so the patch was never installed here; nothing to do."
            return
        }
        Write-File $exe ([System.IO.File]::ReadAllBytes($orig))
        Write-Host "Restored the original H5_Game.exe from H5_Game.exe.orig." -ForegroundColor Green
        if ($modPath -and (Test-Path -LiteralPath $modPath)) {
            Remove-Item -LiteralPath $modPath
            Write-Host "Removed $modPath."
        }
        return
    }

    # Install
    if (-not (Test-Path -LiteralPath $orig)) {
        $current = [System.IO.File]::ReadAllBytes($exe)
        if ((Get-Sha256 $current) -ne $Patch.original_sha256) {
            Fail 'H5_Game.exe is not the GOG Polish build this patch is made for, and there is no backup. Nothing was changed.'
        }
        try { Copy-Item -LiteralPath $exe -Destination $orig }
        catch { Fail "Can't create $orig. Run PowerShell as administrator and try again." }
        Write-Host 'Saved the original program as H5_Game.exe.orig.'
    }

    $original = [System.IO.File]::ReadAllBytes($orig)
    if ((Get-Sha256 $original) -ne $Patch.original_sha256 -or $original.Length -ne $Patch.original_size) {
        Fail 'H5_Game.exe.orig is not the GOG Polish build this patch is made for. Nothing was changed.'
    }

    # The base game's patch drops the program's signature (the certificate table at the end) first.
    $keep = if ($Patch.truncate_at) { [int]$Patch.truncate_at } else { $original.Length }
    $append = ConvertFrom-Hex $Patch.append.hex
    $result = New-Object byte[] ($keep + $append.Length + $Patch.append.pad_count)
    [Array]::Copy($original, $result, $keep)
    foreach ($edit in $Patch.edits) {
        $old = ConvertFrom-Hex $edit.old
        $new = ConvertFrom-Hex $edit.new
        for ($i = 0; $i -lt $old.Length; $i++) {
            if ($result[$edit.offset + $i] -ne $old[$i]) { Fail ("Unexpected bytes at offset 0x{0:x}. Nothing was changed." -f $edit.offset) }
        }
        [Array]::Copy($new, 0, $result, $edit.offset, $new.Length)
    }
    [Array]::Copy($append, 0, $result, $keep, $append.Length)
    $pad = [Convert]::ToByte($Patch.append.pad_byte, 16)
    for ($i = $keep + $append.Length; $i -lt $result.Length; $i++) { $result[$i] = $pad }

    if ((Get-Sha256 $result) -ne $Patch.patched_sha256) { Fail 'The patched program has the wrong checksum. Nothing was changed.' }

    Write-File $exe $result
    if ($Patch.mod) { Write-Mod $Folder $Patch.mod }
    Write-Host "Installed the unlearn-anywhere patch ($Name)." -ForegroundColor Green
    Write-Host 'To undo it later, run this script with -Action Uninstall, or copy H5_Game.exe.orig back over H5_Game.exe.'
}

$patches = Get-Patches

$targets = @()
if ($GamePath) {
    $targets += @{ Folder = $GamePath; Name = $null }
} else {
    foreach ($entry in $Games | Where-Object { $Game -eq 'All' -or $Game -eq $_.Key }) {
        $folder = Find-Folder $entry
        if (Test-Path -LiteralPath (Join-Path $folder 'bin\H5_Game.exe')) { $targets += @{ Folder = $folder; Name = $entry.Name } }
    }
}
if (-not $targets) { Fail "Can't find the game. Pass the folder that contains bin\H5_Game.exe with -GamePath." }

if ($Action -ne 'Status' -and (Get-Process -Name H5_Game -ErrorAction SilentlyContinue)) {
    Fail 'The game is running. Close it and try again.'
}

$failed = 0
foreach ($target in $targets) {
    $exe = Join-Path $target.Folder 'bin\H5_Game.exe'
    try {
        if (-not (Test-Path -LiteralPath $exe)) { Fail "Can't find $exe." }
        $patch = Find-Patch $exe $patches
        if (-not $patch) {
            Fail "$exe is not a GOG Polish build this patch is made for (Tribes of the East 3.1 or the base game). Nothing was changed."
        }
        $name = if ($target.Name) { $target.Name } else { ($Games | Where-Object { $_.Patch -eq "$($patch.name).json" }).Name }
        Invoke-Action $target.Folder $patch $name
    }
    catch { $failed++ }
}
if ($failed) { throw "$failed of $($targets.Count) game folders failed; see the messages above." }
