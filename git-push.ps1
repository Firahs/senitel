#!/bin/bash
# Quick Git Setup and Push Script for Windows PowerShell
# Save as: git-push.ps1
# Usage: .\git-push.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Senitel GitHub Push Script" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if git is installed
$gitCheck = git --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Git is not installed!" -ForegroundColor Red
    Write-Host "Please download and install Git from: https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Git found: $gitCheck" -ForegroundColor Green
Write-Host ""

# Get repository information
$repoName = Read-Host "GitHub repository name (default: senitel)"
if ([string]::IsNullOrWhiteSpace($repoName)) { $repoName = "senitel" }

$gitHub = Read-Host "GitHub username (required)"
if ([string]::IsNullOrWhiteSpace($gitHub)) {
    Write-Host "❌ GitHub username is required!" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Repository: https://github.com/$gitHub/$repoName" -ForegroundColor Cyan
Write-Host ""

# Confirm settings
$confirm = Read-Host "Continue with push? (y/n)"
if ($confirm -ne 'y') {
    Write-Host "Cancelled." -ForegroundColor Yellow
    exit 0
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Step 1: Initialize Git Repository" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

git init
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Failed to initialize repository" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Step 2: Stage Files" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

git add .
Write-Host "✅ Files staged" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Step 3: Create Initial Commit" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

git commit -m "Initial commit: Senitel IDS/IPS system with Telegram bot control"
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Failed to create commit" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Initial commit created" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Step 4: Configure GitHub Remote" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

$remoteUrl = "https://github.com/$gitHub/$repoName.git"
Write-Host "Remote URL: $remoteUrl" -ForegroundColor Cyan

git remote add origin $remoteUrl
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Failed to add remote" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Remote configured" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Step 5: Push to GitHub" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "You may be prompted for credentials." -ForegroundColor Yellow
Write-Host "If asked for password, use a Personal Access Token from:" -ForegroundColor Yellow
Write-Host "https://github.com/settings/tokens" -ForegroundColor Cyan
Write-Host ""

git push -u origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "⚠️  Push failed. Check your credentials and try again." -ForegroundColor Yellow
    Write-Host "Make sure the repository exists on GitHub first." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "✅ SUCCESS! Repository Pushed to GitHub" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Your repository is now available at:" -ForegroundColor Green
Write-Host "https://github.com/$gitHub/$repoName" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Visit the URL above in your browser" -ForegroundColor White
Write-Host "2. Update README.md with your actual GitHub username" -ForegroundColor White
Write-Host "3. Add repository description and topics" -ForegroundColor White
Write-Host "4. Share with collaborators!" -ForegroundColor White
Write-Host ""
