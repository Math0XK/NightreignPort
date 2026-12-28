@echo off
rem Opens NightreignPort.exe, the window that prepares, builds and starts the mod from your own copies of the games. The game folders are never changed.
rem With options (1-install.bat --er "..."), or without that program, the same work is done here, as text.
cd /d "%~dp0"
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
if not "%~1"=="" goto text
if not exist NightreignPort.exe goto text
start "" ".\NightreignPort.exe"
exit /b
:text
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
