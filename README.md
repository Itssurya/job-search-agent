# AI Job Search Agent

A local Python agent that searches for Python/Machine Learning jobs from **LinkedIn**, **Wellfound**, **Naukri**, and **Indeed**, stores results in **Neon PostgreSQL**, filters relevant jobs using **Google Gemini** (free tier friendly) or **OpenAI**, and optionally applies to them via browser automation.

## Setup

```bash
cd /home/cartrabbit/Documents/project/job-search-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Create `.env`:

```bash
cp .env.example .env
```

Edit `.env` and set at least:
- `DATABASE_URL` (Neon connection string)
- **`GEMINI_API_KEY`** (recommended — [Google AI Studio](https://aistudio.google.com/apikey))
- Optional: `GEMINI_MODEL` (default `gemini-1.5-flash`), `FILTER_MAX_LLM_JOBS` (e.g. `25` to stay within free daily limits)
- Optional fallback: `OPENAI_API_KEY` if you set `AI_PROVIDER=openai` or leave no Gemini key

## Create / Upgrade DB table (Neon)

### Using migrations (recommended)

```bash
alembic -c alembic.ini upgrade head
```

### Without migrations (simple create)

```bash
python init_db.py
```

## Run

Run once:

```bash
python main.py --once
```

Search only:

```bash
python main.py --search-only
```

Search only + email newly found jobs (no OpenAI):

```bash
python main.py --search-only --email-search --email-top 20
```

**Only jobs posted in last 24 hours** (default: on). In `.env`:

```bash
PAST_24H_ONLY=true
```

- **LinkedIn**: uses URL filter `f_TPR=r86400` (past 24h).
- **Wellfound / Naukri**: parse "posted X hours/days ago" from the page and only keep jobs ≤ 24h. Set `PAST_24H_ONLY=false` to store all.

Location/work-mode filtering (optional). Add to `.env`:

```bash
LOCATION_ALLOW=chennai,bengaluru,bangalore,india
MODE_ALLOW=remote,hybrid
```

Filter only:

```bash
python main.py --filter-only --threshold 70
```

Apply to top N filtered jobs:

```bash
python main.py --apply 5 --threshold 70
```

Run daily at 9 AM (default) — **keeps the process running** (fine on your laptop, **not** for system `cron`):

```bash
python main.py
```

For **system crontab**, use a **one-shot** command that exits after the run (`--once`, `--cron-daily`, or `--search-only --email-search`). Do **not** use bare `python main.py` in cron — it never exits.

## Cron (recommended for local automation)

### Option A — **Recommended**: `scripts/run_cron_daily.sh` (search + email, **no Gemini/OpenAI**)

Sets `HOME`/`PATH` for Playwright and calls `main.py --cron-daily` once.

```bash
chmod +x /home/cartrabbit/Documents/project/job-search-agent/scripts/run_cron_daily.sh
crontab -e
```

Add (adjust paths to your machine):

```cron
0 9 * * * /home/cartrabbit/Documents/project/job-search-agent/scripts/run_cron_daily.sh >> /home/cartrabbit/Documents/project/job-search-agent/cron.log 2>&1
0 18 * * * /home/cartrabbit/Documents/project/job-search-agent/scripts/run_cron_daily.sh >> /home/cartrabbit/Documents/project/job-search-agent/cron_6pm.log 2>&1
```

Optional: `CRON_EMAIL_TOP=30` in the crontab line:

```cron
0 9 * * * CRON_EMAIL_TOP=30 /path/to/job-search-agent/scripts/run_cron_daily.sh >> /path/to/job-search-agent/cron.log 2>&1
```

`--cron-daily` emails **new** jobs after each run; if nothing new was inserted, it sends a **short digest** of recent unapplied jobs (so you still get a daily email when listings are quiet).

### Option B — Full pipeline once (uses Gemini/OpenAI filter if configured)

```cron
0 9 * * * cd /home/cartrabbit/Documents/project/job-search-agent && /home/cartrabbit/Documents/project/job-search-agent/.venv/bin/python main.py --once --email-top 20 --threshold 60 >> /home/cartrabbit/Documents/project/job-search-agent/cron_9am.log 2>&1
```

### Option C — Search + email new jobs only (no LLM; **no email** if zero new inserts)

```cron
0 9 * * * cd /home/cartrabbit/Documents/project/job-search-agent && /home/cartrabbit/Documents/project/job-search-agent/.venv/bin/python main.py --search-only --email-search --email-top 20 >> /home/cartrabbit/Documents/project/job-search-agent/cron_9am.log 2>&1
```

Email will be sent if you set `EMAIL_TO` and `SMTP_*` variables in `.env`.

## Single-user HTTP API (no login)

For a minimal “SaaS-shaped” host: one shared secret instead of accounts.

1. Install deps (includes FastAPI):

```bash
pip install -r requirements.txt
```

2. In `.env`, set a long random **`API_SECRET`** (and your usual `DATABASE_URL`, `EMAIL_TO`, `SMTP_*`, `JOB_KEYWORDS`, `LOCATION_ALLOW`, etc.).

3. Run the API:

```bash
uvicorn api_server:app --host 0.0.0.0 --port 8000
```

4. Trigger the same work as `--cron-daily` (scrape + email, **no LLM**):

```bash
curl -sS -H "Authorization: Bearer YOUR_API_SECRET" \
  -X POST "http://127.0.0.1:8000/v1/run/daily?email_top=20"
