# ADR 0002: Tenant isolation library
- Decision: use `django-boundary` if available, else equivalent TenantModel/Manager/middleware.
- Resolver chain: Subdomain > JWT claim > Header; strict mode + session var required.
