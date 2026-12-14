# Learn2Earn (`v1.0.0`)

**Learn2Earn** is a cross-platform academic note-sharing, peer-review, and points-redemption application built with Python and the Flet framework (`0.86.5`). Designed for students, peer reviewers, and academic moderators, the application allows users to upload, search, recommend, review, and verify academic study notes while earning reward points redeemable in an integrated rewards store. 

Built following strict **MVVM (Model-View-ViewModel)** separation, role-based access control (RBAC), and security-first design principles, Learn2Earn works seamlessly across desktop (`1280px`) and mobile (`360px`) viewports—backed by local SQLite persistence and an optional FastAPI/Alembic backend service.

### Application Screenshots

| Desktop View (`1280px`) | Mobile View (`360px`) |
| :---: | :---: |
| ![Desktop Screenshot](docs/screenshots/desktop_view.png) | ![Mobile Screenshot](docs/screenshots/phone_view.png) |
| *Full navigation rail, notes workspace, and summary analytics* | *Adaptive bottom navigation bar and responsive card layout* |

*(Note: Place your captured `desktop_view.png` and `phone_view.png` inside `docs/screenshots/` before tagging your release.)*

---

## Demo and Code Walkthrough Video

* **Unlisted YouTube Link:** `[INSERT UNLISTED YOUTUBE VIDEO LINK HERE]` *(CCCS 106 Final Project - Learn2Earn - [Team Name])*

---

## Features

Learn2Earn implements the **State Option (Advanced State Management)** alongside rich academic content processing:

* **Shared Reactive State (`ST1`):** Centralized state store (`src/viewmodels/store.py`) and ViewModels observed across Authentication, Notes Workspace, Points & Rewards Store, Analytics Summary, and Admin Moderation views—updating automatically without manual refresh buttons.
* **Enforced Multi-State Workflow (`ST2`):** Structured note verification and moderation lifecycle (`src/viewmodels/workflow.py`) with strict state transition guards and user-friendly rejection messages for invalid transitions.
* **Destructive Action Undo (`ST3`):** Safe undo support for note deletions and status changes, synchronized directly with the database repository.
* **Persistent User Preferences (`ST4`):** Theme mode (Light/Dark), sorting, and default filter preferences managed via `PreferencesViewModel` and persisted across application restarts.
* **Derived Analytics & Summary (`ST5`):** Real-time computation of note accuracy scores, keyword extraction, originality checks, recommendation rankings (`src/services/recommender.py`), and points ledger summaries without duplicate state storage.
* **Security & Role-Based Access Control (RBAC):** Salted password hashing (`src/security/crypto.py`), session/password reset flows, audit logging (`src/security/audit.py`), and strict permission gates (`src/security/rbac.py`) separating regular learners from moderators/administrators.

---

## Download and Install

Standalone packaged builds are published on the GitHub Releases page so end users can run Learn2Earn without installing Python.

* **Release Page:** `[INSERT GITHUB RELEASE URL FOR v1.0.0]`
* **Bug Reports & Issues:** `[INSERT GITHUB ISSUES URL]`

### System Requirements
* **OS:** Windows 10/11 (64-bit), macOS 12+, or Ubuntu 22.04+
* **Storage:** ~150 MB free disk space (plus user data folder storage for SQLite database and logs)
* **Python:** Not required for standalone builds

### Installation Steps
1. Download the appropriate standalone archive (e.g., `Learn2Earn-1.0.0-windows.zip`) and `SHA256SUMS.txt` from the **v1.0.0 Release Page**.
2. Verify the download integrity using SHA-256 checksums:
   * **Windows (PowerShell):**
     ```powershell
     Get-FileHash .\Learn2Earn-1.0.0-windows.zip -Algorithm SHA256
     ```
   * **macOS / Linux (Terminal):**
     ```bash
     sha256sum -c SHA256SUMS.txt
     ```
3. Extract the archive to a local folder and launch the `Learn2Earn` executable.
4. Open the **About** view inside the app to confirm the version displays `1.0.0`.

---

## Set Up the Environment

To run or test Learn2Earn from source, ensure **Python 3.12 or newer** is installed on your machine.

### Windows (PowerShell)
```powershell
# 1. Check that Python 3.12 or newer is installed
py --version

# 2. Create and activate the virtual environment (inside the project folder)
py -m venv .venv
.venv\Scripts\Activate.ps1

# 3. Install the pinned dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Create your local settings file, then edit if needed
Copy-Item .env.example .env
```

