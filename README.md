# Learn2Earn

> **Demo video (Unlisted YouTube):** _add link here after recording_

Learn2Earn is an academic note-sharing and reward platform for CSPC students. Students upload notes,
an administrator reviews them, approved notes earn **Learn Points**, and points unlock premium
features. Search uses TF-IDF with cosine similarity. Built with Flet (Python) for CCCS 106.

| Desktop width | Phone width |
|---|---|
| _docs/screenshots/desktop.png_ | _docs/screenshots/phone.png_ |

(Add the two screenshots to `docs/screenshots/` and link them here.)

## Features

**Integration option chosen: State Option** (advanced shared state across several views).

- Register / login with PBKDF2-salted hashes; first-run administrator setup; students use `username@my.cspc.edu.ph`.
- Forgot password with an emailed one-time code (10 min expiry, 5 attempts, 60 s resend wait, single use, stored hashed).
- Notes CRUD: drafts, validation, soft delete, file attachments (PDF, DOCX, PPTX, PNG, JPG, TXT, MD up to 100 MB) with text extraction from PDF, DOCX, PPTX, TXT, MD.
- Ranked search (TF-IDF + cosine similarity) with relevance labels.
- Note Accuracy Evaluation: relevance, clarity, completeness, consistency with trusted references.
- Moderation workflow: Draft, Pending, Approved, Rejected, Archived (role-checked transitions).
- Learn Points ledger and premium features (below). Profile editing, dark mode, responsive layout.

| State Option requirement | Where |
|---|---|
| Shared state observed by several views | `viewmodels/store.py` (`AppStore`: current user, subscribers) |
| Workflow with 4+ states | `viewmodels/workflow.py` (5 states, transitions, roles) |
| Undo | `AppStore.push_undo/undo`: note delete, status change (reverses points), account delete, reference delete |
| Persisted preferences | `settings` table: theme (per device), My Notes sort (per user) |
| Derived state | balances, counts and summaries computed from the database, never stored twice |

### Learn Points and premium features

Approval earns **10 points**, **+5** if the accuracy score is 70 or more, never twice for the same note.

| Feature | Cost | Effect |
|---|---|---|
| Enhanced Resource Filters | 50 | Subject and year-level filters in Browse Notes |
| Expanded Saved Resources | 75 | Saved-notes limit 5 to 20 |
| Priority Review Queue | 100 | Your pending notes appear first for the administrator |

## Download and install

Release page: _add the GitHub Release link for v1.0.0_ (packages and `SHA256SUMS.txt` are attached there).

- **Requirements:** Windows 10/11 64-bit (or the platform of the package you download); no Python needed.
- **Install:** unzip the package and run `Learn2Earn.exe`.
- **Check the checksum** (compare with the line in `SHA256SUMS.txt`):
  - Windows: `Get-FileHash .\Learn2Earn-1.0.0-windows.zip -Algorithm SHA256`
  - macOS/Linux: `sha256sum Learn2Earn-1.0.0-windows.zip`
- **Report a bug:** open a GitHub Issue on the repository.

## Set up the environment

**macOS / Linux (Terminal)**

```bash
python3 --version                  # must be 3.12 or newer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env               # optional: SMTP settings for password-reset emails
```

**Windows (PowerShell)**

```powershell
py --version                       # must be 3.12 or newer
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env        # optional: SMTP settings for password-reset emails
```

If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
`.env` (git-ignored) holds `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`; real
credentials never go in code or git. Without `SMTP_HOST` the Forgot password screen says email is not set up.

## Run from source

```bash
flet run src/main.py
```

First launch: choose **First-time setup** on the login screen to create the administrator, then
**Load synthetic demo data** on the admin dashboard.

## Run the tests

```bash
ruff check .
pytest --cov --cov-report=term-missing
```

The terminal report lists coverage per file (target: 70% or more for `viewmodels/` and `data/`).
Tests do not open a window. CI (`.github/workflows/ci.yml`) runs both commands on every push and pull request.

## Build the package

```bash
flet build windows        # built on: Windows 11 (fill in the platform your team used)
```

Check search after building: scikit-learn must be bundled in the package. See `docs/RELEASE.md`.

## Architecture

```
View (Flet only)  ->  ViewModel (rules, no Flet)  ->  Repository (only SQL)  ->  SQLite
                         |  AppStore: user, observers, undo stack
src/
  main.py        entry point, logging, screen switching
  app_info.py    app name and version (shown on About)
  views/         Flet screens; no SQL, no business rules
  viewmodels/    validation, workflow, points, undo, preferences (no Flet imports)
  services/      TF-IDF recommender, accuracy evaluator, password hashing, mailer, text extraction
  data/          schema and migrations, Repository, models, demo seed, data-folder paths, .env loader
  assets/        icon.png
tests/           pytest (not shipped)       docs/   screenshots and release notes
```

## Data and privacy

SQLite file `learn2earn.db` in the per-user data folder (`FLET_APP_STORAGE_DATA` if set, else the OS
user-data folder; the path is shown on About). Attachments are copied to an `uploads` folder beside it.
Stored: accounts (salted password hashes, never plain text), notes, bookmarks, points ledger,
redemptions, trusted references, activity log, preferences, hashed reset codes. **Only synthetic data is used** for demos and tests.

## Definition of Done and workflow

- **Done =** acceptance criteria met; `ruff check .` and `pytest` pass; no SQL in views or Flet in viewmodels; docstrings on public code; checked at 360 px and desktop widths; README/CHANGELOG updated; reviewed by another member.
- **Branches:** `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`; work on a branch, never directly on `main`.
- **Reviews:** every pull request (template in `.github/pull_request_template.md`) needs one approval from a teammate and green CI. Commit messages: `type(scope): summary`.

## Team

| Member | Role | Owns |
|---|---|---|
| Visitacion, Princess Shayla B. | _fill in_ | _fill in_ |
| Villazer, Devine Grace S. | _fill in_ | _fill in_ |
| Nomo, Micabelle Allison L. | _fill in_ | _fill in_ |

## Credits, license, and AI use disclosure

| Library | License |
|---|---|
| Flet (flet, flet-desktop, flet-cli, flet-web) | Apache-2.0 |
| scikit-learn | BSD-3-Clause |
| pypdf | BSD-3-Clause |
| pytest, pytest-cov | MIT |
| ruff | MIT |

The icon (`src/assets/icon.png`) was generated with Pillow for this project. Project license: MIT, see [LICENSE](LICENSE).

**AI use disclosure.** The team used an AI assistant (Claude, by Anthropic) to restructure the original
Flet prototype into this MVVM project and to help write the repository, services, ViewModels, tests,
CI configuration and this documentation. In the assistant's environment the Flet screens could not be
launched, so views were only checked against a stubbed Flet module; the repository, services and
ViewModels are covered by the pytest suite. _Each member must replace this paragraph's last line with
what they personally reviewed, ran and changed, and be able to explain their part on the video._

## Known limitations

- Accuracy scores measure text similarity and structure; they do not prove correctness (stated in the app).
- Text is read from PDF, DOCX, PPTX, TXT and MD attachments; scanned PDFs and images are stored but not read, so students paste the text.
- Password reset needs an SMTP server and works for student accounts only; there is no email verification at registration.
- Phone layout is implemented (bottom bar, wrapping cards) but only desktop was tested on a real display.
- Packaging with scikit-learn has not been verified yet.
- Learn Points have no cash value and exist only inside the platform.
