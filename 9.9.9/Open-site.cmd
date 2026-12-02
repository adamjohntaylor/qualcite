@echo off
rem Opens this Qualcite site in your browser, with its recordings and with coding.
rem Double-click to start. Close the window it opens to stop.
title Qualcite site
color 2F
set "QC=/home/claude/qualcite/app/siteserve.py"
if not exist "%QC%" (
  echo The Qualcite program was not found where this site was built from:
  echo   "%QC%"
  echo Build the site again from Qualcite on this computer.
  pause
  exit /b 1
)
where py >nul 2>nul
if %errorlevel%==0 (py -3 -B "%QC%" "%~dp0." --open) else (python -B "%QC%" "%~dp0." --open)
if errorlevel 1 pause
