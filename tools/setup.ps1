# setup.ps1 - set up a Windows computer to run Qualcite. Started by Setup.cmd in Qualcite's folder.
#
# Installs, for this Windows user only (no administrator rights), whatever is missing:
#   1. Python 3.13 (python.org's own installer, its signature checked) and the two
#      add-ons Qualcite uses, openpyxl and lxml
#   2. llama.cpp's model server, build b13024 for Windows (Vulkan), the same file as on
#      Adam's laptop, its SHA-256 checked
#   3. the language model, Qwen3.5-9B-Q4_K_M.gguf (5.68 GB), its SHA-256 checked
#   4. ffmpeg (used only by tools\word_to_vtt.py --audio)
# then tells Qualcite where the server and the model are (qualcite.py model --setup),
# maps O: to OneDrive for Gatehouse where O: is free, and puts a Qualcite shortcut on the
# Desktop.
#
# The server, the model and ffmpeg go in %LOCALAPPDATA%\Qualcite, outside OneDrive, where
# Qualcite requires them. Safe to run again: what is already there and checks out is kept,
# and an interrupted download carries on where it stopped. A log without any research data
# is written to %LOCALAPPDATA%\Qualcite\setup-log.txt.
#
# This is the only part of Qualcite that uses the internet, and only while it runs.
# Windows PowerShell 5.1 or later. ASCII only.

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
# Whatever stops the setup is said in one plain line, without PowerShell's own lines about
# where in this file it happened; Setup.cmd then says what to do.
trap {
    Write-Host ''
    Write-Host ('Setup stopped: ' + $_.Exception.Message) -ForegroundColor Red
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}

# -- what is installed, pinned ----------------------------------------------------------
$PythonVersion = '3.13.17'
$PythonUrl     = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe"
$PythonMinor   = 13                                         # Qualcite is checked on 3.13
$LlamaBuild    = 'b13024'
$LlamaZip      = "llama-$LlamaBuild-bin-win-vulkan-x64.zip"
$LlamaUrl      = "https://github.com/ggml-org/llama.cpp/releases/download/$LlamaBuild/$LlamaZip"
$LlamaSha      = '7eca536aa65ffae82f83f9a5880ba1d72366c239e43fb3a99be3938e3adf591f'
$ModelFile     = 'Qwen3.5-9B-Q4_K_M.gguf'
$ModelUrl      = "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/$ModelFile"
$ModelSha      = '03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8'
$ModelBytes    = 5680522464
$FfmpegUrl     = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'

$Here = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)      # Qualcite's folder
$Base = [IO.Path]::Combine($env:LOCALAPPDATA, 'Qualcite')
$Downloads = [IO.Path]::Combine($Base, 'downloads')
New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
try { Start-Transcript -Path ([IO.Path]::Combine($Base, 'setup-log.txt')) -Append | Out-Null } catch { }

$Results = [ordered]@{}
function Say([string]$t)  { Write-Host $t }
function Head([string]$t) { Write-Host ''; Write-Host ('== ' + $t + ' ==') -ForegroundColor Cyan }
function Good([string]$t) { Write-Host ('   ' + $t) -ForegroundColor Green }
function Warn([string]$t) { Write-Host ('   ' + $t) -ForegroundColor Yellow }

function Run([string]$exe, [string[]]$a) {
    # A program run with its error output kept as text, so that Windows PowerShell 5.1 does
    # not stop the setup when the program writes to it. Returns @{ Code; Out }.
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { $out = (& $exe @a 2>&1 | ForEach-Object { "$_" }) -join "`n"; $code = $LASTEXITCODE }
    finally { $ErrorActionPreference = $old }
    return @{ Code = $code; Out = $out }
}

function Sha256([string]$path) { (Get-FileHash -Algorithm SHA256 -Path $path).Hash.ToLower() }

