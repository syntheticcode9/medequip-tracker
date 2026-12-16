# Contributing

Use synthetic records and a separate PostgreSQL 16 instance. Keep patient data, credentials, dumps and production logs out of issues and commits.

## Local checks

Use Python 3.12. Provide a local PostgreSQL role with CREATEDB for pytest and an empty tracker database owned by that role. Supply DB_USER, POSTGRES_PASSWORD and DB_HOST in your environment. The test database is named test_tracker. The application reads process variables. Compose supplies these from .env.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
export SECRET_KEY="$(openssl rand -hex 48)"
export DB_HOST=127.0.0.1
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py makemigrations --check --dry-run
ruff check .
ruff format --check .
pytest -q
```

For the browser test use a new disposable database. Run `python manage.py demo`, `python manage.py remind` and `python manage.py runserver --noreload`. Install Chromium with `python -m playwright install chromium` or export CHROMIUM pointing to a compatible executable. From a second shell with the same environment run `DISPOSABLE_DEMO=yes PYTHONPATH=. python scripts/browser.py`. This changes demo credentials temporarily, creates a ticket, renders a PDF in /tmp and overwrites documentation screenshots. Run only on an isolated runner. Never point it at a live service.

## Structure and review

The config package contains Django settings and URL routing. The tracker application shares one migration graph. Domain modules own forms and views. The access module gates routes, register.visible scopes equipment and audit records model saves. The scheduler invokes the remind management command.

Keep a change focused. Include migrations, regression tests, role and department checks, accessible form labels and documentation. Use transactions for related writes and locks for concurrent status transitions. Avoid queryset updates that skip audit hooks. Test empty results, validation failures and narrow screens. Run Ruff and pytest before submission. Optional pre-commit hooks are configured. Explain operational effects and migration recovery in the change description.
