# AnonTranscripts.ps1
# Runs every routine in this folder on this computer, with no AI involved:
#   Scan        reads the raw Zoom .vtt transcripts and writes Anonymisation_Review.xlsx
#   Build       copies the decisions you made in the review workbook into Anonymisation_Table.xlsx
#   Apply       applies the table and writes the *_anon.vtt files
#   Handover    says what is now waiting in the anonymised folder for an AI, makes everything
#               ready for both ways of handing it over, and ends by asking which you want:
#               C  Alternative 1, Claude: copies the sentence to say to the clipboard;
#               S  Alternative 2, the University's Spark AI: runs the Spark route now, in this
#                  window (naturalise, add to the project, code), using the chunk files it has cut;
#               U  (offered while Spark's dataset of coded examples is behind the coded project)
#                  leads you step by step through updating it in Spark.
#               The Spark route is scripts\spark\spark.py with spark.json. Text goes to Spark and
#               back by your own paste and copy; the routine contacts nothing.
#   UpdateWeb   after Claude, or the Spark route, has finished: identifiable project, local site, recordings
#               (scripts\web\update_web.py with update_web.json; the same as 5_UpdateWeb.bat)
#   BuildNVivo  an NVivo project file (.qdpx) with synchronised recordings
#               (scripts\nvivo\build_nvivo.py with build_nvivo.json; the same as 6_BuildNVivo.bat)
# The numbered files run these in order: 1_Scan, 2_Build, 3_Apply, 4_Handover (which hands the
# work to Claude or runs the Spark route), 5_UpdateWeb, 6_BuildNVivo. The menu (AnonTranscripts.bat) offers all six under the same numbers, and the
# other things this folder can do (check runs, the anonymised NVivo edition, the settings files).
# The Python scripts in .\scripts do the work; this file only asks the questions.
# Nothing here sends data anywhere. Console output is counts and file names only.

param(
    [ValidateSet('Menu', 'Scan', 'Build', 'Apply', 'Handover', 'UpdateWeb', 'BuildNVivo')]
    [string]$Mode = 'Menu'
)

$ErrorActionPreference = 'Continue'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$ScriptDir = Join-Path $Here 'scripts'
$SettingsPath = Join-Path $Here 'settings.json'
$WebScript = Join-Path (Join-Path $ScriptDir 'web') 'update_web.py'
$WebConfig = Join-Path $Here 'update_web.json'
$NVivoScript = Join-Path (Join-Path $ScriptDir 'nvivo') 'build_nvivo.py'
$NVivoConfig = Join-Path $Here 'build_nvivo.json'
$SparkScript = Join-Path (Join-Path $ScriptDir 'spark') 'spark.py'
$SparkConfig = Join-Path $Here 'spark.json'
$ReadmePath = Join-Path $Here 'README.txt'
$script:Asked = $false
$TableName = 'Anonymisation_Table.xlsx'
$ReviewName = 'Anonymisation_Review.xlsx'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONDONTWRITEBYTECODE = '1'

# ---------------------------------------------------------------- helpers

function Write-Head([string]$text) {
    Write-Host ''
    Write-Host ('== ' + $text + ' ==') -ForegroundColor Cyan
}

function Read-YesNo([string]$question, [bool]$default = $true) {
    $hint = '[y/N]'
    if ($default) { $hint = '[Y/n]' }
    $answer = Read-Host ($question + ' ' + $hint)
    if ([string]::IsNullOrWhiteSpace($answer)) { return $default }
    return $answer.Trim().ToLower().StartsWith('y')
}

function Clean-Path([string]$text) {
    if ($null -eq $text) { return '' }
    return $text.Trim().Trim('"').Trim("'").TrimEnd('\')
}

function Select-FolderDialog([string]$description, [string]$start) {
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $description
    $dialog.ShowNewFolderButton = $true
    if ($start -and (Test-Path -LiteralPath $start)) { $dialog.SelectedPath = $start }
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dialog.SelectedPath }
    return ''
}

function Select-FileDialog([string]$title, [string]$startFolder) {
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = $title
    $dialog.Filter = 'Excel workbook (*.xlsx)|*.xlsx'
    $dialog.CheckFileExists = $false
    $dialog.FileName = $TableName
    if ($startFolder -and (Test-Path -LiteralPath $startFolder)) { $dialog.InitialDirectory = $startFolder }
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dialog.FileName }
    return ''
}

