# Learn2Earn: An Academic Note-Sharing and Reward Platform

*Share Knowledge. Earn Rewards. Learn Together.*

## Demo Videos

| Course | Video (YouTube, Unlisted) |
|---|---|
| CCCS 106 â€“ demo and code walkthrough | **TODO (team):** paste link |
| CS 3110 â€“ requirements, design, verification and demo | **TODO (team):** paste link (add in a README-only commit after the release tag) |

**Release:** `v1.0.0` (annotated Git tag and GitHub Release) â€“ **TODO (team):** link to the GitHub Release page.

**Project:** Learn2Earn
**Institution:** Camarines Sur Polytechnic Colleges (CSPC)
**Department:** College of Computer Studies
**Courses:** CCCS 106 â€“ Application Development and Emerging Technologies / CS 319 â€“ Information Assurance and Security / CS 3110 â€“ Software Engineering 1
**Application Version:** 1.0.0
**Project Status:** Release 1.0.0

---

## 1. Project Overview

Learn2Earn is an academic note-sharing and reward platform designed to encourage students of Camarines Sur Polytechnic Colleges (CSPC) to share their original academic resources and support collaborative learning.

The platform allows students to upload, organize, search, and save academic notes and study materials. Submitted resources undergo administrator moderation before becoming available to other students.

Students can earn **Learn Points** for approved contributions. These points can be used to unlock selected premium platform features.

Learn2Earn aims to improve access to student-created learning materials while promoting collaboration, knowledge sharing, and academic participation.

The project supports **United Nations Sustainable Development Goal 4 (SDG 4): Quality Education** by encouraging accessible learning resources and collaborative education.

### Objectives

- Provide a centralized platform for sharing student-created academic resources.
- Allow students to upload and manage their own study materials.
- Implement an administrator approval process for submitted resources.
- Provide relevant academic resource recommendations through text-based similarity.
- Encourage academic contributions through the Learn Points reward system.
- Apply authentication and authorization safeguards to protect user accounts and resources.

---

## 2. Main Features

### Student Features

- User registration and login.
- Profile management.
- Upload academic notes and study materials.
- View, edit, and manage personal submissions.
- Search and browse approved academic resources.
- Receive relevant resource recommendations.
- Save academic resources for future reference.
- Track earned Learn Points.
- Redeem points for available premium features.
- Manage account sessions.

### Administrator Features

- Administrator account setup.
- Review submitted academic resources.
- Approve or reject submissions.
- Provide rejection comments.
- Manage student accounts.
- Monitor platform activities.
- Review resource submissions and moderation status.

### Academic Resource Search

Learn2Earn uses a text-based recommendation approach involving:

- TF-IDF (Term Frequencyâ€“Inverse Document Frequency).
- Cosine similarity.
- Text preprocessing and feature extraction.
- Relevance-based resource ranking.

The search functionality compares a student's search query with available approved student-contributed resources.

Resources are classified using relevance thresholds:

| Similarity Score | Classification |
|---|---|
| 0.35 and above | Most Relevant |
| 0.15â€“0.34 | Relevant |
| Below 0.15 | Related Resource |

The similarity percentage represents the calculated textual similarity score, not guaranteed search accuracy.

### Learn Points and Rewards

Students receive Learn Points for eligible approved contributions.

Points can be redeemed for premium platform features, such as:

- Enhanced resource filters.
- Expanded saved-resource capacity.
- Priority review features.

Learn Points are internal platform rewards and do not represent cash or monetary value.

---

## 3. Technology Stack

| Technology | Purpose | License |
|---|---|---|
| Python 3.12+ | Main programming language | PSF License |
| Flet 0.86.5 | Desktop application interface | Apache-2.0 |
| SQLite | Local database | Public domain |
| FastAPI | Backend API | MIT |
| HTTPX | API communication | BSD-3-Clause |
| scikit-learn | TF-IDF and cosine similarity | BSD-3-Clause |
| bcrypt | Password hashing | Apache-2.0 |
| cryptography | Encryption utilities | Apache-2.0 or BSD-3-Clause |
| pypdf | PDF text extraction | BSD-3-Clause |
| pytest | Automated testing | MIT |
| pytest-cov | Test coverage | MIT |
| Ruff | Code quality and linting | MIT |

Licenses are listed from each project's published license; **TODO (team):** confirm against the installed versions (for example with `pip-licenses`).

---

## 4. System Architecture

Learn2Earn follows a layered architecture using the Model-View-ViewModel (MVVM) pattern.

