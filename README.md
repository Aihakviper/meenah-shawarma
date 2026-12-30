# Meenah Shawarma — Ordering, Operations & AI WhatsApp Platform

Full-stack ordering, manual bank transfer verification, raw material inventory tracking, bulk catering PDF invoicing, and AI WhatsApp intake platform built with **FastAPI**, **SQLAlchemy 2.x**, **PostgreSQL**, **ReportLab**, and **React (Vite PWA)**.

---

## Architecture Overview

- **Backend (`backend/`):** Modular FastAPI API with Alembic migrations (`0001_initial_schema`, `0002_raw_material_inventory`), branch-scoped RBAC (`super_admin`, `branch_manager`, `cashier`, `kitchen`), server-side pricing with location delivery zones, auto-deducted raw material recipes & movement ledger, ReportLab catering PDFs, Meta WhatsApp Cloud API webhook (HMAC + `wamid` dedupe + triage gatekeeper + decoupled Gemini/OpenAI extractor), and pluggable `local` / `s3` (Cloudflare R2 / Supabase Storage) adapter.
- **Frontend (`frontend/`):** Mobile-first React PWA (`< 100 KB` gzipped JS) with Storefront, Modifier customizer, Delivery Zone checkout, Bank Transfer & Receipt Upload, `/o/:code` WhatsApp AI draft confirmation, Staff Ops (Cashier Queue, Kitchen Board, Menu Stock Toggles, Raw Material Inventory Ledger, WhatsApp Review Inbox, Admin Setup CRUD), and Bulk Catering Invoice builder.

---

## 1. Local Development

### Backend (FastAPI + PostgreSQL)

```powershell
cd backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Configure local PostgreSQL credentials & JWT secret
Copy-Item .env.example .env

# Run migrations and seed Kano branch, delivery zones, menu, staff, and raw materials
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m scripts.seed

# Start API server (Swagger docs: http://127.0.0.1:8000/docs)
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

### Frontend (React PWA)

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. If FastAPI is not running yet, the frontend automatically falls back to interactive Demo Mode so you can preview or pitch offline.

### Run Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 2. Production Deployment (Recommended Stack)

### Step A — Object Storage (Cloudflare R2 or Supabase Storage)
1. Create a private bucket named `meenah-media` in Cloudflare R2 (10 GB free tier, zero egress fees).
2. Generate an R2 S3 API token and note:
   - `STORAGE_BACKEND=s3`
   - `STORAGE_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com`
   - `STORAGE_REGION=auto`
   - `STORAGE_BUCKET_NAME=meenah-media`
   - `STORAGE_ACCESS_KEY` / `STORAGE_SECRET_KEY`
3. Leave `STORAGE_PUBLIC_BASE_URL` blank to serve private presigned URLs automatically for receipts and PDFs.

### Step B — Backend API + PostgreSQL (Render Blueprint)
1. Push this repository to GitHub and connect it to [Render](https://render.com) using `render.yaml`.
2. Note on Render's PostgreSQL URL: Render provides `postgresql://...`; if needed, prefix with `postgresql+psycopg://` (or verify SQLAlchemy driver in `DATABASE_URL`).
3. Fill in the `sync: false` environment variables (`FRONTEND_BASE_URL`, `CORS_ORIGINS`, R2 keys, Meta WhatsApp tokens, `AI_API_KEY`).
4. `backend/entrypoint.sh` automatically runs `alembic upgrade head` on every deploy before starting Uvicorn.
5. Seed your initial branch & Super Admin once via Render Shell:
   ```bash
   SEED_STAFF_PASSWORD="YourStrongInitialPassword!" python -m scripts.seed
   ```
   Immediately rotate dev passwords and edit your real bank details, delivery zones, menu prices, and raw materials inside **Staff Ops → Admin Setup**.

### Step C — Frontend PWA (Vercel or Netlify)
1. Import `frontend/` as the root directory in Vercel (uses `frontend/vercel.json`) or Netlify (uses `frontend/public/_redirects`) so `/o/MS-XXXXXX` draft links route cleanly.
2. Set `VITE_API_BASE_URL=https://<your-render-api-domain>`.
3. Deploy and set your custom domain (e.g. `meenah.ng`) in both Vercel and Render's `FRONTEND_BASE_URL` / `CORS_ORIGINS`.

### Step D — Meta WhatsApp Cloud API Webhook
1. In the Meta Developer Console → WhatsApp → Configuration:
   - **Callback URL:** `https://<your-api-domain>/api/v1/webhooks/whatsapp`
   - **Verify Token:** exact value of `WHATSAPP_VERIFY_TOKEN`
2. Subscribe to the `messages` webhook field.
3. Set `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN`, and `WHATSAPP_PHONE_NUMBER_ID` in your backend environment.

---

## 3. Full-Stack Docker Compose (VPS / Self-Hosted)

```bash
# Set POSTGRES_PASSWORD in root .env and configure backend/.env first
docker compose up --build -d
```
