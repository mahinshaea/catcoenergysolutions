# Verification record

Local verification used PostgreSQL 16, the built Django application, a separate test database, and synthetic contact information. The public website inspection was read-only until the authenticated Cloudflare inbox was deployed.

| Check | Evidence |
| --- | --- |
| Backend and role boundaries | Ten Django regression cases passed on 26 November 2026. They cover sign-in, administrator-created staff accounts, representative isolation, CSRF, manager access, staff inbox isolation, lead normalization, search, filters, conversion, direct customers, tasks, deal transitions, payments and report exports. |
| Intake reliability | Authenticated n8n webhook accepted a sample submission, then returned an existing receipt on replay. Two distinct events for the same person create two interactions on one profile. |
| Reminders and reports | Database tests exercised upcoming, overdue, stale and completed reminders, sequence exclusion, daily summaries, claims, leases and acknowledgements. |
| Public Cloudflare inbox | Production GET returned 401 without authentication and 200 with the configured collector. A labelled synthetic POST returned 201 with a receipt. The SQLite-backed handler test covered validation, retries, throttling, acknowledgement and payload removal. |
| Database recovery | The local database recovered after Docker Desktop restarted. A custom-format PostgreSQL archive passed catalogue verification before the migration to a restricted application login. |
| Google mailbox | The mail ingestion API was tested with synthetic messages. A real Google mailbox requires staff OAuth authorization. |

The read-only browser suite passed sign-in, navigation and seven screens at 1440, 768 and 390 pixels after correcting the mobile lead form width. Run `qa/browser_check.py` with Playwright and a locally installed Edge or Chrome browser. Pass the staff password on stdin.

The dedicated n8n scheduler ran accelerated copies of the task, sequence, summary and employee email workflows. Mailpit captured exactly four synthetic staff messages: lead creation, overdue task, day 7 follow-up and daily summary. Each outbox row had its sent acknowledgement in PostgreSQL. The QA containers were stopped after the check. No customer email was sent.

The backup was restored with pg_restore into a disposable database. The recovered employee table contained the provisioned administrator. The runtime role was confirmed as catco_app with neither SUPERUSER nor CREATEDB.
