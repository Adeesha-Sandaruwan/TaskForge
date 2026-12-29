# Control center

Open **Control center** in the sidebar. Workspace members can search and inspect records. Owners and admins manage schedules, releases, reports, incidents, KPI targets, usage limits and retention.

## Releases and scheduling

Create development, staging and production environments. Propose a published workflow version and have a different manager approve it. A rollback creates another proposal from a superseded release. Compare definitions before approving.

Create a daily, weekly or monthly schedule against an active release. The preview calculates the next occurrence in the selected timezone. Month-end dates are clamped to the last day of shorter months. Daylight-saving gaps move forward to the next valid minute.

Low and medium risk workflows may be scheduled. External actions require an independent manager to review the exact recurring plan. Editing the schedule clears approval. Each occurrence checks the plan, connection status and reviewer access again. High-risk workflows require individual approval through the workflow studio. Stopped or superseded releases pause their schedules. Update the schedule to an active release before enabling it again.

## Reports and incidents

Scheduled reports save a snapshot and notify their owner. Email delivery is opt-in under Notifications. Failed jobs create incidents for managers to investigate and resolve. KPI targets and measured values can be edited by managers.

## Usage and retention

Usage limits count attempted AI, workflow and connector operations per UTC month. AI cost estimates require provider token usage and configured model prices. Set `AI_MODEL_PRICES` to a JSON object mapping model names to input and output USD prices per million tokens, for example `{"model-name":{"input":1,"output":2}}`. Use your contracted rates. Missing prices are shown as unavailable.

Data governance identifies possible duplicate process names and supports versioned bulk archiving. Retention is disabled by default. When enabled, the worker deletes old completed notification records and report snapshots after the configured periods. Audit records and execution receipts are preserved. Back up data before enabling retention.

## Production setup

1. Install dependencies with `python -m pip install -r requirements.txt`.
2. Configure PostgreSQL, a unique Django secret, HTTPS, allowed hosts, trusted CSRF origins and SMTP. Set `PUBLIC_BASE_URL` to the public HTTPS origin.
3. Generate separate Fernet keys for `MFA_ENCRYPTION_KEY` and `CONNECTOR_ENCRYPTION_KEY` using `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Store the keys securely and keep them stable across deployments. Back them up separately from the database.
4. Back up PostgreSQL, then run `python manage.py migrate --noinput` and `python manage.py collectstatic --noinput`.
5. Run the web process and `python manage.py run_operations_worker` under a supervisor. The Procfile defines both. Configure hosting alerts, log collection and database backups.
6. Verify SMTP, OAuth, MFA recovery, provider actions, PostgreSQL concurrency and backup restoration in staging before serving production traffic.

Two-factor authentication supports authenticator apps, recovery codes and security keys through django-allauth. MFA is available for users to enable individually. Account security lists and revokes Django sessions. Security alerts are recorded in each of the user's workspaces.

The interface includes Sinhala translations for common navigation and controls. Additional page copy and third-party authentication text need language review and translation coverage before a fully localized release.
