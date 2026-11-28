@echo off
rem Runs AnonTranscripts.ps1 (Handover). Double-click to start.
rem Says what is waiting in the anonymised folder for an AI and makes it ready for both alternatives.
rem It ends by asking which you want: C copies the sentence for Claude; S runs the Spark route now.
rem Run it after 3_Apply.bat. When the AI's part is finished, run 5_UpdateWeb.bat.
title AnonTranscripts - Handover to Claude or Spark
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0AnonTranscripts.ps1" -Mode Handover
if errorlevel 1 pause
