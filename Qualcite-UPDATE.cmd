@echo off
rem Qualcite-UPDATE.cmd - fetch and apply the latest Qualcite commits from GitHub (runs tools\pull.ps1).
rem Use it on a computer you did NOT commit from, or after a Claude session has pushed for you;
rem Qualcite-PUSH.cmd is the other direction.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\pull.ps1"
if errorlevel 1 (
    echo.
    echo pull.ps1 reported an error - see above.
    pause
)
