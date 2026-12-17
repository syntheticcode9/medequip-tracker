# Security and deployment

Use a dedicated host, managed workstations and a restricted hospital network. Before go-live, have hospital IT review access, patch levels, data retention, recovery, downtime procedures and local regulatory requirements. No external analytics or hosted UI assets are required.

## Configure HTTPS before using phones

1. Provision an internal DNS name and a certificate trusted by ward devices. Configure a TLS terminator on the Docker host. Redirect cleartext requests there. Only trusted proxies should be able to reach the loopback listener.
2. Forward to 127.0.0.1 port 8000, preserving Host and **overwriting** X-Forwarded-Proto with https. Remove untrusted forwarding headers. Keep the Gunicorn and PostgreSQL ports private. Enforce login throttling per actual client at the TLS boundary. The bundled Nginx limit groups clients sharing a proxy address.
3. Set PUBLIC_URL in .env to the exact HTTPS origin without a path. Keep .env owner-readable only. Run the setup command again. Run `docker compose exec web python manage.py check --deploy`. HTTPS enables secure cookies, redirects and one year of HSTS. Enable HSTS_SUBDOMAINS=1 only if every subdomain supports HTTPS. Set HSTS_PRELOAD=1 only after an authorized domain-wide preload decision. Both flags are off by default.
4. Check TLS, CSRF, redirects, login, logout, QR scans and department boundaries on the real network. Verify restore and reminder delivery. Review image and dependency security updates before deployment. Run the full test suite after upgrades.

Use unique accounts and strong passphrases. Deactivate leavers promptly. Reassign their scheduled work and tickets. Restrict administrator access, including Docker access. Use an upstream identity gateway when MFA is required. Keep access logs private and avoid logging tokens or form bodies. Treat QR labels as sensitive despite authentication. Rotate database credentials using PostgreSQL role changes coordinated with .env updates. Changing a file alone does not change credentials on an initialized volume.

The application records changes through Django model saves. Direct SQL, bulk updates, external database changes and authentication events are outside this trail. Preserve protected independent logs if tamper resistance is required. Apply a retention policy to import previews, audits, reminder history and backups. Free text cannot reliably detect patient data. Train staff to omit it and use local incident procedures if entered.

## Reporting a vulnerability

Report vulnerabilities privately through GitHub: open the **Security** tab of this repository and choose **Report a vulnerability**. If you run a deployment, also notify your operator through an approved security channel.

Include the affected version, the impact and a minimal demonstration with synthetic records. Never post private data, tokens, credentials or vulnerability details in a public issue.
