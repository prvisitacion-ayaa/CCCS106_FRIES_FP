# Learn2Earn: An Academic Note-Sharing and Reward Platform

**Project:** Learn2Earn  
**Institution:** Camarines Sur Polytechnic Colleges (CSPC)  
**Department:** College of Computer Studies  
**Courses:** CCCS 106 – Application Development and Emerging Technologies / CS 319 – Information Assurance and Security  
**Application Version:** 1.0.0  
**Project Status:** Prototype – Integrated Development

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

- TF-IDF (Term Frequency–Inverse Document Frequency).
- Cosine similarity.
- Text preprocessing and feature extraction.
- Relevance-based resource ranking.

The search functionality compares a student's search query with available approved student-contributed resources.

Resources are classified using relevance thresholds:

| Similarity Score | Classification |
|---|---|
| 0.35 and above | Most Relevant |
| 0.15–0.34 | Relevant |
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

| Technology | Purpose |
|---|---|
| Python 3.12+ | Main programming language |
| Flet 0.86.5 | Desktop application interface |
| SQLite | Local database |
| FastAPI | Backend API |
| HTTPX | API communication |
| scikit-learn | TF-IDF and cosine similarity |
| bcrypt | Password hashing |
| cryptography | Encryption utilities |
| pypdf | PDF text extraction |
| pytest | Automated testing |
| pytest-cov | Test coverage |
| Ruff | Code quality and linting |

---

## 4. System Architecture

Learn2Earn follows a layered architecture using the Model-View-ViewModel (MVVM) pattern.

### Application Layers

1. **Views** – Present the user interface and handle user interactions.
2. **ViewModels** – Manage application behavior, validation, and communication between views and services.
3. **Services** – Handle application logic, authentication support, search, evaluation, and other reusable operations.
4. **Repository** – Centralizes database operations.
5. **Database** – Stores application records using SQLite.

### Architecture Flow

Flet Views → ViewModels → Services → Repository → SQLite Database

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
│
├── backend/
│   ├── app/
│   └── tests/
│
├── docs/
│   ├── security_design.md
│   ├── threat_model_and_risks.md
│   ├── rbac_gate_check.md
│   ├── policy_and_compliance.md
│   ├── bia_and_recovery.md
│   ├── test_and_pentest_report.md
│   ├── dev_log.md
│   └── contribution_and_ai_statement.md
│
├── scripts/
│   └── seed_demo.py
│
├── src/
│   ├── assets/
│   │
│   ├── data/
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── repository.py
│   │   └── seed.py
│   │
│   ├── security/
│   │   ├── auth.py
│   │   ├── rbac.py
│   │   ├── audit.py
│   │   └── crypto.py
│   │
│   ├── services/
│   │   ├── authentication
│   │   ├── API client
│   │   ├── search
│   │   ├── evaluation
│   │   └── other application services
│   │
│   ├── viewmodels/
│   │
│   ├── views/
│   │
│   └── main.py
│
├── tests/
│
├── .env.example
├── CHANGELOG.md
├── LICENSE
├── MERGE_NOTES.md
├── pyproject.toml
├── requirements.txt
└── README.md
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
git clone <repository-url>
```

Navigate to the project directory:

```bash
cd Learn2Earn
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

All test results should be reviewed before considering the application ready for submission.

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

Record the results of security testing and document any identified vulnerabilities.

Do not report a security scan as passed without executing and reviewing its results against the final project.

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

Update responsibilities according to the team's final approved task assignments.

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

---

## 15. License

This project is distributed under the MIT License.

See the `LICENSE` file for additional information.

---

## 16. Acknowledgment

Learn2Earn is developed as an academic project for the College of Computer Studies at Camarines Sur Polytechnic Colleges.

The project demonstrates the application of software engineering, application development, database management, information assurance, security principles, and collaborative learning through a student-centered academic resource-sharing platform.

**Learn2Earn – Share Knowledge. Earn Rewards. Learn Together.**