function Fetch([string]$url, [string]$dest, [string]$sha) {
    # Download to dest.part (carrying on a partial one), check the SHA-256 where given, then rename.
    if ((Test-Path $dest) -and ((-not $sha) -or ((Sha256 $dest) -eq $sha))) { return }
    $part = $dest + '.part'
    & curl.exe -L --fail --retry 3 --retry-delay 5 -C - -o $part $url
    if ($LASTEXITCODE -ne 0) {
        # curl also stops this way when the .part was already complete (nothing left to fetch),
        # so a .part whose SHA-256 is right is used; anything else is kept to carry on from.
        if (-not ((Test-Path $part) -and $sha -and ((Sha256 $part) -eq $sha))) {
            throw "The download from $url did not complete. Run Setup again: it carries on where it stopped."
        }
    }
    elseif ($sha -and ((Sha256 $part) -ne $sha)) {
        Remove-Item -Force $part
        throw "The file from $url is not the expected one (SHA-256 differs). It was deleted; run Setup again."
    }
    if (Test-Path $dest) { Remove-Item -Force $dest }
    Move-Item $part $dest
}

function Find-Python {
    # The Python that Qualcite.cmd will use: 'py -3' if the launcher is there, else 'python'.
    $cands = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $cands += ,@('py', '-3') }
    if (Get-Command python -ErrorAction SilentlyContinue) { $cands += ,@('python') }
    $own = [IO.Path]::Combine($env:LOCALAPPDATA, 'Programs', 'Python', 'Python313', 'python.exe')
    if (Test-Path $own) { $cands += ,@($own) }
    foreach ($c in $cands) {
        try {
            $exe = $c[0]; $pre = @(); if ($c.Count -gt 1) { $pre = $c[1..($c.Count - 1)] }
            $v = & $exe @pre -c "import sys; print('%d %d %s' % (sys.version_info[0], sys.version_info[1], sys.executable))" 2>$null
            if ($LASTEXITCODE -eq 0 -and $v) {
                $p = "$v".Trim().Split(' ', 3)
                return @{ Major = [int]$p[0]; Minor = [int]$p[1]; Exe = $p[2] }
            }
        } catch { }
    }
    return $null
}

function Add-UserPath([string]$dir) {
    $p = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not $p) { $p = '' }
    if (($p.Split(';') | Where-Object { $_ -ieq $dir }).Count -eq 0) {
        [Environment]::SetEnvironmentVariable('Path', ($p.TrimEnd(';') + ';' + $dir).TrimStart(';'), 'User')
    }
    $env:Path = $env:Path + ';' + $dir
}

function OneDrive-Roots {
    $r = @()
    foreach ($k in 'OneDriveCommercial', 'OneDrive', 'OneDriveConsumer') {
        $v = [Environment]::GetEnvironmentVariable($k)
        if ($v -and (Test-Path $v) -and ($r -notcontains $v)) { $r += $v }
    }
    return ,$r
}

