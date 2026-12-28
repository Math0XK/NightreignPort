# Gathers what is needed to look into a problem in one file, _reports\NightreignPort-report_<date>.zip. Nothing is sent anywhere.
# Never included: the co-op password (ersc_settings.ini), the saves, the files of the games. User names and Steam numbers are erased.
param([switch]$Quiet)      # -Quiet: does not open the folder at the end
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$own = Join-Path $root 'natives\Nightfarer'
$name = 'NightreignPort-report_' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss')
$folder = Join-Path $root '_reports'; $temp = Join-Path $folder $name
New-Item -ItemType Directory -Force $temp | Out-Null

# The password is read only to erase it, should a log ever quote it.
$settings = Join-Path $root 'natives\SeamlessCoop\ersc_settings.ini'
$secret = if (Test-Path $settings) { (Select-String -Path $settings -Pattern '^\s*cooppassword\s*=\s*(\S.*?)\s*$' | Select-Object -First 1).Matches.Groups[1].Value }
function Hide-Personal([string]$text) {
    if ($secret) { $text = $text.Replace($secret, '<password>') }
    $text = $text -replace '\x1b\[[0-9;]*m', ''
    $text = $text -replace '(?i)([\\/]+Users[\\/]+)[^\\/"\r\n]+', '$1<user>'
    foreach ($word in $env:USERNAME, (Split-Path $env:USERPROFILE -Leaf), $env:COMPUTERNAME) {
        if ($word -and $word.Length -ge 3) { $text = $text -replace [regex]::Escape($word), '<user>' }
    }
    $text -replace '(?<!\d)7656119\d{10}(?!\d)', '<steam number>'
}
function Save-Copy($from, $to) {      # returns whether the file was there
    if (-not (Test-Path -LiteralPath $from)) { return $false }
    [IO.File]::WriteAllText((Join-Path $temp $to), (Hide-Personal ([IO.File]::ReadAllText($from))))
    return $true
}
function Get-Short($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.Substring(0, 12).ToLower() }

$lines = New-Object Collections.Generic.List[string]
function Add-Line($label, $value) { $lines.Add(('{0,-24}{1}' -f ($label + ':'), $value)) }

# --- versions
$cargo = Join-Path $root 'native\Cargo.toml'
$version = if (Test-Path $cargo) { (Select-String -Path $cargo -Pattern '^version = "(.+?)"' | Select-Object -First 1).Matches[0].Groups[1].Value } else { 'unknown' }
Add-Line 'Mod' $version
$dll = Join-Path $own 'nightfarer.dll'
Add-Line 'nightfarer.dll' $(if (Test-Path $dll) { "$((Get-Item $dll).Length) bytes, $(Get-Short $dll)" } else { 'MISSING' })
$ersc = Join-Path $root 'natives\SeamlessCoop\ersc.dll'
Add-Line 'Seamless Co-op' $(if (Test-Path $ersc) { "$((Get-Item $ersc).VersionInfo.FileVersion), $(Get-Short $ersc)".TrimStart(',', ' ') } else { 'not installed (solo)' })
try {
    $os = Get-CimInstance Win32_OperatingSystem
    Add-Line 'Windows' "$($os.Caption) $($os.Version), $([math]::Round($os.TotalVisibleMemorySize / 1MB)) GB of memory"
    Add-Line 'Graphics card' ((Get-CimInstance Win32_VideoController).Name -join '; ')
} catch { Add-Line 'Windows' 'unknown' }

# --- Seamless Co-op's difficulty: these lines only, and only numbers. The rest of the file holds the password.
if (Test-Path $settings) {
    foreach ($m in Select-String -Path $settings -Pattern '^\s*((?:enemy|boss)_(?:health|damage|posture)_scaling)\s*=\s*(\d{1,4})\s*$') {
        Add-Line $m.Matches[0].Groups[1].Value $m.Matches[0].Groups[2].Value
    }
}

# --- files of the mod: all present, and the ones that matter most in co-op identical to everyone's
$mod = Join-Path $root 'mod'; $seal = Join-Path $root 'docs\fingerprints.json'
if (-not (Test-Path (Join-Path $mod 'regulation.bin'))) { Add-Line 'mod folder' 'NOT BUILT: open NightreignPort.bat' }
elseif (Test-Path $seal) {
    $files = ([IO.File]::ReadAllText($seal) | ConvertFrom-Json).files.PSObject.Properties
    $missing = @($files | Where-Object { -not (Test-Path -LiteralPath (Join-Path $mod $_.Name)) } | ForEach-Object Name)
    $other = @($files | Where-Object { $_.Name -match '^(regulation\.bin|hits\.bin|action/|script/|chr/|msg/)' -and $missing -notcontains $_.Name } |
        Where-Object { (Get-FileHash -LiteralPath (Join-Path $mod $_.Name) -Algorithm SHA256).Hash -ne $_.Value } | ForEach-Object Name)
    Add-Line 'mod folder' $(if ($missing -or $other) { "DIFFERENT from the other players': $($missing.Count) missing, $($other.Count) changed" } else { "same as the other players' ($(@($files).Count) files)" })
    foreach ($f in ($missing | Select-Object -First 10)) { $lines.Add("    missing  $f") }
    foreach ($f in ($other | Select-Object -First 10)) { $lines.Add("    changed  $f") }
}

# --- settings and logs: this session and the one before
[void](Save-Copy (Join-Path $own 'nightfarer.ini') 'nightfarer.ini')
$log = Save-Copy (Join-Path $own 'nightfarer.log') 'nightfarer.log'
[void](Save-Copy (Join-Path $own 'nightfarer-previous.log') 'nightfarer-previous.log')
Add-Line 'Log of the mod' $(if ($log) { "from $((Get-Item (Join-Path $own 'nightfarer.log')).LastWriteTime.ToString('yyyy-MM-dd HH:mm'))" } else { 'none' })
$dirs = '_title', 'NightreignPort', 'NightreignPort-solo' | ForEach-Object { Join-Path $env:LOCALAPPDATA "garyttierney\me3\data\logs\$_" } | Where-Object { Test-Path $_ }
$n = 0
if ($dirs) { foreach ($f in (Get-ChildItem $dirs -Filter *.log | Sort-Object LastWriteTime -Descending | Select-Object -First 2)) { $n++; [void](Save-Copy $f.FullName "me3-$n.log") } }

[IO.File]::WriteAllLines((Join-Path $temp 'summary.txt'), $lines)
$zip = "$temp.zip"
Compress-Archive -Path (Join-Path $temp '*') -DestinationPath $zip
Remove-Item -LiteralPath $temp -Recurse -Force

$lines | ForEach-Object { Write-Host $_ }
Write-Host "`nReport ready: _reports\$name.zip" -ForegroundColor Green
Write-Host 'It holds your settings and logs, without your co-op password, your user name or your saves. Nothing was sent.'
Write-Host 'Attach it to your message, and say what you did, what happened, and what you expected.'
if (-not $log) { Write-Host "`nThere is no log yet: put log = yes in natives\Nightfarer\nightfarer.ini, play until the problem comes back, then run this again." -ForegroundColor Yellow }
if (-not $Quiet) { Start-Process "$env:windir\explorer.exe" "/select,`"$zip`"" }
