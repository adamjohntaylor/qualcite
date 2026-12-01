# pull.ps1 - fetch the latest Qualcite commits from GitHub and apply them here.
# Run via Qualcite-UPDATE.cmd in the Qualcite folder (it bypasses the execution policy for this script only).
# Modelled on PDFSearch's tools\pull.ps1. Use it on a computer you did NOT commit from, or after a
# Claude session has pushed a change for you. Authentication comes from Git Credential Manager.
# Only the program is updated: projects, the locked store and config\projects.json are not in git
# and are never touched.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")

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

function Get-QualciteVersion {
    if (-not (Test-Path "app\qualcite.py")) { return "" }
    $m = [regex]::Match((Get-Content "app\qualcite.py" -Raw), '(?m)^VERSION\s*=\s*"([^"]+)"')
    if ($m.Success) { return $m.Groups[1].Value }
    return ""
}

$host.UI.RawUI.WindowTitle = "Qualcite - update from GitHub"
$branch = git rev-parse --abbrev-ref HEAD
Write-Host ""
Write-Host "Qualcite - update from GitHub" -ForegroundColor Cyan
Write-Host ("Repository: " + (git remote get-url origin))
Write-Host ("Branch:     " + $branch)
Write-Host ""

# 1. Refuse to pull over uncommitted local edits (run Qualcite-PUSH.cmd first, or discard them).
$changes = git status --porcelain --untracked-files=no
if ($changes) {
    Write-Host "You have uncommitted local changes:" -ForegroundColor Yellow
    git status --short --untracked-files=no
    Write-Host ""
    Write-Host "Commit and push them first (Qualcite-PUSH.cmd), or discard them, then run Qualcite-UPDATE.cmd again." -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 1
}

# 2. What is new on GitHub?
git fetch -q origin
if ($LASTEXITCODE -ne 0) { throw "git fetch failed (exit code $LASTEXITCODE)" }
$upstream = Invoke-GitQuiet @("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
if (-not $upstream) {
    # This copy has never been told which branch on GitHub it follows: tell it now.
    git branch -q ("--set-upstream-to=origin/" + $branch)
    if ($LASTEXITCODE -ne 0) { throw ("origin/" + $branch + " was not found on GitHub") }
}
$behind = [int](git rev-list --count 'HEAD..@{u}')
$ahead  = [int](git rev-list --count '@{u}..HEAD')

if ($behind -eq 0) {
    Write-Host "Already up to date with GitHub." -ForegroundColor Green
    if ($ahead -gt 0) {
        Write-Host ("This copy has " + $ahead + " commit(s) GitHub does not have: run Qualcite-PUSH.cmd to send them.") -ForegroundColor Yellow
    }
} else {
    Write-Host ("Pulling " + $behind + " new commit(s):") -ForegroundColor Cyan
    git log --oneline 'HEAD..@{u}'
    Write-Host ""
    $verBefore = Get-QualciteVersion
    $reqBefore = (git ls-tree HEAD tools/Install-pipeline-requirements.cmd) -join ''
    if ($ahead -gt 0) {
        Write-Host "This copy also has $ahead unpushed commit(s); rebasing them on top." -ForegroundColor Yellow
        git pull --rebase
    } else {
        git pull --ff-only
    }
    if ($LASTEXITCODE -ne 0) { throw "git pull failed (exit code $LASTEXITCODE) - resolve the conflict and try again" }
    Write-Host ""
    $verAfter = Get-QualciteVersion
    if ($verBefore -ne $verAfter) {
        Write-Host ("Updated: version " + $verBefore + " -> " + $verAfter + ".") -ForegroundColor Green
    } else {
        Write-Host ("Updated. Version " + $verAfter + ".") -ForegroundColor Green
    }
    Write-Host "If Qualcite is running, close its window and start it again to use the new version." -ForegroundColor Yellow
    $reqAfter = (git ls-tree HEAD tools/Install-pipeline-requirements.cmd) -join ''
    if ($reqBefore -ne $reqAfter) {
        Write-Host "tools\Install-pipeline-requirements.cmd changed - double-click it to install what Qualcite now needs." -ForegroundColor Yellow
    }
}

Write-Host ""
Read-Host "Press Enter to close"
