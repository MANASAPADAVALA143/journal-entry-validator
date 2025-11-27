# GitHub Setup Guide

## 📋 Step 1: Create GitHub Repository

1. Go to [GitHub.com](https://github.com) and sign in
2. Click the **"+"** icon in the top right → **"New repository"**
3. Repository name: `journal-entry-validator` (or your preferred name)
4. Description: `Production-ready journal entry validation system with anomaly detection`
5. Choose **Private** or **Public**
6. **DO NOT** initialize with README, .gitignore, or license (we already have these)
7. Click **"Create repository"**

## 🔗 Step 2: Connect Local Repository to GitHub

After creating the repository on GitHub, run these commands in your project directory:

```bash
cd "C:\Users\HCSUSER\Desktop\Journal Entry Validator"

# Add GitHub remote (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/journal-entry-validator.git

# Or if using SSH:
# git remote add origin git@github.com:YOUR_USERNAME/journal-entry-validator.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## 🔐 Step 3: Authentication

If you get authentication errors:

### Option A: Personal Access Token (Recommended)
1. Go to GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Click "Generate new token (classic)"
3. Give it a name: "Journal Entry Validator"
4. Select scopes: `repo` (full control)
5. Click "Generate token"
6. Copy the token
7. When pushing, use the token as your password:
   ```
   Username: YOUR_USERNAME
   Password: YOUR_TOKEN
   ```

### Option B: GitHub CLI
```bash
# Install GitHub CLI if not installed
# Then authenticate:
gh auth login
```

## 📤 Step 4: Push Your Code

```bash
# Make sure you're in the project directory
cd "C:\Users\HCSUSER\Desktop\Journal Entry Validator"

# Check status
git status

# Add any new changes
git add .

# Commit changes
git commit -m "Your commit message"

# Push to GitHub
git push origin main
```

## 🔄 Daily Workflow

```bash
# 1. Check status
git status

# 2. Add changes
git add .

# 3. Commit
git commit -m "Description of changes"

# 4. Push
git push origin main

# 5. Pull latest changes (if working with team)
git pull origin main
```

## 🌿 Branching (Optional)

```bash
# Create a new branch
git checkout -b feature/new-feature

# Make changes, then:
git add .
git commit -m "Add new feature"
git push origin feature/new-feature

# Merge back to main (on GitHub or locally)
git checkout main
git merge feature/new-feature
```

## 📝 Useful Commands

```bash
# View commit history
git log --oneline

# View remote repositories
git remote -v

# Update remote URL if needed
git remote set-url origin https://github.com/YOUR_USERNAME/journal-entry-validator.git

# Clone repository (on another machine)
git clone https://github.com/YOUR_USERNAME/journal-entry-validator.git
```

## ✅ Verification

After pushing, verify on GitHub:
1. Go to your repository page
2. You should see all your files
3. Check that `.gitignore` is working (node_modules, __pycache__ should NOT be visible)

## 🚨 Troubleshooting

### "Repository not found"
- Check that the repository name matches
- Verify you have access (if private repo)
- Check your authentication

### "Authentication failed"
- Use Personal Access Token instead of password
- Or set up SSH keys

### "Large file" errors
- Check `.gitignore` includes large files
- Remove large files: `git rm --cached large_file.csv`
- Commit the removal

---

**Need help?** Check GitHub documentation or contact your team lead.

