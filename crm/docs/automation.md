# n8n workflows

Workflow metadata and encrypted credentials use a dedicated local PostgreSQL database and role, both named `catco_automation`. The required broker token is set for external task-runner mode. The supplied flows use built-in nodes.

The local automation engine runs independently from the existing n8n installation on this PC. Its editor is on http://localhost:5686. All CRM HTTP nodes talk to the private Compose service at http://crm:8126. Schedule times use Asia/Kolkata.

## Installation and credentials

On this PC the dedicated editor has already been provisioned. Its login is in `%LOCALAPPDATA%\CatcoEnergyWorkspace\local-automation-login.txt`. Five workflows are published. Staff notifications appear in the CRM while external SMTP is disconnected. The SMTP and Gmail workflows can be configured in the editor.

On a fresh installation, complete the owner setup in the local editor. With the new dedicated container running, use `python workflows/install.py catco-energy-workspace-n8n-1 --env-file <private-env-path>`. Import into a new dedicated workspace. The importer uses fixed workflow IDs to support deployment and resets imports to inactive. It places import-only credential material in container memory and then removes it. Use the editor to publish the workflows needed for your installation. Preserve local customizations before reimporting.

| Credential | Use |
| --- | --- |
| CATCO automation | HTTP Header Auth, Authorization = Bearer plus AUTOMATION_TOKEN. Restricted to CRM scheduling, mail ingestion and staff delivery endpoints. |
| CATCO intake | Separate Authorization bearer credential for the CRM intake endpoint. |
| CATCO website | Separate Authorization bearer credential for trusted inbound n8n webhook callers. |
| CATCO Cloudflare pull | Authorization bearer matching the Cloudflare project's CATCO_PULL_TOKEN. |
| CATCO staff SMTP | Configure your approved employee mail transport and update the From field to its approved sender. |
| CATCO reviewed mailbox | Gmail OAuth credential in the owner's n8n account. Attach to the Gmail trigger and draft node only after mailbox authorization. |

## Workflow behavior

1. **Website enquiry** accepts an authenticated POST to `/webhook/catco-verified-enquiry`. Required fields are event_id, name, message and a reachable email or phone. The CRM normalizes identity, locks concurrent intake, selects an active representative with the fewest contacts, records the timeline and queues employee notifications. Without representatives it uses an active admin. A retried event returns the previous receipt. New submissions from an existing contact add new timeline entries. Ambiguous email/phone matches require staff review.
2. **Pull Cloudflare enquiries** is the local-host alternative to inbound delivery. Every five minutes it reads the protected D1-backed queue, records each event in PostgreSQL and acknowledges only a successful commit. It works while the local service has no publicly reachable address. Configure and test the Cloudflare deployment before enabling it.
3. **Employee email delivery** claims up to 20 outbox records each minute. SMTP sends to the responsible employee and administrators using their staff email addresses. It acknowledges each delivery using its private lease. Claimed work becomes available after 15 minutes on failure. Normal repeated scheduler runs deduplicate. An SMTP server accepting an email immediately before a worker failure can still cause a repeated delivery on retry.
4. **Task reminders** checks deadlines every ten minutes. It queues advance and overdue messages for assigned staff. It escalates inactive open leads to administrators after the configured interval. The reminder identity includes the scheduled deadline.
5. **Lead follow-up sequence** checks every hour. New enquiries generate the day-zero notification immediately. Default subsequent reminders fall on days 1, 3 and 7. Staff can opt a lead out. Closed and converted leads stop the sequence. After downtime only the latest due step runs.
6. **Daily business summary** runs at 18:00 India time, queues a daily report for active administrators and deduplicates it by date. It includes new and contacted leads, deal outcomes, pending and overdue tasks and urgent enquiries.
7. **Customer email to review draft** monitors inbound messages carrying the Gmail label `catco-crm`. Staff or a mailbox rule choose which inquiries receive that label. It matches the sender, records the email and marks it for response, then saves a proposed acknowledgement in Gmail Drafts. Staff review and manually send any reply. The workflow has no customer send operation.

Open n8n Executions for run status. The workflows suppress successful payload retention to reduce storage of contact information. The CRM audit trail and notification queue are separate from n8n execution retention. External mail and Cloudflare credentials must be attached in the intended environment.
