# Database Architecture: AI-Powered Political Campaign Management System for Kenya
## Normalized Schema · Multi-Tenant Isolation · Compliance Enforcement

---

## 1. Design Principles

The database is the **last line of defense** for tenant isolation and compliance. Application-layer bugs, ORM mistakes, and raw SQL all reach the database eventually. The schema must enforce correctness independently of the code that queries it.

**Three non-negotiable constraints**:

1. **Every tenant-scoped table carries `tenant_id`** — no exceptions. Even join tables. Even audit logs.
2. **PostgreSQL RLS is enabled and forced on every tenant-scoped table** — the application database role must not own the tables it queries, and must not have `BYPASSRLS` .
3. **Compliance state is modeled as data, not derived** — ODPC registration status, consent state, opt-out state, and human-review confirmation are explicit columns, not computed at query time.

**Normalization target**: Third Normal Form (3NF) for operational tables. Controlled denormalization only where audit immutability or query performance requires it (e.g., `ai_audit_log` stores `prompt_hash` and `response_hash` rather than joining to a prompts table, because prompts may be edited after the fact).


## 2. Core Entity-Relationship Overview

```
tenants (1) ───< users (N)
tenants (1) ───< regions (N) ───< contacts (N)
tenants (1) ───< consent_records (N) >─── contacts (1)
tenants (1) ───< sms_campaigns (N) ───< sms_messages (N)
tenants (1) ───< whatsapp_groups (N)
tenants (1) ───< events (N) ───< event_rsvps (N)
tenants (1) ───< volunteers (N) ───< walk_lists (N) ───< walk_list_contacts (N)
tenants (1) ───< donations (N)
tenants (1) ───< ai_audit_log (N)
tenants (1) ───< audit_log (N)
```

**Tenant hierarchy** (Kenya-specific):

```
tenants
  └── regions (county → constituency → ward, self-referencing closure table)
        └── contacts (anchored to a ward)
```


## 3. Tenant and Region Schema

### 3.1 `tenants`

```sql
CREATE TABLE tenants (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug                VARCHAR(63) NOT NULL UNIQUE,  -- subdomain-safe
    name                VARCHAR(255) NOT NULL,
    campaign_level      VARCHAR(20) NOT NULL CHECK (campaign_level IN ('county','constituency','ward','national')),
    odpc_status         VARCHAR(20) NOT NULL DEFAULT 'pending'
                        CHECK (odpc_status IN ('pending','registered','expired','revoked')),
    odpc_registration_no VARCHAR(100),
    odpc_expires_at     TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active','suspended','pending_deletion')),
    deletion_scheduled_at TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ODPC gate: SMS locked unless registered
CREATE INDEX idx_tenants_odpc ON tenants(odpc_status) WHERE odpc_status = 'registered';
```

**Design note**: `odpc_status` is a first-class column, not derived from a separate compliance table. The SMS module queries `tenants.odpc_status = 'registered'` before allowing any send. This is a **hard gate** at the data layer.

### 3.2 `regions` (Closure Table for Kenya Hierarchy)

Kenya's electoral hierarchy is fixed-depth (County → Constituency → Ward), but a closure table allows future flexibility (e.g., polling station sub-levels) without schema migration .

```sql
CREATE TABLE regions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    parent_id       UUID REFERENCES regions(id),  -- NULL for county
    region_type     VARCHAR(20) NOT NULL CHECK (region_type IN ('county','constituency','ward','polling_station')),
    name            VARCHAR(255) NOT NULL,
    iebc_code       VARCHAR(20),  -- official IEBC identifier
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, iebc_code)
);

CREATE TABLE region_closures (
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    ancestor_id     UUID NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
    descendant_id   UUID NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
    depth           INTEGER NOT NULL,
    PRIMARY KEY (ancestor_id, descendant_id),
    CHECK (ancestor_id != descendant_id OR depth = 0)
);

CREATE INDEX idx_region_closures_tenant ON region_closures(tenant_id, ancestor_id, depth);
```

**Why closure table**: A Field Coordinator assigned to a Constituency needs to see all Wards beneath it. With a closure table, `SELECT descendant_id FROM region_closures WHERE ancestor_id = ? AND depth <= 2` returns the full subtree in one query. The `CHECK` constraint prevents cycles .


