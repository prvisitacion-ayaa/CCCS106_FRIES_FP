# Combined project: CCCS 106 + CS 319 (IAS Track B1)

# Learn2Earn: An Academic Note-Sharing and Reward Platform

Learn2Earn is a desktop application developed for Camarines Sur Polytechnic Colleges (CSPC) students. It provides a platform where students can upload, discover, save, and share academic notes. Students earn Learn Points when their submitted notes are reviewed and approved by an administrator. The application combines academic resource sharing, note moderation, reward management, and role-based access control.

> **IAS One-Sentence Test:** Learn2Earn protects academic resources and user operations through authenticated access, role-based permissions, and controlled administrative approval.

---

## Table of Contents

1. [Project Information](#project-information)
2. [Problem and Purpose](#problem-and-purpose)
3. [Features](#features)
4. [Technology Stack](#technology-stack)
5. [User Roles and Permissions](#user-roles-and-permissions)
6. [Screenshots](#screenshots)
7. [Installation and Running the Application](#installation-and-running-the-application)
8. [Development Setup](#development-setup)
9. [Backend Deployment and Configuration](#backend-deployment-and-configuration)
10. [Architecture](#architecture)
11. [Security and Access Control](#security-and-access-control)
12. [Data, Privacy, and Recovery](#data-privacy-and-recovery)
13. [Testing and Quality Assurance](#testing-and-quality-assurance)
14. [Windows Packaging](#windows-packaging)
15. [Team Contributions](#team-contributions)
16. [Git Workflow and Definition of Done](#git-workflow-and-definition-of-done)
17. [Known Limitations](#known-limitations)
18. [Credits and License](#credits-and-license)

---

## 1. Project Information

| Information | Details |
|---|---|
| Project Name | Learn2Earn |
| Project Type | Desktop Application |
| Application Version | 1.0.0 |
| Programming Language | Python |
| User Interface Framework | Flet 0.86.5 |
| Architecture | MVVM with Service and Repository Layers |
| Courses | CCCS 106 and CS 319 |
| IAS Track | Track B1 |
| Organization | Camarines Sur Polytechnic Colleges (CSPC) |
| Target Users | CSPC Students and Administrators |
| License | See [LICENSE](LICENSE) |

**Academic Context**

- CCCS 106 – Application Development and Emerging Technologies
- CS 319 – Information Assurance and Security

**Project Repository:** [CCCS106_FRIES_FP](https://github.com/prvisitacion-ayaa/CCCS106_FRIES_FP)

**Development Branch:** `Crammer-2`

---

## 2. Problem and Purpose

Students often use different sources and platforms to find academic notes and learning materials. This can make it difficult to organize resources, discover useful notes, and identify materials that are relevant to their courses.

Learn2Earn addresses this problem by providing a centralized academic note-sharing platform.

The application supports the following objectives:

- Provide a centralized platform for student-uploaded academic resources.
- Allow students to discover notes based on their academic interests and topics.
- Encourage students to contribute useful learning materials.
- Maintain resource quality through administrator review and approval.
- Protect user accounts and application operations through access control.

**Sustainable Development Goal**

Learn2Earn supports **UN Sustainable Development Goal 4: Quality Education** by encouraging access to shared learning resources and supporting collaborative learning.

---

## 3. Features

### Student Features

- Student registration and authentication.
- Email verification.
- Password recovery through verification codes.
- Dashboard for accessing application features.
- Upload academic notes and attachments.
- Browse administrator-approved academic resources.
- Search notes using relevance-based matching.
- View matched terms and relevance percentages.
- Save notes for later access.
- View personal submissions and their statuses.
- Earn Learn Points when uploaded notes are approved.
- Access optional features using earned points.

### Administrator Features

- Administrator authentication.
- Dashboard for administrative activities.
- Review submitted academic notes.
- Approve or reject submissions.
- Manage student accounts.
- Manage academic references.
- View application activity.

### Search and Recommendation

Learn2Earn uses TF-IDF and cosine similarity to identify academic resources relevant to a student's search query.

Search results are grouped using these relevance labels:

| Similarity Score | Label |
|---|---|
| 0.35 and above | Most Relevant |
| 0.15 to below 0.35 | Relevant |
| Below 0.15 | Related Resource |

Only administrator-approved uploaded resources are included in the shared-resource search workflow.

### Reward System

Students earn Learn Points when their uploaded academic notes are approved by an administrator. These points can unlock optional application features.

---

## 4. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.13 |
| Desktop UI | Flet 0.86.5 |
| Backend API | FastAPI |
| Local Database | SQLite |
| Cloud Database | PostgreSQL through Neon |
| Object Storage | Tigris |
| API Communication | HTTPX |
| Password Security | bcrypt with legacy PBKDF2 verification support |
| Search Algorithm | TF-IDF and Cosine Similarity |
| PDF Processing | pypdf |
| Testing | pytest |
| Code Quality | Ruff |
| Deployment | Render |
| Version Control | Git and GitHub |

The desktop application uses a shared API client to communicate with the deployed backend. Local SQLite storage is also retained for application functionality that has not yet been migrated to the cloud.

---

## 5. User Roles and Permissions

Learn2Earn uses role-based access control (RBAC) to separate student and administrator responsibilities.

| Feature / Permission | Student | Administrator |
|---|:---:|:---:|
| Register an account | Yes | No |
| Log in | Yes | Yes |
| Manage own account | Yes | Yes |
| Upload academic notes | Yes | No |
| Browse approved notes | Yes | Yes |
| Search academic resources | Yes | Yes |
| Save notes | Yes | No |
| View own submissions | Yes | No |
| Earn Learn Points | Yes | No |
| Review submissions | No | Yes |
| Approve or reject notes | No | Yes |
| Manage user accounts | No | Yes |
| Manage academic references | No | Yes |
| View administrative activity | No | Yes |

Protected operations must be validated through the application's security and service logic. Hiding a button or screen is not treated as the only authorization control.

---

## 6. Screenshots

### Desktop Application

![Learn2Earn Desktop View](docs/screenshots/desktop_view.png)

### Additional Screenshots

Additional application and architecture screenshots are available in:

- `docs/screenshots/`
- `docs/architecture/`
- `docs/srs/`

**Mobile-width screenshot:** [Add screenshot when available]

---

## 7. Installation and Running the Application

### 7.1 Windows Packaged Application (For Group Testing)

The project includes a packaged Windows application inside `build/windows`.

Users who receive the complete project folder through Google Drive do not need to install Python, Flet, or the development dependencies to run the packaged application.

**System Requirements**

- Windows 10 or Windows 11 (64-bit).
- Internet connection for cloud-connected features.
- Sufficient storage space for the extracted project folder.

**Steps**

1. Download the complete Learn2Earn project folder from the shared Google Drive link.
2. Extract the downloaded folder completely.
3. Open the extracted `Learn2Earn` folder.
4. Make sure the `build/windows` directory remains intact.
5. Locate `Run-Learn2Earn.bat`.
6. Double-click `Run-Learn2Earn.bat`.
7. Wait for the application to launch.
8. Register or log in using your own student account.

**Important Notes**

- Keep the entire project folder together.
- Do not move the executable separately from its supporting build files.
- Use `Run-Learn2Earn.bat` instead of launching the executable directly because the batch file configures the cloud API URL.
- An internet connection is required for cloud-connected functionality.
- Report any errors, login problems, or features that do not work as expected.

**Google Drive Distribution Link:** [Insert shared Google Drive link]

### 7.2 Release Information

| Item | Link |
|---|---|
| GitHub Repository | https://github.com/prvisitacion-ayaa/CCCS106_FRIES_FP |
| Release Page | [Insert GitHub Release URL] |
| Windows Package | [Insert package link] |
| SHA-256 Checksum | [Insert checksum] |

---

## 8. Development Setup

This section is for developers who want to run Learn2Earn from its source code instead of using the packaged Windows application.

### Requirements

- Python 3.13
- Git
- Internet connection
- A compatible operating system
- Required Python packages listed in `requirements.txt`

### 8.1 Clone the Repository

```bash
git clone --branch Crammer-2 --single-branch https://github.com/prvisitacion-ayaa/CCCS106_FRIES_FP.git
```

Navigate to the project folder:

```bash
cd CCCS106_FRIES_FP/Learn2Earn
```

### 8.2 Create a Virtual Environment

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

### 8.3 Install Dependencies

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install the required packages:

```bash
pip install -r requirements.txt
```

### 8.4 Configure Environment Variables

Copy the example environment file.

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
cp .env.example .env
```

Edit `.env` and configure the required development settings.

Do not commit `.env` to GitHub. Never place real passwords, API keys, database credentials, or encryption secrets in the repository.

### 8.5 Run the Application

From the `Learn2Earn` project directory:

```bash
flet run
```

### 8.6 Demo Data

The project includes:

```text
scripts/seed_demo.py
```

This script is intended to create fictional demonstration data when running the project from source.

Only run it with an appropriately configured development database. Do not run demo-seeding scripts against the production database.

---

## 9. Backend Deployment and Configuration

Learn2Earn uses a FastAPI backend deployed through Render.

**Deployed API**

```text
https://learn2earn-api-c8r5.onrender.com
```

**Health Check**

```text
https://learn2earn-api-c8r5.onrender.com/api/v1/health
```

**Database Readiness**

```text
https://learn2earn-api-c8r5.onrender.com/api/v1/health/ready
```

The desktop application connects to the backend through its API client.

The Windows launcher configures the API URL automatically.

### Local Backend Development

The backend source code is located in:

```text
backend/
```

Install backend dependencies from its own requirements file:

```powershell
cd backend

py -3.13 -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

pip install -r requirements.txt
```

Configure the backend environment using `backend/.env.example`. Use a development database and development-only secrets.

Run database migrations:

```powershell
alembic upgrade head
```

Start the development API:

```powershell
uvicorn app.main:app --reload
```

The local API will normally be available at:

```text
http://127.0.0.1:8000
```

Do not copy production credentials into development environment files.

---

## 10. Architecture

Learn2Earn follows a four-layer architecture combining Model-View-ViewModel (MVVM) with service and repository responsibilities.

| Layer | Responsibility |
|---|---|
| View | Displays the interface and receives user interactions. |
| ViewModel | Manages screen state and application commands. |
| Service | Handles application rules, authentication, authorization, and protected operations. |
| Repository | Handles database access and persistence. |

### Architecture Flow

```text
User
  |
  v
Flet Views
  |
  v
ViewModels
  |
  v
Services
  |
  +--------------------+
  |                    |
  v                    v
API Client          Repository
  |                    |
  v                    v
FastAPI API          SQLite
  |
  v
Cloud Database
(PostgreSQL / Neon)
  |
  v
Object Storage
(Tigris)
```

The API client handles communication with the cloud backend, while the repository layer handles local persistence.

The application separates user-interface responsibilities from business logic and data access to improve maintainability and testability.

### Architecture Diagrams

See:

- `docs/architecture/`
- `docs/srs/`

---

## 11. Security and Access Control

Learn2Earn includes security features designed to protect user accounts, application resources, and administrative operations.

### Authentication

- Password hashing using bcrypt.
- Legacy PBKDF2 password verification support.
- Login attempt restrictions and temporary lockout.
- Session management and expiration.
- Account verification and password recovery workflows.
- Generic authentication error handling where applicable.

### Authorization

- Role-based access control.
- Student and administrator permission separation.
- Protected administrative operations.
- Ownership checks for user-specific resources.
- Separation of duties for protected workflows.

### Audit and Encryption

The security modules include:

- HMAC-based audit logging and chain verification.
- Field encryption support.
- Environment-first key management.
- Fail-closed handling for missing or invalid security keys.

### Security Documentation

Additional information is available in:

- `docs/security_design.md`
- `docs/CLOUD_AUTH_SESSION_DESIGN.md`
- `docs/rbac_gate_check.md`
- `docs/threat_model_and_risks.md`
- `docs/policy_and_compliance.md`
- `docs/test_and_pentest_report.md`

---

## 12. Data, Privacy, and Recovery

Learn2Earn handles account information, academic resources, uploaded attachments, and application activity.

### Data Storage

| Data | Storage |
|---|---|
| Local application data | SQLite |
| Cloud account and application records | PostgreSQL through Neon |
| Uploaded object files | Tigris object storage |
| Application logs | Local application data directory |
| Security keys | Protected application configuration / key storage |

### Privacy and Security Practices

- Environment variables are used for sensitive configuration.
- Production credentials are excluded from source control.
- User access is controlled through authentication and authorization.
- Administrative operations are restricted by role.
- Local database and application data are separated from the source-code directory.

### Backup and Recovery

Refer to:

`docs/bia_and_recovery.md`

The document describes the project's business impact and recovery considerations.

---

## 13. Testing and Quality Assurance

Learn2Earn uses automated tests to verify application behavior, security controls, and backend functionality.

### Desktop Application Tests

From the `Learn2Earn` directory:

```powershell
python -m pytest .\tests -q
```

### Backend Tests

From the `Learn2Earn/backend` directory:

```powershell
python -m pytest .\tests -q
```

### Code Quality

Run Ruff:

```powershell
ruff check .
```

### Test Coverage

Run:

```powershell
pytest --cov=src --cov-report=term-missing --cov-report=html
```

Open the generated HTML report:

```powershell
start htmlcov\index.html
```

### Security Scans

The project also uses:

```powershell
bandit -r src backend/app
```

```powershell
pip-audit -r requirements.txt
```

Security scan reports should be reviewed and retained in the appropriate security documentation folder before the final submission.

### Continuous Integration

The GitHub Actions workflow is located at:

```text
.github/workflows/ci.yml
```

It runs automated quality checks for repository changes.

---

## 14. Windows Packaging

Learn2Earn uses Flet to create a standalone Windows desktop application.

### Build Command

From the project root:

```powershell
flet build windows
```

The generated application is located in:

```text
build/windows/
```

The complete build directory must be retained when distributing the application.

### Distribution

For Windows testing, distribute the complete project folder containing:

- Application source files.
- Backend files.
- Documentation.
- `build/windows/`.
- `Run-Learn2Earn.bat`.

Do not distribute only the executable file.

The packaged application is intended to run without requiring the recipient to install Python or the development dependencies.

---

## 15. Team Contributions

| Member | Assigned Role | Responsibilities |
|---|---|---|
| [Member 1] | [Role] | [Assigned features and contributions] |
| [Member 2] | [Role] | [Assigned features and contributions] |
| [Member 3] | Testing | Test execution, verification, and documentation of issues |

Update this table with the actual team members and their contributions.

---

## 16. Git Workflow and Definition of Done

### Branching Strategy

The project uses Git and GitHub for version control.

The personal development branch used for the latest Learn2Earn update is:

```text
Crammer-2
```

The group integration branch is:

```text
main
```

### Development Workflow

1. Create or use the appropriate development branch.
2. Implement the assigned changes.
3. Run the relevant automated tests.
4. Review the changes before staging.
5. Commit changes with descriptive messages.
6. Push changes to the appropriate branch.
7. Create a Pull Request for group review.
8. Merge only after review and successful verification.

### Definition of Done

A change is considered ready for integration when:

- The implementation meets its intended requirements.
- Relevant automated tests pass.
- No unintended files or secrets are included.
- Code quality checks are completed.
- Documentation is updated when necessary.
- The changes have been reviewed before merging.

---

## 17. Known Limitations

The following limitations should be considered when using or evaluating Learn2Earn:

1. Not all application features have been migrated to cloud storage.
2. Some application functionality continues to use local SQLite persistence.
3. Cloud-connected features require an active internet connection.
4. Email verification and password recovery depend on the backend email configuration.
5. The Windows packaged application is intended for Windows systems.
6. The application requires further integration and compatibility testing before claiming complete cloud synchronization.
7. Search results depend on the content and quality of uploaded academic resources.
8. The application is an academic project prototype and is not presented as a production-certified enterprise platform.

---

## 18. Credits and License

### Project Credits

Developed by the Learn2Earn project team for:

- CCCS 106 – Application Development and Emerging Technologies
- CS 319 – Information Assurance and Security

Camarines Sur Polytechnic Colleges (CSPC)

### AI Use and Contribution Statement

Refer to:

[`docs/contribution_and_ai_statement.md`](docs/contribution_and_ai_statement.md)

### License

This project is distributed under the license included in:

[`LICENSE`](LICENSE)

---

## Project Demonstration Videos

**CCCS 106 – Application Development Demo and Code Walkthrough**

[\[YouTube Link\]](https://youtu.be/b4Nww4k8B3E?si=pU3dge5Jlri4TV-k)

**CS 319 – Information Assurance and Security Demo**

[\[YouTube Link\]](https://youtu.be/b4Nww4k8B3E?si=pU3dge5Jlri4TV-k)

Both videos should be uploaded as Unlisted videos, and their links should be included in the final submission.

---

**Learn2Earn — Share Knowledge. Earn Points. Learn Together.**
