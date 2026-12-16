#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
if [ ! -e .env ]; then
  (set -C; sed -e "s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 48)/" \
      -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 32)/" \
      -e "s/^DB_ROOT_PASSWORD=.*/DB_ROOT_PASSWORD=$(openssl rand -hex 32)/" .env.example >.env)
fi
docker compose build
docker compose up -d --wait db
docker compose run --rm --no-deps web python manage.py migrate --noinput
docker compose up -d --wait
if [ "${NONINTERACTIVE:-0}" != 1 ] && ! docker compose exec -T web python manage.py shell -c 'from tracker.models import User; raise SystemExit(not User.objects.filter(role="admin",is_active=True).exists())'; then
  docker compose exec web python manage.py createsuperuser
fi
grep '^PUBLIC_URL=' .env