```

- `GET /health` is public (no token).
- If `API_SECRET` is empty, `POST /v1/run/daily` returns **503** (so you don’t accidentally expose open triggers).

**Hosted scheduling:** point [cron-job.org](https://cron-job.org), GitHub Actions, or Fly Machines cron at `POST https://your-host/v1/run/daily` with the `Authorization` header.

**Docker (Fly.io / any container host):** build with the included `Dockerfile` (Playwright image). Set secrets/env for `DATABASE_URL`, `API_SECRET`, email, and `PORT` if the platform provides it.

## Web dashboard (schedule + jobs + apply)

There is a small **React (Vite)** UI in `frontend/`:

- Edit **daily email times** (stored in Postgres `schedule_slots`)
- Browse jobs and trigger **Apply** (runs Playwright on the server)

### Backend env vars (Render)

- `API_SECRET` (same token you paste into the UI)
- `FRONTEND_ORIGIN` = comma-separated allowed origins; production: `https://your-app.vercel.app` (CORS). Local dev defaults include both `http://localhost:5173` and `http://127.0.0.1:5173`.
- **Local UI:** leave `VITE_API_URL` unset so the Vite dev server proxies `/api` and `/v1` to `http://127.0.0.1:8000` (avoids CORS). Start API: `uvicorn api_server:app --host 0.0.0.0 --port 8000`.
- `SCHEDULER_TZ` = e.g. `Asia/Kolkata` or `UTC` (must match what you expect for schedule times)

### DB migration (required once)

```bash
alembic -c alembic.ini upgrade head
```

This creates `schedule_slots` + `scheduler_fires` and seeds 09:00 + 18:00.

### “Run at the times I saved in the UI” (hosted)

Cron cannot read your UI. Instead, create **one** external cron (recommended: **every minute**) calling:

```text
POST https://<render-host>/v1/run/schedule-tick?email_top=20
Authorization: Bearer <API_SECRET>
```

The backend compares **current time in `SCHEDULER_TZ`** to enabled slots and runs `run_cron_daily` **at most once per minute** when a slot matches.

### Frontend (Vercel)

```bash
cd frontend
npm install
npm run build
```

Set Vercel env:

- `VITE_API_URL` = `https://<render-host>` (no trailing slash)

Deploy the `frontend/` folder as a static Vite site (Vercel detects Vite automatically).

**Security note:** the UI stores `API_SECRET` in `sessionStorage` (single-user convenience). Anyone with access to the deployed site can attempt logins; keep the URL private or add Vercel password protection.

# job-search-agent
