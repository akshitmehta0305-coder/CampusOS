# Swiggy CampusOS — Installation & Setup Guide

> **Disclaimer:** Swiggy CampusOS is an independent student-built concept prototype. It is not officially owned, endorsed, or operated by Swiggy, and uses clearly labeled `DEMO DATA` until authorized campus and partner feeds are connected.

## Prerequisites
- **Python 3.11+** (verified on Python 3.14.6)
- Optional: PostgreSQL 15+ (defaults to local SQLite for zero-config execution)
- Optional: Docker & Docker Compose

## Local Setup (PowerShell / Windows)

1. **Create and activate virtual environment**
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\Activate.ps1
   pip install -r backend\requirements.txt
   ```

2. **Configure environment**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` to set `CAMPUSOS_JWT_SECRET` for non-local use, or optionally configure `CAMPUSOS_DATABASE_URL` for PostgreSQL and `CAMPUSOS_AI_PROVIDER` / `CAMPUSOS_AI_API_KEY` for LLM insight explanations (application remains 100% functional without AI credentials via deterministic local fallback).

3. **Run database migrations**
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   ```

4. **Start the application**
   ```powershell
   $env:PYTHONPATH = "$PWD\backend"
   backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
   ```
   Open **http://127.0.0.1:8000/** for the full 18-screen web app and **http://127.0.0.1:8000/docs** for interactive OpenAPI documentation.

## Running Automated Tests
```powershell
backend\.venv\Scripts\pytest.exe backend\tests -p no:cacheprovider -v
```

## Docker Deployment
```bash
docker compose up --build
```
