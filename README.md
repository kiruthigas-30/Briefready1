# BriefReady – AI-Powered Requirement Intelligence Platform

Full-stack BriefReady application consisting of:
- **`Frontend/`** — Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, GSAP scroll-linked hero experience, and interactive requirement workspace.
- **`backend/`** — Python 3.11+, FastAPI, SQLAlchemy, Alembic, JWT authentication, document extraction, AI requirement intelligence, clarification workflow, project brief generation, and PDF export.

## Quick Start

### 1. Start the Backend (`http://localhost:8000`)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Interactive API documentation is available at `http://localhost:8000/docs` and `http://localhost:8000/redoc`.

### 2. Start the Frontend (`http://localhost:3000`)

```powershell
cd Frontend
npm install
copy .env.example .env.local
npm run dev
```

Open `http://localhost:3000`.
