# push.ps1 - commit any local changes to Qualcite and push them to GitHub.
# Run via Qualcite-PUSH.cmd in the Qualcite folder (it bypasses the execution policy for this script only).
# Modelled on PDFSearch's tools\push.ps1. Authentication comes from Git Credential Manager, so no
# token is needed here.
#
# Three things differ from PDFSearch:
#   - the version number is read from app\qualcite.py, and a commit message is "0.15.4: what changed";
#   - no tag is made (fixes are not released one by one with tags); a tag made by hand is pushed;
#   - nothing that could come from a study is ever committed (see the check below).

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

# Run git where a failure is an answer, not an error (a path absent from HEAD; no upstream yet).
function Invoke-GitQuiet {
    param([string[]]$GitArgs)
    $out = $null
    $prevEap = $ErrorActionPreference
    try {
        $ErrorActionPreference = "Continue"
        $out = & git @GitArgs 2>$null
        if ($LASTEXITCODE -ne 0) { $out = $null }
    } catch { $out = $null } finally { $ErrorActionPreference = $prevEap }
    return $out
}

$host.UI.RawUI.WindowTitle = "Qualcite - push to GitHub"
$branch = git rev-parse --abbrev-ref HEAD
Write-Host ""
Write-Host "Qualcite - push to GitHub" -ForegroundColor Cyan
Write-Host ("Repository: " + (git remote get-url origin))
Write-Host ("Branch:     " + $branch)
Write-Host ""

# 1. Anything uncommitted?
$changes = git status --porcelain
if ($changes) {
    Write-Host "Uncommitted changes:" -ForegroundColor Yellow
    git status --short
    Write-Host ""
    # The commit message is led by the version number from app\qualcite.py: "0.15.4" on its own if
    # Enter is pressed, or "0.15.4: <what you type>". A note appears if the number has not changed
    # since the last commit: right for a change to the log or the documents, but a change to the
    # program is meant to have a new number (see docs\CHANGELOG.md).
    $version = $null
    if (Test-Path "app\qualcite.py") {
        $m = [regex]::Match((Get-Content "app\qualcite.py" -Raw), '(?m)^VERSION\s*=\s*"([^"]+)"')
        if ($m.Success) { $version = $m.Groups[1].Value }
    }
    if ($version) {
        $committed = Invoke-GitQuiet @("show", "HEAD:app/qualcite.py")
        if ($committed -and ($committed -join "`n") -match ('(?m)^VERSION\s*=\s*"' + [regex]::Escape($version) + '"')) {
            Write-Host ("Note: app\qualcite.py still says " + $version + " - the last commit had the same number.") -ForegroundColor Yellow
        }
        $default = $version
        $msg = Read-Host "Commit message [$default] (type a note to append after the version)"
        if ([string]::IsNullOrWhiteSpace($msg)) { $msg = $default } else { $msg = $default + ": " + $msg.Trim() }
    } else {
        $default = "Update " + (Get-Date -Format "yyyy-MM-dd HH:mm")
        $msg = Read-Host "Commit message [$default]"
        if ([string]::IsNullOrWhiteSpace($msg)) { $msg = $default }
    }
    git add -A
    # Nothing from a study is ever committed. .gitignore already keeps these out; this is the second
    # lock, for a file that was added by force or a .gitignore that has been changed. Only names are
    # looked at, and only files being added or changed (a removal is always allowed).
    $staged = @(git diff --cached --name-only --diff-filter=d)
    $bad = @($staged | Where-Object {
        $_ -match '\.(vtt|mp4|m4a|mp3|wav|xlsx|qdpx)$' -or $_ -match '^scratch/' -or
        $_ -match '^config/projects\.json$' -or $_ -match '^config/archive/'
    })
    if ($bad.Count -gt 0) {
        git reset -q
        Write-Host ""
        Write-Host "Stopped: nothing was committed." -ForegroundColor Red
        Write-Host "These files look like study material or this computer's own settings, which never go to GitHub:" -ForegroundColor Red
        $bad | ForEach-Object { Write-Host ("    " + $_) }
        Write-Host "Move them out of the Qualcite folder (or see .gitignore), then run Qualcite-PUSH.cmd again."
        Write-Host ""
        Read-Host "Press Enter to close"
        exit 1
    }
    git commit -q -m $msg
    if ($LASTEXITCODE -ne 0) { throw "git commit failed (exit code $LASTEXITCODE)" }
    Write-Host ("Committed: " + $msg) -ForegroundColor Green
} else {
    Write-Host "Working tree clean - nothing new to commit."
}

# 2. Anything to push?
git fetch -q origin
if ($LASTEXITCODE -ne 0) { throw "git fetch failed (exit code $LASTEXITCODE)" }
$upstream = Invoke-GitQuiet @("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
if (-not $upstream) {
    # This copy has never been told which branch on GitHub it follows: say so once, with the push.
    Write-Host ("Pushing, and setting this copy to follow origin/" + $branch + " from now on...") -ForegroundColor Cyan
    git push -u --follow-tags origin $branch
    if ($LASTEXITCODE -ne 0) { throw "git push failed (exit code $LASTEXITCODE)" }
    Write-Host ""
    Write-Host "Pushed." -ForegroundColor Green
} else {
    $ahead  = [int](git rev-list --count '@{u}..HEAD')
    $behind = [int](git rev-list --count 'HEAD..@{u}')
    if ($behind -gt 0) {
        Write-Host ("GitHub has " + $behind + " commit(s) that this copy does not have:") -ForegroundColor Yellow
        git log --oneline 'HEAD..@{u}'
        Write-Host ""
        Write-Host "Run Qualcite-UPDATE.cmd first, then Qualcite-PUSH.cmd again. Your commit is safe here meanwhile." -ForegroundColor Yellow
        Write-Host ""
        Read-Host "Press Enter to close"
        exit 1
    }
    if ($ahead -eq 0) {
        Write-Host "GitHub is already up to date." -ForegroundColor Green
    } else {
        Write-Host ""
        Write-Host ("Pushing " + $ahead + " commit(s)...") -ForegroundColor Cyan
        git log --oneline '@{u}..HEAD'
        git push --follow-tags
        if ($LASTEXITCODE -ne 0) { throw "git push failed (exit code $LASTEXITCODE)" }
        Write-Host ""
        Write-Host "Pushed." -ForegroundColor Green
    }
}

Write-Host ""
Read-Host "Press Enter to close"
