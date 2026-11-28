@echo off
rem Puts a Qualcite shortcut, with its icon, on your Desktop.
for %%I in ("%~dp0..") do set "HERE=%%~fI"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Qualcite.lnk')); $s.TargetPath=(Join-Path $env:HERE 'Qualcite.cmd'); $s.WorkingDirectory=$env:HERE; $s.IconLocation=(Join-Path $env:HERE 'images\Qualcite.ico'); $s.WindowStyle=7; $s.Description='Qualcite'; $s.Save(); Write-Host ('Shortcut created: ' + (Join-Path $d 'Qualcite.lnk'))"
pause