### Application Layers

1. **Views** â€“ Present the user interface and handle user interactions.
2. **ViewModels** â€“ Manage application behavior, validation, and communication between views and services.
3. **Services** â€“ Handle application logic, authentication support, search, evaluation, and other reusable operations.
4. **Repository** â€“ Centralizes database operations.
5. **Database** â€“ Stores application records using SQLite.

### Architecture Flow

Flet Views â†’ ViewModels â†’ Services â†’ Repository â†’ SQLite Database

The application also includes an AppStore component for shared application state and state-related functionality.

The backend API is maintained separately from the desktop application's local SQLite repository.

---

## 5. Security Implementation

Security features are included as part of the CS 319 Information Assurance and Security requirements.

### Password Security

- bcrypt password hashing for new passwords.
- Legacy PBKDF2 password verification.
- Password hash migration support.
- Secure password verification.

Existing PBKDF2 accounts can be verified using the legacy implementation and migrated to bcrypt when the authentication migration flow is invoked.

### Authentication Protection

- Generic authentication error messages.
- Failed login attempt tracking.
- Temporary account lockout.
- Password recovery functionality.
- Session validation and expiration.

### Session Management

The application includes database-backed session management with:

- Session creation.
- Session validation.
- Session expiration.
- Session revocation.

The configured session lifetime is eight hours.

### Role-Based Access Control (RBAC)

The security package provides centralized role and permission definitions.

Supported roles:

- Student
- Administrator

The RBAC implementation includes permission checking, resource ownership helpers, and separation-of-duties checks.

However, application-wide enforcement across every protected ViewModel and repository operation still requires verification.

### Cryptographic Protection

The security package includes Fernet-based encryption utilities for protecting sensitive information.

It provides:

- Secure encryption key generation.
- Environment-based key loading.
- Key-file support.
- Encryption and decryption utilities.
- Fail-closed behavior when an existing database has lost its encryption key.

**Important:** The encryption utilities are not yet fully integrated into all database read/write operations.

### Audit Logging

The project includes HMAC-SHA256 audit-chain primitives to support tamper-evident audit records.

The primitives provide:

- Audit record creation.
- HMAC generation.
- Previous-record hash linking.
- Audit-chain verification.

Persistent audit-chain storage and complete integration with application events remain to be completed.

---

## 6. Project Structure

The main project directory is organized as follows:

```text
Learn2Earn/
â”‚
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ app/
â”‚   â””â”€â”€ tests/
â”‚
â”œâ”€â”€ docs/
â”‚   â”œâ”€â”€ security_design.md
â”‚   â”œâ”€â”€ threat_model_and_risks.md
â”‚   â”œâ”€â”€ rbac_gate_check.md
â”‚   â”œâ”€â”€ policy_and_compliance.md
â”‚   â”œâ”€â”€ bia_and_recovery.md
â”‚   â”œâ”€â”€ test_and_pentest_report.md
â”‚   â”œâ”€â”€ dev_log.md
â”‚   â”œâ”€â”€ contribution_and_ai_statement.md
â”‚   â”œâ”€â”€ CS3110_FRIES_Capstone_Manuscript.pdf
â”‚   â”œâ”€â”€ srs/                    # SRS diagrams and sources
â”‚   â”œâ”€â”€ architecture/           # architecture diagrams and ADR sources
â”‚   â”œâ”€â”€ testing/                # requirements.csv, test_cases.csv
â”‚   â”œâ”€â”€ release/                # release plan
â”‚   â”œâ”€â”€ planning/               # estimate and risk register
â”‚   â””â”€â”€ evidence/               # pytest, coverage, layer check, trace check output
â”‚
â”œâ”€â”€ scripts/
â”‚   â””â”€â”€ seed_demo.py
â”‚
â”œâ”€â”€ tools/                      # CS 3110 verification tools
â”‚   â”œâ”€â”€ check_layers.py
â”‚   â”œâ”€â”€ trace_check.py
â”‚   â””â”€â”€ pm_toolkit.toml
â”‚
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ assets/
â”‚   â”‚
â”‚   â”œâ”€â”€ data/
â”‚   â”‚   â”œâ”€â”€ database.py
â”‚   â”‚   â”œâ”€â”€ models.py
â”‚   â”‚   â”œâ”€â”€ repository.py
â”‚   â”‚   â””â”€â”€ seed.py
â”‚   â”‚
â”‚   â”œâ”€â”€ security/
â”‚   â”‚   â”œâ”€â”€ auth.py
â”‚   â”‚   â”œâ”€â”€ rbac.py
â”‚   â”‚   â”œâ”€â”€ audit.py
â”‚   â”‚   â””â”€â”€ crypto.py
â”‚   â”‚
â”‚   â”œâ”€â”€ services/
â”‚   â”‚   â”œâ”€â”€ authentication
â”‚   â”‚   â”œâ”€â”€ API client
â”‚   â”‚   â”œâ”€â”€ search
â”‚   â”‚   â”œâ”€â”€ evaluation
â”‚   â”‚   â””â”€â”€ other application services
â”‚   â”‚
â”‚   â”œâ”€â”€ viewmodels/
â”‚   â”‚
â”‚   â”œâ”€â”€ views/
â”‚   â”‚
â”‚   â””â”€â”€ main.py
â”‚
â”œâ”€â”€ tests/
â”‚
â”œâ”€â”€ .env.example
â”œâ”€â”€ CHANGELOG.md
â”œâ”€â”€ LICENSE
â”œâ”€â”€ MERGE_NOTES.md
â”œâ”€â”€ pyproject.toml
â”œâ”€â”€ requirements.txt
â””â”€â”€ README.md
```

