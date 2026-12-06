# BriefReady Backend (FastAPI)

AI-Powered Requirement Intelligence Platform backend built with **FastAPI**, **SQLAlchemy**, **Alembic**, **Pydantic**, **JWT**, and configurable LLM providers (**Gemini** / **OpenAI-compatible** with a clearly labeled deterministic baseline fallback).

## Project Structure

```
backend/
├── app/
│   ├── main.py              # FastAPI app, CORS, exception handlers, router registration
│   ├── core/                # Settings, bcrypt/JWT security, auth & rate-limit dependencies
│   ├── database/            # SQLAlchemy engine/session, declarative base, relational models
│   ├── schemas/             # Pydantic request & response schemas
│   ├── routers/             # Modular API routers (auth, users, projects, conversations, analysis, requirements, clarifications, briefs)
│   ├── services/            # Auth, AI analysis, extraction, ambiguity, conflict, clarification, requirement, brief & PDF services
│   └── utils/               # File validation & text extraction (.txt, .md, .csv, .json, .pdf, .docx)
├── alembic/                 # Database migrations
├── tests/                   # Pytest + FastAPI TestClient suite
├── uploads/                 # Safe storage for uploaded documents
├── .env.example
├── requirements.txt
└── alembic.ini
```

## Setup & Startup (Windows PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env and set SECRET_KEY and optionally GEMINI_API_KEY or OPENAI_API_KEY
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Running Tests

```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```