function Inside([string]$path, [string]$root) {
    $a = [IO.Path]::GetFullPath($path).TrimEnd('\') + '\'
    $b = [IO.Path]::GetFullPath($root).TrimEnd('\') + '\'
    return $a.StartsWith($b, [StringComparison]::OrdinalIgnoreCase)
}

function Same-Folder([string]$a, [string]$b) {
    # Whether two paths are one folder, by the times the folder itself carries. Used for O:,
    # because what 'subst' prints cannot be compared with a folder whose name has letters
    # outside ASCII (it comes back in the console's code page).
    try {
        $x = Get-Item -LiteralPath $a -Force; $y = Get-Item -LiteralPath $b -Force
        return ($x.CreationTimeUtc -eq $y.CreationTimeUtc) -and ($x.LastWriteTimeUtc -eq $y.LastWriteTimeUtc)
    } catch { return $false }
}

Write-Host 'Qualcite setup' -ForegroundColor Cyan
Say "Qualcite folder: $Here"
Say "Programs and the model go in: $Base"

# -- 0. this computer ---------------------------------------------------------------------
Head 'This computer'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Qualcite needs 64-bit Windows.' }
if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) {
    throw 'curl.exe is not on this computer (it comes with Windows 10 from 2018 on). Update Windows, then run Setup again.'
}
$roots = OneDrive-Roots
foreach ($r in $roots) {
    if (Inside $Here $r) {
        throw ("Qualcite's folder is inside OneDrive ($r). Qualcite must not run from OneDrive. Move the whole " +
               "Qualcite folder somewhere else, for example $env:USERPROFILE\Qualcite, then run Setup.cmd from there.")
    }
}
Get-ChildItem -Path $Here -Recurse -File | Unblock-File                  # files from a downloaded zip
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
$drive = (Get-Item $Base).PSDrive.Name
$freeGB = [math]::Floor((Get-PSDrive $drive).Free / 1GB)
Good "Memory: $ramGB GB. Free space on ${drive}: $freeGB GB."
if ($ramGB -lt 16) { Warn 'Under 16 GB of memory: the language model may run very slowly or not at all.' }
$modelThere = Test-Path ([IO.Path]::Combine($Base, 'models', $ModelFile))
if ((-not $modelThere) -and $freeGB -lt 8) {
    throw "Setup needs about 8 GB free on ${drive}: (the model alone is 5.7 GB). Free some space, then run Setup again."
}
if ($roots.Count -gt 0) { Good "OneDrive found: $($roots[0])"; $Results['OneDrive'] = 'found' }
else {
    Warn 'OneDrive was not found. Qualcite keeps identifiable material on OneDrive: sign in to OneDrive before setting up a project.'
    $Results['OneDrive'] = 'NOT FOUND: sign in to OneDrive'
}

# -- 1. Python and its add-ons ------------------------------------------------------------
Head '1. Python'
$py = Find-Python
if ($py -and $py.Major -eq 3 -and $py.Minor -ge $PythonMinor) {
    Good "Python $($py.Major).$($py.Minor) is already here."
} else {
    Say "Installing Python $PythonVersion for this user (about 30 MB). This can take several minutes, with nothing shown..."
    $inst = [IO.Path]::Combine($Downloads, "python-$PythonVersion-amd64.exe")
    Fetch $PythonUrl $inst ''
    $sig = Get-AuthenticodeSignature -FilePath $inst
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        Remove-Item -Force $inst
        throw 'The Python installer is not signed by the Python Software Foundation. It was deleted; run Setup again.'
    }
    $p = Start-Process -FilePath $inst -Wait -PassThru -ArgumentList @(
        '/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=1', 'InstallLauncherAllUsers=0',
        'Include_test=0', 'Include_doc=0', 'Shortcuts=0')
    if ($p.ExitCode -ne 0) { throw "The Python installer stopped with code $($p.ExitCode)." }
    $env:Path = [IO.Path]::Combine($env:LOCALAPPDATA, 'Programs', 'Python', 'Launcher') + ';' +
                [IO.Path]::Combine($env:LOCALAPPDATA, 'Programs', 'Python', 'Python313') + ';' + $env:Path
    $py = Find-Python
    if (-not ($py -and $py.Minor -ge $PythonMinor)) { throw 'Python was installed but cannot be found. Restart Windows, then run Setup again.' }
    Good "Python $PythonVersion installed."
}
$Python = $py.Exe
$Results['Python'] = "$($py.Major).$($py.Minor)"

Head '1b. The add-ons openpyxl and lxml'
if ((Run $Python @('-c', 'import openpyxl, lxml')).Code -eq 0) { Good 'Already installed.' }
else {
    $r = Run $Python @('-m', 'pip', 'install', '--disable-pip-version-check', '--quiet', 'openpyxl', 'lxml')
    if ($r.Code -ne 0) { $r = Run $Python @('-m', 'pip', 'install', '--disable-pip-version-check', '--quiet', '--user', 'openpyxl', 'lxml') }
    if ((Run $Python @('-c', 'import openpyxl, lxml')).Code -ne 0) {
        Say $r.Out
        throw 'openpyxl and lxml could not be installed. See the messages above.'
    }
    Good 'Installed.'
}
$Results['openpyxl, lxml'] = 'installed'