### macOS / Linux (Terminal)
```bash
# 1. Check that Python 3.12 or newer is installed
python3 --version

# 2. Create and activate the virtual environment (inside the project folder)
python3 -m venv .venv
source .venv/bin/activate

# 3. Install the pinned dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Create your local settings file, then edit if needed
cp .env.example .env
```

*(Optional Backend Setup: If running the companion FastAPI backend in `backend/`, install `backend/requirements.txt` and run `alembic upgrade head` inside `backend/`.)*

---

## Run from Source

Once your virtual environment is activated and dependencies are installed, start the Flet desktop application:

```bash
flet run
```
*(Alternatively, run `python src/main.py`.)*

---

## Run the Tests

Learn2Earn includes an automated test suite (`tests/` and `backend/tests/`) covering architecture layer boundaries, RBAC, cryptography, validation, state workflows, repository CRUD, and ViewModels—all running headlessly without opening a GUI window.

```bash
# 1. Run linter checks
ruff check .

# 2. Run pytest with coverage report on ViewModels and Data layers
pytest --cov=src/viewmodels --cov=src/data --cov-report=term-missing
```

* **Layer Verification Tools:** You can also verify architectural boundaries and requirement traceability via:
  ```bash
  python tools/check_layers.py
  python tools/trace_check.py
  ```

---

## Build the Package

Standalone executables are packaged using the Flet CLI (`flet==0.86.5`). Run the build command on your target operating system:

```bash
# Build standalone desktop executable (example for Windows)
flet build windows

# Or package via flet pack
flet pack src/main.py --name Learn2Earn --icon src/assets/icon.png
```
* **Build Platform Used:** `[e.g., Windows 11 x64 / Python 3.12]`
* **Output Location:** `build/windows/` (or `dist/` when using `flet pack`).

---

## Architecture

Learn2Earn enforces a strict layered **MVVM Architecture** verified by `tests/test_architecture.py` and `tools/check_layers.py`:

```
+-------------------------------------------------------------------+
|                               User                                |
|                   (taps, types, resizes window)                   |
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
|                     Views (src/views/*.py)                        |
|   Flet UI controls, responsive layout, theme, event forwarding    |
+---------------+-----------------------------------+---------------+
                | calls commands                    ^ notifies state
                v                                   |
+-------------------------------------------------------------------+
|                ViewModels (src/viewmodels/*.py)                   |
|   App Store, Workflow state machine, Validation, Derived metrics  |
|                   (Zero Flet imports allowed)                     |
+---------------+-----------------------------------+---------------+
                | domain logic                      | CRUD & queries
                v                                   v
+-------------------------------+   +-------------------------------+
|   Services & Security         |   |   Data Layer (src/data/)      |
|   (src/services/, security/)  |   |   Repository, Schema, Paths   |
|   Recommender, Originality,   |   |   Parameterized SQLite (?)    |
|   RBAC, Crypto, Audit         |   +---------------+---------------+
+-------------------------------+                   |
                                                    v
                                    +-------------------------------+
                                    |  SQLite Database & Logs       |
                                    |  Stored in OS User Data Dir   |
                                    +-------------------------------+
```

### Repository Structure

| Path | Responsibility |
| :--- | :--- |
| `src/main.py` & `src/app_info.py` | Application entry point (`ft.run(main)`), theme initialization, and version metadata (`1.0.0`). |
| `src/views/` | Thin Flet UI views (`auth_views.py`, `notes_views.py`, `points_views.py`, `admin_views.py`, `common_views.py`, `shell.py`). |
| `src/viewmodels/` | Pure Python ViewModels, validation rules, state store (`store.py`), and workflow state machine (`workflow.py`). |
| `src/data/` | SQLite connection (`database.py`), parameterized CRUD repository (`repository.py`), `schema.sql`, synthetic seeder (`seed.py`), and OS data paths (`paths.py`). |
| `src/services/` | Domain services: note recommender (`recommender.py`), accuracy scoring (`accuracy.py`), originality detection (`originality.py`), text extraction, and API client. |
| `src/security/` | Password hashing (`crypto.py`), authentication helpers (`auth.py`), RBAC policies (`rbac.py`), and security audit logging (`audit.py`). |
| `src/assets/` | Bundled UI icons, light/dark logos, and synthetic dataset (`academic_notes_dataset.csv`). |
| `backend/` | Companion FastAPI service, SQLAlchemy models, Alembic migrations, and backend tests. |
| `tests/` | Headless `pytest` test suite covering requirements, architecture rules, ViewModels, and repository CRUD. |
| `docs/` | Security design, threat model, RBAC gate checks, BIA/recovery, testing matrices (`requirements.csv`, `test_cases.csv`), and release notes. |
| `tools/` | Static architectural boundary checker (`check_layers.py`), traceability checker (`trace_check.py`), and project management utilities. |

