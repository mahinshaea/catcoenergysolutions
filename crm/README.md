# CATCO Energy sales workspace

A local staff CRM for CATCO's Kerala solar, battery and backup-power business. Open [the CRM](http://127.0.0.1:8126) on the hosting computer. The [public enquiry form](https://catcoenergy.in/#contact) is connected through the Cloudflare Worker and local n8n. The application uses Django 5.2 LTS, PostgreSQL 16, Waitress and n8n. Server-rendered forms keep validation, CSRF protection and permissions in one backend. All counts and charts query PostgreSQL. The public website and local CRM have separate deployments.

## This computer

The local Docker Compose project is `catco-energy-workspace`. From this directory use `.\local.ps1 status`, `.\local.ps1 start` or `.\local.ps1 stop`. Docker Desktop must be running. Services use restart policies and named volumes. Stopping services retains data. When the computer is offline, the website queues new enquiries in Cloudflare until the collector resumes. The CRM and n8n publish only loopback ports. PostgreSQL runs on the private Compose network.

Runtime configuration and first-login details live under `%LOCALAPPDATA%\CatcoEnergyWorkspace`. Open `staff-login.txt` for the local administrator login. Change the password and add the real administrator email in Workspace settings. Create employee accounts in Settings. Staff can change their own password at `/password/`. Everyone can read their assigned notices under Notifications, including when external SMTP is offline.

## Fresh installation

1. Install Docker with Compose. Copy `.env.example` to a private `.env`. Generate a different random value for each key, for example with `python -c "import secrets;print(secrets.token_urlsafe(48))"`. Configure the secrets, including the website-header credential. Keep the example hosts for loopback. Use the actual service URL in `CRM_URL`.
2. Run `docker compose --env-file .env up -d --build`. The web entrypoint migrates the database and collects static assets before serving requests. Check `docker compose logs crm` and visit the local URL.
3. Run `docker compose exec crm python manage.py createsuperuser`. This prompts for the first staff administrator. Subsequent employee provisioning goes through the authenticated settings page. Superusers always have administrator access.
4. Follow [automation setup](docs/automation.md) to import workflows and configure the employee mail transport. Link the public website using [Cloudflare intake](docs/cloudflare.md).
5. For a host-native installation, install the pinned Python requirements into a virtual environment, point the PostgreSQL environment settings at a dedicated database, run `python manage.py migrate`, `python manage.py collectstatic --noinput`, `python manage.py createsuperuser`, then `waitress-serve --listen=127.0.0.1:8126 config.wsgi:application`. The container n8n HTTP nodes must be able to resolve the CRM service address.

## Working with records

- Use **Leads** for manual enquiries, qualification and account assignment. Normalized phone and email constraints protect contact identity. Converting a lead keeps its ID and history. The customer directory also supports existing customers entered directly.
- **Sales pipeline** supports dragging a deal to another stage and a keyboard-friendly stage selector. Enter the expected closing date, probability, owner and product. Forecast sums the value of open deals multiplied by their probabilities. Won and lost transitions set the actual closing timestamp.
- A contact profile brings together previous enquiries, interactions, follow-ups, deals and received payments. Each payment has a unique reference, amount, date and product. Total sales uses won deal value. Monthly revenue uses dated payment receipts. The lead conversion denominator is the number of originating leads.
- Administrators and managers see all team records. Representatives see their own contacts and their assigned deals and tasks. The reports page supports monthly and yearly cohorts, won/lost totals and sales by employee, lead source and cash receipts, with CSV and native Excel downloads.
- Administrators manage employees, stages, sequence intervals and escalation age. Completed and lost leads are excluded from subsequent sequence reminders. Staff can also exclude individual profiles.

## Operations and recovery

Set `CATCO_BACKUP_DIR` to a backup folder on a drive with space, then run `.\local.ps1 backup` for PostgreSQL custom-format dumps of both the CRM and automation databases on this installation. The script verifies the archive catalogue and prints the resulting path. Schedule it nightly with Windows Task Scheduler while the PC is on. Keep encrypted off-machine copies and retain the latest seven daily and four weekly backups. Back up the n8n volume and its encryption key separately while n8n is stopped. Treat database backups as customer data.

For a restore drill, create a separate empty database, copy a dump into the PostgreSQL container, run `pg_restore --exit-on-error --no-owner -U catco -d <empty_database> <dump>` and compare record counts before using the restored database. Keep the original database until the restore is verified. Check container logs for intake and delivery errors and monitor disk space.

For a future remote deployment terminate HTTPS at a trusted reverse proxy, restrict accepted hostnames, set `PRODUCTION=1`, configure `CRM_URL`, the n8n public URL and secure cookies. Enable `TRUST_TLS_PROXY=1` only behind a proxy that replaces the forwarded protocol header. Local HTTP is deliberately restricted to loopback.

## Verification and source

Application regression tests require a disposable PostgreSQL test database. Run the tests with a PostgreSQL test account that has CREATEDB. In Compose, supply that test account to an ephemeral CRM container using `docker compose run --rm --no-deps -e POSTGRES_USER -e POSTGRES_PASSWORD --entrypoint python crm manage.py test sales`. Django creates and destroys a separate test database. The normal application account has no cluster administration privileges. For Cloudflare handler checks run `node integrations/cloudflare/test.mjs` with Node 24. See [test results](docs/testing.md), [business research](docs/business.md), [workflow setup](docs/automation.md), and [Cloudflare configuration](docs/cloudflare.md).

The application lives in `config/`, `sales/`, `templates/` and `static/`. Versioned database migrations are under `sales/migrations/`. Workflow exports contain credential references. Customer records, passwords, mail tokens and n8n credential material belong outside Git.
