# ADR 0003: Action-based RBAC
- Decision: `Permission(action)` + `Role` + `UserRole(region_id)`; anti-escalation in transaction with `SELECT FOR UPDATE`.
- Super Admin is code-defined only; last Super Admin cannot be removed.
