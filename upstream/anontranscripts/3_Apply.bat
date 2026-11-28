@echo off
rem Runs AnonTranscripts.ps1 (Apply). Double-click to start.
title AnonTranscripts - Apply
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0AnonTranscripts.ps1" -Mode Apply
if errorlevel 1 pause