---

## Data and Privacy

* **Database Storage Location:** On first launch, Learn2Earn initializes its SQLite database (`PRAGMA foreign_keys = ON`) and application log files inside the operating system's user data directory (`FLET_APP_STORAGE_DATA` / platform app data folder resolved by `src/data/paths.py`), ensuring persistence across restarts and packaged updates without writing beside executable binaries.
* **Stored Records:** Relational tables for users, academic notes, reference materials, saved notes, peer reviews, points ledger transactions, reward redemptions, activity logs, and user preferences. All SQL queries use strict `?` parameter placeholders.
* **Synthetic Data & Privacy Compliance:** In compliance with the Data Privacy Act of 2012 (RA 10173), **only synthetic (made-up) user profiles, credentials, and academic datasets (`src/assets/academic_notes_dataset.csv` and `src/data/seed.py`) are used** across development, testing, screenshots, and the demo release. No real personal data or secrets are stored in the repository.

---

## Definition of Done and Workflow

### Definition of Done (DoD)
A feature or user story is considered **Done** only when:
1. Code adheres strictly to MVVM layer boundaries (`tools/check_layers.py` passes with zero violations).
2. All user inputs are validated with friendly UI feedback and zero unhandled exceptions or tracebacks.
3. Unit and integration tests pass under `pytest` without opening a GUI window.
4. `ruff check .` passes with zero warnings or errors.
5. Documentation, docstrings, and traceability matrices (`docs/testing/requirements.csv`) are updated and reviewed via Pull Request.

### Git Branching & Review Rules
* **Branch Naming:** `feat/<feature-name>`, `fix/<issue-name>`, `docs/<doc-update>`, `test/<test-scope>`.
* **Commits:** Conventional Commits format (`feat(notes): add originality score calculation`, `fix(auth): handle expired reset tokens`).
* **Pull Requests:** Direct pushes to `main` are restricted; every feature branch requires at least one peer review before merging.

---

## Team

| Member | Role | Owned Features (End-to-End: View, ViewModel, Repository, Tests) |
| :--- | :--- | :--- |
| **[Member 1 Name]** | **Lead UI & Notes Workspace** | Academic Notes CRUD, Search & Recommender Engine, Responsive Shell (`360px`/`1280px`), CI/Ruff Quality |
| **[Member 2 Name]** | **Data, Analytics & Rewards** | Points Ledger & Rewards Store, Data Summary & Accuracy Metrics, SQLite Schema & OS Data Paths |
| **[Member 3 Name]** | **State Workflow, Security & Release** | Multi-State Moderation Workflow & Undo (`ST1`–`ST5`), RBAC/Auth Security, Packaging & Release (`v1.0.0`) |

---

## Credits, License, and AI Use Disclosure

### Third-Party Libraries & Assets
* **Flet (`0.86.5`)** – Cross-platform Python UI framework (Apache-2.0 License)
* **Pytest & Pytest-Cov** – Automated testing and coverage reporting (MIT License)
* **Ruff** – Python linter and code formatter (MIT License)
* **FastAPI, SQLAlchemy, Alembic** – Companion backend API and database migrations (MIT License)
* **Custom Brand Assets** – Logo marks, wordmarks, and icons in `src/assets/` created by the project team.

### License
This project is licensed under the terms specified in the [`LICENSE`](LICENSE) file in the root of this repository.

### AI Use Disclosure
* **Tools Used:** `[e.g., GitHub Copilot / ChatGPT / Gemini]`
* **Purpose:** Used for boilerplate test scaffolding, drafting documentation structure, and debugging edge cases in Flet responsive layouts.
* **Verification:** All AI-assisted code and documentation were manually reviewed, refactored to conform to our MVVM layer boundaries (`tools/check_layers.py`), and verified through automated `pytest` suites and peer code reviews. Additional details are documented in [`docs/contribution_and_ai_statement.md`](docs/contribution_and_ai_statement.md).

---

## Known Limitations

* **Offline-First Local SQLite Default:** The standalone desktop package defaults to local SQLite persistence (`src/data/database.py`); real-time multi-device cloud synchronization requires connecting to the companion FastAPI backend (`backend/`).
* **Text Extraction Scope:** Automatic text extraction (`src/services/text_extract.py`) supports standard plain-text and structured document formats; scanned image-only PDFs without embedded text layers are not OCR-parsed in `v1.0.0`.
* **Desktop-Targeted Release:** `v1.0.0` is packaged and verified primarily for desktop environments (`1280px` default and `360px` resized mobile layout); native mobile `.apk` packaging is slated for a future release.
