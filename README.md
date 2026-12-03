# Job Search Dashboard

A personal job board for finding junior tech roles and keeping track of applications. It collects listings from several sources, extracts structured job details, and gives you one list to search, bookmark, and update from a phone or computer.

## How it works

- Python collectors accept Telegram messages, public job-board listings, WhatsApp exports, and plain-text LinkedIn Job Alerts. The email importer takes alert text from standard input, so email access and scheduling can be configured separately.
- The ingestion pipeline uses listing URLs and normalized content to detect duplicates. The analyzer extracts fields such as experience and skills from supported job descriptions. New role categories can appear in the filters and statistics as listings are collected.
- FastAPI serves the React dashboard and reads from SQLite. Bookmarks and application statuses are stored in the same database, so devices using the same server see the same list.

## Run the demo on Windows

Use Python 3.13, Node.js 24, and pnpm 11. The demo uses fictional listings and runs without any account connections or API key.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
pnpm --dir dashboard install --frozen-lockfile
pnpm --dir dashboard run build

.\.venv\Scripts\python.exe main.py demo-jobs.db
$env:JOB_AGENT_DB_PATH = Join-Path (Get-Location) 'demo-jobs.db'
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open [the local dashboard](http://127.0.0.1:8000/) to search the sample listings, save one, or change an application status. For frontend development, keep the API running and use `pnpm --dir dashboard run dev` in another terminal.

## Use your own sources

Run the API without `JOB_AGENT_DB_PATH` to use the project’s default `jobs.db`. Copy `.env.example` to `.env` and configure the credentials and sources you intend to use. Collectors that analyze job descriptions require an OpenAI API key.

| Source | Local entry point |
| --- | --- |
| Telegram | `python telegram_qr_login.py`, then `python telegram_client.py --history-only --history-limit 5` |
| Public job boards | `python job_sites_collector.py --preset alljobs --preset drushim --pages 1 --max-total-new 10` |
| WhatsApp export | `python whatsapp_importer.py path/to/export.txt` |
| LinkedIn Job Alert | Pipe a plain-text alert to `python linkedin_alert_importer.py --entry-level-tech --save` |

The API assumes a trusted network and keeps one shared set of application records. For remote use, keep it behind a private connection. Keep your database, sessions, message exports, and credentials outside the repository.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover
```

The tests use mock analysis responses and temporary databases.
