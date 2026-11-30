# HalalVerify XAI — Complete Unified Web + Mobile App & Public Online Deployment Guide

## Why This Solves Every Issue Permanently
Previously, running WordPress (`halal-verify-xai.local`) separately from FastAPI (`127.0.0.1:8000`) caused:
1. WordPress stripping/breaking `<script>` tags (`Ping` and image upload stopped working).
2. Chrome Private Network Access & VPN extensions blocking cross-port local requests.

Now, **FastAPI directly hosts the complete Web + Installable Mobile App (PWA)** on the exact same server & URL (`/`, `/manifest.json`, `/sw.js`, `/api/v1/...`). There is **zero CORS**, **zero Ping failure**, and **zero WordPress dependency**.

---

## Step 1: One-Click Local Setup (Takes 10 Seconds)
1. Extract all files from this ZIP directly into **`C:\halal-product-verification`** (so `web_portal`, `install_unified_web_app.py`, and `Dockerfile.public` sit inside `C:\halal-product-verification`).
2. Open PowerShell and run:
   ```powershell
   cd C:\halal-product-verification
   python install_unified_web_app.py
   ```
3. Start the server:
   ```powershell
   $env:PYTHONPATH="C:\halal-product-verification;C:\halal-product-verification\backend"
   python -m uvicorn main:app --app-dir backend --host 0.0.0.0 --port 8000
   ```
4. Open **`http://127.0.0.1:8000/`** in your browser — the status pill immediately turns green (**`AI Server Connected (Live)`**) and image scanning works out of the box!

---

## Step 2: Make It Public Online (Web + Mobile App)

### Option A: Permanent 24/7 Free Cloud Hosting (Hugging Face Spaces — 16GB RAM Free)
Hugging Face Spaces supports Docker with 16GB RAM for free (ideal for YOLO11 + EasyOCR):
1. Create a free account at **https://huggingface.co** and click **New Space**.
2. Name it `halal-verify-xai`, select **Docker** as the Space SDK, and click **Create Space**.
3. Replace your project's `Dockerfile` with `Dockerfile.public` (rename `Dockerfile.public` -> `Dockerfile`) and upload the contents of `C:\halal-product-verification` to the Space.
4. Once built, you get a permanent public HTTPS URL like:
   `https://<your-username>-halal-verify-xai.hf.space`
   - Open this URL on any laptop or smartphone browser -> full Web App works globally!
   - On Android/iPhone Chrome/Safari, tap **"Install App / Add to Home Screen"** -> installs as a standalone **Mobile App** on your phone!

### Option B: Instant Public URL From Your PC (No Cloud Upload Needed)
If you want an instant public HTTPS URL directly from your running PC during your presentation:
1. Keep FastAPI running on port `8000`.
2. Run Cloudflare's free instant tunnel (no account needed):
   ```powershell
   winget install Cloudflare.cloudflared
   cloudflared tunnel --url http://127.0.0.1:8000
   ```
3. Copy the generated `https://....trycloudflare.com` URL — anyone with that link can open the Web App, install the Mobile PWA, or connect the React Native/Flutter `mobile_app` to it!
