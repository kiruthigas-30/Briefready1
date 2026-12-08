# BriefReady Backend (FastAPI + MongoDB)

AI-Powered Requirement Intelligence Platform backend built with **FastAPI**, **MongoDB (`pymongo` `AsyncMongoClient`)**, **Pydantic v2**, **JWT + rotating HttpOnly cookies**, **ReportLab Unicode PDF / DOCX / Markdown exports**, and configurable LLM providers (**Gemini** / **OpenAI-compatible** with a clearly labeled deterministic baseline fallback).

## Project Structure

```text
backend/
├── app/
│   ├── main.py              # FastAPI factory, CORS, CSRF/security headers, Mongo error handlers, health probes
│   ├── core/                # Settings validation, bcrypt/JWT security, auth & Redis/memory rate-limiting, project/org RBAC
│   ├── database/            # AsyncMongoClient lifecycle, 21 collection schemas, validators & compound indexes
│   ├── schemas/             # Pydantic request & response schemas
│   ├── routers/             # 14 modular API routers under /api/* (incl. organizations & workspace dashboard/activity)
│   ├── services/            # Auth, AI analysis, extraction, ambiguity, conflict, clarification, brief, PDF/DOCX/MD, orgs, activity, files, email, jobs
│   └── utils/               # File upload validation, filename sanitization, text extraction (.txt, .md, .csv, .json, .pdf, .docx)
├── scripts/
│   └── migrate_sqlite_to_mongo.py  # Idempotent SQLite -> MongoDB migration utility (--verify-only supported)
├── tests/                   # Pytest + TestClient suite isolated to briefready_test
├── uploads/                 # Local storage for uploaded documents
├── Dockerfile               # Non-root python:3.11-slim runtime container
└── requirements.txt
```

## Setup & Startup (Windows PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit backend/.env with MONGODB_URL, MONGODB_DB_NAME, SECRET_KEY, and optional GEMINI_API_KEY
python -m uvicorn app.main:app --reload --port 8000
```

FastAPI automatically initializes all 21 collections, `$jsonSchema` validators, and unique/compound indexes on startup (or on `/health/ready` if MongoDB reconnects later).

API docs & health probes:
- Swagger UI: `http://localhost:8000/docs` (disabled automatically when `ENVIRONMENT=production` unless `ENABLE_API_DOCS=true`)
- ReDoc: `http://localhost:8000/redoc`
- Liveness / Readiness: `http://localhost:8000/health` and `http://localhost:8000/health/ready`

## Core Application Flows

- **Authentication**: `POST /api/auth/login` sets HttpOnly `briefready_access_token` (`Path=/`) and `briefready_refresh_token` (`Path=/api/auth`) cookies alongside returning a short-lived Bearer JWT. `POST /api/auth/refresh` performs atomic single-use rotation (`find_one_and_update`) and revokes the entire session family + bumps `token_version` if reuse is detected. State-changing cookie requests without `Authorization: Bearer` enforce CSRF Origin/Referer checks.
- **File Processing**: `POST /api/projects/{project_id}/conversations/upload` streams uploads up to `MAX_UPLOAD_SIZE_BYTES` (default 5 MB) in 64 KB chunks before validating extensions (`.txt`, `.md`, `.csv`, `.json`, `.pdf`, `.docx`), extracting normalized text in a worker thread (`<= 100` PDF pages), storing a sanitized file in `UPLOAD_DIR`, and recording a SHA-256 checksum in `uploaded_files`.
- **Requirement Analysis**: `POST /api/analysis/{project_id}` routes via `AI_PROVIDER` (`gemini`, `openai`, `auto`, or `deterministic_fallback`), retries transient 429/5xx errors respecting `Retry-After`, validates structured JSON output, computes requirement quality metrics & auxiliary signals, preserves manual requirement edits on `safe_merge`, and batch-persists versioned `analysis_runs` (`safe_merge`, `replace`, or `preview`).
- **Brief Generation & Multi-Format Export**: `POST /api/projects/{project_id}/brief/generate` compiles 16 sections with optimistic locking (`expected_version`), per-section regeneration, draft -> approved sign-off, version comparison, and restore; `GET /api/projects/{project_id}/brief/export?format=pdf|docx|markdown` renders bundled ReportLab `Vera` Unicode PDF (with numbered footers), DOCX, or Markdown streams.
- **Organizations, Collaboration & Activity**: `organizations`, `organization_members`, `organization_invitations` (hashed expiring tokens), `project_members` with effective project-scoped roles, and real `activity_logs` aggregated in `GET /api/workspace/dashboard`.

## MongoDB Atlas Network Access Reliability

- **Why ISP IP changes break connections**: Residential and mobile ISPs periodically reassign public IPv4 addresses. When your outbound IP rotates away from a `/32` entry in Atlas **Security -> Network Access**, TCP port `27017` still connects cleanly while the Atlas proxy terminates the TLS handshake with `[SSL: TLSV1_ALERT_INTERNAL_ERROR]`.
- **How to update Atlas allowlist**: Check your current IP (`https://api.ipify.org`), open **MongoDB Atlas -> Security -> Network Access -> Add IP Address**, add `<current-ip>/32`, and wait for status **Active**.
- **Production network security**: Avoid permanent `0.0.0.0/0` in production; bind a **static NAT gateway / egress IP** or use **VPC Peering / PrivateLink**. `app/database/connection.py` enforces strict `certifi` TLS verification (`tlsCAFile=certifi.where()`).

## Data Persistence & Backup / Restore

- **Docker volumes**: `docker-compose.yml` mounts `mongodb_data` (`/data/db`), `mongodb_configdb` (`/data/configdb`), and `uploads_data` (`/var/lib/briefready/uploads`).
- **Logical backup / restore**:
  ```bash
  mongodump --uri="$MONGODB_URL" --db=briefready --out=./backups/mongo_$(date +%F)
  mongorestore --uri="$MONGODB_URL" --db=briefready ./backups/mongo_YYYY-MM-DD/briefready
  ```
- **Docker volume backup**:
  ```bash
  docker compose exec -T mongodb mongodump --username="$MONGO_INITDB_ROOT_USERNAME" --password="$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase=admin --db=briefready --archive > briefready_backup.archive
  docker run --rm -v briefready1_uploads_data:/data -v "$PWD":/backup alpine tar czf /backup/uploads_backup.tar.gz -C /data .
  ```

## Running Tests & Compilation

Tests target the isolated `briefready_test` database and clear only test collections before/after each test:

```powershell
cd backend
.\venv\Scripts\python.exe -m compileall -q app scripts tests
.\venv\Scripts\pytest.exe -v
```
