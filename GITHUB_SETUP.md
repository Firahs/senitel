# GitHub Setup Guide for Senitel

This guide walks you through setting up and pushing the Senitel project to GitHub.

## Prerequisites

### 1. Install Git
Download and install Git from: https://git-scm.com/download/win

During installation:
- Choose "Use Git from the Windows Command Prompt" when asked
- Keep other defaults or customize as needed
- Complete the installation

### 2. Verify Installation
Open PowerShell and run:
```powershell
git --version
```

You should see: `git version X.X.X...`

### 3. Configure Git
```powershell
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

Verify:
```powershell
git config --global --list
```

### 4. Create GitHub Account (if needed)
- Go to https://github.com
- Sign up for a free account
- Verify your email

## Steps to Push to GitHub

### Step 1: Create a Repository on GitHub

1. Go to https://github.com/new
2. Repository name: `senitel` (or your preferred name)
3. Description: "Intrusion Detection & Prevention System with Telegram Bot"
4. Visibility: **Public** (for open source) or **Private** (for private use)
5. **DO NOT** initialize with README (we already have one)
6. Click "Create repository"

### Step 2: Initialize Local Git Repository

Open PowerShell and navigate to your project:

```powershell
cd "C:\Users\sa21i\OneDrive\Desktop\senitel"
git init
```

### Step 3: Add Files to Git

```powershell
git add .
```

Verify files staged:
```powershell
git status
```

Should show all files in green.

### Step 4: Create Initial Commit

```powershell
git commit -m "Initial commit: Senitel IDS/IPS system with Telegram bot control"
```

### Step 5: Connect to GitHub Repository

Replace `yourusername` with your GitHub username and `senitel` with your repo name:

```powershell
git remote add origin https://github.com/yourusername/senitel.git
```

Verify:
```powershell
git remote -v
```

Should show two lines with your GitHub URL.

### Step 6: Rename Branch (if needed)

Modern GitHub uses `main` as default. If needed:

```powershell
git branch -M main
```

### Step 7: Push to GitHub

```powershell
git push -u origin main
```

**First time only:** You may be prompted for credentials:
- GitHub username or email
- **Personal Access Token** (NOT your password)

#### Creating a Personal Access Token

If prompted for token:

1. Go to https://github.com/settings/tokens
2. Click "Generate new token"
3. Token name: `senitel-push`
4. Scopes: Select `repo` (full control of private repositories)
5. Expiration: 90 days (or as preferred)
6. Click "Generate token"
7. **Copy the token immediately** (you won't see it again)
8. Paste it in PowerShell when prompted

## Verify Push Was Successful

1. Go to https://github.com/yourusername/senitel
2. You should see all your files
3. Verify these specific files are present:
   - README.md (with full documentation)
   - .gitignore (Python/project files)
   - LICENSE (MIT license)
   - CONTRIBUTING.md
   - CHANGELOG.md
   - config/ folder with service files
   - senitel/ folder with .py files

## Next Steps: GitHub Settings

### 1. Add Repository Description

1. Go to your repository on GitHub
2. Click "Edit" (gear icon) on the right
3. Add description: "Intrusion Detection & Prevention System with Telegram Bot"
4. Add website (optional): Your project documentation URL
5. Add topics: `security`, `ids`, `ips`, `telegram`, `python`, `suricata`, `intrusion-detection`
6. Save

### 2. Enable Features (Optional)

1. Go to Settings → Features
2. Enable:
   - Issues (for bug reports)
   - Discussions (for questions)
   - Sponsorships (to accept donations)

### 3. Set Up Branch Protection (Optional)

1. Go to Settings → Branches
2. Add rule for `main` branch:
   - Require pull request reviews
   - Require status checks to pass
   - Require branches to be up to date

## Updating Your Repository

After making changes locally:

```powershell
cd "C:\Users\sa21i\OneDrive\Desktop\senitel"
git status           # See what changed
git add .            # Stage all changes
git commit -m "Describe your changes here"
git push             # Push to GitHub
```

## Important Notes

### Keep Secrets Safe

**NEVER commit these files:**
- `config.env` with BOT_TOKEN
- `blocked_ips.json`
- Personal API keys or tokens
- GeoIP database files

They're already in `.gitignore`, but double-check before committing.

### Update README.md

The README.md has placeholder text:
```markdown
https://github.com/yourusername/senitel
```

Update it with:
1. Your actual GitHub username
2. Your Telegram bot handle (if sharing)
3. Links to your documentation

Search for "yourusername" in README.md and update all occurrences.

## Troubleshooting

### "fatal: not a git repository"
```powershell
# Make sure you're in the right directory
cd "C:\Users\sa21i\OneDrive\Desktop\senitel"
git init
```

### "Authentication failed"
1. Verify your GitHub username/email is correct
2. Generate a new Personal Access Token
3. Use token instead of password

### "fatal: destination path exists and is not an empty directory"
Repository already initialized. Try:
```powershell
git status  # If this works, repo is ready
```

### Changes not showing on GitHub
```powershell
git push -u origin main  # Note: -u flag for first push
```

## Example Complete Workflow

```powershell
# 1. Install Git (one-time)
# Download from https://git-scm.com/download/win

# 2. Configure Git (one-time)
git config --global user.name "Your Name"
git config --global user.email "you@example.com"

# 3. Navigate to project
cd "C:\Users\sa21i\OneDrive\Desktop\senitel"

# 4. Initialize repository
git init

# 5. Add all files
git add .

# 6. Create initial commit
git commit -m "Initial commit: Senitel IDS/IPS system"

# 7. Add GitHub remote
git remote add origin https://github.com/yourusername/senitel.git

# 8. Push to GitHub
git push -u origin main
```

## What You Now Have

✅ Professional README.md with complete documentation
✅ MIT License file
✅ .gitignore for Python/project files
✅ Contributing guidelines
✅ Issue templates for bug reports and feature requests
✅ Changelog for version tracking
✅ All source code organized professionally

## GitHub Features Now Available

- Public repository for collaboration
- Issue tracking for bugs and features
- Pull requests for community contributions
- Discussions for questions and ideas
- GitHub Pages for documentation (optional)
- GitHub Actions for CI/CD (optional)

## Resources

- Git Documentation: https://git-scm.com/doc
- GitHub Guides: https://guides.github.com
- GitHub API: https://docs.github.com/en/rest

---

You're now ready to share your Senitel project with the world! 🚀