The structure above summarizes the major project directories. Individual files and subdirectories may vary as development continues.

---

## 7. Installation and Setup

### Prerequisites

Before running the project, install:

- Python 3.12 or later.
- Visual Studio Code (recommended).
- Git.
- pip package manager.

### Step 1: Clone the Repository

```bash
git clone https://github.com/<owner>/<repository>.git   # TODO (team): replace with the real URL
```

Navigate to the project directory:

```bash
cd <repository>/Learn2Earn
```

### Step 2: Create a Virtual Environment

Windows PowerShell:

```powershell
py -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a local `.env` file using the provided example:

```powershell
Copy-Item .env.example .env
```

Configure the SMTP settings if email-based features are required.

Never commit actual passwords, email credentials, encryption keys, or other sensitive configuration values.

### Step 5: Initialize Demo Data

Run the demo-data script:

```bash
python scripts/seed_demo.py
```

This loads fictional demonstration users and academic resources into the local database.

### Step 6: Run the Application

```bash
flet run src/main.py
```

On the first launch, follow the administrator setup process to create an administrator account.

---

## 8. Running the Tests

Learn2Earn uses pytest for automated testing.

Run the complete test suite:

```bash
python -m pytest -v --tb=short
```

Run a specific test file:

```bash
python -m pytest tests/test_auth_security.py -v
```

Run tests with coverage:

```bash
python -m pytest --cov --cov-report=term-missing
```

Run code-quality checks:

```bash
ruff check .
```

Test results for the release are saved in `docs/evidence/` (see Section 17).

---

## 9. Security Testing

The project supports additional security analysis using Bandit and pip-audit.

Install the tools:

```bash
python -m pip install bandit pip-audit
```

Run Bandit:

```bash
bandit -r src backend
```

Run dependency vulnerability checks:

```bash
pip-audit -r requirements.txt
```

Results of the final security scans are recorded in `docs/test_and_pentest_report.md`. **TODO (team):** run both tools on the release and record the actual results there; this README does not claim a pass until that is done.

---

## 10. Data Storage

Learn2Earn uses SQLite for local application data.

The application stores its database and supporting files in the operating-system application data directory.

Typical locations:

**Windows**

```text
%APPDATA%\Learn2Earn\
```

**macOS**

```text
~/Library/Application Support/Learn2Earn/
```

**Linux**

```text
~/.local/share/Learn2Earn/
```

The main database file is:

```text
learn2earn.db
```

The application also maintains log files and supporting user-uploaded content.

Database backups and encryption keys should be handled as protected assets.

---

## 11. Development and Integration Approach

The combined project integrates the API/database implementation with the security-related components.

The integration includes:

- Combining application dependencies.
- Adding the security package.
- Integrating bcrypt authentication support.
- Retaining legacy password verification.
- Adding session-related database support.
- Incorporating RBAC policy definitions.
- Adding cryptographic utilities.
- Adding audit-chain primitives.
- Integrating security documentation and tests.

The project follows the State Option for the CCCS 106 application integration requirement.

The existing API client uses synchronous HTTPX calls. It should not be represented as a completed asynchronous API implementation.

---

## 12. Known Limitations and Future Improvements

The following items require additional development or verification:

1. Complete application-wide RBAC enforcement.
2. Integrate ownership checks into protected operations.
3. Complete separation-of-duties enforcement for resource moderation.
4. Integrate field encryption into database operations.
5. Connect audit-chain records to persistent storage and application events.
6. Complete full regression testing after project integration.
7. Perform security scans and review the results.
8. Verify the standalone application build.
9. Complete clean-install and recovery testing.
10. Add final demonstration screenshots and recording links.

These limitations are documented to distinguish implemented components from requirements that still need verification.

---

## 13. Team Members

| Member | Responsibility |
|---|---|
| Princess Shayla B. Visitacion | Project development |
| Devine Grace S. Villazer | Project development |
| Micabelle Allison L. Nomo | Testing and test verification |

**TODO (team):** confirm each member's final responsibilities (the CS 3110 manuscript lists roles from the Concept Paper).

---

## 14. Documentation

Additional project documentation is available in the `docs/` directory.

| Document | Description |
|---|---|
| `security_design.md` | Security architecture and controls |
| `threat_model_and_risks.md` | Threat identification and risk analysis |
| `rbac_gate_check.md` | RBAC implementation assessment |
| `policy_and_compliance.md` | Security policies and compliance considerations |
| `bia_and_recovery.md` | Business impact analysis and recovery |
| `test_and_pentest_report.md` | Testing and penetration-testing documentation |
| `dev_log.md` | Development history |
| `contribution_and_ai_statement.md` | Contribution and AI-use disclosure |
| `CS3110_FRIES_Capstone_Manuscript.pdf` | CS 3110 capstone manuscript (SRS, architecture, verification, project management) |
| `testing/requirements.csv`, `testing/test_cases.csv` | Requirements and test cases used by the traceability check |
| `evidence/` | Saved output of the test, coverage, layer and trace checks |

---

## 15. License

This project is distributed under the MIT License.

See the `LICENSE` file for additional information.

---

## 16. Acknowledgment

Learn2Earn is developed as an academic project for the College of Computer Studies at Camarines Sur Polytechnic Colleges.

The project demonstrates the application of software engineering, application development, database management, information assurance, security principles, and collaborative learning through a student-centered academic resource-sharing platform.
## 17. Software Engineering (CS 3110)

This repository is the system specified, designed and verified in the CS 3110 capstone manuscript (`docs/CS3110_FRIES_Capstone_Manuscript.pdf`).

### Where to find each deliverable

| Deliverable | Location |
|---|---|
| Final SRS (ISO/IEC/IEEE 29148), UML diagrams | Manuscript Part I; diagram sources in `docs/srs/` |
| Architecture, decision records, design patterns | Manuscript Part II; sources in `docs/architecture/` |
| Verification and validation | Manuscript Part III; `docs/testing/`, `docs/evidence/` |
| Configuration and project management | Manuscript Part IV; `CHANGELOG.md`, `docs/release/`, `docs/planning/` |
| Working prototype | Git tag `v1.0.0` and its GitHub Release |
| Demo video | See the links at the top of this file |

### Reproduce the verification evidence

Run from the repository root:

```bash
python -m coverage run --branch -m pytest -q > docs/evidence/pytest.txt
python -m coverage report -m --include="src/viewmodels/*,src/services/*" > docs/evidence/coverage.txt
python tools/check_layers.py src > docs/evidence/check_layers.txt
python tools/trace_check.py docs/testing/requirements.csv docs/testing/test_cases.csv > docs/evidence/trace_check.txt
```

`docs/testing/requirements.csv` lists every requirement with its ID and verification method, and `docs/testing/test_cases.csv` maps each automated test to a requirement. `tools/trace_check.py` fails if a requirement has no test case or a test case points to a missing test.

### Deferred or partial requirements

| Requirement | State | Reason |
|---|---|---|
| REQ-F-035 â€“ OCR for scanned PDFs and images | Deferred | Out of scope for v1.0.0; students paste text from scans instead. |
| REQ-NF-PORT-002 â€“ packaged Windows build | Partially implemented | Packaged build is not yet verified (see Section 12, item 8). |

**TODO (team):** add any other requirement from `docs/testing/requirements.csv` that the final release does not fully implement.

### Data and ethics

- Only synthetic data is used in the demo data, tests and screenshots. No real student data is stored in this repository.
- Learn Points have no cash value.
- AI-tool use is disclosed in `docs/contribution_and_ai_statement.md` and in the manuscript's AI Use Disclosure table.
