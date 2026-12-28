# Shared by launch.ps1 and tools\setup: where things are on this computer. Reads only; nothing is changed or sent.
$ModRoot = Split-Path $PSScriptRoot -Parent
$ChoicesFile = Join-Path $ModRoot '_settings.json'      # this computer's own choices, never published

function Get-Choices {
    $c = [ordered]@{ er = ''; nr = ''; updates = $false; language = '' }
    if (Test-Path -LiteralPath $ChoicesFile) {
        try { $read = [IO.File]::ReadAllText($ChoicesFile) | ConvertFrom-Json; foreach ($k in @($c.Keys)) { if ($null -ne $read.$k) { $c[$k] = $read.$k } } } catch { }
    }
    $c
}
function Save-Choices($c) { [IO.File]::WriteAllText($ChoicesFile, ($c | ConvertTo-Json)) }

function Get-SteamLibraries {
    $places = @()
    foreach ($k in @('HKCU:\Software\Valve\Steam', 'SteamPath'), @('HKLM:\SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath')) {
        $p = (Get-ItemProperty $k[0] -ErrorAction SilentlyContinue).($k[1]); if ($p) { $places += $p }
    }
    foreach ($p in @($places)) {
        $vdf = Join-Path $p 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf) { $places += [regex]::Matches((Get-Content -LiteralPath $vdf -Raw), '"path"\s+"([^"]+)"') | ForEach-Object { $_.Groups[1].Value -replace '\\\\', '\' } }
    }
    $places
}

$Games = @{ er = @{ folder = 'ELDEN RING'; exe = 'eldenring.exe' }; nr = @{ folder = 'ELDEN RING NIGHTREIGN'; exe = 'nightreign.exe' } }
# The folder that holds the game's executable, from the folder a player may point at: the game's own, or its Game folder.
function Resolve-Game($game, $folder) {
    if (-not $folder) { return }
    foreach ($p in $folder, "$folder\Game") { if (Test-Path -LiteralPath "$p\$($Games[$game].exe)") { return $p.TrimEnd('\') } }
}
# Steam's libraries first. The folder chosen by hand is only for a game that is not in them.
function Find-Game($game, $chosen) {
    foreach ($p in Get-SteamLibraries) { $f = Resolve-Game $game "$p\steamapps\common\$($Games[$game].folder)"; if ($f) { return @{ path = $f; steam = $true } } }
    $f = Resolve-Game $game $chosen; if ($f) { return @{ path = $f; steam = $false } }
}
function Get-ExeVersion($path) {
    $v = (Get-Item -LiteralPath $path).VersionInfo
    [version]"$($v.FileMajorPart).$($v.FileMinorPart).$($v.FileBuildPart).$($v.FilePrivatePart)"
}

function Find-Me3 {
    $me3 = (Get-Command me3 -ErrorAction SilentlyContinue).Source
    if (-not $me3) {
        $dirs = "$env:LOCALAPPDATA\Programs\garyttierney\me3", "$env:LOCALAPPDATA\garyttierney\me3" | Where-Object { Test-Path $_ }
        if ($dirs) { $me3 = Get-ChildItem $dirs -Recurse -Filter me3.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName }
    }
    $me3
}
function Get-ModVersion {
    $m = Select-String -Path (Join-Path $ModRoot 'native\Cargo.toml') -Pattern '^version = "(.+?)"' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m) { $m.Matches[0].Groups[1].Value } else { '0.0.0' }
}
