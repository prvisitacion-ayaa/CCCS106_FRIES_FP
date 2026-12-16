# Cloud Authentication and Session Design

## Session authority separation

The desktop application now records `AppStore.session_mode`:

- `local`: the random session token is hashed and validated against the desktop SQLite `user_sessions` table.
- `cloud`: the bearer JWT is validated against `GET /api/v1/auth/me`.

A cloud bearer token is never passed to `Repository.validate_session()` or `Repository.revoke_session()`. This prevents a valid hosted login from being rejected because the JWT does not exist in the local SQLite session table.

## Cloud session validation

On navigation and store refresh, the desktop app calls the API's `/auth/me` endpoint. If the API explicitly returns 401 or 403, the desktop clears the cloud session. If the server is temporarily unavailable or returns a retryable server error, the desktop retains the in-memory session; protected API requests remain subject to server-side token validation.

## Logout and revocation

JWTs include a unique `jti` claim. The API logout endpoint records that identifier in `revoked_tokens` until the token's original expiry. Protected API requests reject revoked identifiers. The desktop always clears its local token even if the network is unavailable during logout.

The token lifetime is configurable through `ACCESS_TOKEN_EXPIRE_MINUTES` and defaults to 30 minutes. There is no refresh-token flow in this release; users must sign in again after expiry.

## Current integration scope

Hosted authentication is active when `LEARN2EARN_API_URL` is configured. Registration, password recovery, notes, saved notes, points, preferences, and other desktop workflows remain local unless separately migrated to corresponding API operations. The application must not be represented as fully cloud-backed yet.
