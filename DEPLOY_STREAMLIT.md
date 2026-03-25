# Deploy to Streamlit Community Cloud

## Prerequisites

- Your project pushed to a **public** GitHub repository
- A free account at [share.streamlit.io](https://share.streamlit.io)
- Your OpenAI API key

## Step 1: Push to GitHub

```bash
cd ats-resume-tailor
git init
git add .
git commit -m "Initial commit"
gh repo create ats-resume-tailor --public --source=. --push
```

Or manually create a repo on github.com and push:

```bash
git remote add origin https://github.com/YOUR_USERNAME/ats-resume-tailor.git
git branch -M main
git push -u origin main
```

## Step 2: Deploy on Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Click **"Sign in with GitHub"**
3. Click **"New app"**
4. Fill in:
   - **Repository**: `YOUR_USERNAME/ats-resume-tailor`
   - **Branch**: `main`
   - **Main file path**: `app.py`
5. Click **"Deploy"**

Streamlit will install `requirements.txt` automatically and launch the app.

## Step 3: Add Your OpenAI API Key as a Secret

Your API key should NOT be in the code. Use Streamlit secrets:

1. In the Streamlit Cloud dashboard, click your deployed app
2. Click **"Settings"** (gear icon) → **"Secrets"**
3. Paste this:

```toml
OPENAI_API_KEY = "sk-your-key-here"
```

4. Click **"Save"**

The app already reads `OPENAI_API_KEY` from environment variables, so it will pick this up automatically. Users can also enter their own key in the sidebar.

## Step 4: Verify

Your app will be live at:

```
https://YOUR_USERNAME-ats-resume-tailor-app-XXXXX.streamlit.app
```

The exact URL is shown in the Streamlit Cloud dashboard after deployment.

## Troubleshooting

| Issue | Fix |
|---|---|
| Build fails | Check `requirements.txt` has all dependencies |
| App crashes on start | Check Streamlit Cloud logs (Manage app → Logs) |
| OpenAI errors | Verify your API key is correct in Secrets |
| "No module named X" | Add the missing package to `requirements.txt` and push |

## Optional: Custom Domain

1. In Streamlit Cloud dashboard → **Settings** → **General**
2. Set a custom subdomain like `ats-resume-tailor.streamlit.app`
