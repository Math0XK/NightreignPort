@echo off
rem Builds the mod from your own copies of the games, as text, without the window. The game folders are never changed.
rem Options go to tools\install.py: 1-install.bat --er "...\Game" --nr "...\Game"
cd /d "%~dp0.."
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
set "PY="
echo Looking for Python. The first time, it may be downloading itself: this can take a few minutes.
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY (
    echo [FAILED] Python was not found. Install it from https://www.python.org/downloads/windows/ ^(3.12 or newer^),
    echo          then open a terminal, type py, press Enter and wait until ^>^>^> shows. Then run this file again.
    echo          With the older standalone installer, tick "Add python.exe to PATH" instead.
    pause
    exit /b 1
)
%PY% tools\install.py %*
pause
