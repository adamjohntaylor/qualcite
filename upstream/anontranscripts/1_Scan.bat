@echo off
rem Runs AnonTranscripts.ps1 (Scan). Double-click to start.
title AnonTranscripts - Scan
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0AnonTranscripts.ps1" -Mode Scan
if errorlevel 1 pause
