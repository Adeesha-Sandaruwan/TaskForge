# TaskForge

See [Operations deployment and usage](docs/operations.md) for the dashboard, run monitoring, analytics and notification worker.

See [Control center](docs/control-center.md) for scheduling, releases, reports, security and deployment setup.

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

## Connecting business systems

Open **Automations → Connections** as a workspace owner or admin. Add a provider, configure its OAuth app on the server, then choose **Connect account** and **Test connection**. The callback path is `/workspace/automation/connectors/oauth/callback/`. Register its full HTTPS URL with each provider. Google sign-in credentials are separate from connector credentials.

Set `CONNECTOR_ENCRYPTION_KEY` to a Fernet key and keep it in your secret manager. Generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Configure `CONNECTOR_GMAIL_CLIENT_ID` and `CONNECTOR_GMAIL_CLIENT_SECRET` for Gmail. Use the same naming pattern with `GOOGLE_CALENDAR`, `GOOGLE_SHEETS`, `HUBSPOT`, `ZENDESK`, `XERO`, and `JIRA`. Register the requested scopes shown in the connection screen with each provider. Google restricted scopes may require verification before public deployment.

For Zendesk enter the subdomain. For Xero and Jira enter an authorised organisation or site ID. Test the connection to see available IDs. For Sheets enter a spreadsheet ID. Use separate test accounts or provider sandboxes where available. Live API calls require real provider consent and have not been verified against your accounts.

For approved APIs, set `CONNECTOR_API_ALLOWLIST` to a server-managed JSON object. Each named entry needs an HTTPS `origin`, a `health_path`, an optional `token_env` naming a server secret, and a `routes` object mapping operation names to fixed `method` and `path` values. Redirects are disabled. Never put credentials in workflow inputs.

In the workflow canvas, select a connection ID and operation, then map input fields using `{{field.path}}`. Set an output field and sample provider result if later steps use the response. Preview the run and confirm the listed actions. The worker rejects actions that differ from the reviewed preview. Provider results that cannot be predicted may require a new preview. Run `python manage.py run_workflow_jobs` under a process supervisor on PostgreSQL. A rate-limited action is retried with delay. An uncertain provider outcome requires checking the provider before starting another run. Pausing or cancelling cannot undo a request already sent.

Disconnect removes local credentials. Google and Xero also receive a revocation request. For other providers, revoke the app in the provider account when necessary. Review connector events and job step logs for outcomes. Apply migrations before starting workers.

## Operations and approval setup

Owners and admins can open **Workflow studio → Approval inbox → Approval rules**. Set review roles in order, a review team, risk or amount thresholds, expiry and a backup. Assign team names under **Team access**. Each stage needs a different eligible reviewer. Requests expire and backups become eligible after escalation. A changed workflow version requires a new request.

External runs and high risk runs require approval of the previewed actions. Manage requests in the inbox. Emergency controls in the workflow studio pause affected jobs and invalidate their worker leases. Review paused jobs before resuming. A request already sent to a provider cannot be recalled. Provider responses in job records and action receipts are encrypted using `CONNECTOR_ENCRYPTION_KEY`.

For deployment, set `DJANGO_DEBUG=false`, a unique `DJANGO_SECRET_KEY` of at least 32 characters, PostgreSQL `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, SMTP settings and provider secrets. Enable `TRUST_PROXY_HTTPS` only behind a trusted proxy that sets the header. Configure HTTPS at the host. Use the Procfile release, web and worker processes. The worker checks approval deadlines and processes due jobs. Run `python manage.py collectstatic --noinput` during the build and `python manage.py migrate --noinput` during release. Use `/health/` for liveness and `/health/ready/` for database readiness.

Back up PostgreSQL before release and rehearse restoring it into an isolated database. Keep encryption keys in a secret manager and back them up separately. Verify the restored database and credentials before switching traffic. Roll back application code only after checking migration compatibility. Monitor failed jobs, expired approvals, connection health and structured request logs. Set provider error alerts in your hosting service.

Webhook subscriptions are created in the workflow studio. Send `X-TaskForge-Timestamp` as Unix seconds, `X-TaskForge-Event-ID` as a unique ID, and `X-TaskForge-Signature` as the lowercase HMAC-SHA256 hex digest of `timestamp + "." + event_id + "." + raw_body`, using the secret shown once on creation. Events older than five minutes are rejected. Each event creates a review request and repeated event IDs are ignored. Rate limit the endpoint at the hosting edge.

Use provider test accounts for integration verification. OAuth consent, real provider actions, PostgreSQL concurrency, backup restoration and a deployed HTTPS environment require access to those systems and must be verified there.
