@echo off
rem STEP 6. Builds an NVivo project file (.qdpx) with synchronised recordings. Double-click to start.
rem Run it after 5_UpdateWeb.bat: it builds from the coded identifiable project that step leaves.
rem You run this yourself: no AI takes part, and the identifiable folders stay unconnected.
rem On a command line:  6_BuildNVivo.bat --check                 counts only, no file written
rem                     6_BuildNVivo.bat --edition anonymised    pseudonym text beside the real recordings
title AnonTranscripts - Build NVivo
where py >nul 2>nul
if %errorlevel%==0 goto usepy
python -B "%~dp0scripts\nvivo\build_nvivo.py" --config "%~dp0build_nvivo.json" %*
goto done
:usepy
py -3 -B "%~dp0scripts\nvivo\build_nvivo.py" --config "%~dp0build_nvivo.json" %*
:done
echo.
pause
