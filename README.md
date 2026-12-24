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
# Business process discovery and opportunity assessment

The process catalog supports workspace-scoped process records with owner, team, lifecycle, risk, data classification, systems, inputs, outputs, handoffs, policy references, data notes, current steps, a Mermaid-style source field, and a live step-flow preview. It records volume, total cycle time, manual minutes, hourly cost, errors, exceptions, approval wait, and manual-entry share. Each save creates an immutable version snapshot with editor and change note; prior versions can be restored as a new revision. Interview/observation notes and UTF-8 TXT, Markdown, or CSV documents up to 512 KB are stored with the process.

The catalog can search name/team/purpose and filter by team, risk, lifecycle, automation state, and estimated annual manual value. Process and opportunity CSV exports are workspace scoped and neutralize spreadsheet formulas.

## Opportunity scoring

Choose **Assess automation** on one process or **Assess process catalog** to create/update candidates. This is a deterministic planning heuristic, not a generative AI recommendation. It calculates estimated annual manual hours from weekly volume × manual minutes × 52 / 60, then applies a 50%, 65%, or 75% automatable-share assumption for high, medium, or low risk. Annual value multiplies estimated hours by the entered hourly cost. The priority score blends value (40%), readiness (30%), inverse effort (20%), and inverse risk (10%). The detail page shows the formulas and missing prerequisites. These estimates need a pilot and owner review before anyone treats them as savings.

Implementation cost starts from estimated implementation hours (12 base + 4 per mapped step + 8 per connected system, with risk/data-classification additions) multiplied by the entered hourly cost. Monthly run cost starts at 5% of annual estimated value divided by 12. Time-to-value uses two calendar days per eight implementation hours, with a seven-day minimum. Users can override those planning assumptions; assessment refreshes preserve overrides and human-led decisions. Enter actual annual hours and value after a pilot to compare measured impact with the original estimate.

High-risk, confidential, and restricted-data processes are flagged for human oversight. Heuristic bottleneck signals can highlight manual entry, approval waits, recurring errors/exceptions, high recurring manual workload, multiple handoffs, and possible process overlap. Similarity warnings are only prompts for investigation.

The process catalogue, editable map, revisions, documents, recommendations, decisions, and measured impact are implemented in this branch. Assessment currently uses rules and recorded process metrics; it does not call an external AI model. No workflow is executed or third-party business-system action is taken.
# Workflow studio, connector registry and approvals

The workflow studio is available at `/workspace/automation/` for signed-in workspace members. Owners and admins can create versioned JSON workflow drafts, simulate structural outcome paths, and request independent publication approval. Simulations do not execute connector calls.

A workflow definition is a `steps` array. Supported step types are `trigger`, `action`, `condition`, `branch`, `loop`, `transform`, and `validate`. Connector registry entries describe provider type and requested permission labels. Provider credentials are deliberately excluded from workflow JSON and database fields; `secret_reference` is metadata only. OAuth adapters and live provider execution require separate provider-specific setup and are not enabled by this registry.

Publication requests are workspace scoped, expire after the configured approval policy period, and cannot be approved by the requester. Workflow and workspace stop controls block resume through the UI. Review records preserve requester, approver, reason, and timestamps.

Tests use SQLite and verify tenant isolation, safe simulation, and self-approval rejection.

## Workflow runtime

Workflow drafts have a simple visual step editor for triggers, actions, conditions, branches, loops, validation, and field transforms. Definitions remain versioned JSON so they can be reviewed and diffed. The evaluator supports sample data, condition checks, basic transforms, validation, and simulated failure and timeout cases. A simulation never performs an external action.

Published workflows can enqueue durable, idempotent jobs. Run `python manage.py run_workflow_jobs` as a worker process to claim due jobs, evaluate internal workflow steps, record outputs, and retry raised runtime errors. The worker uses database row locks where supported. Use a process supervisor to keep it running. Scheduled jobs use the `run_at` field.

The current worker is not a general-purpose integration executor. Action steps only modify the in-memory simulation payload. No provider API is called, and OAuth sandboxes are not wired. Loops currently inspect the collection and report item count; nested loop-body execution remains a future extension. Retry behavior covers raised errors, while explicit provider rate-limit/backoff policies require real provider adapters.
