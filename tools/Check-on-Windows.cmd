@echo off
rem Runs Qualcite's checks on this computer and prints four facts. Nothing from a real study is read.
title Qualcite: check on Windows
cd /d "%~dp0.."
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B tools\check_on_windows.py) else (python -B tools\check_on_windows.py)
echo.
echo Select the lines above, copy them, and paste them to Claude.
pause
