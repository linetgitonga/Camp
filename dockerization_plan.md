## Conclusion

This system's Dockerization and deployment plan follows one core principle: **Staging is a rehearsal ground for Production, not a "smaller Production."** Both environments use the same Compose structure, same health check endpoints, and same migration process; the only differences are environment variables and resource quotas. Monitoring uses **django-prometheus + Prometheus + Grafana** for infrastructure metrics, **Loki + Promtail** for log aggregation, and **django-deploy-probes** for health/readiness probes. Database migrations must never be baked into container startup commands; they must be executed through an independent step with `--check` pre-validation and backup.

---

## 1. Dockerization Architecture

### 1.1 Container Topology

```
Internet
  │
  ▼
┌─────────────────────────────────────────────┐
│ Nginx (nginx:1.25-alpine)                   │
│ :80/:443                                    │
│ /static/ → shared volume                    │
│ /media/  → shared volume                    │
│ /api/, /admin/ → Gunicorn :8000             │
└─────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────┐
│ Django + Gunicorn (non-root user)           │
│ 4 workers × 2 threads                       │
│ /healthz, /readyz, /metrics                 │
└─────────────────────────────────────────────┘
  │
  ├──▶ PostgreSQL 15 (healthcheck: pg_isready)
  ├──▶ Redis (healthcheck: redis-cli ping)
  └──▶ Celery Worker + Beat (optional)
```

**Key decisions**:
- **Nginx serves static/media files directly**, not through Django. Shared volumes connect the Django container (write) with the Nginx container (read) .
- **Gunicorn runs inside the Django container**, with Nginx reverse-proxying `/api/` and `/admin/` to `backend:8000` .
- **Non-root user**: The Dockerfile creates a non-root user, and Nginx worker processes must be able to read the media volume; otherwise 403 Forbidden occurs .

### 1.2 Dockerfile Key Points

```dockerfile
FROM python:3.12-slim AS builder
# ... install dependencies ...

FROM python:3.12-slim
RUN groupadd -r app && useradd -r -g app app
WORKDIR /app
COPY --from=builder /app /app
RUN mkdir -p /vol/web/static /vol/web/media && chown -R app:app /vol/web
USER app
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4", "--timeout", "60"]
```

**Hard rule**: Do not put `python manage.py migrate` in the Dockerfile `CMD` or `docker-compose.yml` `command`. Migrations must be executed through an independent script or CI step; otherwise, multiple replicas will race to execute them, or the container will fail to start due to database not being ready .

---

## 2. Environment Separation: Staging vs Production

### 2.1 Compose File Strategy

| File | Purpose |
|---|---|
| `docker-compose.yml` | Development environment (local) |
| `docker-compose.staging.yml` | Staging environment |
| `docker-compose.prod.yml` | Production environment |
| `.env.staging` | Staging environment variables |
| `.env.prod` | Production environment variables |

**Staging must be iso-prod**: Same image, same Compose structure, same health check endpoints. The only differences are:
- `APP_ENV=staging` vs `production`
- Database connection points to staging DB
- Resource limits are lower (e.g., Gunicorn workers 2 vs 4)
- Monitoring data is written to different labels

### 2.2 Environment Variable Template

```bash
# .env.prod.example
APP_ENV=production
APP_DEBUG=false
APP_PORT=8000
DB_HOST=db
DB_NAME=campaign_prod
DB_USER=campaign
DB_PASSWORD=<secret>
REDIS_HOST=redis
JWT_SECRET=<secret>
ODPC_GATE_ENABLED=true
SMS_SENDER_ID=<registered>
```

**Hard rule**: `.env.prod` must never be committed to version control. CI/CD injects secrets through variables or secret management .

### 2.3 CI/CD Environment Mapping

```yaml
# .gitlab-ci.yml or GitHub Actions concept
deploy-staging:
  branch: develop
  script:
    - docker compose -f docker-compose.staging.yml up -d
  environment: staging

deploy-production:
  branch: main
  when: manual
  script:
    - docker compose -f docker-compose.prod.yml up -d
  environment: production
```

**Staging automatically deploys, Production requires manual approval**. This ensures every change is validated in Staging first .

---

## 3. Database Migration Safe Process

### 3.1 Migration Generation and Version Control

**Never run `makemigrations` in Production** . Migration files must:
1. Be generated in Development
2. Be reviewed and committed to version control
3. Be built into the Docker image
4. At runtime, only execute `migrate`

