# Msimamo API Reference

Comprehensive endpoint documentation: request JSON, response JSON, and **why**
each endpoint exists — which Kenyan compliance rule or product need motivates it.

Base URL (dev via nginx): `http://localhost:80` (proxies `/api/` to Django,
`/` to Next.js). JSON everywhere. Auth is JWT (`Authorization: Bearer <access>`);
tenant is resolved server-side (JWT `tenant_id` claim → `X-Tenant-ID` header →
user's tenant). **Never trust a `tenant_id` sent in a request body.**

Conventions used below:

- `UUID` — tenant/region/contact/campaign ids.
- `E.164` — phone format `+2547XXXXXXXX`.
- Errors: `400` validation / blocked-by-gate, `401` no auth, `403` no
  permission or no tenant context, `404` not found (includes cross-tenant ids —
  existence is never leaked), `503` AI backend down.

---

## 0. Global auth & request headers

Every request after login sends:

```
Authorization: Bearer <access_token>
Content-Type: application/json
X-Tenant-ID: <tenant_uuid>          # optional; server falls back to JWT claim → user.tenant
```

**Why:** tenant is derived from the login token, never from client-supplied
body fields — this is what makes cross-tenant guessing return `404` instead of
data (see `security_plan.md` §2). The header exists only for internal/service
clients.

---

## 1. Authentication — `/api/auth/`

### 1.1 `POST /api/auth/login/`

**Why:** single entry point that binds a user to their tenant. The access token
carries a `tenant_id` claim so every later request is tenant-scoped without the
client ever stating which tenant it wants (prevents tenant-ID tampering).

Request:

```json
{
  "email": "admin@demo.test",
  "password": "demo1234"
}
```

Response `200`:

```json
{
  "refresh": "<jwt>",
  "access": "<jwt-with-tenant_id-claim>"
}
```

Decoded access payload (for illustration — clients never parse it manually,
the frontend stores `tenant_id` from it for the header):

```json
{
  "token_type": "access",
  "user_id": "fceb8930-…",
  "tenant_id": "21f50efe-…"
}
```

Errors: `401` — `{"detail": "No active account found with the given credentials"}`.

### 1.2 `POST /api/auth/refresh/`

Request: `{ "refresh": "<jwt>" }` → Response `200`: `{ "access": "<jwt>" }`.

**Why:** short-lived access tokens (default 30 min, `SESSION_TIMEOUT_MINUTES`)
limit session hijack blast radius per `security_plan.md` §8.

### 1.3 `GET /api/auth/me/`

**Why:** the frontend is role-aware (hides SMS send buttons etc. from Viewers),
but UI hiding is cosmetic — the backend re-checks every action. `/me/` tells
the UI which actions to show.

Response `200`:

```json
{
  "id": "fceb8930-…",
  "tenant_id": "21f50efe-…",
  "permissions": ["contact.read", "contact.write", "sms.read", "sms.send"]
}
```

---

## 2. Tenants & modules — `/api/tenants/`

### 2.1 `GET /api/tenants/` · `POST /api/tenants/`

Permission: `tenant.manage` (Super Admin). List/create tenants.

Create request:

```json
{
  "slug": "nairobi-north",
  "name": "Nairobi North Campaign",
  "campaign_level": "constituency",
  "odpc_status": "pending",
  "status": "active"
}
```

Response `201`: same object plus `"id"`.

**Why:** tenant provisioning is a platform-level act (SA-01). `odpc_status`
defaults to `pending`, which keeps the SMS module locked until registration is
recorded (TO-01) — a hard gate, not a UI warning.

### 2.2 `GET /api/tenants/{id}/modules/` · `POST .../toggle/`

Permission: `module.configure`.

List response `200`:

```json
[
  { "name": "contacts", "enabled": true },
  { "name": "consent", "enabled": true },
  { "name": "sms", "enabled": false },
  { "name": "whatsapp", "enabled": true },
  { "name": "ai_sentiment", "enabled": false },
  { "name": "ai_content", "enabled": false },
  { "name": "volunteers", "enabled": true },
  { "name": "events", "enabled": true },
  { "name": "donations", "enabled": true },
  { "name": "compliance", "enabled": true }
]
```

Toggle request:

```json
{ "module": "sms", "enabled": true }
```

Response `200`: `{ "name": "sms", "enabled": true }`.
Response `400` (non-disableable): `{ "error": "ContactModule cannot be disabled." }`.

**Why:** pluggable architecture (`concept_note.md` §2.1) — a campaign enables
modules as it grows. `contacts`, `consent`, `compliance` can **never** be
disabled: disabling the consent gate while keeping SMS would let campaigns send
to non-consented voters, which is exactly the ODPC violation the system exists
to prevent.

---

## 3. Contacts — `/api/contacts/`

Permissions: reads need `contact.read`; writes need `contact.write`.
Field Coordinators/Volunteers only see contacts in their assigned regions;
cross-tenant ids return `404` (never `403` — no existence leak).

### 3.1 `GET /api/contacts/?search=&region_id=`

Response `200` (array):

```json
[
  {
    "id": "2e955654-…",
    "region": "9948534e-…",
    "full_name": "Wanjiku Test",
    "phone_e164": "+254700000001",
    "support_score": 0,
    "consent_state": "granted"
  }
]
```

- `search` matches name or phone substring (volunteer door-knock lookup, V-05).
- `region_id` narrows to a ward/constituency (FC-01 dashboard).
- `consent_state` is derived from the latest `sms` consent record
  (`granted` / `withdrawn` / `unknown`).

**Why:** the consent state rides along on every listing so Managers can see at
a glance who is legally contactable — the consent gate made visible before any
send is attempted.

### 3.2 `POST /api/contacts/`

Request:

### 3.3 `POST /api/contacts/import_csv/`

**Why this is the most important write endpoint:** bulk voter-list imports are
where untraceable data enters the system. ODPC guidance says *if you cannot
trace the origin of data, do not use it* — so the import **rejects entire
batches** unless every row carries consent provenance (CM-01). No partial
imports of unconsented contacts, ever.

Request:

```json
{
  "region_id": "9948534e-…",
  "rows": [
    {
      "name": "Wanjiku Test",
      "phone": "+254700000001",
      "consent_source": "party_hq_csv",
      "consent_date": "2026-01-15T10:00:00Z",
      "channel": "sms",
      "keyword": "GOTV",
      "opt_in_method": "import"
    }
  ]
}
```

Field notes:

- `phone` or `phone_e164` accepted (CSV headers vary); one is mandatory.
- `consent_source` (e.g. `party_hq_csv`, `field_form_2026-01`) and
  `consent_date` are **mandatory per row**; `region_id` may be per-row or
  top-level default.
- Rows are deduplicated by `(tenant_id, phone_hash)`; re-imports only add the
  missing consent record.
- The whole import runs in one transaction: all-or-nothing.

Success response `201`:

```json
{ "imported": 1, "received": 1 }
```

(`imported` = new contacts; `received` = rows processed. `imported: 0` with
`received: N` means idempotent re-import — not a failure.)

Rejection response `400`:

```json
{
  "error": "Consent source and date are mandatory for all contacts",
  "invalid": [
    { "row": 0, "reason": "consent_source and consent_date mandatory" },
    { "row": 3, "reason": "phone mandatory" }
  ]
}
```

Tenant-context failure response `403`:

```json
{ "error": "Tenant context required (X-Tenant-ID or tenant login)." }
```

### 3.4 `POST /api/contacts/{id}/consent/`

Records an additional consent (e.g. volunteer collects SMS opt-in at the door).

Request:

```json
{
  "channel": "sms",
  "keyword": "RALLY",
  "state": "granted",
  "consent_source": "field_form_2026-03",
  "consent_date": "2026-03-02T09:30:00Z"
}
```

Response `201`: the created `ConsentRecord` (`contact` filled from the URL).

**Why separate object, not a checkbox:** one contact can consent to several
programs with different keywords (`GOTV`, `RALLY`); opt-out must withdraw all
of them at once (`consent_records` design, `DATABASE_ARCHITECTURE.md` §4.2).

---

## 4. SMS campaigns — `/api/sms/campaigns/` (the compliance core)

Permissions: `sms.read` for list/retrieve, `sms.send` for create/pre-check/send.
**Every send re-evaluates every recipient** — there is no "approve once, send
forever" path.

### 4.1 `POST /api/sms/campaigns/`

Request:

```json
{
  "name": "Launch SMS",
  "message_body": "Vote JANE. STOP to opt out.",
  "sender_id": "TESTKE",
  "pre_vetting_submitted_at": "2026-01-10T10:00:00Z"
}
```

Response `201` (server fills `tenant_id`, `created_by`):

```json
{
  "id": "02e00c7f-…",
  "name": "Launch SMS",
  "message_body": "Vote JANE. STOP to opt out.",
  "sender_id": "TESTKE",
  "status": "draft",
  "pre_vetting_submitted_at": "2026-01-10T10:00:00Z"
}
```

**Why these fields:** `message_body` must contain the sponsor name (Safaricom
rule — *"Vote JANE"*) and an opt-out keyword (`STOP`/`ONDOKA`/`ACHA`);
`sender_id` is the registered Safaricom sender ID (TA-02);
`pre_vetting_submitted_at` starts the 48-hour clock — sending is physically
impossible before it elapses.

### 4.2 `POST /api/sms/campaigns/{id}/pre_check/`

**Why:** dry-run of the full compliance gate before anything is queued. The UI
renders per-contact reasons so the Manager can fix data (missing consent) or
copy (missing sponsor name) instead of guessing.

Pass response `200`:

```json
{ "ok": true, "checked": 2 }
```

Block response `400` (nothing is queued):

```json
{
  "ok": false,
  "checked": 2,
  "blocked": [
    { "contact": "2e955654-…", "ok": false, "reason": "outside_hours" },
    { "contact": "7585a586-…", "ok": false, "reason": "no_consent" }
  ]
}
```

Gate reasons in evaluation order (first failure wins per contact):

| reason | rule | source |
|---|---|---|
| `odpc_not_registered` | `tenants.odpc_status` must be `registered` | Data Protection Act mandatory registration |
| `no_consent` | granted, non-opted-out `sms` consent row | consent gate |
| `pre_vetting_pending` | `pre_vetting_submitted_at` ≥ 48h ago | Safaricom 48h rule |
| `outside_hours` | send time inside 08:00–18:00 Africa/Nairobi | Safaricom timing rule |
| `no_sender_id` | registered sender ID present | Safaricom sender-ID rule |
| `missing_opt_out_keyword` | body contains STOP/ONDOKA/ACHA | Safaricom opt-out rule |
| `daily_limit` | < 2 sends/contact/day | anti-spam cap |
| `ai_review_pending` | AI-drafted copy has `human_reviewed=true` audit | human-review gate |

### 4.3 `POST /api/sms/campaigns/{id}/send/`

**Why the send endpoint re-runs the gate instead of trusting pre-check:**
data changes between check and send (an opt-out SMS can arrive in between).
The send is therefore atomic: evaluate → write per-recipient rows → set status.

All-pass response `200`:

```json
{ "ok": true, "status": "sending", "queued": 2 }
```

Partial/blocked response `400`:

```json
{
  "ok": false,
  "status": "blocked",
  "blocked": [{ "contact": "…", "ok": false, "reason": "no_consent" }],
  "queued": 1
}
```

Side effects:

- Each recipient gets an `SmsMessage` row: `queued` or `blocked` with
  `blocked_reason` — **blocked attempts are audit evidence**, not silent drops.
- Campaign status becomes `sending` or `blocked`.
- Publishes `message.sent` / `message.blocked` on the event bus.

---

## 5. WhatsApp groups (manual registry) — `/api/whatsapp/groups/`

CRUD on `{ name, purpose, member_count, admin_contact, status }`.

Request:

```json
{
  "name": "Kawangware Volunteers",
  "purpose": "Canvassing coordination",
  "member_count": 28,
  "admin_contact": "+254700000010",
  "status": "active"
}
```

**Why only a registry, no sending:** WhatsApp's Business Platform bans
political campaigns outright. The API therefore stores *group metadata* (for
TA-05 compliance documentation) and the config schema rejects
`whatsapp.mode = "api"` at startup. `member_count` is capped at 32 by a
database check constraint.

---

## 6. Field operations — `/api/field/`

### 6.1 Walk lists — `/api/field/walk-lists/`

CRUD on `{ region, name, assigned_to }`; lists are region-scoped like contacts
(a Coordinator in Ward A never sees Ward B's lists — FC-02).

**Why:** the walk list is the unit of door-to-door work (CM-05): a Manager
builds an ordered contact set, assigns it to a volunteer, who sees it in the
mobile PWA.

### 6.2 Canvassing records — `/api/field/canvassing/`

Request:

```json
{
  "contact": "2e955654-…",
  "volunteer": "aa11…",
  "result": "support",
  "notes": "Concerned about road construction"
}
```

`result` ∈ `support | oppose | undecided | not_home`.

**Why:** every door knock updates `support_score`, feeding the persuasion/GOTV
segmentation that SMS audiences are built from (V-02 → CM-02 loop). Voice memos
land in `voice_transcript` for AI transcription (V-03).

---

## 7. Events — `/api/events/` + RSVP

Event CRUD on `{ region, name, event_date, location_text, capacity }`
(`created_by` filled server-side).

### `POST /api/events/{id}/rsvp/`

Request: `{ "contact_id": "…", "rsvp_status": "yes" }` (`yes|no|maybe`).
Response `200`: `{ "id": "…", "rsvp_status": "yes" }` (idempotent
update-or-create on `(tenant, event, contact)`).

**Why:** rallies need headcounts and QR check-in (CM-07, FC-05); the unique
constraint prevents double-counting a contact.

---

## 8. Donations — `/api/donations/`

Request:

```json
{
  "donor_name": "W. Otieno",
  "amount_kes": "5000.00",
  "mpesa_reference": "QHX1AB2C3D",
  "received_at": "2026-02-01T10:00:00Z"
}
```

Response `201`: the record (`recorded_by` filled server-side).


---

## 9. AI — `/api/ai/` (local Ollama, data never leaves Kenya)

### 9.1 `POST /api/ai/sentiment/analyze/`

Request:

```json
{ "source": "facebook_comments_jan", "texts": ["Hongera!", "Hii ni mbaya kabisa"] }
```

Response `200` (batch persisted for audit + trend charts):

```json
{
  "batch_id": "c3…",
  "results": [
    { "text_hash": "9f…", "label": "positive", "confidence": 0.6 },
    { "text_hash": "41…", "label": "negative", "confidence": 0.6 }
  ]
}
```

(`text_hash` = SHA-256 of the redacted text — raw voter text is never stored
alongside labels.)

**Why:** batch sentiment over exported comments (CM-08). Phone numbers are
redacted before the model ever sees text; nothing leaves the local Ollama
container (`AI_ALLOW_EXTERNAL=false`).

### 9.2 `POST /api/ai/content/generate/`

Request: `{ "prompt": "GOTV SMS for youth rally", "module": "content_gen" }`.

Response `200`:

```json
{ "text": "[draft:llama3.1:8b] …", "audit_id": 17 }
```

**Why the `audit_id`:** every generation writes an `AiAuditLog` row with
`human_reviewed=false`. The SMS gate (`ai_review_pending`) refuses to send
AI-drafted copy until a human confirms — the draft and its approval are linked
by `correlation_id`.

Error `503`: `{ "error": "…" }` when Ollama is unreachable — the Manager
composes manually instead (no crash, no silent failure).

### 9.3 `GET /api/ai/audit/`

Last-50 AI audit rows: `[{ "id", "module", "human_reviewed" }]` — the ODPC
traceability view (SA-08).

---

## 10. Compliance & audit — `/api/compliance/*`, `/api/audit/`

### 10.1 `GET /api/compliance/`

Response: `{ "odpc_status": "registered" }`.

**Why:** the single value the whole SMS subsystem hinges on, exposed for
dashboards (TO-04). If it flips to `expired`/`revoked`, sends stop
immediately — no grace period, by design.

### 10.2 `GET/POST /api/compliance/breaches/`

Breach lifecycle (TA-07): create on detection (`detected_at`, `severity`,
`affected_records_count`, `description`) → confirm → record
`odpc_notified_at` + reference. The 72-hour ODPC notification clock starts at
`detected_at`; missing it escalates to Super Admin and can suspend the tenant.

### 10.3 `GET /api/audit/` (read-only)

Response: `[{ "id", "action", "outcome", "created_at" }]`
(`outcome` ∈ `success | failure | blocked`).

**Why read-only and append-only:** blocked compliance-gate attempts are logged
here with reasons — during an ODPC inquiry, "we tried to send 400 messages and
blocked 37 for missing consent" is exculpatory evidence. `UPDATE`/`DELETE`
are revoked at the database-role level.

---

## 11. Platform health & metrics (internal network only via nginx)

| Endpoint | purpose |
|---|---|
| `GET /healthz` | liveness → `{"status": "ok"}` (Docker healthcheck) |
| `GET /readyz` | readiness: DB + Redis + migrations applied |
| `GET /version` | build version (deploy verification) |
| `GET /metrics` | Prometheus exposition (request rates, 5xx, DB latency) |

**Why internal-only:** probes can leak version/topology details; nginx
restricts them to private ranges while `/api/` and `/admin/` stay public
(behind auth).

---

## 12. Worked example (matches `scripts/smoke_*.ps1`)

```bash
# 1. login
POST /api/auth/login/ {"email":"admin@demo.test","password":"demo1234"}
# → {"access": "…", "refresh": "…"}

# 2. import a contact with consent provenance
POST /api/contacts/import_csv/
{"region_id":"…","rows":[{"name":"Achieng Live","phone":"+254700000042",
  "consent_source":"party_hq_csv","consent_date":"2026-01-15T10:00:00Z"}]}
# → 201 {"imported":1,"received":1}

# 3. verify
GET /api/contacts/
# → [{"full_name":"Achieng Live","phone_e164":"+254700000042","consent_state":"granted"}]

# 4. create campaign + pre-check (live result: blocked, outside_hours — evening in Nairobi)
POST /api/sms/campaigns/ {"name":"Launch SMS","message_body":"Vote JANE. STOP to opt out.",
  "sender_id":"TESTKE","pre_vetting_submitted_at":"2026-01-10T10:00:00Z"}
POST /api/sms/campaigns/{id}/pre_check/
# → 400 {"ok":false,"checked":2,
#        "blocked":[{"contact":"…","ok":false,"reason":"outside_hours"}, …]}
```

