# Learn2Earn merge and deployment notes

## Merge baseline

The primary desktop application is retained from `l2E_f - Copy.zip`. The FastAPI backend and cloud integration components are incorporated from `Learn2Earn_Merged_CloudAuth (1).zip`, with the fixes described below.

## Improvements included

- Cloud and local sessions are distinguished using `AppStore.session_mode`.
- Cloud sessions validate against the hosted `/api/v1/auth/me` endpoint, not the local SQLite session repository.
- Temporary network failures do not automatically destroy an in-memory cloud session; explicit 401/403 responses do.
- API client transport failures, timeouts, HTTP status errors, invalid JSON, and malformed response payloads are normalized into `APIError`.
- The API client avoids exposing server stack traces or sensitive 5xx response details to the desktop UI.
- JWTs carry a unique `jti`; logout revokes the token in the backend `revoked_tokens` table.
- SQLAlchemy session handling rolls back failed requests and closes sessions reliably.
- Missing bearer credentials receive a consistent 401 response.
- Browser CORS is opt-in and restricted to configured origins.
- Database readiness has a dedicated health endpoint.
- Upload size is configurable; DOCX/PPTX containers receive structural and expansion-ratio checks.
- Root and backend dependency manifests are separated and the malformed concatenated dependency line is corrected.
- Deployment and session design documentation are added.

## Important deployment boundary

Cloud login is integrated. Existing desktop notes, points, saved-note and other workflows still use the local SQLite repository. A hosted API deployment alone does not migrate those workflows.

## Verification status

The files in this package have been syntax-compiled and the test suite should be run in the target Python environment after installing the appropriate dependencies. A successful Windows executable build and a live cloud deployment have not been performed by generating this package.
