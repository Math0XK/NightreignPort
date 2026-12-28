# Is there a newer version of the mod? Only used when the player turned the option on, or clicked "Check now".
# This is the only file of the mod that goes online: without it, the option disappears and everything else works.
# One request to GitHub's public list of versions. Nothing about the player or the computer is sent, nothing is downloaded or installed.
param([int]$Seconds = 6)
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'common.ps1')
$now = Get-ModVersion; $out = [ordered]@{ state = 'offline'; current = $now; latest = ''; url = 'https://github.com/Math0XK/NightreignPort/releases' }
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'
    $list = Invoke-RestMethod 'https://api.github.com/repos/Math0XK/NightreignPort/releases?per_page=20' -UserAgent 'NightreignPort' -TimeoutSec $Seconds
    $best = $list | Where-Object { -not $_.draft -and $_.tag_name -match '^v\d+\.\d+\.\d+$' } | ForEach-Object { [version]$_.tag_name.Substring(1) } | Sort-Object -Descending | Select-Object -First 1
    if ($best) { $out.latest = "$best"; $out.state = if ($best -gt [version]$now) { 'newer' } else { 'current' }; $out.url = "https://github.com/Math0XK/NightreignPort/releases/tag/v$best" }
} catch { }
$out | ConvertTo-Json -Compress
