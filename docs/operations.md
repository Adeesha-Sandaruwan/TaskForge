# Operations

Open **Operations** in the sidebar to see run health, approvals, connections and estimated value. The dashboard refreshes every 20 seconds while visible. **Runs** lists jobs and shows their step timeline, refreshed every 10 seconds. Managers can retry failed runs when the published version still matches and no provider action has an uncertain outcome.

**Analytics** shows annual value estimates, measured results, first-year costs and estimated ROI. The comparison chart includes only opportunities with recorded measurements. ROI is net estimated value divided by first-year cost. Values use the workspace currency.

**Notifications** contains personal, workspace-scoped alerts. The operations worker scans for recent failed jobs, pending approvals, escalated approval stages and expiring connections that lack refresh credentials. Alerts are deduplicated. Users can opt into email for each alert type. Email delivery uses a leased queue with bounded retries. A crash after SMTP accepts a message can result in duplicate delivery.

## Deployment

1. Back up PostgreSQL and run `python manage.py migrate --noinput`.
2. Configure SMTP using the email settings in `.env.example`. Set `PUBLIC_BASE_URL` to the public HTTPS origin to include links in emails.
3. Configure `CONNECTOR_ENCRYPTION_KEY` for provider credentials and encrypted provider results.
4. Run `python manage.py collectstatic --noinput` during the build.
5. Run the web process and `python manage.py run_operations_worker` under a process supervisor. The Procfile defines both. Monitor worker health, failed jobs and email delivery states.
6. Verify real SMTP delivery, PostgreSQL locking, provider consent and browser layouts in a staging environment before release.

The worker scans every 30 seconds. Email is opt-in per user and workspace. A connection with a refresh token is not treated as expiring solely because its short-lived access token is near expiry. Provider refresh failures still require connection troubleshooting.

## Verification

Run `python manage.py test`, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. The operations tests cover tenant isolation, dashboard rendering, safe retries, redacted timelines, analytics, alert deduplication and email retry behavior.
