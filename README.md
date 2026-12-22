# Kenya Political Campaign Management System

Production-grade, multi-tenant campaign platform (Django + PostgreSQL + Next.js).

## Plans (source of truth)
- `concept_note.md`
- `DATABASE_ARCHITECTURE.md`
- `security_plan.md`
- `dockerization_plan.md`
- `usecases.md`

## Quickstart (Docker, recommended)
```bash
cp .env.example .env            # dev only; staging/prod use injected secrets
docker compose up -d db redis   # wait for healthy
docker compose run --rm backend python manage.py migrate --check
docker compose run --rm backend python manage.py migrate
docker compose run --rm backend python manage.py seed_demo
docker compose up -d            # backend, frontend, nginx, workers, monitoring
```

Smoke test (login -> import contact -> list):
```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke_live.ps1
powershell -ExecutionPolicy Bypass -File scripts/smoke_sms.ps1   # campaign create + pre-check
```

Local backend tests (no Docker):
```bash
cd backend && python -m pytest -q --cov=apps --cov-report=term-missing --cov-fail-under=80
```

## Env
Copy `.env.example` to `.env` / `.env.staging` / `.env.prod`. Never commit real secrets.
Staging/prod compose files accept missing env files (`required: false`) so `config`
validation passes in CI; real deploys inject secrets.

## Hard gates
- WhatsApp is manual-assist only (`WHATSAPP_MODE=manual_assist`; `api` rejected).
- SMS locked unless `tenants.odpc_status='registered'`.
- Consent + opt-out (`STOP/ONDOKA/ACHA`) enforced at query level.
- AI SMS requires `ai_audit_log.human_reviewed=true`.
- RLS `FORCE` + composite FKs + append-only audit logs.
