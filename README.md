# medequip-tracker

A single-hospital equipment register and maintenance log built with Python 3.12, Django 5.2, PostgreSQL 16, Bootstrap and HTMX. Local assets keep the interface usable on an intranet. MIT licensed.

**This is a record-keeping tool. It is not a medical device and does not guarantee NABH compliance.** Never enter patient information. Use your hospital's escalation procedures for urgent faults. A submitted ticket records a report in the queue and does not page on-call staff.

![Dashboard with fictional equipment, open tickets and due activities](docs/screenshots/dashboard.png)

## One-command setup

Install Docker with Compose v2 supporting `up --wait`, OpenSSL and a POSIX shell. On Windows use Docker Desktop with WSL2 integration and unpack inside WSL. Allow initial downloads of images and pinned packages. In the extracted project directory run

```sh
sh scripts/setup.sh
```

The script creates a private local .env if absent, builds containers, initializes a named PostgreSQL volume, runs migrations and prompts for the first administrator. Choose a unique username and strong password. Open [localhost on port 8000](http://localhost:8000). Use your username in the navigation to change your password. No credentials ship with this project.

The default HTTP listener is local to the host. **A phone cannot use a localhost label.** Before printing real labels, configure a stable HTTPS origin reachable from ward Wi-Fi as described in [SECURITY.md](SECURITY.md). Reprint labels after any origin change.

Use `docker compose ps` and `docker compose logs --tail=100 web scheduler db proxy` to investigate startup. Stop with `docker compose down`. Keep the volume and .env. Never run down with the volume removal flag against real data. Restart with the setup command.

## First shift

1. In **Admin**, add departments with unique codes, vendors and named staff accounts. Give every ward user a department. Create at least one biomedical engineer before assigning work.
2. In **Equipment**, add a device or use **Import**. From its details, print the QR label and schedule each activity. Use one active entry per device per activity type. Edit the entry when details change.
3. A nurse scans the label, signs in if needed, chooses the fault and priority, and submits. The receipt shows the ticket number. Without a camera, choose **Report fault**, find the device and select the same action on its row.
4. In **Tickets**, assign an engineer and select Assigned. Move to In progress, optionally Awaiting parts and back, then Resolved and Closed. A progress note is required for each update. Reopen a resolved or closed fault if needed.
5. Record PM and calibration completion with findings and actions. The next date is calculated from completion plus the repeat interval in days. For a contract, enter its start and expiry, vendor and type. Renewal uses the completion date as the new start and requires a later expiry.
6. In **Reports**, select a report and optional department or equipment. Apply the filters before printing. Choose Save as PDF in the browser print dialog or export CSV. The equipment page links directly to its maintenance history.

| Phone fault form | Submission receipt |
|---|---|
| ![Fault form on a phone](docs/screenshots/fault.png) | ![Ticket receipt](docs/screenshots/receipt.png) |

[Register](docs/screenshots/register.png) · [Mobile register](docs/screenshots/mobile.png) · [QR label](docs/screenshots/label.png)

## Access

| Capability | Administrator | Biomedical engineer | Ward staff |
|---|---|---|---|
| Dashboard, equipment, tickets, report fault | All | All | Current department only |
| Create and edit equipment, mark maintenance, print labels | Yes | Yes | No |
| Assign, update and resolve tickets | Yes | Yes | No |
| Maintenance, calibration, contracts, reports and import | Yes | Yes | No |
| Retire equipment, edit users and directories, audit log and reminder settings | Yes | No | No |

Import previews are private to their uploader. Department transfers change access to the device's entire ticket history. Ward staff can see repair notes in their department. Retired equipment stays in reports and cannot accept new tickets. Active faults prevent retirement. Administrator self-edit and changes to superuser accounts are blocked in the web interface. For a password reset use `docker compose exec web python manage.py changepassword USERNAME`.

## Operational definitions

- Downtime runs from the first report to resolution of the last simultaneous fault. Reopening starts another interval. Device totals count overlapping faults once. Ticket hours count each ticket separately. Scheduled maintenance alone does not count toward breakdown hours. The dashboard excludes retired equipment and reports lifetime breakdown hours for the remaining inventory.
- Dates use Asia/Kolkata by default. Lists display due dates as DD/MM/YYYY. Native date controls follow the browser locale.
- The scheduler checks hourly. By default the assigned engineer and active administrators receive reminders 30, 14, 7, 1 and 0 days before due and daily thereafter. **Admin → Reminder settings** overrides REMINDER_DAYS. Today’s unread reminders appear on the dashboard. The schedule always shows outstanding work. Run `docker compose exec web python manage.py remind` for a manual check.
- Optional email uses STARTTLS. Configure SMTP_HOST, SMTP_PORT, SMTP_FROM, SMTP_USER and SMTP_PASSWORD privately in .env, then recreate the services. Check scheduler logs for failures. The delivery flag prevents repeat sends on normal reruns. A crash after SMTP acceptance can still cause duplicate delivery.
- Audit records capture application saves with actor, time and before/after values. System jobs appear as system. Credentials, QR tokens, login timestamps and raw import payloads are excluded. Audit records have no web edit or delete action. Database administrators can change them. See [security guidance](SECURITY.md).

## Import

Download the CSV template from Import. Use UTF-8 CSV or a single plain XLSX worksheet with these exact headers. The sample needs department code ICU and vendor Example Instruments to exist.

```csv
asset,name,kind,model,serial,department,location,vendor
EQ-9001,Demo monitor,Monitor,M100,DEMO-9001,ICU,Bay 01,Example Instruments
```

Use text for identifiers. Only model and serial may be empty. This workflow creates new operational devices. Schedule dates separately. Limits are 500 data rows, 2 MiB upload, 80 archive entries and 5 MB expanded XML. Do not use formulas, macros, linked files or values beginning with =, +, - or @. Fix row errors and re-upload. File-level errors reject the whole file. Confirmation revalidates the preview and writes all rows in one transaction. Saved previews and error reports contain submitted business data.

## Fictional demo

Only on a disposable database with empty directories and inventory, run

```sh
docker compose exec web python manage.py demo
docker compose exec web python manage.py remind
```

The demo creates fictional equipment and accounts without usable passwords. Sign in with your setup administrator or assign a local password with changepassword. Keep demo and operational databases separate.

## Backup and recovery

From the project root run `sh scripts/backup.sh`. It writes a private PostgreSQL custom-format dump in backups. Encrypt and move the dump off-host. Save .env separately in a secret manager. Schedule backups through the host scheduler, monitor failures and rehearse recovery on a separate deployment.

To restore, use a trusted dump and matching application version. Start the destination with the setup command. Copy the dump to the destination backups directory and take a fresh backup of the destination first. The following operation **replaces existing application records**.

```sh
CONFIRM_RESTORE=tracker sh scripts/restore.sh backups/recovery.dump
```

Use the actual dump filename. The script checks the archive, stops application traffic, restores in one transaction, migrates, invalidates sessions and restarts. If it fails, keep traffic stopped and check the error before restarting. Verify counts, a known equipment history, QR destination, administrator login and schedule. Suspend outgoing mail during drills. The database includes staff details and session data. Restrict access accordingly.

## Project notes

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Verification and limitations](docs/VERIFICATION.md) · [MIT license](LICENSE)

Bundled Bootstrap 5.3.8 CSS and HTMX 2.0.8 JavaScript retain their own licenses in docs.
