@echo off
rem Gathers versions, settings and logs in one file to attach to a report. Nothing is sent; the co-op password is never included.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\report.ps1" %*
pause
