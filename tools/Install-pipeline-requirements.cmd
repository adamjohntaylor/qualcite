@echo off
rem One-off setup: installs two small Python add-ons from the internet.
rem openpyxl reads and writes the anonymisation workbooks (the table: steps 2 to 4).
rem lxml checks each .qdpx file Qualcite writes against the REFI-QDA standard (the .qdpx file).
where py >nul 2>nul
if %errorlevel%==0 (py -3 -m pip install openpyxl lxml) else (python -m pip install openpyxl lxml)
echo.
echo Finished. Start Qualcite again.
pause
