@echo off
rem Fabrique le mod a partir de vos copies des jeux. Builds the mod from your own copies of the games.
cd /d "%~dp0"
python tools\install.py %*
pause