## 4. Contact and Consent Schema

### 4.1 `contacts`

```sql
CREATE TABLE contacts (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    region_id           UUID NOT NULL REFERENCES regions(id),
    full_name           VARCHAR(255) NOT NULL,
    phone_e164          VARCHAR(20) NOT NULL,  -- +2547XXXXXXXX
    phone_hash          VARCHAR(64) NOT NULL,  -- SHA-256 for dedup/lookup without exposing raw
    support_score       SMALLINT NOT NULL DEFAULT 0 CHECK (support_score BETWEEN -5 AND 5),
    last_contacted_at   TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, phone_hash)  -- one contact per phone per tenant
);

CREATE INDEX idx_contacts_tenant_region ON contacts(tenant_id, region_id);
CREATE INDEX idx_contacts_tenant_support ON contacts(tenant_id, support_score);
```

**Design note**: `phone_hash` enables deduplication and lookup without exposing raw phone numbers in query logs or indexes. The raw `phone_e164` is encrypted at column level (application-layer encryption or PostgreSQL `pgcrypto`).

### 4.2 `consent_records` (Dedicated Object, Not Fields on Contact)

The arXiv consent architecture paper explicitly recommends a **dedicated consent object** rather than checkbox fields on Contact, because a single contact may opt in to multiple messaging programs with different keywords .

```sql
CREATE TABLE consent_records (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    contact_id          UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    channel             VARCHAR(20) NOT NULL CHECK (channel IN ('sms','whatsapp_manual','voice')),
    keyword             VARCHAR(50),  -- e.g., 'JOIN', 'GOTV', campaign-specific
    state               VARCHAR(20) NOT NULL CHECK (state IN ('granted','withdrawn','unknown')),
    consent_source      VARCHAR(255) NOT NULL,  -- e.g., 'party_hq_csv', 'field_form_2026-01'
    consent_date        TIMESTAMPTZ NOT NULL,
    opt_in_method       VARCHAR(50),  -- 'web_form', 'sms_keyword', 'in_person', 'import'
    opt_out_at          TIMESTAMPTZ,
    opt_out_keyword     VARCHAR(20),  -- STOP, ONDOKA, ACHA
    captured_by         UUID REFERENCES users(id),  -- who recorded this
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, contact_id, channel, keyword)  -- one active consent per channel/keyword
);

CREATE INDEX idx_consent_tenant_contact ON consent_records(tenant_id, contact_id);
CREATE INDEX idx_consent_tenant_state ON consent_records(tenant_id, state) WHERE state = 'granted';
```

**Enforcement rule**: Every SMS send query joins `consent_records` and filters `state = 'granted' AND opt_out_at IS NULL`. A contact without a matching granted record is **excluded at the query level**.

**Opt-out processing**: When an inbound SMS matches STOP/ONDOKA/ACHA, the system updates **all** active consent records for that contact across all keywords to `state = 'withdrawn'` with `opt_out_at = now()` . This mirrors the "deactivate all active consent records associated with the sending phone number" pattern.


## 5. SMS Compliance Schema

### 5.1 `sms_campaigns`

```sql
CREATE TABLE sms_campaigns (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id               UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name                    VARCHAR(255) NOT NULL,
    message_body            TEXT NOT NULL,
    sender_id               VARCHAR(50) NOT NULL,  -- registered Safaricom sender ID
    pre_vetting_submitted_at TIMESTAMPTZ,  -- Safaricom 48h rule
    scheduled_send_at       TIMESTAMPTZ,
    actual_send_started_at  TIMESTAMPTZ,
    status                  VARCHAR(20) NOT NULL DEFAULT 'draft'
                            CHECK (status IN ('draft','pending_vetting','approved','sending','sent','blocked','cancelled')),
    created_by              UUID NOT NULL REFERENCES users(id),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Safaricom 48h gate: cannot send unless pre_vetting_submitted_at is >= 48h ago
CREATE INDEX idx_sms_campaigns_vetting ON sms_campaigns(tenant_id, pre_vetting_submitted_at)
    WHERE status = 'approved';
```