# -- 2. the model server ------------------------------------------------------------------
Head "2. llama.cpp's model server ($LlamaBuild)"
$LlamaDir = [IO.Path]::Combine($Base, "llama-$LlamaBuild")
$Server = [IO.Path]::Combine($LlamaDir, 'llama-server.exe')
if (Test-Path $Server) { Good 'Already here.' }
else {
    $zip = [IO.Path]::Combine($Downloads, $LlamaZip)
    Fetch $LlamaUrl $zip $LlamaSha
    if (Test-Path $LlamaDir) { Remove-Item -Recurse -Force $LlamaDir }
    Expand-Archive -Path $zip -DestinationPath $LlamaDir
    if (-not (Test-Path $Server)) { throw 'llama-server.exe is not in the downloaded file.' }
    Good 'Installed (its SHA-256 matches).'
}
$Results['Model server'] = $LlamaBuild

# -- 3. the model ---------------------------------------------------------------------
Head "3. The language model ($ModelFile, 5.7 GB)"
$ModelDir = [IO.Path]::Combine($Base, 'models')
New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
$Model = [IO.Path]::Combine($ModelDir, $ModelFile)
if ((Test-Path $Model) -and ((Get-Item $Model).Length -eq $ModelBytes)) {
    Say 'Already here; checking it (a minute or two)...'
}
else { Say 'Downloading. This can take an hour or more; if it stops, run Setup again and it carries on.' }
Fetch $ModelUrl $Model $ModelSha
Good 'In place (its SHA-256 matches the model Qualcite was measured with).'
$Results['Language model'] = $ModelFile

# -- 4. ffmpeg (optional) ---------------------------------------------------------------
Head '4. ffmpeg (only for making audio files with word_to_vtt)'
try {
    # What an earlier run of Setup put here is used, whether or not this window's Path knows of it yet
    # (a second run in the same window fetched all of it again: seen in Windows Sandbox, 4.2.4).
    $ffDir = [IO.Path]::Combine($Base, 'ffmpeg')
    $ffLinks = [IO.Path]::Combine($env:LOCALAPPDATA, 'Microsoft', 'WinGet', 'Links')
    $ffHave = $null
    if (Test-Path $ffDir) { $ffHave = Get-ChildItem -Path $ffDir -Recurse -Filter ffmpeg.exe | Select-Object -First 1 }
    if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Good 'Already here.' }
    elseif ($ffHave) { Add-UserPath $ffHave.DirectoryName; Good 'Already here.' }
    elseif (Test-Path ([IO.Path]::Combine($ffLinks, 'ffmpeg.exe'))) { $env:Path = $env:Path + ';' + $ffLinks; Good 'Already here.' }
    else {
        $done = $false
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Run 'winget' @('install', '--id', 'Gyan.FFmpeg', '--exact', '--scope', 'user', '--silent',
                           '--accept-package-agreements', '--accept-source-agreements') | Out-Null
            $links = [IO.Path]::Combine($env:LOCALAPPDATA, 'Microsoft', 'WinGet', 'Links')
            if (Test-Path ([IO.Path]::Combine($links, 'ffmpeg.exe'))) { $env:Path = $env:Path + ';' + $links; $done = $true }
        }
        if (-not $done) {
            $zip = [IO.Path]::Combine($Downloads, 'ffmpeg-release-essentials.zip')
            $shaFile = $zip + '.sha256'
            if (Test-Path $zip) { Remove-Item -Force $zip }
            & curl.exe -L --fail -s -o $shaFile ($FfmpegUrl + '.sha256')
            $want = (Get-Content $shaFile -Raw).Trim().Split(' ')[0].ToLower()
            Fetch $FfmpegUrl $zip $want
            $dir = [IO.Path]::Combine($Base, 'ffmpeg')
            if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
            Expand-Archive -Path $zip -DestinationPath $dir
            $bin = Get-ChildItem -Path $dir -Recurse -Filter ffmpeg.exe | Select-Object -First 1
            Add-UserPath $bin.DirectoryName
        }
        if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Good 'Installed.' } else { throw 'not found after installing' }
    }
    $Results['ffmpeg'] = 'installed'
} catch {
    Warn "ffmpeg was not installed ($($_.Exception.Message)). Qualcite runs without it; only word_to_vtt --audio needs it."
    $Results['ffmpeg'] = 'not installed (optional)'
}

