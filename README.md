# TaskForge

TaskForge helps teams map business operations, find valuable automation opportunities, and create reliable workflows with AI assistance.

## Current foundation

Django 5.2 project with a PostgreSQL-first database configuration, email-based accounts, workspace membership roles, a protected workspace dashboard, and starter health endpoint. AI recommendations, workflow execution, and external integrations are roadmap items, not active features yet.

## Requirements

- Python 3.12+
- PostgreSQL 16+ (local development may use SQLite when `DATABASE_URL` is unset)

## Run locally (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Set `DATABASE_URL` to your PostgreSQL connection string when a local PostgreSQL server is available, for example `postgresql://taskforge:password@localhost:5432/taskforge`. Without it the project uses SQLite so onboarding can start before PostgreSQL is installed. Configure `DJANGO_SECRET_KEY` with a strong unique value outside local development. `DJANGO_DEBUG` defaults to true for local use.

Visit `/` for the landing page, `/accounts/signup/` to create an account, `/accounts/login/` to sign in, `/workspace/` for the protected workspace, `/health/` for service status, and `/admin/` for Django administration. The first registered account can create a workspace during signup.

## Product plan

1. Workspace profile and onboarding.
2. Team invitations, workspace roles, and access boundaries.
3. Validated business data forms and CSV imports.
4. Process inventory with owners, tools, inputs, outputs, and exceptions.
5. Opportunity ranking by value, effort, readiness, and risk.
6. AI suggestions grounded in supplied business data and reviewed by a human.
7. Workflow designer with triggers, conditions, approvals, and recovery paths.
8. Scoped third-party integrations and credential lifecycle.
9. Approval inbox for consequential actions.
10. Reliable execution queue with idempotency and retry policies.
11. Run history, troubleshooting, and controlled replay.
12. Configurable alerts and escalation.
13. Transparent operational reporting and estimated value.
14. Audit, retention, export, and deletion controls.
15. Guided adoption and feedback.

AI should draft and explain proposed automation. Deterministic workflow rules and explicit approvals should govern actions. Keep all business records workspace-scoped and log important changes.
# Initialize database schema before applying migrations on a fresh checkout
python manage.py makemigrations accounts workspaces
python manage.py migrate


## Workspace foundation setup

Workspace owners can edit company details, create separate workspaces, invite teammates, and assign admin/member/viewer roles. Invitation links expire after seven days and only the invited email can accept. CSV and XLSX uploads are limited to 2 MB and 1,000 rows and are previewed before confirmation. Confirmed imports are retained as workspace-scoped records; define a retention policy before production use. Workspace profile and team changes are recorded in a read-only audit log.

English/Sinhala labels and light/dark themes are available in the signed-in navigation. Google sign-in uses django-allauth. To enable it, configure a Google OAuth web client and set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`. Add `http://127.0.0.1:8000/accounts/google/login/callback/` to the OAuth client's authorized redirect URIs. Do not commit these values.

For production, configure HTTPS, a unique Django secret, allowed hosts, SMTP, and account email verification. Google OAuth remains unavailable until its client credentials are configured.
