# Learn2Earn

Learn2Earn is a desktop and web application for CSPC students to share academic notes, discover approved resources, and earn Learn Points when administrators approve submitted notes.

## Project structure

- `src/` — Flet desktop application, ViewModels, local SQLite repository, and API client.
- `backend/` — FastAPI service, SQLAlchemy models, authentication, note routes, private attachment storage, and Alembic migrations.
- `tests/` — desktop, API-client, and cloud-session tests.
- `docs/` — deployment and security notes.

## Desktop application

Use Python 3.13 (or another supported Python version satisfying `pyproject.toml`).

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pytest
```

Build the Windows application from the project root:

```powershell
flet build windows
```

## FastAPI backend

The backend has its own dependency set and deployment lifecycle. Follow [Cloud Backend Deployment](docs/CLOUD_BACKEND_DEPLOYMENT.md).

Quick local setup:

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy the root `.env.example` to the project root as `.env`, set `DATABASE_URL` and a unique `SECRET_KEY`, then from `backend/` run:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

Health endpoints:

- `GET /api/v1/health` — process liveness.
- `GET /api/v1/health/ready` — database readiness.

Interactive API documentation is available at `/docs` in development mode.

## Cloud authentication behavior

When `LEARN2EARN_API_URL` is set in the desktop application's environment, login is handled by the hosted FastAPI service. Cloud sessions are tagged separately from local SQLite sessions. Cloud session validation calls `/api/v1/auth/me`; local session validation continues to use the local session table. Temporary API/network failures do not erase the in-memory cloud session, while explicit unauthorized/forbidden responses invalidate it.

The API uses short-lived JWT access tokens. Logout attempts server-side token revocation and always clears the desktop's local token.

**Current migration boundary:** hosted authentication is integrated, but the existing desktop note, rewards, saved-note, and other data workflows still use the local SQLite repository. Deploying the API does not automatically migrate those desktop workflows to cloud storage.

## Security and secrets

- Never commit `.env` or production credentials.
- Use a unique random `SECRET_KEY` of at least 32 characters.
- Use a persistent PostgreSQL database for production.
- Configure CORS with exact origins only when browser clients need it.
- Tigris/S3 storage is optional; configure all Tigris settings together.
- Do not include `.venv`, local databases, uploaded files, or build output in deployment archives.
