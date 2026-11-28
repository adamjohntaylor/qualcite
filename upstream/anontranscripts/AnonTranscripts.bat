@echo off
rem Runs AnonTranscripts.ps1 (Menu). Double-click to start.
title AnonTranscripts - Menu
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0AnonTranscripts.ps1" -Mode Menu
if errorlevel 1 pause
