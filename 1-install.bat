@echo off
rem Opens the window that prepares, builds and starts the mod from your own copies of the games. The game folders are never changed.
rem With options (1-install.bat --er "..."), or if Windows cannot show the window, the same work is done here, as text.
cd /d "%~dp0"
if not "%~1"=="" goto text
powershell -NoProfile -ExecutionPolicy Bypass -File tools\setup\window.ps1 -Probe >nul 2>&1 || goto text
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File tools\setup\window.ps1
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
