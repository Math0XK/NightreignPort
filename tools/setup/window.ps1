# Opens the window of NightreignPort.bat: Program.cs (what it does), window.xaml (its drawing) and text.json (its words), next to this file.
# Windows' own PowerShell reads Program.cs and keeps the result in memory: the mod comes without any program for its window.
#   window.ps1 shot page.png 4 en    -> the test commands (see Trial in Program.cs): here, draws a page into a picture
param([switch]$Here, [Parameter(ValueFromRemainingArguments = $true)][string[]]$Trial)
$ErrorActionPreference = 'Stop'
# The text window of the .bat closes at once: a second PowerShell, without one (-Here), shows the real window.
if (-not $Here) {
    $start = New-Object Diagnostics.ProcessStartInfo "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $start.Arguments = "-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Here " + (@($Trial | Where-Object { $_ } | ForEach-Object { "`"$_`"" }) -join ' ')
    $start.UseShellExecute = $false; $start.CreateNoWindow = $true
    $window = [Diagnostics.Process]::Start($start)
    if ($Trial -and $Trial[0] -eq 'shot') { $window.WaitForExit(); exit $window.ExitCode }
    exit
}
try {
    $source = [IO.File]::ReadAllText("$PSScriptRoot\Program.cs")
    if ($Trial) { $source = "#define TRIAL`n$source" }
    Add-Type -TypeDefinition $source -ReferencedAssemblies PresentationFramework, PresentationCore, WindowsBase, UIAutomationTypes, System.Xaml, System.Windows.Forms, System.Web.Extensions, System.Core
    exit [Program]::Start((Split-Path (Split-Path $PSScriptRoot -Parent) -Parent), [string[]]@($Trial | Where-Object { $_ }))
}
catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show("The window could not be opened. The mod can be built and started without it: scripts\1-install.bat, then scripts\2-play.bat.`n`nLa fen$([char]0xEA)tre n'a pas pu s'ouvrir. Le mod peut $([char]0xEA)tre fabriqu$([char]0xE9) et lanc$([char]0xE9) sans elle : scripts\1-install.bat, puis scripts\2-play.bat.`n`n$($_.Exception.Message)", 'Nightreign Port')
    exit 1
}
