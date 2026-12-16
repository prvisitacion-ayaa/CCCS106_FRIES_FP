# Security design

## Existing application structure

The application uses Flet, SQLite, a repository (`src/data/repository.py`), ViewModels, and service modules. The uploaded project already contained `src/security/auth.py` and `src/security/crypto.py`; `rbac.py` and `audit.py` were empty and have now been implemented as reusable policy/cryptographic primitives.

## Authentication

- New account passwords use bcrypt (12 rounds) through `security.auth`.
- Existing PBKDF2 hashes remain verifiable. After a successful legacy login, `AuthViewModel` rehashes the password with bcrypt and stores the new marker/hash.
- bcrypt is declared in both dependency files.
- Login failure text for unknown email and wrong password is now the same generic message.
- Login lockout is five failed attempts followed by a ten-minute lockout.
- Sessions store only a SHA-256 token hash, expire after eight hours, and can be revoked. Session validation also checks account active status.

## Authorization

`security.rbac` defines student/admin permissions, deny-by-default checks, ownership helpers, and separation-of-duties checks. The helpers are a policy foundation, not a completed application-wide enforcement layer. Protected operations still need to be moved behind services and guarded before repository access.

## Cryptography

`security.crypto` provides Fernet key validation, environment-first key loading, first-run key creation, and fail-closed behavior if an existing database has lost its key. It provides encrypt/decrypt helpers. **Sensitive database fields are not yet encrypted in the repository schema or read/write paths**, and the key loader is not yet wired into application startup. Do not describe field encryption as active until that integration and a migration are complete.

`security.audit` provides canonical JSON serialization and HMAC-SHA256 chain creation/verification. **The chain is not yet persisted to the database or wired into application events.** Use a dedicated audit key of at least 32 random bytes, separate from the field-encryption key.

## Data layout

The project already has `src/data/database.py` and `src/data/repository.py`. `src/data/schema.sql` has been added as a readable schema snapshot; `database.py` remains the runtime schema authority until the two are deliberately consolidated. `scripts/seed_demo.py` invokes existing fictional demo data in `src/data/seed.py`.

## First-run administrator

The existing UI has a first-run administrator setup screen gated by `repo.has_admin()`. Keep it as the only packaged-app administrator creation path. Verify the packaged build on a clean data directory before release.
