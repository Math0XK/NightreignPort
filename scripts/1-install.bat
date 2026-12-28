@echo off
rem Builds the mod from your own copies of the games, as text, without the window. The game folders are never changed.
rem Options go to tools\install.py: 1-install.bat --er "...\Game" --nr "...\Game"
cd /d "%~dp0.."
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
set "PY="
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY (
    echo [FAILED] Python was not found. Install Python 3.12 or newer from https://www.python.org
    echo          and tick "Add Python to PATH" in its installer, then run this file again.
    pause
    exit /b 1
)
%PY% tools\install.py %*
pause
