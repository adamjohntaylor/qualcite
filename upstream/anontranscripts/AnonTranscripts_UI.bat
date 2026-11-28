@echo off
rem Opens AnonTranscripts in your browser, on this computer only (http://127.0.0.1). Double-click to start.
rem It runs the same scripts, with the same settings files, as the numbered files in this folder.
rem Keep this window open while you use the page. To stop: Quit on the page, or close this window.
title AnonTranscripts in the browser - keep this window open
where py >nul 2>nul
if %errorlevel%==0 goto usepy
python -B "%~dp0ui\server.py" %*
goto done
:usepy
py -3 -B "%~dp0ui\server.py" %*
:done
if errorlevel 1 pause
