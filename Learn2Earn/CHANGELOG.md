# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-05

### Added
- MVVM structure (`views`, `viewmodels`, `services`, `data`) with SQLite persistence, enforced foreign keys and parameterised queries.
- Register, login and first-run administrator setup (PBKDF2-salted password hashes); students must use `username@my.cspc.edu.ph`.
- Forgot password with a one-time emailed code (10 minute expiry, 5 attempts, 60 s resend wait, single use, stored hashed).
- Notes CRUD with drafts, validation, soft delete, and file attachments (PDF, DOCX, PPTX, PNG, JPG, TXT, MD up to 100 MB) with text extraction.
- TF-IDF / cosine-similarity search with relevance labels.
- Note Accuracy Evaluation (relevance, clarity, completeness, consistency with trusted references).
- Moderation workflow with five states (Draft, Pending, Approved, Rejected, Archived) and reviewer comments.
- Learn Points ledger and three premium features redeemable once with points.
- Shared state store with observers, undo for deletes, status changes, account and reference removal, persisted preferences, derived summaries.
- Profile editing, light/dark theme, responsive layout (navigation rail on desktop, bottom bar on phones).
- Interface styled after the original prototype: dark-blue sidebar, stat cards, decorated login with logo and background circles.
- pytest suite, ruff configuration (including docstring checks) and GitHub Actions CI.

### Security
- No default administrator password; the administrator is created on first run.
