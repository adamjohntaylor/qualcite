@echo off
rem Runs AnonTranscripts.ps1 (Build). Double-click to start.
title AnonTranscripts - Build
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0AnonTranscripts.ps1" -Mode Build
if errorlevel 1 pause