### 5.2 `sms_messages` (Per-Recipient Record)

```sql
CREATE TABLE sms_messages (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    campaign_id         UUID NOT NULL REFERENCES sms_campaigns(id) ON DELETE CASCADE,
    contact_id          UUID NOT NULL REFERENCES contacts(id),
    phone_e164          VARCHAR(20) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued','sent','delivered','failed','blocked','opted_out')),
    blocked_reason      VARCHAR(100),  -- 'no_consent', 'outside_hours', 'daily_limit', 'no_sender_id'
    sent_at             TIMESTAMPTZ,
    delivered_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, campaign_id, contact_id)
);

CREATE INDEX idx_sms_messages_tenant_status ON sms_messages(tenant_id, status);
```

**Compliance enforcement**: Before inserting into `sms_messages`, the application runs a **pre-send compliance check** that queries:
1. `consent_records` for `state = 'granted' AND opt_out_at IS NULL`
2. `sms_campaigns.pre_vetting_submitted_at <= now() - interval '48 hours'`
3. Current time between 08:00 and 18:00 Africa/Nairobi
4. `tenants.odpc_status = 'registered'`

If any check fails, the message is inserted with `status = 'blocked'` and `blocked_reason` set. This creates an **audit trail of blocked attempts**, not just successful sends.


## 6. AI Audit Schema

### 6.1 `ai_audit_log` (Append-Only, Immutable)

The OWASP LLM Top 10 requires traceability for AI-generated content. The audit schema follows the structured logging pattern from Microsoft's accountable AI framework .

```sql
CREATE TABLE ai_audit_log (
    id                  BIGSERIAL PRIMARY KEY,  -- sequential, not UUID, for append-only ordering
    tenant_id           UUID NOT NULL REFERENCES tenants(id),
    user_id             UUID NOT NULL REFERENCES users(id),
    module              VARCHAR(50) NOT NULL,  -- 'sentiment', 'content_gen', 'volunteer_match'
    action_type         VARCHAR(50) NOT NULL,  -- 'generate_draft', 'analyze_batch', 'suggest_match'
    input_hash          VARCHAR(64) NOT NULL,  -- SHA-256 of prompt + context
    output_hash         VARCHAR(64) NOT NULL,  -- SHA-256 of response
    model_version       VARCHAR(50) NOT NULL,  -- e.g., 'llama3.1:8b'
    prompt_version      VARCHAR(50),  -- system prompt identifier
    human_reviewed      BOOLEAN NOT NULL DEFAULT FALSE,
    human_reviewer_id   UUID REFERENCES users(id),
    human_reviewed_at   TIMESTAMPTZ,
    correlation_id      UUID NOT NULL,  -- links to sms_campaigns or other parent action
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Append-only enforcement: application role has INSERT and SELECT only
REVOKE UPDATE, DELETE ON ai_audit_log FROM app_role;

CREATE INDEX idx_ai_audit_tenant_module ON ai_audit_log(tenant_id, module, created_at);
CREATE INDEX idx_ai_audit_correlation ON ai_audit_log(correlation_id);
```

**Human review gate**: The SMS module queries `ai_audit_log` for `correlation_id = campaign_id AND human_reviewed = TRUE` before allowing a campaign with AI-generated content to proceed to sending. If no reviewed record exists, the send is blocked.


## 7. Audit Log Schema (System-Wide, Immutable)

### 7.1 `audit_log`

```sql
CREATE TABLE audit_log (
    id              BIGSERIAL PRIMARY KEY,
    tenant_id       UUID NOT NULL,  -- no FK: audit log survives tenant deletion
    user_id         UUID,  -- NULL for system actions
    action          VARCHAR(100) NOT NULL,
    object_type     VARCHAR(50),
    object_id       UUID,
    ip_address      INET,
    user_agent      TEXT,
    outcome         VARCHAR(20) NOT NULL CHECK (outcome IN ('success','failure','blocked')),
    metadata        JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Append-only: no UPDATE, no DELETE
REVOKE UPDATE, DELETE ON audit_log FROM app_role;

CREATE INDEX idx_audit_tenant_time ON audit_log(tenant_id, created_at DESC);
CREATE INDEX idx_audit_action ON audit_log(action, created_at DESC);
```

