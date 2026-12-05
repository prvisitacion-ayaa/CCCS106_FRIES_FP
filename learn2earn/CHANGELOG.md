# Changelog

## 1.2.0

- Text is now extracted from attached PDF, DOCX, PPTX, TXT and MD files, so they are searchable and scorable.
- Raised the attachment limit to 100 MB.

## 1.1.0

- Forgot password with a one-time emailed code (student `@my.cspc.edu.ph` only).
- File attachments for notes (PDF, DOCX, PPTX, PNG, JPG, TXT, MD) with validation.
- Students must register with a `@my.cspc.edu.ph` address.
- Database migration adds `notes.file_path` to existing databases.

## 1.0.0

- Restructured the Flet prototype into MVVM (`views`, `viewmodels`, `services`, `data`).
- Added SQLite persistence with enforced foreign keys and parameterized queries.
- Added TF-IDF / cosine-similarity search and the Note Accuracy Evaluation module.
- Added the moderation workflow (5 states), Learn Points ledger, premium feature redemption.
- Added shared store with undo, persisted preferences, responsive layout and dark mode.
- Added pytest suite, ruff configuration and GitHub Actions CI.
- Removed the hard-coded admin shortcut; the administrator is created on first run.