function Load-Settings {
    $settings = @{ Folder = ''; Table = ''; Pattern = '*.vtt'; Out = '' }
    if (Test-Path -LiteralPath $SettingsPath) {
        try {
            $saved = Get-Content -LiteralPath $SettingsPath -Raw | ConvertFrom-Json
            foreach ($key in @('Folder', 'Table', 'Pattern', 'Out')) {
                if ($saved.$key) { $settings[$key] = [string]$saved.$key }
            }
        } catch {
            Write-Host 'settings.json could not be read; starting with no saved answers.' -ForegroundColor Yellow
        }
    }
    return $settings
}

function Save-Settings($settings) {
    $settings | ConvertTo-Json | Set-Content -LiteralPath $SettingsPath -Encoding UTF8
}

function Default-Table([string]$folder) {
    # 1. a table already in the transcript folder; 2. the pipeline layout
    #    (_anonymisation beside the folder); 3. a new one in the transcript folder.
    $inFolder = Join-Path $folder $TableName
    if (Test-Path -LiteralPath $inFolder) { return $inFolder }
    $parent = Split-Path -Parent $folder
    if ($parent) {
        $beside = Join-Path (Join-Path $parent '_anonymisation') $TableName
        if (Test-Path -LiteralPath $beside) { return $beside }
    }
    return $inFolder
}

# ---------------------------------------------------------------- questions

function Ask-Folder($settings) {
    while ($true) {
        Write-Host ''
        Write-Host 'Where are the raw Zoom transcripts (.vtt)?'
        if ($settings.Folder) { Write-Host ('  Enter = ' + $settings.Folder) -ForegroundColor DarkGray }
        $answer = Clean-Path (Read-Host '  Type or paste a folder, or B to browse')
        if (-not $answer) { $answer = $settings.Folder }
        elseif ($answer.ToLower() -eq 'b') { $answer = Select-FolderDialog 'Folder of raw Zoom .vtt transcripts' $settings.Folder }
        if ($answer -and (Test-Path -LiteralPath $answer -PathType Container)) {
            $answer = (Resolve-Path -LiteralPath $answer).ProviderPath
            if ($answer -ne $settings.Folder) {
                # a different folder: the old table and output answers no longer apply
                $settings.Table = ''
                $settings.Out = ''
            }
            $settings.Folder = $answer
            $count = @(Get-ChildItem -LiteralPath $answer -Filter '*.vtt' -File | Where-Object { $_.Name -notlike '*_anon.vtt' }).Count
            Write-Host ('  ' + $count + ' raw .vtt file(s) in that folder.') -ForegroundColor DarkGray
            return
        }
        Write-Host '  That folder was not found. Try again.' -ForegroundColor Yellow
    }
}

function Ask-Table($settings) {
    $default = $settings.Table
    if (-not $default) { $default = Default-Table $settings.Folder }
    while ($true) {
        Write-Host ''
        Write-Host ('Where is (or should be) ' + $TableName + '?')
        Write-Host ('  Enter = ' + $default) -ForegroundColor DarkGray
        $answer = Clean-Path (Read-Host '  Type or paste a path, or B to browse')
        if (-not $answer) { $answer = $default }
        elseif ($answer.ToLower() -eq 'b') { $answer = Select-FileDialog 'Anonymisation table' (Split-Path -Parent $default) }
        if (-not $answer) { continue }
        if (Test-Path -LiteralPath $answer -PathType Container) { $answer = Join-Path $answer $TableName }
        if ($answer -notlike '*.xlsx') {
            Write-Host '  The table must be an .xlsx file.' -ForegroundColor Yellow
            continue
        }
        $settings.Table = $answer
        if (Test-Path -LiteralPath $answer) { Write-Host '  Existing table found; its rows are kept.' -ForegroundColor DarkGray }
        else { Write-Host '  No table there yet; Build will create it.' -ForegroundColor DarkGray }
        return
    }
}

