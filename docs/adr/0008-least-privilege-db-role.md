# ADR 0008: Least-privilege Postgres role + audit_log RLS

- Context: dev ran the app as the `campaign` superuser/BYPASSRLS owner, which
  voids RLS. `audit_log` was also missing its tenant policy.
- Decision: `infra/postgres/init/01-app-role.sql` creates `app_role`
  (NOBYPASSRLS, no superuser) with table grants minus UPDATE/DELETE on audit
  tables; migration `0005_audit_log_rls` adds FORCE RLS + tenant policy on
  `audit_log`. Production must switch `DATABASE_URL` to the app role.
