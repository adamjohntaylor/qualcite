@echo off
title Qualcite
color 1F
cd /d "%~dp0"
rem Since 6.5.0: an update that was begun and not finished (the computer was turned off in the
rem middle) is undone before Qualcite starts. While one is unfinished the updater keeps the name
rem of its dated folder in updates\unfinished.txt; the copy of the updater in that folder puts
rem the earlier version back. It answers 3 where an update is being made at this very moment.
if not exist "updates\unfinished.txt" goto begin
set /p QC_UPDATE=<"updates\unfinished.txt"
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B "updates\%QC_UPDATE%\updater.py" recover) else (python -B "updates\%QC_UPDATE%\updater.py" recover)
if errorlevel 3 exit /b 0
:begin
if /i "%~1"=="console" goto console
rem Since 6.0.0 Qualcite opens in a window of its own, with no console window left open.
rem "Qualcite.cmd console" starts it as before: this blue window, and Qualcite in the browser.
where pyw >nul 2>nul
if %errorlevel%==0 (start "" pyw -3 -B app\qualcite.py serve --window & exit /b 0)
where pythonw >nul 2>nul
if %errorlevel%==0 (start "" pythonw -B app\qualcite.py serve --window & exit /b 0)
:console
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B app\qualcite.py serve --open) else (python -B app\qualcite.py serve --open)
if errorlevel 1 pause
