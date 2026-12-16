# Cloud Backend Deployment

This document deploys the FastAPI service independently from the Flet desktop application.

## 1. Required production environment

Configure these environment variables in the hosting provider:

| Variable | Required | Description |
|---|---:|---|
| `APP_ENV` | Yes | Set to `production`. |
| `DATABASE_URL` | Yes | Persistent PostgreSQL connection string. |
| `SECRET_KEY` | Yes | Unique random secret, at least 32 characters. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | JWT lifetime; defaults to 30 minutes. |
| `CORS_ORIGINS` | If browser client | Comma-separated exact web origins. |
| `BREVO_API_KEY` and `BREVO_SENDER_EMAIL` | If using Brevo | Transactional email delivery. |
| `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` | Alternative email | SMTP delivery configuration. |
| `TIGRIS_BUCKET_NAME`, `TIGRIS_ACCESS_KEY_ID`, `TIGRIS_SECRET_ACCESS_KEY`, `TIGRIS_ENDPOINT_URL` | If using Tigris | Configure all four or leave all blank. |
| `MAX_UPLOAD_MB` | No | Upload limit; defaults to 100 MB. |

Generate a secret locally with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not reuse a secret from the ZIP archive or commit it to Git.

## 2. Deploy command

Set the service's working/root directory to `backend`.

Build command:

```bash
pip install -r requirements.txt && alembic upgrade head
```

Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Configure the platform health-check path as:

```text
/api/v1/health/ready
```

The readiness endpoint checks the database connection. The basic `/api/v1/health` endpoint checks only whether the API process is responding.

## 3. Database migrations

The deployment migration chain contains the original Learn2Earn schema and the additional `revoked_tokens` table used to invalidate JWTs after logout.

Run migrations from the `backend/` directory:

```bash
alembic upgrade head
```

Do not use `Base.metadata.create_all()` as a production migration strategy. Back up the database before applying schema changes.

## 4. Configure the desktop client

Set this environment variable on the machine running the desktop application:

```text
LEARN2EARN_API_URL=https://YOUR-DEPLOYED-API-HOST
```

Do not add `/api/v1` to the value; the API client adds the route prefix.

When this variable is blank, the desktop application retains its local SQLite authentication behavior. When configured, login uses the hosted API and does not silently fall back to local credentials after a connection or authentication failure.

## 5. Verify the deployment

Check:

```text
GET https://YOUR-DEPLOYED-API-HOST/api/v1/health
GET https://YOUR-DEPLOYED-API-HOST/api/v1/health/ready
```

Then verify the authentication flow:

1. Register a CSPC student account using the API registration endpoint.
2. Complete email verification.
3. Sign in through the desktop app with `LEARN2EARN_API_URL` configured.
4. Confirm the authenticated account loads.
5. Navigate between screens and confirm the cloud session is validated through `/api/v1/auth/me`, not the local SQLite `user_sessions` table.
6. Log out and confirm the bearer token is revoked by the API.

## 6. Storage and data migration boundary

The backend stores uploaded attachments in private local storage unless Tigris is configured. Local disk on many cloud platforms is ephemeral; production attachment storage should therefore use a persistent object-storage service such as the configured Tigris/S3-compatible storage.

Cloud sign-in is integrated into the desktop app. The current desktop note, points, saved-note, and other application workflows still use the local SQLite repository. Those features must be migrated endpoint-by-endpoint before the desktop app can be described as fully cloud-backed.

## 7. Operational notes

- Keep `/docs` disabled in production; the application does this when `APP_ENV=production`.
- Restrict CORS to exact origins.
- Monitor API and database logs without logging passwords, OTPs, bearer tokens, or secret values.
- Back up PostgreSQL and object storage independently.
- The revoked-token table retains token IDs until expiry. Schedule periodic cleanup of expired rows as an operational maintenance task.
