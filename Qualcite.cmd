@echo off
title Qualcite
color 1F
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B app\qualcite.py serve --open) else (python -B app\qualcite.py serve --open)
if errorlevel 1 pause
