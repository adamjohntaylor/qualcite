@echo off
rem One-off setup for the Prepare page: installs one small Python add-on from the internet.
rem openpyxl reads and writes the anonymisation workbooks.
where py >nul 2>nul
if %errorlevel%==0 (py -3 -m pip install openpyxl) else (python -m pip install openpyxl)
echo.
echo Finished. Start Qualcite again.
pause
