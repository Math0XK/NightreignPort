# Checks the environment, backs up the saves, then launches the me3 profile.
#   .\launch.ps1 -CheckOnly        -> checks only, nothing is launched
#   .\launch.ps1 -Save test.co2    -> another save file (10 empty slots), the real characters stay apart
#   .\launch.ps1 -Solo             -> without Seamless Co-op, even if it is installed
param([switch]$CheckOnly, [switch]$Solo, [string]$Save, [string]$GameDir)
. (Join-Path $PSScriptRoot 'tools\common.ps1')
$choices = Get-Choices
$byHand = [bool]$GameDir      # a game Steam's libraries do not list: me3 must be told where it is
if (-not $GameDir) {          # Steam's libraries first, else the folder chosen in the window
    $found = Find-Game 'er' $choices.er
    if ($found) { $GameDir = $found.path; $byHand = -not $found.steam } else { $GameDir = 'game-not-found' }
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
$me3 = Find-Me3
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
Write-Check (Test-Path (Join-Path $GameDir 'eldenring.exe')) 'eldenring.exe found' 'Open NightreignPort.bat to choose its folder, or give it with -GameDir'
$running = Get-Process eldenring, nightreign, start_protected_game, EasyAntiCheat* -ErrorAction SilentlyContinue
Write-Check (-not $running) 'No game or EAC running' "Close: $(($running.Name | Select-Object -Unique) -join ', ')"
if (Test-Path (Join-Path $GameDir 'dinput8.dll')) { Write-Warn 'dinput8.dll in the game folder: another mod loader is active' }
$loose = 'parts', 'chr', 'sfx', 'material' | Where-Object { Test-Path (Join-Path $GameDir $_) }
if ($loose) { Write-Warn "Unpacked folders in the game folder: $($loose -join ', ')" }
if (-not (Test-Path (Join-Path $root 'mod\regulation.bin'))) { Write-Host '[INFO]   No regulation.bin in mod: open NightreignPort.bat and build the mod first' }

# --- versions: a game that Steam updated
$settings = Join-Path $root 'natives\Nightfarer\nightfarer.ini'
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
        Write-Host "         -> Wait for a new version of the mod: https://github.com/Math0XK/NightreignPort/releases"
    }
    elseif ($changed) { Write-Warn "Elden Ring is at version $game, but this mod is made for ${made}: update the game in Steam" }
}

# --- a newer version of the mod: only if the player turned this on in the window
$search = Join-Path $root 'tools\setup\updates.ps1'
if ($choices.updates -and (Test-Path $search)) {
    $new = & $search -Seconds 4 | ConvertFrom-Json
    if ($new.state -eq 'newer') { Write-Warn "Version $($new.latest) of the mod is out (you have $($new.current)). In co-op, everyone updates together"; Write-Host "         -> $($new.url)" }
    elseif ($new.state -eq 'offline') { Write-Host '[INFO]   Could not look for a new version of the mod' }
}

if ($script:errors) { Write-Host "`n$($script:errors) problem(s): launch cancelled." -ForegroundColor Red; exit 1 }
if ($CheckOnly) { Write-Host "`n$(if ($changed) { 'The versions do not match: see the warning above.' } else { 'Everything is ready.' })"; exit 0 }
if ($changed) {
    choice.exe /C YN /M "`nStart the game anyway"
    if ($LASTEXITCODE -ne 1) { Write-Host 'Launch cancelled.'; exit 1 }
}

# --- back up the saves, if they have changed since the last copy, then launch
$saves = Join-Path $env:APPDATA 'EldenRing'
$backup = Join-Path $root '_backup'
function Get-Copies { @(Get-ChildItem -LiteralPath $backup -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^\d{4}(-\d\d){2}_\d\d(-\d\d){2}$' } | Sort-Object Name -Descending) }
function Get-State($folder) {      # name, size and date of each file, except the graphics settings: the game writes them again every time
    $at = (Get-Item -LiteralPath $folder).FullName.Length
    (Get-ChildItem -LiteralPath $folder -Recurse -File -ErrorAction Stop | Where-Object { $_.Extension -ne '.xml' } |
        ForEach-Object { '{0}|{1}|{2}' -f $_.FullName.Substring($at), $_.Length, $_.LastWriteTimeUtc.Ticks } | Sort-Object) -join "`n"
}
if (Test-Path -LiteralPath $saves) {
    try {
        $last = Get-Copies | Select-Object -First 1
        if ($last -and (Get-State $last.FullName) -ceq (Get-State $saves)) { Write-Host "Saves unchanged since the copy of $($last.Name)" }
        else {
            # under another name until it is whole: a copy cut short is never taken for a good one
            $dest = Join-Path $backup (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'); $part = Join-Path $backup 'unfinished'
            if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Recurse -Force -ErrorAction Stop }
            New-Item -ItemType Directory -Path $backup -Force -ErrorAction Stop | Out-Null
            Copy-Item -LiteralPath $saves -Destination $part -Recurse -ErrorAction Stop
            Rename-Item -LiteralPath $part -NewName (Split-Path $dest -Leaf) -ErrorAction Stop
            Write-Host "Saves copied to $dest"
        }
    }
    catch { Write-Host "Backup failed, launch cancelled: $_" -ForegroundColor Red; exit 1 }
    # each copy can weigh 250 MB: keep the last five, and the last one of each of the last five days of play
    $copies = Get-Copies
    $kept = @($copies | Select-Object -First 5) + @($copies | Group-Object { $_.Name.Substring(0, 10) } | Sort-Object Name -Descending | Select-Object -First 5 | ForEach-Object { $_.Group[0] }) | ForEach-Object Name
    $old = @($copies | Where-Object { $kept -notcontains $_.Name })
    foreach ($copy in $old) { Remove-Item -LiteralPath $copy.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    if ($old) { Write-Host "Old copies of the saves removed: $($old.Count). To keep one for good, give its folder another name." }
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
    else { Write-Warn 'nightreign_title_music: build the mod again to get the title screen' }
}
# The mod starts its log afresh each time: keep the one of the session before, for scripts\3-report.bat.
$log = Join-Path $root 'natives\Nightfarer\nightfarer.log'
if (Test-Path $log) { Copy-Item $log ($log -replace '\.log$', '-previous.log') -Force -ErrorAction SilentlyContinue }
$options = @()
if ($byHand) { $options += '--exe', (Join-Path $GameDir 'eldenring.exe') }
if ($Save) { $options += '--savefile', $Save, '--savefile-exts', [IO.Path]::GetExtension($Save).TrimStart('.') }
& $me3 launch -p $profilePath --no-boot-boost @options
exit $LASTEXITCODE