function Ask-Pattern($settings) {
    Write-Host ''
    Write-Host 'Which transcripts? Give a file-name pattern.'
    Write-Host '  *.vtt = all of them.   GMT20261117-*.vtt = only one day''s downloads.' -ForegroundColor DarkGray
    if ($settings.Pattern -match '[\\/]') { $settings.Pattern = ($settings.Pattern -split '[\\/]')[-1] }
    Write-Host ('  Enter = ' + $settings.Pattern) -ForegroundColor DarkGray
    $answer = Clean-Path (Read-Host '  Pattern')
    if (-not $answer) { $answer = $settings.Pattern }
    # A whole path may be pasted here. Only the file name is the pattern; the folder was asked for above.
    if ($answer -match '[\\/]') {
        $answer = ($answer -split '[\\/]')[-1]
        Write-Host ('  Using the file name only: ' + $answer) -ForegroundColor DarkGray
    }
    if (-not $answer) { $answer = '*.vtt' }
    if ($answer -notlike '*.vtt') { $answer = $answer + '.vtt' }
    $settings.Pattern = $answer
    $count = @(Get-ChildItem -LiteralPath $settings.Folder -Filter $settings.Pattern -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike '*_anon.vtt' }).Count
    if ($count -eq 0) {
        Write-Host ('  No transcript in ' + $settings.Folder + ' matches ' + $settings.Pattern + '.') -ForegroundColor Yellow
        Write-Host '  Check the transcript folder above, or choose F in the menu to change it.' -ForegroundColor Yellow
    } else {
        Write-Host ('  ' + $count + ' transcript(s) match.') -ForegroundColor DarkGray
    }
}