### 3.2 Pre-Deployment Validation (Mandatory CI Step)

```bash
# Before deploying new image, run against staging DB
docker compose -f docker-compose.staging.yml run --rm web \
  python manage.py migrate --check
```

`--check` checks whether migration files are compatible with the database state; it errors out without executing actual migrations . **If this step fails, deployment is blocked.**

### 3.3 Production Migration Execution Flow

```bash
# 1. Backup (mandatory)
docker compose -f docker-compose.prod.yml exec db \
  pg_dump -U campaign campaign_prod > backup_$(date +%Y%m%d).sql

# 2. View migration plan
docker compose -f docker-compose.prod.yml run --rm web \
  python manage.py migrate --plan

# 3. Confirm no destructive operations (DROP COLUMN, ALTER TYPE, etc.)

# 4. Execute migration
docker compose -f docker-compose.prod.yml run --rm web \
  python manage.py migrate
```

**Hard rule**: If `--plan` output contains destructive operations, migration requires additional review and a longer backup retention period .

### 3.4 Migration Conflict Handling

- Never manually delete records from `django_migrations` table
- If records don't match, use `migrate --fake <app>` to mark already-executed migrations, but first identify the root cause 
- Multiple developers generating migrations in parallel: use `makemigrations --merge` 

---

## 4. Monitoring and Observability

### 4.1 Metrics: django-prometheus + Prometheus + Grafana

**Django side**:

```python
# settings.py
INSTALLED_APPS = [
    "django_prometheus",
    # ...
]
MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    # ...
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]
```

Expose `/metrics` endpoint. Metrics include :
- `django_http_requests_total` — request rate
- `django_http_requests_latency_seconds_by_view_method` — per-endpoint latency
- `django_http_responses_total_by_status_total` — status code distribution
- Database query count and latency
- Cache hit rate

**Prometheus configuration**:

```yaml
scrape_configs:
  - job_name: 'django'
    scrape_interval: 15s
    static_configs:
      - targets: ['web:8000']
  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres_exporter:9187']
  - job_name: 'redis'
    static_configs:
      - targets: ['redis_exporter:9121']
```

**Grafana**: Auto-provisions Prometheus data source and dashboards. Pre-built dashboards cover Django Overview, Django Requests, Celery Tasks .

### 4.2 Logs: Loki + Promtail

**Architecture**: Django and Celery log to stdout → Docker captures container logs → Promtail reads container logs and adds labels → Loki stores → Grafana queries .

**Docker Compose labels** (on containers that need log collection):

```yaml
services:
  web:
    labels:
      collect_logs: "true"
      service_type: "api"
      env: "${APP_ENV}"
  celery_worker:
    labels:
      collect_logs: "true"
      service_type: "celery"
      env: "${APP_ENV}"
```

**Promtail configuration key points**: Exclude nginx, postgres, redis containers (their logs are handled separately); parse JSON logs .

**Grafana Loki queries**:
- All Django logs: `{container="django"}`
- Errors only: `{container=~"django|celery"} |= "ERROR"`
- Error rate: `count_over_time({container=~"django|celery"} |= "ERROR" [1m])`

### 4.3 Health Checks and Readiness Probes

Use **django-deploy-probes** to provide standardized endpoints :

```python
INSTALLED_APPS = ["django_deploy_probes"]
urlpatterns = [path("", include("django_deploy_probes.urls"))]
```

| Endpoint | Purpose | Docker/K8s Usage |
|---|---|---|
| `/healthz` | Liveness: process is alive | Docker healthcheck |
| `/readyz` | Readiness: database, Redis, migration status | Load balancer traffic admission |
| `/version` | Version info | Deployment validation |

**Configuration example**:

```python
DEPLOY_PROBES = {
    "SERVICE_NAME": "campaign-api",
    "ENVIRONMENT": "production",
    "READY_CHECKS": ["database", "redis"],
    "STARTUP_CHECKS": ["migrations"],
    "EXPOSE_CHECK_MESSAGES": False,  # Don't leak sensitive info
}
```

**Docker Compose healthcheck**:

```yaml
web:
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:8000/healthz"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 40s
```

**Critical**: `start_period` must be long enough for migration and static file collection to complete. If health check fails during startup, Docker will keep restarting the container .

### 4.4 Critical Alert Rules (Prometheus)