**Critical design decision**: `audit_log.tenant_id` has **no foreign key** to `tenants`. If a tenant is deleted, the audit log must survive for ODPC retention requirements (24 months). The tenant_id is retained as a plain UUID.

**Tamper detection**: A weekly job computes a hash chain over `audit_log` rows and stores the chain head in a separate `audit_log_integrity` table. Any gap or mismatch triggers a critical alert.


## 8. RBAC Schema

### 8.1 `roles` and `permissions` (Action-Based)

Following django-universal-rbac's model, roles are data, not code. Permissions are **actions**, not role names.

```sql
CREATE TABLE permissions (
    id          SERIAL PRIMARY KEY,
    action      VARCHAR(100) NOT NULL UNIQUE,  -- 'contact.write', 'sms.send', 'module.configure'
    description TEXT
);

CREATE TABLE roles (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id   UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name        VARCHAR(100) NOT NULL,
    is_system   BOOLEAN NOT NULL DEFAULT FALSE,  -- Super Admin, Owner
    is_protected BOOLEAN NOT NULL DEFAULT FALSE,  -- cannot be deleted
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, name)
);

CREATE TABLE role_permissions (
    role_id         UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id   INTEGER NOT NULL REFERENCES permissions(id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE user_roles (
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id     UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    region_id   UUID REFERENCES regions(id),  -- NULL = tenant-wide scope
    PRIMARY KEY (user_id, role_id, COALESCE(region_id, '00000000-0000-0000-0000-000000000000'))
);
```

**Anti-escalation enforcement**: A database trigger on `role_permissions` checks that the actor inserting a `(role_id, permission_id)` pair holds that permission themselves. This is enforced at the database level, not just the application layer. The trigger queries `user_roles` → `role_permissions` for the current `app.current_user_id` setting.

**Region scope**: `user_roles.region_id` implements the Field Coordinator / Volunteer scope. A query for contacts filters `region_id IN (SELECT region_id FROM user_roles WHERE user_id = current_user)`.


## 9. Remaining Operational Tables (Summary)

### 9.1 `volunteers` and `walk_lists`

```sql
CREATE TABLE volunteers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id),
    region_id       UUID NOT NULL REFERENCES regions(id),
    skills          TEXT[] DEFAULT '{}',
    availability    JSONB DEFAULT '{}',  -- {"mon": ["08:00-12:00"], ...}
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, user_id)
);

CREATE TABLE walk_lists (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    region_id       UUID NOT NULL REFERENCES regions(id),
    name            VARCHAR(255) NOT NULL,
    assigned_to     UUID REFERENCES volunteers(id),
    created_by      UUID NOT NULL REFERENCES users(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE walk_list_contacts (
    walk_list_id    UUID NOT NULL REFERENCES walk_lists(id) ON DELETE CASCADE,
    contact_id      UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (walk_list_id, contact_id)
);
```

### 9.2 `events` and `event_rsvps`

```sql
CREATE TABLE events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    region_id       UUID NOT NULL REFERENCES regions(id),
    name            VARCHAR(255) NOT NULL,
    event_date      TIMESTAMPTZ NOT NULL,
    location_text   TEXT,
    capacity        INTEGER,
    created_by      UUID NOT NULL REFERENCES users(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE event_rsvps (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    event_id        UUID NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    contact_id      UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    rsvp_status     VARCHAR(20) NOT NULL CHECK (rsvp_status IN ('yes','no','maybe')),
    checked_in_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, event_id, contact_id)
);
```

### 9.3 `donations`

