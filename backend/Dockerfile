FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl postgresql-client \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r app && useradd -r -g app app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY . /app
RUN DJANGO_SETTINGS_MODULE=config.settings.production \
    SECRET_KEY=build-only \
    DATABASE_URL=sqlite:///build.sqlite3 \
    python manage.py collectstatic --noinput --clear \
    && rm -f build.sqlite3 \
    && mkdir -p /vol/web/static /vol/web/media && chown -R app:app /vol/web /app
COPY scripts/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh
USER app
EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
# NOTE: never run migrate in CMD; use backend/scripts/migrate.sh via `make migrate`
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4", "--threads", "2", "--timeout", "60"]
