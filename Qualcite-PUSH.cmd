@echo off
rem Qualcite-PUSH.cmd - commit and push Qualcite to GitHub (runs tools\push.ps1).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\push.ps1"
if errorlevel 1 (
    echo.
    echo push.ps1 reported an error - see above.
    pause
)
