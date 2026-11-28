@echo off
rem STEP 5. Rebuilds the local GenIFER site from the coded anonymised project. Double-click to start.
rem Run it after Claude has finished (4_Handover.bat says when). Called 4_UpdateWeb.bat until 19 November 2026.
rem You run this yourself: no AI takes part, and the identifiable folders stay unconnected.
rem Add --check on a command line to see what would change without changing anything.
title AnonTranscripts - Update web
where py >nul 2>nul
if %errorlevel%==0 goto usepy
python -B "%~dp0scripts\web\update_web.py" --config "%~dp0update_web.json" %*
goto done
:usepy
py -3 -B "%~dp0scripts\web\update_web.py" --config "%~dp0update_web.json" %*
:done
echo.
pause
