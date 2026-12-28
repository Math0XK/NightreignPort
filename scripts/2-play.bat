@echo off
rem Checks the environment, backs up the saves and starts the game. Never on the official servers.
cd /d "%~dp0.."
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\launch.ps1" %*
pause
