# ADR 0001: Shared PostgreSQL + RLS multi-tenancy
- Decision: single shared schema, `tenant_id` everywhere, `FORCE ROW LEVEL SECURITY`.
- Rationale: last line of defense vs ORM bugs/raw SQL; matches DATABASE_ARCHITECTURE.md.
