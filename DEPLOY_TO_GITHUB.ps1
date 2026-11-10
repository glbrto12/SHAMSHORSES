# Run in PowerShell INSIDE the project directory:
# powershell -ExecutionPolicy Bypass -File .\DEPLOY_TO_GITHUB.ps1
# This does not overwrite the remote branch or push customer data.
$ErrorActionPreference = 'Stop'
$remote = 'https://github.com/glbrto12/SHAMSHORSES.git'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git is not installed. Install Git for Windows first.' }
Set-Location $PSScriptRoot
if (-not (Test-Path '.git')) { git init; if ($LASTEXITCODE -ne 0) { throw 'git init failed' } }
$origin = git remote get-url origin 2>$null
if ($LASTEXITCODE -ne 0) { git remote add origin $remote }
elseif ($origin -ne $remote) { throw "Current origin is $origin. Check it manually before changing remotes." }
git branch -M main
if ($LASTEXITCODE -ne 0) { throw 'Could not set branch main' }
git add server.py site_render.py assets README_AR.md README_DEPLOY_AR.md render.yaml .gitignore .env.example START_WINDOWS.bat START_MAC_LINUX.sh DEPLOY_TO_GITHUB.ps1 data/.gitkeep uploads/.gitkeep
if ($LASTEXITCODE -ne 0) { throw 'git add failed' }
git status --short
git commit -m 'Prepare Shams Horses CMS for Render deployment'
if ($LASTEXITCODE -ne 0) { Write-Host 'Nothing to commit or check git user.name/user.email.' }
Write-Host 'Pushing to GitHub; login may be required through browser...'
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw 'Push rejected or failed. If the remote already has commits, clone it and copy these files, then push without force.' }
Write-Host 'SUCCESS: GitHub repository updated.'
