# ADR 0007: Tenant resolution after authentication (TenantJWTAuthentication)

- Context: DRF performs JWT authentication inside the view, after middleware
  runs. Middleware therefore never sees `request.auth` for token requests, so
  tenant context was `None` on real traffic (found by live Docker smoke test).
- Decision: custom `TenantJWTAuthentication` resolves tenant post-auth from
  JWT `tenant_id` claim -> token payload -> `user.tenant_id`, sets the context
  var and `SET LOCAL app.current_tenant`. Middleware keeps header/subdomain
  paths. `ATOMIC_REQUESTS=True` so `SET LOCAL` survives on pooled connections.
