@echo off
rem Controle l environnement, copie les sauvegardes et lance le jeu hors ligne. Starts the game, never on the official servers.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" %*
pause
