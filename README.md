# BriefReady — AI-Powered Requirement Intelligence Platform

Full-stack **BriefReady** application converting unstructured client notes and specification documents into classified requirements, clarification workflows, versioned 16-section project briefs, collaborative workspaces, and PDF / DOCX / Markdown deliverables.

## 1. Architecture Overview

- **`Frontend/`**: Next.js 15 (App Router), React 19, TypeScript (`strict`), Tailwind CSS 3, GSAP ScrollTrigger 39-frame hero (`_000.jpg`–`_038.jpg`), botanical canvas backdrop, same-origin runtime API proxy (`/api/*`), and interactive collaborative workspace.
- **`backend/`**: Python 3.11+, FastAPI (14 routers), Pydantic v2, `pymongo` `AsyncMongoClient` (21 MongoDB collections with `$jsonSchema` validators and indexes), JWT + rotating HttpOnly refresh cookies, project-scoped RBAC, ReportLab Unicode PDF + DOCX + Markdown exports, and Gemini / OpenAI / deterministic analysis engine.
- **Infrastructure**: `docker-compose.yml`, `backend/Dockerfile`, `Frontend/Dockerfile`, and GitHub Actions CI ([.github/workflows/ci.yml](file:///c:/Users/kirut/Downloads/Briefready1/.github/workflows/ci.yml)).
- **API Contract Reference**: [docs/API_CONTRACT.md](file:///c:/Users/kirut/Downloads/Briefready1/docs/API_CONTRACT.md).

## 2. Prerequisites

- **Node.js 20+** (verified on `v24.11.0`) & npm
- **Python 3.11+**
- **MongoDB Atlas** cluster or **MongoDB 8** (`mongo:8` in Docker / local `mongod`)
- *(Optional for container deployment)* **Docker Desktop** / Docker Engine with Compose v2
- *(Optional for multi-worker rate limiting)* **Redis 7+**

## 3. Installation & Environment Setup

### Backend (`backend/.env`)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Key variables in `backend/.env` (see [backend/.env.example](file:///c:/Users/kirut/Downloads/Briefready1/backend/.env.example) and [backend/.env.production.example](file:///c:/Users/kirut/Downloads/Briefready1/backend/.env.production.example)):
- `MONGODB_URL` / `MONGODB_DB_NAME` (default `briefready`)
- `SECRET_KEY` (minimum 32 random bytes in production)
- `ENVIRONMENT` (`development` | `test` | `production`), `DEBUG` (`false` in production)
- `COOKIE_SECURE`, `COOKIE_SAMESITE` (`lax` | `strict` | `none`), `COOKIE_DOMAIN`, `CORS_ORIGINS`, `FRONTEND_APP_URL`
- `UPLOAD_DIR` (`./uploads` locally, `/var/lib/briefready/uploads` in Docker), `MAX_UPLOAD_SIZE_BYTES` (`5242880`)
- `AI_PROVIDER` (`gemini` | `openai` | `auto` | `deterministic_fallback`), `ALLOW_AI_FALLBACK`, `GEMINI_API_KEY`, `OPENAI_API_KEY`
- `EMAIL_PROVIDER` (`console` | `smtp` | `disabled`), `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME`, `SMTP_STARTTLS`, `REDIS_URL` (optional)

### Frontend (`Frontend/.env.local`)

```powershell
cd Frontend
npm ci
copy .env.example .env.local
```

- `NEXT_PUBLIC_API_URL=http://localhost:8000/api`
- `API_PROXY_TARGET=http://127.0.0.1:8000/api` (Docker uses `http://backend:8000/api`)

Never store database credentials or API keys in Frontend `.env*` files, and never overwrite existing `.env` / `.env.local` files during deployment.

## 4. Local Startup

### Backend (`http://localhost:8000`)

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend (`http://localhost:3000`)

```powershell
cd Frontend
npm run dev
```

Open `http://localhost:3000` (Swagger UI at `http://localhost:8000/docs` in development).

## 5. Gmail SMTP Email Integration Setup

BriefReady supports transactional emails for **Welcome messages**, **Email verification**, **Password resets**, **Security notifications**, and **Project activity updates** (project creation, requirement analysis completion, and brief generation).

### Step A: Enable Gmail 2-Step Verification
1. Sign in to your Google Account at <https://myaccount.google.com/security>.
2. Under **How you sign in to Google**, enable **2-Step Verification** (Google requires 2-Step Verification before App Passwords can be generated).

### Step B: Generate a Google App Password
1. Visit **App passwords** in your Google Account security settings (<https://myaccount.google.com/apppasswords>).
2. Enter an app name such as `BriefReady Backend` and click **Create**.
3. Copy the generated 16-character App Password (enter it into `SMTP_PASSWORD` without spaces). Never use your regular Gmail login password, and never commit `.env` files to Git.

### Step C: Configure `backend/.env`

```env
EMAIL_PROVIDER=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-gmail-address@gmail.com
SMTP_PASSWORD=your16charapppassword
SMTP_FROM_EMAIL=your-gmail-address@gmail.com
SMTP_FROM_NAME=BriefReady
SMTP_STARTTLS=true
SMTP_TIMEOUT_SECONDS=15
FRONTEND_APP_URL=http://localhost:3000
```

> **Production links & verification:** Set `ENVIRONMENT=production`, `FRONTEND_APP_URL=https://your-domain.com`, and `REQUIRE_EMAIL_VERIFICATION=true` in production hosting (e.g., Vercel / Render / Docker). Non-local `http://` app URLs are automatically upgraded to `https://` in production email links.

### Step D: Local Testing Without Sending Real Emails
- Keep `EMAIL_PROVIDER=console` in development or `ENVIRONMENT=test` for pytest. Outgoing messages are safely queued in memory and verified via mocked SMTP in tests without contacting Gmail.

### Common Gmail SMTP Errors & Solutions
- **`535 5.7.8 Username and Password not accepted` (`SMTPAuthenticationError`)**: You used your standard Gmail password instead of a 16-character Google App Password, or 2-Step Verification is disabled on the Gmail account.
- **Connection timed out (`TimeoutError`)**: Outbound port `587` (STARTTLS) may be blocked by a corporate firewall or local ISP; verify `SMTP_PORT=587`, `SMTP_STARTTLS=true`, and outbound TCP access to `smtp.gmail.com:587`.
- **Verification or reset link redirects to localhost in production**: Set `FRONTEND_APP_URL=https://your-production-domain.com` on the backend service.

## 6. Testing & Verification

- **Backend**:
  ```powershell
  cd backend
  .\venv\Scripts\python.exe -m compileall -q app scripts tests
  .\venv\Scripts\pytest.exe -v
  ```
- **Frontend**:
  ```powershell
  cd Frontend
  npm test
  npx tsc --noEmit
  npm run lint
  npm run build
  ```

## 7. Deployment

### Docker Compose (`mongo:8`)

```powershell
copy .env.example .env
copy backend\.env.example backend\.env
# Edit .env and backend\.env (set MONGO_INITDB_ROOT_PASSWORD and strong SECRET_KEY; for production set ENVIRONMENT=production, DEBUG=false, COOKIE_SECURE=true)
docker compose --env-file .env up --build -d
```

Optional Redis scaling profile:

```powershell
docker compose --env-file .env --profile scaling up --build -d
```

### Non-Docker Production Deployment

1. Run FastAPI with `ENVIRONMENT=production`, `DEBUG=false`, `COOKIE_SECURE=true`, `ENABLE_API_DOCS=false`, strong `SECRET_KEY`, and strict `CORS_ORIGINS` behind an HTTPS reverse proxy (`TRUST_PROXY_HEADERS=true`).
2. Build Frontend with `npm ci && npm run build` and serve with `npm run start`, setting `API_PROXY_TARGET` (or public `NEXT_PUBLIC_API_URL`) cleanly.
3. For MongoDB Atlas connectivity, whitelist a static egress IP or configure PrivateLink (`certifi` strict TLS is always enabled).

## 8. Troubleshooting

- **Atlas `[SSL: TLSV1_ALERT_INTERNAL_ERROR]`**: Public ISP IPv4 rotated off Atlas Network Access allowlist — add `<current-ip>/32` in MongoDB Atlas.
- **Session cookies disappearing locally**: Ensure browser accesses Frontend via `http://localhost:3000` (or `127.0.0.1:3000`) consistently; `client.ts` routes loopback requests through same-origin `/api/*`.
- **Docker Compose fails with missing `backend/.env` or password**: Ensure both root `.env` (`MONGO_INITDB_ROOT_PASSWORD`) and `backend/.env` exist and Docker Desktop is running.

See [backend/README.md](file:///c:/Users/kirut/Downloads/Briefready1/backend/README.md) and [Frontend/README.md](file:///c:/Users/kirut/Downloads/Briefready1/Frontend/README.md) for service-specific details.