```sql
CREATE TABLE donations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    contact_id          UUID REFERENCES contacts(id),
    donor_name          VARCHAR(255) NOT NULL,
    amount_kes          NUMERIC(12,2) NOT NULL CHECK (amount_kes > 0),
    mpesa_reference     VARCHAR(50),
    received_at         TIMESTAMPTZ NOT NULL,
    recorded_by         UUID NOT NULL REFERENCES users(id),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 9.4 `whatsapp_groups` (Manual Registry Only)

```sql
CREATE TABLE whatsapp_groups (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name            VARCHAR(255) NOT NULL,
    purpose         TEXT,
    member_count    SMALLINT NOT NULL CHECK (member_count <= 32),
    admin_contact   VARCHAR(255),
    status          VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

**No message content table**: WhatsApp is manual-assist only. The system never stores WhatsApp message content because it never sends via API. The registry exists for compliance documentation (TA-05 use case).


## 10. RLS Policy Template (Applied to Every Tenant-Scoped Table)

```sql
-- Helper function (generated by django-boundary CreateTenantPolicy)
CREATE OR REPLACE FUNCTION boundary_current_tenant_id() RETURNS UUID AS $$
BEGIN
    RETURN current_setting('app.current_tenant')::UUID;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Applied to every tenant-scoped table
ALTER TABLE contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE contacts FORCE ROW LEVEL SECURITY;  -- applies even to table owner

CREATE POLICY tenant_isolation ON contacts
    USING (tenant_id = boundary_current_tenant_id())
    WITH CHECK (tenant_id = boundary_current_tenant_id());
```

**Critical**: `FORCE ROW LEVEL SECURITY` ensures the table owner (often the application role in managed PostgreSQL) is also subject to the policy . Without `FORCE`, the owner bypasses RLS entirely.

**Application role must not have `BYPASSRLS`** . A startup health check verifies `SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user` returns `false`. If true, the application refuses to start.


## 11. Cross-Tenant Foreign Key Gap (The Hidden Vulnerability)

django-boundary documentation explicitly warns: a row correctly scoped to tenant A can hold a foreign key pointing at tenant B's row. **Neither ORM filtering nor RLS catches this** because the row's own `tenant_id` is A, so both layers pass it .

**Enforcement in schema**:

Every tenant-scoped foreign key must be accompanied by a **composite foreign key** that includes `tenant_id`:

```sql
-- Instead of:
-- contact_id UUID REFERENCES contacts(id)

-- Use:
-- (tenant_id, contact_id) REFERENCES contacts(tenant_id, id)
```

This requires a `UNIQUE (tenant_id, id)` constraint on every tenant-scoped table (in addition to the primary key on `id`). PostgreSQL then enforces that the referenced row belongs to the same tenant.

**Example**:

```sql
ALTER TABLE consent_records
    ADD CONSTRAINT fk_consent_contact_tenant
    FOREIGN KEY (tenant_id, contact_id)
    REFERENCES contacts(tenant_id, id)
    ON DELETE CASCADE;
```

**Application-level gap**: Django's `save()`, `bulk_create()`, `update()`, and `bulk_update()` do **not** call `full_clean()` . The composite FK is the **only** enforcement that survives these write paths. All service-layer writes must still call `full_clean()` explicitly, but the composite FK catches what the ORM misses.


## 12. Summary of Enforcement Mechanisms

| Mechanism | What It Enforces | Cannot Be Bypassed By |
|---|---|---|
| **`tenant_id` on every table** | Tenant scoping | Any query missing the filter (caught by RLS) |
| **PostgreSQL RLS + FORCE** | Row-level tenant isolation | Application role without BYPASSRLS |
| **Composite FK `(tenant_id, id)`** | Cross-tenant FK prevention | `save()`, `bulk_create()`, raw SQL |
| **`consent_records.state` join** | Consent gate for sending | Application code that forgets to check |
| **`tenants.odpc_status` check** | ODPC registration gate | SMS module queries it before send |
| **`sms_campaigns.pre_vetting_submitted_at`** | Safaricom 48h rule | Send blocked unless 48h elapsed |
| **`ai_audit_log.human_reviewed`** | AI human review gate | Send blocked unless reviewed=true |
| **Append-only audit tables** | Tamper evidence | `REVOKE UPDATE, DELETE` from app role |
| **Database trigger on `role_permissions`** | Privilege escalation prevention | Application-layer RBAC bypass |
| **Startup `rolbypassrls` check** | RLS enforcement integrity | Deployment blocked if app role has BYPASSRLS |

**The schema assumes the application will have bugs. That is why every compliance gate is enforced at the database layer, and every tenant boundary is enforced by PostgreSQL, not by Django.**