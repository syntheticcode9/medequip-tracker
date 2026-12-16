FROM python:3.12.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m tracker
COPY . .
RUN SECRET_KEY="$(python -c 'import secrets;print(secrets.token_hex(48))')" python manage.py collectstatic --noinput
USER tracker
CMD ["gunicorn","config.wsgi","--bind","0.0.0.0:8000","--no-control-socket","--workers","3","--timeout","90"]
