@echo off
rem The file to open: it opens the window that prepares, builds and starts the mod from your own copies of the games (tools\setup\window.ps1).
rem The game folders are never changed. The same work without the window: the files of the scripts folder.
if not exist "%~dp0tools\setup\window.ps1" goto unzip
rem Programs are never looked for in this folder, only where Windows and their installers put them.
set "NoDefaultCurrentDirectoryInExePath=1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup\window.ps1"
exit /b
:unzip
echo Please extract the whole ZIP into a folder first, then open NightreignPort.bat from there.
echo Veuillez d'abord extraire tout le ZIP dans un dossier, puis ouvrir NightreignPort.bat depuis celui-ci.
pause
exit /b 1