function Test-SameFolder([string]$a, [string]$b) {
    if (-not $a -or -not $b) { return $false }
    return ($a.TrimEnd('\').ToLower() -eq $b.TrimEnd('\').ToLower())
}

function Test-InsideFolder([string]$a, [string]$b) {
    if (-not $a -or -not $b) { return $false }
    return ($a.TrimEnd('\').ToLower().StartsWith($b.TrimEnd('\').ToLower() + '\'))
}

function Get-DefaultOut([string]$folder) {
    # The anonymised folder sits beside the transcripts folder: X_locked -> X_anonymised, otherwise X -> X_anonymised.
    $f = $folder.TrimEnd('\')
    if ($f.ToLower().EndsWith('_locked')) { return ($f.Substring(0, $f.Length - 7) + '_anonymised') }
    return ($f + '_anonymised')
}

function Ask-Out($settings) {
    $default = $settings.Out
    if (-not $default -or (Test-SameFolder $default $settings.Folder) -or (Test-InsideFolder $default $settings.Folder)) { $default = Get-DefaultOut $settings.Folder }
    while ($true) {
        Write-Host ''
        Write-Host 'Where should the anonymised *_anon.vtt files go? (A separate folder, not the raw transcripts or inside them.)'
        Write-Host ('  Enter = ' + $default) -ForegroundColor DarkGray
        $answer = Clean-Path (Read-Host '  Type or paste a folder, or B to browse')
        if (-not $answer) { $answer = $default }
        elseif ($answer.ToLower() -eq 'b') {
            $answer = Select-FolderDialog 'Folder for anonymised transcripts (not the raw transcript folder)' $settings.Folder
            if (-not $answer) { $answer = $default }
        }
        if ((Test-SameFolder $answer $settings.Folder) -or (Test-InsideFolder $answer $settings.Folder)) {
            Write-Host '  That is the folder holding the raw transcripts, or a folder inside it. The anonymised files' -ForegroundColor Yellow
            Write-Host '  must go in a separate folder beside it (for example Data_anonymised), so that folder' -ForegroundColor Yellow
            Write-Host '  alone can be connected to an AI. Press Enter to use the suggestion.' -ForegroundColor Yellow
            continue
        }
        $settings.Out = $answer
        return
    }
}

function Ask-All($settings) {
    Ask-Folder $settings
    Ask-Table $settings
    Ask-Pattern $settings
    Save-Settings $settings
    $script:Asked = $true
}

function Confirm-Asked($settings) {
    # The Part A steps need the folder, the table and the pattern. In the menu they are
    # asked for once, the first time a Part A step is chosen, not before the menu appears.
    if (-not $script:Asked) { Ask-All $settings }
}

# ---------------------------------------------------------------- python

function Find-Python {
    $candidates = @(@('py', '-3'), @('python'), @('python3'))
    foreach ($candidate in $candidates) {
        $exe = $candidate[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $pre = @($candidate | Select-Object -Skip 1)
        try {
            $version = & $exe @pre -c "import sys; print(sys.version_info[0] * 100 + sys.version_info[1])" 2>$null
            if ($LASTEXITCODE -eq 0 -and $version -and ([int]("$version".Trim()) -ge 308)) { return , $candidate }
        } catch { }
    }
    return $null
}

function Invoke-Python($python, [string[]]$arguments) {
    $python = @($python)
    $exe = $python[0]
    $pre = @($python | Select-Object -Skip 1)
    # Out-Host: show Python's output on screen instead of returning it to the caller
    & $exe @pre -B @arguments | Out-Host
    return ($LASTEXITCODE -eq 0)
}

function Test-Setup {
    foreach ($name in @('anon_table.py', 'anonymise_vtt.py', 'handover.py')) {
        if (-not (Test-Path -LiteralPath (Join-Path $ScriptDir $name))) {
            Write-Host ('Missing ' + (Join-Path $ScriptDir $name)) -ForegroundColor Red
            return $null
        }
    }
    $python = Find-Python
    if (-not $python) {
        Write-Host 'Python 3.8 or later was not found (tried: py -3, python, python3).' -ForegroundColor Red
        Write-Host 'Install it from python.org, tick "Add python.exe to PATH", then run this again.'
        return $null
    }
    $exe = $python[0]
    $pre = @($python | Select-Object -Skip 1)
    & $exe @pre -c "import openpyxl" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'The Python package openpyxl is not installed.' -ForegroundColor Yellow
        if (Read-YesNo 'Install it now (pip install openpyxl)?') {
            & $exe @pre -m pip install openpyxl | Out-Host
            & $exe @pre -c "import openpyxl" 2>$null
        }
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'openpyxl is still missing; cannot continue.' -ForegroundColor Red
            return $null
        }
    }
    return , $python
}

# ---------------------------------------------------------------- the steps

function Get-ReviewPath($settings) {
    return (Join-Path (Split-Path -Parent $settings.Table) $ReviewName)
}

function Test-WorkbookClosed([string]$path) {
    # Excel keeps a ~$ lock file beside an open workbook.
    $lock = Join-Path (Split-Path -Parent $path) ('~$' + (Split-Path -Leaf $path))
    while (Test-Path -LiteralPath $lock) {
        Write-Host ''
        Write-Host ((Split-Path -Leaf $path) + ' is open in Excel.') -ForegroundColor Yellow
        Write-Host 'Save it and close it, then press Enter (or type S to skip this step).'
        $answer = Read-Host
        if ($answer.Trim().ToLower() -eq 's') { return $false }
    }
    return $true
}

function Step-Scan($python, $settings, [bool]$offerOpen = $true) {
    Write-Head 'Scan: list speakers and candidate identifiers'
    $review = Get-ReviewPath $settings
    if (-not (Test-WorkbookClosed $review)) { return $false }
    if (-not (Test-WorkbookClosed $settings.Table)) { return $false }
    $ok = Invoke-Python $python @((Join-Path $ScriptDir 'anon_table.py'), 'scan', $settings.Folder,
        '--table', $settings.Table, '--review', $review, '--pattern', $settings.Pattern)
    if (-not $ok) {
        Write-Host 'Scan did not finish.' -ForegroundColor Red
        return $false
    }
    Write-Host ''
    Write-Host 'Next: fill in the yellow cells. Do the Speakers sheet first, then Build and Scan again;' -ForegroundColor Green
    Write-Host 'the speakers'' own names then drop off the Candidates sheet. Save and close before Build.' -ForegroundColor Green
    if ($offerOpen -and (Read-YesNo 'Open the review workbook in Excel now?')) { Start-Process -FilePath $review }
    return $true
}

function Step-Build($python, $settings) {
    Write-Head 'Build: copy your decisions into the table'
    $review = Get-ReviewPath $settings
    if (-not (Test-Path -LiteralPath $review)) {
        Write-Host ('No review workbook at ' + $review + '. Run Scan first.') -ForegroundColor Yellow
        return $false
    }
    if (-not (Test-WorkbookClosed $review)) { return $false }
    if (-not (Test-WorkbookClosed $settings.Table)) { return $false }
    $ok = Invoke-Python $python @((Join-Path $ScriptDir 'anon_table.py'), 'build',
        '--table', $settings.Table, '--review', $review)
    if (-not $ok) {
        Write-Host 'Build did not finish.' -ForegroundColor Red
        return $false
    }
    $check = Join-Path (Join-Path (Split-Path -Parent $settings.Table) 'audit') 'table_check.md'
    if (Test-Path -LiteralPath $check) {
        Write-Host ''
        Write-Host 'If the line above reports conflicts or shared first names, the details are in table_check.md.'
        if (Read-YesNo 'Open table_check.md in Notepad?' $false) { Start-Process -FilePath 'notepad.exe' -ArgumentList ('"' + $check + '"') }
    }
    return $true
}

function Step-Apply($python, $settings) {
    Write-Head 'Apply: write the anonymised transcripts'
    if (-not (Test-Path -LiteralPath $settings.Table)) {
        Write-Host ('No table at ' + $settings.Table + '. Run Scan and Build first.') -ForegroundColor Yellow
        return $false
    }
    if (-not $settings.Out -or (Test-SameFolder $settings.Out $settings.Folder)) {
        Ask-Out $settings
        Save-Settings $settings
    }
    if (-not (Test-WorkbookClosed $settings.Table)) { return $false }
    $ok = Invoke-Python $python @((Join-Path $ScriptDir 'anonymise_vtt.py'), $settings.Folder,
        '--table', $settings.Table, '--out', $settings.Out, '--pattern', $settings.Pattern)
    if (-not $ok) {
        Write-Host 'Apply did not finish.' -ForegroundColor Red
        return $false
    }
    Write-Host ''
    Write-Host 'Read the *_anon.vtt files yourself before any AI does: whatever the table missed is still in them.' -ForegroundColor Green
    Write-Host 'NOT WRITTEN means a speaker is missing from the table: Scan, fill in the Speakers sheet, Build.'
    if (Read-YesNo 'Open the output folder?' $false) { Start-Process -FilePath 'explorer.exe' -ArgumentList ('"' + $settings.Out + '"') }
    Write-Host ''
    Write-Host 'Next: 4_Handover.bat (or 4 in the menu) says what to do next, by Claude or by Spark.' -ForegroundColor Green
    return $true
}

function Test-AnonFolder($settings) {
    # Step 4 works in the anonymised folder, which Apply has already been told.
    if (-not $settings.Out -or -not (Test-Path -LiteralPath $settings.Out -PathType Container)) {
        if (-not $settings.Folder) {
            Write-Host 'The anonymised folder is not known yet. Run 3_Apply.bat first.' -ForegroundColor Yellow
            return $false
        }
        Ask-Out $settings
        Save-Settings $settings
    }
    if (-not (Test-Path -LiteralPath $settings.Out -PathType Container)) {
        Write-Host ('There is no folder ' + $settings.Out + ' yet. Run 3_Apply.bat first.') -ForegroundColor Yellow
        return $false
    }
    return $true
}

function Step-SparkRun($python, $settings) {
    # Alternative 2: naturalise, add to the project and code, straight through, with Spark.
    Write-Head 'Spark route: naturalise, add to the project, code'
    if (-not (Test-Path -LiteralPath $SparkScript)) {
        Write-Host ('Missing ' + $SparkScript) -ForegroundColor Red
        return $false
    }
    $sargs = @($SparkScript, 'run', $settings.Out)
    if (Test-Path -LiteralPath $SparkConfig) { $sargs += @('--config', $SparkConfig) }
    Write-Host 'Keep Spark open in your browser beside this window. Only anonymised text is pasted into it.' -ForegroundColor DarkGray
    $ok = Invoke-Python $python $sargs
    if (-not $ok) {
        Write-Host 'The Spark route did not finish. The lines above say why.' -ForegroundColor Red
    }
    return $ok
}

function Step-Handover($python, $settings) {
    Write-Head 'Handover: what is waiting for an AI, and the two ways to hand it over'
    if (-not (Test-AnonFolder $settings)) { return $false }
    $script = Join-Path $ScriptDir 'handover.py'
    $hargs = @($script, $settings.Out)
    # the raw transcripts folder, so a transcript that Apply did not write is reported too
    if ($settings.Folder -and (Test-Path -LiteralPath $settings.Folder -PathType Container)) {
        $hargs += @('--transcripts', $settings.Folder)
        if ($settings.Table) { $hargs += @('--table', $settings.Table) }
    }
    $ok = Invoke-Python $python $hargs
    if (-not $ok) {
        Write-Host 'Handover could not read the anonymised folder.' -ForegroundColor Red
        return $false
    }
    # Alternative 2: cut the chunk files for Spark and say how to use them
    $python = @($python)
    $exe = $python[0]
    $pre = @($python | Select-Object -Skip 1)
    $waiting = 0
    $behind = $false
    if (Test-Path -LiteralPath $SparkScript) {
        $sargs = @($SparkScript, 'prepare', $settings.Out)
        $wargs = @($SparkScript, 'waiting', $settings.Out)
        if (Test-Path -LiteralPath $SparkConfig) {
            $sargs += @('--config', $SparkConfig)
            $wargs += @('--config', $SparkConfig)
        }
        if (Invoke-Python $python $sargs) {
            try {
                $counts = @(((& $exe @pre -B @wargs | Out-String).Trim()) -split '\s+')
                $waiting = [int]$counts[0]
                if ($counts.Count -gt 1) { $behind = ($counts[1] -eq '1') }
            } catch { $waiting = 0 }
        } else {
            Write-Host 'Alternative 2 (Spark) could not be prepared. Alternative 1 is not affected.' -ForegroundColor Yellow
        }
    }
    # Alternative 1: the sentence for Claude
    $say = ''
    try { $say = (& $exe @pre -B $script $settings.Out '--prompt-only' | Out-String).Trim() } catch { $say = '' }
    if (-not $say -and $waiting -le 0 -and -not $behind) { return $true }
    # which alternative?
    Write-Host ''
    if ($say -or $waiting -gt 0) { Write-Host 'WHICH ALTERNATIVE?' -ForegroundColor Cyan }
    else { Write-Host 'ONE THING IS OUTSTANDING' -ForegroundColor Cyan }
    if ($say) { Write-Host '  C      Claude: copy the sentence for Claude to the clipboard (Alternative 1)' }
    if ($waiting -gt 0) { Write-Host '  S      Spark: start the Spark route now, in this window (Alternative 2)' }
    if ($behind) { Write-Host '  U      Update the dataset in Spark first: it is behind the coded project (leads you through it)' }
    Write-Host '  Enter  decide later (run 4_Handover.bat again when you have)'
    $choice = (Read-Host 'Choose').Trim().ToLower()
    if ($choice -eq 'c' -and $say) {
        try {
            Set-Clipboard -Value $say
            Write-Host 'Copied. Paste it into Claude.' -ForegroundColor Green
        } catch {
            Write-Host 'Could not reach the clipboard; type the sentence shown above.' -ForegroundColor Yellow
        }
    } elseif ($choice -eq 's' -and $waiting -gt 0) {
        Step-SparkRun $python $settings | Out-Null
    } elseif ($choice -eq 'u' -and $behind) {
        $uargs = @($SparkScript, 'dataset', $settings.Out)
        if (Test-Path -LiteralPath $SparkConfig) { $uargs += @('--config', $SparkConfig) }
        Invoke-Python $python $uargs | Out-Null
        if ($say -or $waiting -gt 0) {
            Write-Host ''
            Write-Host 'Run 4_Handover.bat again to choose C (Claude) or S (Spark) for the waiting interview.' -ForegroundColor Green
        }
    }
    return $true
}

function Invoke-Routine($python, [string]$script, [string]$config, [string[]]$extra, [string]$name, [string]$bat) {
    # Part C routines: each has its own settings file (.json) in this folder.
    if (-not (Test-Path -LiteralPath $script)) {
        Write-Host ('Missing ' + $script) -ForegroundColor Red
        return $false
    }
    if (-not (Test-Path -LiteralPath $config)) {
        Write-Host ('Missing ' + $config + ' (the settings file for ' + $name + ').') -ForegroundColor Red
        return $false
    }
    $rargs = @($script, '--config', $config)
    if ($extra) { $rargs += $extra }
    $ok = Invoke-Python $python $rargs
    if (-not $ok) {
        Write-Host ($name + ' did not finish. The lines above say why; ' + $bat + ' runs the same step.') -ForegroundColor Red
    }
    return $ok
}

function Step-UpdateWeb($python, [bool]$checkOnly = $false) {
    if ($checkOnly) { Write-Head 'Update web, check only: what would change (nothing is changed)' }
    else { Write-Head 'Update web: identifiable project, local site, recordings' }
    Write-Host 'Run this after Claude, or the Spark route, has finished (step 4). No AI takes part.' -ForegroundColor DarkGray
    $extra = @()
    if ($checkOnly) { $extra = @('--check') }
    $ok = Invoke-Routine $python $WebScript $WebConfig $extra 'Update web' '5_UpdateWeb.bat'
    if ($ok -and -not $checkOnly) {
        Write-Host ''
        Write-Host 'Next, if you want the NVivo project file: 6_BuildNVivo.bat (or 6 in the menu).' -ForegroundColor Green
    }
    return $ok
}

function Step-BuildNVivo($python, [string]$edition = '', [bool]$checkOnly = $false) {
    $label = 'identifiable edition (as set in build_nvivo.json)'
    if ($edition -eq 'anonymised') { $label = 'anonymised edition' }
    if ($checkOnly) { Write-Head ('Build NVivo, check only, ' + $label + ' (no file is written)') }
    else { Write-Head ('Build NVivo: project file with synchronised recordings, ' + $label) }
    Write-Host 'Run this after 5 Update web: it builds from the coded project that step leaves. No AI takes part.' -ForegroundColor DarkGray
    $extra = @()
    if ($edition) { $extra += @('--edition', $edition) }
    if ($checkOnly) { $extra += @('--check') }
    $ok = Invoke-Routine $python $NVivoScript $NVivoConfig $extra 'Build NVivo' '6_BuildNVivo.bat'
    if ($ok -and -not $checkOnly) {
        Write-Host ''
        Write-Host 'In NVivo: open the .qdpx and save the converted project to a local folder (D:), not OneDrive.' -ForegroundColor Green
        if ($edition -ne 'anonymised') {
            Write-Host 'The identifiable edition and the NVivo project made from it hold real names: never connect their folders to an AI.' -ForegroundColor Green
        }
    }
    return $ok
}

function Show-RoutineSettings {
    # The settings files of the Spark route and of Part C, shown as they are. They hold names only.
    foreach ($pair in @(@('Spark route', $SparkConfig), @('Update web', $WebConfig), @('Build NVivo', $NVivoConfig))) {
        Write-Host ''
        Write-Host ($pair[0] + ': ' + $pair[1]) -ForegroundColor Cyan
        if (Test-Path -LiteralPath $pair[1]) { Get-Content -LiteralPath $pair[1] | ForEach-Object { Write-Host ('  ' + $_) } }
        else { Write-Host '  (not found)' -ForegroundColor Yellow }
    }
    Write-Host ''
    if (Read-YesNo 'Open one of them in Notepad to change it?' $false) {
        $which = (Read-Host '  P = spark.json, W = update_web.json, N = build_nvivo.json').Trim().ToLower()
        $target = ''
        if ($which -eq 'p') { $target = $SparkConfig }
        elseif ($which -eq 'w') { $target = $WebConfig }
        elseif ($which -eq 'n') { $target = $NVivoConfig }
        if ($target -and (Test-Path -LiteralPath $target)) { Start-Process -FilePath 'notepad.exe' -ArgumentList ('"' + $target + '"') }
    }
}

function Show-Settings($settings) {
    Write-Host ''
    Write-Host 'Part A answers (settings.json):' -ForegroundColor DarkGray
    Write-Host ('  Transcripts : ' + $settings.Folder)
    Write-Host ('  Pattern     : ' + $settings.Pattern)
    Write-Host ('  Table       : ' + $settings.Table)
    $review = '(set with the table)'
    if ($settings.Table) { $review = Get-ReviewPath $settings }
    Write-Host ('  Review      : ' + $review)
    $out = $settings.Out
    if (-not $out -and $settings.Folder) { $out = (Get-DefaultOut $settings.Folder) + '  (asked at first Apply)' }
    if (-not $out) { $out = '(asked at first Apply)' }
    Write-Host ('  Output      : ' + $out)
}

# ---------------------------------------------------------------- main

Write-Host 'AnonTranscripts: from Zoom download to anonymised transcript, site and NVivo file (no AI involved)' -ForegroundColor Cyan
Write-Host 'The review workbook, the table, the audit folder, the site and the identifiable NVivo file hold real names.' -ForegroundColor DarkGray

$python = Test-Setup
if (-not $python) {
    Read-Host 'Press Enter to close' | Out-Null
    exit 1
}

$settings = Load-Settings
# Scan, Build and Apply ask for the folder, the table and the pattern. Handover needs only the
# anonymised folder, which Apply has already been told; so do the Spark steps. UpdateWeb and BuildNVivo read their own
# settings files. The menu asks when a Part A step is first chosen.
if ($Mode -in @('Scan', 'Build', 'Apply')) { Ask-All $settings }

switch ($Mode) {
    'Scan' { Step-Scan $python $settings | Out-Null }
    'Build' {
        if (Step-Build $python $settings) {
            if (Read-YesNo 'Scan again now, so decided items drop off the review workbook?') { Step-Scan $python $settings | Out-Null }
        }
    }
    'Apply' {
        Ask-Out $settings
        Save-Settings $settings
        Step-Apply $python $settings | Out-Null
    }
    'Handover' { Step-Handover $python $settings | Out-Null }
    'UpdateWeb' { Step-UpdateWeb $python | Out-Null }
    'BuildNVivo' { Step-BuildNVivo $python | Out-Null }
    'Menu' {
        while ($true) {
            Show-Settings $settings
            Write-Host ''
            Write-Host 'PART A   you, no AI: raw transcript to anonymised transcript' -ForegroundColor Cyan
            Write-Host '  1  Scan         (make or refresh Anonymisation_Review.xlsx)'
            Write-Host '  2  Build        (copy your decisions into the table)'
            Write-Host '  3  Apply        (write the *_anon.vtt files)'
            Write-Host '  4  Handover     (what is waiting; then C for Claude, or S to run the Spark route)'
            Write-Host '  A  All of Part A in one go: Build, Scan again, then Apply'
            Write-Host 'PART B   an AI, on anonymised text only: EITHER Claude OR Spark. Both start from 4 Handover.' -ForegroundColor Cyan
            Write-Host 'PART C   you, no AI: after Claude, or the Spark route, has finished' -ForegroundColor Cyan
            Write-Host '  5  Update web   (identifiable project, local site, recordings)'
            Write-Host '  6  Build NVivo  (NVivo project file with synchronised recordings, identifiable edition)'
            Write-Host '  C  Check the web update: what would change, changing nothing'
            Write-Host '  K  Check the NVivo build: counts only, no file written'
            Write-Host '  N  Build NVivo, anonymised edition (pseudonym text beside the real recordings)'
            Write-Host 'SETTINGS AND HELP' -ForegroundColor Cyan
            Write-Host '  F  Change the folder, table or pattern (Part A)'
            Write-Host '  O  Change the output folder (the anonymised folder)'
            Write-Host '  S  Show or edit the other settings (spark.json, update_web.json, build_nvivo.json)'
            Write-Host '  R  Open README.txt (the whole process, start to end)'
            Write-Host '  Q  Quit'
            $choice = (Read-Host 'Choose').Trim().ToLower()
            switch ($choice) {
                '1' { Confirm-Asked $settings; Step-Scan $python $settings | Out-Null }
                '2' { Confirm-Asked $settings; Step-Build $python $settings | Out-Null }
                '3' { Confirm-Asked $settings; Step-Apply $python $settings | Out-Null }
                '4' { Step-Handover $python $settings | Out-Null }
                'a' {
                    Confirm-Asked $settings
                    if (Step-Build $python $settings) {
                        if (Step-Scan $python $settings $false) { Step-Apply $python $settings | Out-Null }
                    }
                }
                '5' { Step-UpdateWeb $python | Out-Null }
                '6' { Step-BuildNVivo $python | Out-Null }
                'c' { Step-UpdateWeb $python $true | Out-Null }
                'k' { Step-BuildNVivo $python '' $true | Out-Null }
                'n' { Step-BuildNVivo $python 'anonymised' | Out-Null }
                'f' { Ask-All $settings }
                'o' {
                    if (-not $settings.Folder) { Ask-Folder $settings }
                    Ask-Out $settings
                    Save-Settings $settings
                }
                's' { Show-RoutineSettings }
                'r' {
                    if (Test-Path -LiteralPath $ReadmePath) { Start-Process -FilePath 'notepad.exe' -ArgumentList ('"' + $ReadmePath + '"') }
                    else { Write-Host 'README.txt was not found in this folder.' -ForegroundColor Yellow }
                }
                'q' { exit 0 }
                default { Write-Host 'Type 1 to 6, one of the letters shown, or Q.' -ForegroundColor Yellow }
            }
        }
    }
}

Write-Host ''
Read-Host 'Press Enter to close' | Out-Null
