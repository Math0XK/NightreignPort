@echo off
rem Checks the environment, backs up the saves and starts the game. Never on the official servers.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" %*
pause
