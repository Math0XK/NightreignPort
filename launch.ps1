# Checks the environment, backs up the saves, then launches the me3 profile.
#   .\launch.ps1 -CheckOnly        -> checks only, nothing is launched
#   .\launch.ps1 -Save test.co2    -> another save file (10 empty slots), the real characters stay apart
#   .\launch.ps1 -Solo             -> without Seamless Co-op, even if it is installed
param([switch]$CheckOnly, [switch]$Solo, [string]$Save, [string]$GameDir)
if (-not $GameDir) {      # look for the game in the Steam libraries
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    $libs = @($steam | Where-Object { $_ })
    $vdf = if ($steam) { Join-Path $steam 'steamapps\libraryfolders.vdf' }
    if ($vdf -and (Test-Path $vdf)) { $libs += [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"') | ForEach-Object { $_.Groups[1].Value -replace '\\\\', '\' } }
    $GameDir = $libs | ForEach-Object { "$_\steamapps\common\ELDEN RING\Game" } | Where-Object { Test-Path "$_\eldenring.exe" } | Select-Object -First 1
    if (-not $GameDir) { $GameDir = 'game-not-found' }
}
$root = $PSScriptRoot
# Without Seamless Co-op the mod is played solo, in a save file of its own: the ordinary save (ER0000.sl2) is never opened by the modded game.
if (-not (Test-Path (Join-Path $root 'natives\SeamlessCoop'))) { $Solo = $true }
$profilePath = Join-Path $root $(if ($Solo) { 'NightreignPort-solo.me3' } else { 'NightreignPort.me3' })
if ($Solo -and -not $Save) { $Save = 'NightreignPort.sl2' }
$script:errors = 0
function Write-Check($ok, $label, $fix) {
    if ($ok) { Write-Host "[OK]     $label" -ForegroundColor Green }
    else { Write-Host "[FAILED] $label" -ForegroundColor Red; Write-Host "         -> $fix"; $script:errors++ }
}
function Write-Warn($label) { Write-Host "[WARNING] $label" -ForegroundColor Yellow }

# --- me3
$me3 = (Get-Command me3 -ErrorAction SilentlyContinue).Source
if (-not $me3) {
    $dirs = "$env:LOCALAPPDATA\Programs\garyttierney\me3", "$env:LOCALAPPDATA\garyttierney\me3" | Where-Object { Test-Path $_ }
    if ($dirs) { $me3 = Get-ChildItem $dirs -Recurse -Filter me3.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName }
}
Write-Check ([bool]$me3) 'me3 is installed' 'Install me3_installer.exe from github.com/garyttierney/me3/releases'

# --- profile: active lines only (no comments)
$lines = @(Get-Content $profilePath | Where-Object { $_ -notmatch '^\s*#' })
$online = @($lines | Where-Object { $_ -match '^\s*start_online\s*=' })
Write-Check ($online.Count -eq 1 -and $online[0] -match '=\s*false\s*$') 'Profile: start_online = false' 'Put start_online = false back in the .me3 file'

# --- Seamless
$dll = Join-Path $root 'natives\SeamlessCoop\ersc.dll'
$ini = Join-Path $root 'natives\SeamlessCoop\ersc_settings.ini'
if ($Solo) {
    Write-Check ([bool]($lines -match '^\s*savefile\s*=\s*"(?!ER0000).+"')) 'Profile: save file of its own' 'Put savefile = "NightreignPort.sl2" back in NightreignPort-solo.me3'
    Write-Host '[INFO]   Solo, without Seamless Co-op. To play together, copy its SeamlessCoop folder into natives'
}
else {
    Write-Check ([bool]($lines -match '^\s*load_early\s*=\s*true\s*$')) 'Profile: load_early = true' 'Put load_early = true back under ersc.dll'
    Write-Check ((Test-Path $dll) -and (Test-Path $ini)) 'Seamless Co-op found in natives' 'Copy the SeamlessCoop folder from the game folder into natives'
    $gameDll = Join-Path $GameDir 'SeamlessCoop\ersc.dll'
    if ((Test-Path $dll) -and (Test-Path $gameDll) -and (Get-FileHash $dll).Hash -ne (Get-FileHash $gameDll).Hash) {
        Write-Warn 'ersc.dll differs from the one in the game folder: Seamless was updated in one place only'
    }
    if (Test-Path $ini) {
        $pw = Select-String -Path $ini -Pattern '^\s*cooppassword\s*=\s*\S+' -Quiet
        Write-Check ([bool]$pw) 'Co-op password is set' 'Fill in cooppassword in ersc_settings.ini'
    }
}

# --- game and EAC
Write-Check (Test-Path (Join-Path $GameDir 'eldenring.exe')) 'eldenring.exe found' 'Give the right folder with -GameDir'
$running = Get-Process eldenring, nightreign, start_protected_game, EasyAntiCheat* -ErrorAction SilentlyContinue
Write-Check (-not $running) 'No game or EAC running' "Close: $(($running.Name | Select-Object -Unique) -join ', ')"
if (Test-Path (Join-Path $GameDir 'dinput8.dll')) { Write-Warn 'dinput8.dll in the game folder: another mod loader is active' }
$loose = 'parts', 'chr', 'sfx', 'material' | Where-Object { Test-Path (Join-Path $GameDir $_) }
if ($loose) { Write-Warn "Unpacked folders in the game folder: $($loose -join ', ')" }
if (-not (Test-Path (Join-Path $root 'mod\regulation.bin'))) { Write-Host '[INFO]   No regulation.bin in mod: run 1-install.bat first' }

# --- versions: a new version of the mod, or a game that Steam updated
# The list of versions is read from the mod's GitHub page. Nothing is sent, and without an answer within 3 seconds the launch goes on.
$settings = Join-Path $root 'natives\Nightfarer\nightfarer.ini'
$page = 'https://github.com/Math0XK/NightreignPort/releases'
$new = $null
$cargo = Join-Path $root 'native\Cargo.toml'
$own = if (Test-Path $cargo) { Select-String -Path $cargo -Pattern '^version = "(\d+\.\d+\.\d+)"' | Select-Object -First 1 | ForEach-Object { [version]$_.Matches[0].Groups[1].Value } }
$quiet = (Test-Path $settings) -and (Select-String -Path $settings -Pattern '^\s*check_updates\s*=\s*no\b' -Quiet)
if ($own -and -not $quiet) {
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $list = Invoke-RestMethod 'https://api.github.com/repos/Math0XK/NightreignPort/releases?per_page=20' -TimeoutSec 3 -UserAgent 'NightreignPort' -ErrorAction Stop
        $last = $list | Where-Object { $_.tag_name -match '^v\d+\.\d+\.\d+$' } | ForEach-Object { [version]$_.tag_name.Substring(1) } | Sort-Object | Select-Object -Last 1
        if (-not $last) { throw 'no version in the answer' }
        if ($last -gt $own) {
            $new = $last; $page += "/tag/v$new"
            $kind = if (($list | Where-Object { $_.tag_name -eq "v$new" }).prerelease) { ' (pre-release, still being tested)' }
            Write-Warn "Nightreign Port $new$kind is out (you have $own): $page"
        }
        else { Write-Host "[OK]     Nightreign Port $own is up to date" -ForegroundColor Green }
    }
    catch { Write-Host "[INFO]   Nightreign Port $own. New versions could not be checked" }
}
$seal = Join-Path $root 'docs\fingerprints.json'
$exe = Join-Path $GameDir 'eldenring.exe'
$changed = $false
if ((Test-Path $seal) -and (Test-Path $exe)) {
    $made = [version](Get-Content $seal -Raw | ConvertFrom-Json).versions.er
    $v = (Get-Item $exe).VersionInfo
    $game = [version]"$($v.FileMajorPart).$($v.FileMinorPart).$($v.FileBuildPart).$($v.FilePrivatePart)"
    $changed = $game -ne $made
    if ($game -gt $made) {
        Write-Warn "Elden Ring was updated to $game, but this mod is made for ${made}: it may crash or not start"
        Write-Host "         -> $(if ($new) { "Get version $new of the mod: $page" } else { "Wait for a new version of the mod: $page" })"
    }
    elseif ($changed) { Write-Warn "Elden Ring is at version $game, but this mod is made for ${made}: update the game in Steam" }
}

if ($script:errors) { Write-Host "`n$($script:errors) problem(s): launch cancelled." -ForegroundColor Red; exit 1 }
if ($CheckOnly) { Write-Host "`n$(if ($changed) { 'The versions do not match: see the warning above.' } else { 'Everything is ready.' })"; exit 0 }
if ($new) {      # without an answer, the game starts after 10 seconds
    choice.exe /C YN /T 10 /D N /M "`nOpen the download page instead of starting the game"
    if ($LASTEXITCODE -eq 1) { Start-Process $page; exit 0 }
}
if ($changed) {
    choice.exe /C YN /M "`nStart the game anyway"
    if ($LASTEXITCODE -ne 1) { Write-Host 'Launch cancelled.'; exit 1 }
}

# --- back up the saves, then launch
$saves = Join-Path $env:APPDATA 'EldenRing'
if (Test-Path $saves) {
    $dest = Join-Path $root ('_backup\' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'))
    try { Copy-Item $saves $dest -Recurse -ErrorAction Stop }
    catch { Write-Host "Backup failed, launch cancelled: $_" -ForegroundColor Red; exit 1 }
    Write-Host "Saves copied to $dest"
}
# --no-boot-boost: with me3 0.14.0 and Elden Ring 1.17.2, me3's archive cache
# crashes the game at startup, even without any mod. The price: a slower start.
if ($Save -eq 'ER0000.sl2') { Write-Host 'ER0000.sl2 is the save of the unmodified game: choose another name.' -ForegroundColor Red; exit 1 }
# Nightreign's title screen (music and smoke) is a small package of its own, added only if nightfarer.ini asks for it.
# When two packages hold the same file, me3 keeps the last one: this one must come after mod, hence a copy of the profile.
$title = Join-Path $root 'mod\title_music'
if ((Test-Path $settings) -and (Select-String -Path $settings -Pattern '^\s*nightreign_title_music\s*=\s*yes\b' -Quiet)) {
    if (Test-Path $title) {
        $text = [IO.File]::ReadAllText($profilePath); $at = $text.IndexOf("[[natives]]")
        $profilePath = Join-Path $root '_title.me3'
        [IO.File]::WriteAllText($profilePath, $text.Insert($at, "[[packages]]`nid = `"nightfarer-title`"`npath = 'mod/title_music'`n`n"))
    }
    else { Write-Warn 'nightreign_title_music: run 1-install.bat again to get the title screen' }
}
# The mod starts its log afresh each time: keep the one of the session before, for 3-report.bat.
$log = Join-Path $root 'natives\Nightfarer\nightfarer.log'
if (Test-Path $log) { Copy-Item $log ($log -replace '\.log$', '-previous.log') -Force -ErrorAction SilentlyContinue }
$options = @()
if ($Save) { $options += '--savefile', $Save, '--savefile-exts', [IO.Path]::GetExtension($Save).TrimStart('.') }
& $me3 launch -p $profilePath --no-boot-boost @options
exit $LASTEXITCODE
