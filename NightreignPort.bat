@echo off
rem The file to open: it starts tools\NightreignPort.exe, the window that prepares, builds and starts the mod from your own copies of the games.
rem The game folders are never changed. The same work without the window: the files of the scripts folder.
if not exist "%~dp0tools\install.py" goto unzip
if not exist "%~dp0tools\NightreignPort.exe" goto missing
start "" /D "%~dp0" "%~dp0tools\NightreignPort.exe"
exit /b
:unzip
echo Please extract the whole ZIP into a folder first, then open NightreignPort.bat from there.
echo Veuillez d'abord extraire tout le ZIP dans un dossier, puis ouvrir NightreignPort.bat depuis celui-ci.
pause
exit /b 1
:missing
echo tools\NightreignPort.exe is missing: an antivirus may have removed it.
echo The mod can be built and started without it: scripts\1-install.bat, then scripts\2-play.bat.
echo.
echo tools\NightreignPort.exe est absent : un antivirus l'a peut-etre supprime.
echo Le mod peut etre fabrique et lance sans lui : scripts\1-install.bat, puis scripts\2-play.bat.
pause
exit /b 1
