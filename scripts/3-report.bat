@echo off
rem Gathers versions, settings and logs in one file to attach to a report. Nothing is sent; the co-op password is never included.
cd /d "%~dp0.."
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\tools\report.ps1" %*
pause