| Alert | Condition | Severity |
|---|---|---|
| Django 5xx rate | `rate(django_http_responses_total_by_status_total{status=~"5.."}[5m]) > 0.05` | Critical |
| Database connection failure | `pg_up == 0` | Critical |
| Redis unavailable | `redis_up == 0` | Critical |
| Migration not applied | `django_migrations_unapplied > 0` | Warning |
| Disk space low | `node_filesystem_avail_bytes / node_filesystem_size_bytes < 0.1` | Warning |

**Alert routing**: Critical → immediate notification (SMS/Slack); Warning → daily summary.

---

## 5. Deployment Checklist (Staging → Production)

### 5.1 Staging Deployment

```
[ ] 1. Image built and tagged (git SHA)
[ ] 2. docker compose -f docker-compose.staging.yml up -d
[ ] 3. Wait for healthcheck to pass (web, db, redis)
[ ] 4. Run migrate --check (must pass)
[ ] 5. Run migrate
[ ] 6. Verify /healthz returns 200
[ ] 7. Verify /readyz returns 200
[ ] 8. Smoke test: create contact, trigger compliance check
[ ] 9. Verify Grafana dashboards show metrics
[ ] 10. Verify Loki logs are being collected
```

### 5.2 Production Deployment

```
[ ] 1. Staging has been running for at least 24 hours with no alerts
[ ] 2. Backup production database (pg_dump)
[ ] 3. Run migrate --plan, confirm no destructive operations
[ ] 4. docker compose -f docker-compose.prod.yml up -d (rolling or blue-green)
[ ] 5. Wait for healthcheck to pass
[ ] 6. Run migrate --check (must pass)
[ ] 7. Run migrate
[ ] 8. Verify /healthz and /readyz
[ ] 9. Smoke test critical paths: SMS compliance gate, consent validation, RLS isolation
[ ] 10. Monitor error rate for 30 minutes; rollback if abnormal
```

### 5.3 Rollback Strategy

- **Image rollback**: `docker compose -f docker-compose.prod.yml up -d` with previous image tag
- **Database rollback**: Only possible if migration has not been executed, or if backup restoration is used. **Django migrations do not support automatic reverse migration**; destructive migrations require a forward-fix approach
- **Zero-downtime reload**: Do not use `docker compose restart nginx` (interrupts active connections). Use `nginx -s reload` or blue-green deployment 

---

## 6. Critical Anti-Patterns (Must Avoid)

| Anti-Pattern | Consequence | Correct Approach |
|---|---|---|
| `migrate` in Dockerfile CMD | Multi-replica race; database not ready causes startup failure | Independent migration step + `--check` pre-validation  |
| Staging and Production share DB volume | Migration records corrupted; test data mixed with production data | Fully isolated DB containers and volumes  |
| `docker compose restart nginx` | Interrupts active connections | `nginx -s reload` or blue-green  |
| No `restart: unless-stopped` | Container won't recover after crash/VM reboot | Add restart policy to all services  |
| Healthcheck path returns 404 | Container marked unhealthy, keeps restarting | Ensure `/healthz` route exists and returns 200  |
| `EXPOSE_CHECK_MESSAGES=True` | Leaks sensitive info in probe responses | Keep `False` in Production  |
| Prometheus can't scrape Django | `ALLOWED_HOSTS` doesn't include internal hostname `web` | Add `web` to `ALLOWED_HOSTS`  |

---

## 7. Summary

| Layer | Tool | Key Configuration |
|---|---|---|
| **Container Orchestration** | Docker Compose | Staging/Prod separate files; `restart: unless-stopped` |
| **Reverse Proxy** | Nginx | Serves static/media directly; proxies `/api/` to Gunicorn |
| **Application Server** | Gunicorn | 4 workers × 2 threads; non-root user |
| **Metrics** | django-prometheus + Prometheus + Grafana | `/metrics` endpoint; 15s scrape interval |
| **Logs** | Loki + Promtail | Container label `collect_logs=true` |
| **Health Probes** | django-deploy-probes | `/healthz` (liveness), `/readyz` (readiness) |
| **Migration** | Django migrate | `--check` pre-validation; backup first; never in CMD |
| **Environment Separation** | Compose files + .env | Staging iso-prod; Production manual approval |

**Core principle**: Staging is not a "smaller Production"; it is a **rehearsal ground for Production**. If migrations, health checks, and monitoring aren't validated in Staging, they shouldn't be deployed to Production.