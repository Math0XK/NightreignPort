# Controle l'environnement, sauvegarde les saves, puis lance le profil me3.
#   .\launch.ps1 -CheckOnly        -> controles seulement, rien n'est lance
#   .\launch.ps1 -Save test.co2    -> autre fichier de sauvegarde (10 emplacements vides), les vrais personnages restent a part
param([switch]$CheckOnly, [string]$Save, [string]$GameDir)
if (-not $GameDir) {      # cherche le jeu dans les bibliotheques Steam
    $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    $libs = @($steam | Where-Object { $_ })
    $vdf = if ($steam) { Join-Path $steam 'steamapps\libraryfolders.vdf' }
    if ($vdf -and (Test-Path $vdf)) { $libs += [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"') | ForEach-Object { $_.Groups[1].Value -replace '\\\\', '\' } }
    $GameDir = $libs | ForEach-Object { "$_\steamapps\common\ELDEN RING\Game" } | Where-Object { Test-Path "$_\eldenring.exe" } | Select-Object -First 1
    if (-not $GameDir) { $GameDir = 'game-not-found' }
}
$root = $PSScriptRoot
$profilePath = Join-Path $root 'NightreignPort.me3'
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

# --- profil : lignes actives uniquement (hors commentaires)
$lines = @(Get-Content $profilePath | Where-Object { $_ -notmatch '^\s*#' })
$online = @($lines | Where-Object { $_ -match '^\s*start_online\s*=' })
Write-Check ($online.Count -eq 1 -and $online[0] -match '=\s*false\s*$') 'Profile: start_online = false' 'Put start_online = false back in the .me3 file'
Write-Check ([bool]($lines -match '^\s*load_early\s*=\s*true\s*$')) 'Profile: load_early = true' 'Put load_early = true back under ersc.dll'

# --- Seamless
$dll = Join-Path $root 'natives\SeamlessCoop\ersc.dll'
$ini = Join-Path $root 'natives\SeamlessCoop\ersc_settings.ini'
Write-Check ((Test-Path $dll) -and (Test-Path $ini)) 'Seamless Co-op found in natives' 'Copy the SeamlessCoop folder from the game folder into natives'
$gameDll = Join-Path $GameDir 'SeamlessCoop\ersc.dll'
if ((Test-Path $dll) -and (Test-Path $gameDll) -and (Get-FileHash $dll).Hash -ne (Get-FileHash $gameDll).Hash) {
    Write-Warn 'ersc.dll differs from the one in the game folder: Seamless was updated in one place only'
}
if (Test-Path $ini) {
    $pw = Select-String -Path $ini -Pattern '^\s*cooppassword\s*=\s*\S+' -Quiet
    Write-Check ([bool]$pw) 'Co-op password is set' 'Fill in cooppassword in ersc_settings.ini'
}

# --- jeu et EAC
Write-Check (Test-Path (Join-Path $GameDir 'eldenring.exe')) 'eldenring.exe found' 'Give the right folder with -GameDir'
$running = Get-Process eldenring, nightreign, start_protected_game, EasyAntiCheat* -ErrorAction SilentlyContinue
Write-Check (-not $running) 'No game or EAC running' "Close: $(($running.Name | Select-Object -Unique) -join ', ')"
if (Test-Path (Join-Path $GameDir 'dinput8.dll')) { Write-Warn 'dinput8.dll in the game folder: another mod loader is active' }
$loose = 'parts', 'chr', 'sfx', 'material' | Where-Object { Test-Path (Join-Path $GameDir $_) }
if ($loose) { Write-Warn "Unpacked folders in the game folder: $($loose -join ', ')" }
if (-not (Test-Path (Join-Path $root 'mod\regulation.bin'))) { Write-Host '[INFO]   No regulation.bin in mod: run 1-install.bat first' }

if ($script:errors) { Write-Host "`n$($script:errors) problem(s): launch cancelled." -ForegroundColor Red; exit 1 }
if ($CheckOnly) { Write-Host "`nEverything is ready."; exit 0 }

# --- sauvegarde des saves, puis lancement
$saves = Join-Path $env:APPDATA 'EldenRing'
if (Test-Path $saves) {
    $dest = Join-Path $root ('_backup\' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'))
    try { Copy-Item $saves $dest -Recurse -ErrorAction Stop }
    catch { Write-Host "Backup failed, launch cancelled: $_" -ForegroundColor Red; exit 1 }
    Write-Host "Saves copied to $dest"
}
# --no-boot-boost : avec me3 0.14.0 et Elden Ring 1.17.2, le cache d'archives de me3
# fait planter le jeu au demarrage, meme sans aucun mod. Contrepartie : demarrage plus lent.
$options = if ($Save) { '--savefile', $Save, '--savefile-exts', 'co2' }
& $me3 launch -p $profilePath --no-boot-boost @options
exit $LASTEXITCODE
