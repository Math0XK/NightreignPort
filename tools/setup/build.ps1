# Compiles NightreignPort.exe, at the root, with the C# compiler that comes with Windows.
#   .\tools\setup\build.ps1                    -> the program to distribute
#   .\tools\setup\build.ps1 -Trial <folder>    -> in that folder, with the test commands (see Trial in Program.cs): never distribute it
param([string]$Trial)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$net = "$env:windir\Microsoft.NET\Framework64\v4.0.30319"
$version = (Select-String -Path "$root\native\Cargo.toml" -Pattern '^version = "(.+?)"' | Select-Object -First 1).Matches[0].Groups[1].Value
$info = Join-Path $env:TEMP "nightreignport-$PID.cs"
[IO.File]::WriteAllText($info, @"
[assembly: System.Reflection.AssemblyTitle("Nightreign Port")] [assembly: System.Reflection.AssemblyProduct("Nightreign Port")]
[assembly: System.Reflection.AssemblyCompany("Math0XK")] [assembly: System.Reflection.AssemblyCopyright("PolyForm Noncommercial 1.0.0")]
[assembly: System.Reflection.AssemblyVersion("$version.0")] [assembly: System.Reflection.AssemblyFileVersion("$version.0")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.7.2", FrameworkDisplayName = ".NET Framework 4.7.2")]
"@)
$exe = if ($Trial) { Join-Path (Resolve-Path $Trial) 'NightreignPort.exe' } else { Join-Path $root 'NightreignPort.exe' }
$options = @('/nologo', '/target:winexe', '/optimize+', '/platform:anycpu', '/warn:4', "/out:$exe", "/win32icon:$PSScriptRoot\icon.ico", "/win32manifest:$PSScriptRoot\program.manifest")
$options += 'window.xaml', 'text.json', 'icon.ico' | ForEach-Object { "/resource:$PSScriptRoot\$_,$_" }
$options += 'WPF\PresentationFramework.dll', 'WPF\PresentationCore.dll', 'WPF\WindowsBase.dll', 'WPF\UIAutomationTypes.dll', 'System.Xaml.dll', 'System.Windows.Forms.dll', 'System.Web.Extensions.dll', 'System.Core.dll' | ForEach-Object { "/reference:$net\$_" }
if ($Trial) { $options += '/define:TRIAL' }
try { & "$net\csc.exe" @options "$PSScriptRoot\Program.cs" $info; if ($LASTEXITCODE) { throw 'compilation failed' } } finally { Remove-Item $info }
$bytes = [IO.File]::ReadAllBytes($exe)
foreach ($e in [Text.Encoding]::GetEncoding(28591), [Text.Encoding]::Unicode) { if ($e.GetString($bytes).Contains($env:USERPROFILE)) { throw 'the program contains a folder of this computer' } }
Write-Host "$exe compiled$(if ($Trial) { ' (trial)' }), $([math]::Round($bytes.Length / 1KB)) KB."
