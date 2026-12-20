@echo off
title Qualcite
color 1F
cd /d "%~dp0"
if /i "%~1"=="console" goto console
rem Since 5.1.0 Qualcite opens in a window of its own, with no console window left open.
rem "Qualcite.cmd console" starts it as before: this blue window, and Qualcite in the browser.
where pyw >nul 2>nul
if %errorlevel%==0 (start "" pyw -3 -B app\qualcite.py serve --window & exit /b 0)
where pythonw >nul 2>nul
if %errorlevel%==0 (start "" pythonw -B app\qualcite.py serve --window & exit /b 0)
:console
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B app\qualcite.py serve --open) else (python -B app\qualcite.py serve --open)
if errorlevel 1 pause