# -- 5. tell Qualcite where they are ----------------------------------------------------
Head '5. Telling Qualcite where the server and the model are'
# It ends by asking the server, which is not running yet, so its own exit code is not the test.
$r = Run $Python @('-B', [IO.Path]::Combine($Here, 'app', 'qualcite.py'), 'model', '--setup', '--server', $Server, '--model-file', $Model)
if ($r.Out -notmatch 'can start the server itself\s+yes') {
    Say $r.Out
    throw 'Qualcite did not take the places of the server and the model. See the messages above.'
}
Good 'Done. Qualcite starts and stops the model server itself when it needs it.'
$Results['Qualcite settings'] = 'done'

# -- 6. O: for Gatehouse ----------------------------------------------------------------
Head '6. Drive O: for Gatehouse (optional)'
if ($roots.Count -eq 0) {
    Warn 'Skipped: OneDrive was not found. For Gatehouse, choose a folder for its settings on Qualcite''s Settings page.'; $Results['Drive O:'] = 'skipped (no OneDrive)'
} elseif (Test-Path 'O:\') {
    $subst = (Run 'subst' @()).Out
    if (($subst -match ('O:\\: => ' + [regex]::Escape($roots[0]))) -or (Same-Folder 'O:\' $roots[0])) { Good 'O: is already OneDrive.'; $Results['Drive O:'] = 'already OneDrive' }
    else {
        Warn 'O: is already used for something else. For Gatehouse, choose another folder for its settings on Qualcite''s Settings page (card Gatehouse: the outside AI). The rest of Qualcite needs nothing from O:.'
        $Results['Drive O:'] = 'in use by something else: choose a folder for Gatehouse in Settings'
    }
} else {
    Run 'subst' @('O:', $roots[0]) | Out-Null
    $startup = [IO.Path]::Combine([Environment]::GetFolderPath('Startup'), 'Qualcite-O-drive.cmd')
    # Written as UTF-8 with no mark at its head; where the OneDrive folder's name has a letter
    # outside ASCII ("OneDrive - Universite" with its accent), the code page is set first, or
    # the line would name a folder that is not there.
    $line = "@subst O: `"" + $roots[0] + "`""
    if ($roots[0] -match '[^\x20-\x7E]') { $line = "@chcp 65001 >nul`r`n" + $line }
    [IO.File]::WriteAllText($startup, $line + "`r`n", (New-Object Text.UTF8Encoding $false))
    Good "O: now stands for $($roots[0]), now and each time you sign in to Windows."
    $Results['Drive O:'] = 'mapped to OneDrive'
}

# -- 7. Desktop shortcut ----------------------------------------------------------------
Head '7. Desktop shortcut'
$lnk = [IO.Path]::Combine([Environment]::GetFolderPath('Desktop'), 'Qualcite.lnk')
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = [IO.Path]::Combine($Here, 'Qualcite.cmd')
$s.WorkingDirectory = $Here
$s.IconLocation = [IO.Path]::Combine($Here, 'images', 'Qualcite.ico')
$s.WindowStyle = 7
$s.Description = 'Qualcite'
$s.Save()
Good 'Qualcite is on the Desktop.'
$Results['Desktop shortcut'] = 'made'

# -- done -------------------------------------------------------------------------------
Head 'Finished'
foreach ($k in $Results.Keys) { Say ('   {0,-18} {1}' -f $k, $Results[$k]) }
Say ''
Say 'Start Qualcite from the shortcut on the Desktop.'
try { Stop-Transcript | Out-Null } catch { }
