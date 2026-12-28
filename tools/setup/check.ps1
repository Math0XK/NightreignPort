# What this computer has and what is missing, as JSON for NightreignPort.exe. Reads only.
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'common.ps1')
# A program installed while the window is open is not yet in this process's PATH.
$env:Path = ('Machine', 'User' | ForEach-Object { [Environment]::GetEnvironmentVariable('Path', $_) }) -join ';'
$choices = Get-Choices
$sealFile = Join-Path $ModRoot 'docs\fingerprints.json'
$seal = if (Test-Path $sealFile) { [IO.File]::ReadAllText($sealFile) | ConvertFrom-Json }
$out = [ordered]@{ version = Get-ModVersion }

foreach ($g in 'er', 'nr') {
    $found = Find-Game $g $choices[$g]; $r = [ordered]@{ state = 'missing'; path = ''; steam = $false; version = ''; wanted = "$($seal.versions.$g)" }
    if ($found) {
        $r.path = $found.path; $r.steam = $found.steam; $v = Get-ExeVersion "$($found.path)\$($Games[$g].exe)"; $r.version = "$v"
        $r.state = if (-not $r.wanted -or $v -eq [version]$r.wanted) { 'ok' } elseif ($v -lt [version]$r.wanted) { 'old' } else { 'new' }
    }
    $out[$g] = $r
}

# Python: the same search as scripts\1-install.bat
$py = [ordered]@{ state = 'missing'; exe = ''; version = ''; modules = @() }
$ask = "import sys,importlib.util as u;print(sys.executable);print('.'.join(map(str,sys.version_info[:3])));print(' '.join(p for m,p in (('cryptography','cryptography'),('PIL','pillow'),('numpy','numpy')) if not u.find_spec(m)))"
foreach ($try in @('py', '-3'), @('python')) {
    if (-not (Get-Command $try[0])) { continue }
    $lines = @(& $try[0] @($try | Select-Object -Skip 1) -c $ask 2>$null)
    if ($LASTEXITCODE -or $lines.Count -lt 2) { continue }
    $py.exe = $lines[0]; $py.version = $lines[1]; $py.modules = @("$($lines[2])" -split ' ' | Where-Object { $_ })
    $py.state = if ([version]$lines[1] -lt [version]'3.12') { 'old' } else { 'ok' }
    break
}
$out.python = $py

$node = [ordered]@{ state = 'missing'; version = '' }
if ((Get-Command node) -and "$(node -v)" -match '(\d+)\.(\d+)\.(\d+)') { $node.version = $Matches[0]; $node.state = if ([version]$Matches[0] -lt [version]'22.15') { 'old' } else { 'ok' } }
$out.node = $node
$me3 = Find-Me3
$out.me3 = [ordered]@{ state = $(if ($me3) { 'ok' } else { 'missing' }); version = $(if ($me3 -and "$(& $me3 --version)" -match '\d+\.\d+\.\d+') { $Matches[0] } else { '' }) }
if ($out.me3.version -and [version]$out.me3.version -lt [version]'0.14.0') { $out.me3.state = 'old' }
$out.space = [math]::Floor((New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($ModRoot))).AvailableFreeSpace / 1e9)

# Seamless Co-op: only whether a password is set; it is never read out
$here = Join-Path $ModRoot 'natives\SeamlessCoop'; $ini = Join-Path $here 'ersc_settings.ini'
$out.seamless = [ordered]@{
    here = (Test-Path "$here\ersc.dll"); password = (Test-Path $ini) -and [bool](Select-String -Path $ini -Pattern '^\s*cooppassword\s*=\s*\S+' -Quiet)
    game = [bool]$out.er.path -and (Test-Path -LiteralPath "$($out.er.path)\SeamlessCoop\ersc.dll")
}

# The mod: built, and by this version of the installer?
$reg = Join-Path $ModRoot 'mod\regulation.bin'; $title = Join-Path $ModRoot 'mod\menu\05_000_title.gfx'
$out.built = if (-not (Test-Path $reg)) { 'no' } else {
    $same = { param($file, $name) -not $seal -or ((Test-Path $file) -and (Get-FileHash $file -Algorithm SHA256).Hash -eq $seal.files.$name) }
    if ((& $same $reg 'regulation.bin') -and (& $same $title 'menu/05_000_title.gfx')) { 'yes' } else { 'other' }
}
$out | ConvertTo-Json -Depth 4 -Compress
