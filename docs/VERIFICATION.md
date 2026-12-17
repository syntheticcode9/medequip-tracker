# Verification record

Local checks used a disposable PostgreSQL 16.2 database, Python 3.12 and synthetic data. This report describes the supplied source and does not certify a deployment.

| Check | Result |
|---|---|
| Fresh virtual environment and pinned installation | Passed, pip check clean |
| Clean migrations using a non-superuser database owner | Passed, no pending model changes |
| pytest against PostgreSQL | 41 passed |
| Ruff lint and format | Passed |
| Gunicorn with three workers, Django health endpoint and static files | Passed |
| Chromium via Playwright | Passed at 1440 × 1080 and 390 × 844 CSS pixels |
| QR label | Decoded a browser screenshot to the expected local fault URL |
| Print output | Browser produced a maintenance history PDF |
| Backup recovery | pg_dump and pg_restore completed with a separate destination and matching counts of 12 devices, 3 tickets and 33 audit entries |
| Django deployment checks | HTTPS with both optional HSTS flags passed. Their default off state produces W005 and W021 under HTTPS |
| Reminder email | Tested using Django's in-memory mailbox |

Tests exercise authentication, CSRF, roles, department scoping, direct URLs, staff management, audit access, inventory, labels, fault reporting, transitions, notes, overlapping faults, elapsed time, retirement, recurring schedules, renewal, reminders, upload handling, dashboard scope, filters and report exports. Browser checks include login redirection, live search, phone fault submission, receipt, page width, JavaScript exceptions and screenshots.

Review fixes included restoring the prior maintenance state after breakdowns, preserving search filters on pagination, restricting preview ownership, checking compressed spreadsheet dimensions and keeping reminder generation independent of outgoing email. A blocked local database socket was replaced with loopback TCP. The system Chromium launcher lacked its executable and the Playwright browser download failed. A standalone Chromium build completed the browser checks. Gunicorn's optional Unix control socket failed in this environment and was disabled for the successful rerun.

## CI checks

The GitHub Actions workflow passed on the published repository (run #1, commit 6423898). It covers lint, tests, migrations, deployment checks, a browser test, Docker Compose setup, the health endpoint, and backup and restore with demo data.

## Checks still required

Scheduler lifecycle and detailed Nginx behaviour have not been verified end to end. No live SMTP, external TLS endpoint, physical phone camera or printer was used. There was no independent security assessment, load test, formal accessibility certification, hospital acceptance test or regulatory assessment. Validate these in staging before operational use.

