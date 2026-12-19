@echo off
title Qualcite setup
rem Setup.cmd - sets this computer up to run Qualcite (runs tools\setup.ps1). Safe to run again.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup.ps1"
if errorlevel 1 (
    echo.
    echo Setup stopped. The reason is in the lines above. Put it right, then run Setup.cmd again.
)
echo.
pause
