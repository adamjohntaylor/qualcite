@echo off
rem One-off setup for the Prepare page: installs two small Python add-ons from the internet.
rem openpyxl reads and writes the anonymisation workbooks; python-docx writes Word transcripts for NVivo.
where py >nul 2>nul
if %errorlevel%==0 (py -3 -m pip install openpyxl python-docx) else (python -m pip install openpyxl python-docx)
echo.
echo Finished. Start Qualcite again.
pause
