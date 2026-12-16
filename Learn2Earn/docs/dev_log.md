# Development log

## 2026-12-12 — Security review and foundation work
- Inspected the supplied ZIP and excluded the bundled `.venv`, `.git`, and cache files from the working copy.
- Confirmed bcrypt authentication and PBKDF2 backward verification were already implemented.
- Confirmed five-failure/ten-minute login lockout and eight-hour database-backed sessions were already implemented.
- Fixed login account enumeration by returning the same generic failure for an unknown email as for incorrect credentials.
- Added centralized student/admin RBAC policy, ownership and separation-of-duties helpers.
- Added HMAC-SHA256 audit-chain record and verification primitives.
- Added `src/data/schema.sql` snapshot and `scripts/seed_demo.py` entry point.
- Added RBAC matrix tests.
- Declared bcrypt and cryptography dependencies in `requirements.txt` and `pyproject.toml`.
- Added security design, risk, policy, recovery, testing, and gate documentation.

## Known unfinished work
- Wire RBAC and ownership checks through all protected ViewModel/service operations.
- Move all protected repository access behind an application service layer.
- Persist audit chain records and integrate logging events.
- Identify and encrypt sensitive fields; integrate key loading into startup and migrate existing data safely.
- Validate packaging and first-run administrator creation from a clean install.
- Run the full test suite in a clean environment with dependencies installed.
