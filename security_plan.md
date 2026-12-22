# Security Documentation: AI-Powered Political Campaign Management System for Kenya
## Enforcement Architecture · Threat Model · Hard Controls

---

## 1. Security Posture Statement

This system processes **voter contact data, consent records, and campaign communications** for Kenyan political campaigns. A breach is not merely a technical incident—it is an **ODPC enforcement matter**, a **Safaricom compliance violation**, and potentially a **criminal offense** under the Data Protection Act 2019.

Security is therefore **not a feature layer**. It is enforced at four independent levels, each capable of blocking an attack if the others fail:

| Layer | Enforcement Mechanism | What It Catches |
|---|---|---|
| **Database** | PostgreSQL Row-Level Security (RLS) | Raw SQL, ORM bugs, third-party package queries |
| **ORM** | django-boundary TenantManager | Application-level query mistakes |
| **Application** | django-universal-rbac action checks | Privilege escalation, unauthorized access |
| **AI Guardrails** | Human review gates + output validation | Prompt injection, excessive agency |

The OWASP Top 10 2025 identifies **Broken Access Control (A01)** as the most serious application security risk, with 3.73% of tested applications exhibiting one or more of its 40 CWEs . This system's entire architecture is designed around preventing exactly that failure mode.

---

## 2. Multi-Tenant Isolation: Two Independent Layers

### 2.1 Layer 1: ORM-Level Scoping (django-boundary)

Every tenant-scoped model inherits from `TenantModel`. The `TenantManager` automatically filters all querysets by the active tenant:

```python
# Application code never writes WHERE tenant_id = ?
# The manager injects it automatically
Contact.objects.all()  # Returns only current tenant's contacts
```

**Strict mode enforcement**: django-boundary's `BOUNDARY_STRICT_MODE` causes unscoped queries to raise `TenantNotSetError` rather than silently returning all rows. This catches developer mistakes during development, not production .

### 2.2 Layer 2: Database-Level RLS (PostgreSQL)

Even if the ORM layer is bypassed—via raw SQL, a third-party package, or a Django admin action—PostgreSQL RLS policies enforce tenant isolation at the database engine:

```sql
CREATE POLICY tenant_isolation ON contacts
    USING (tenant_id = current_setting('app.current_tenant')::uuid)
    WITH CHECK (tenant_id = current_setting('app.current_tenant')::uuid);
```

`CreateTenantPolicy` generates both `USING` and `WITH CHECK` clauses, enforcing isolation on **SELECT, INSERT, UPDATE, and DELETE** .

### 2.3 The Cross-Tenant Foreign Key Gap (Critical Enforcement Detail)

django-boundary documentation explicitly warns of a gap that **neither isolation layer catches**:

> A row correctly scoped to tenant A can still hold a foreign key pointing at tenant B's row. Neither isolation layer catches that on its own: the row's own `tenant_id` is A, so the ORM filter passes it and the RLS policy predicate is satisfied .

**Enforcement measure**: Tenant-scoped models validate foreign keys on `clean()`. However, Django **does not call `clean()` from `save()`, `bulk_create()`, `update()`, `bulk_update()`, or raw SQL** .

**Hard rule for developers**: All writes to tenant-scoped models with foreign keys **must** go through service functions that explicitly call `full_clean()` before `save()`. Direct `save()` calls with unresolved foreign keys are a **code review blocker**.

### 2.4 Admin Bypass: Controlled and Audited

`admin_bypass()` is the **only supported way** to set the RLS admin bypass flag. It hardcodes the transaction-local form of `set_config`, so the unsafe session-scoped form (which can leak across pooled connections) is not reachable through this API .

```python
from boundary.context import admin_bypass

with admin_bypass():
    # Full cross-tenant access, transaction-local
    Booking.unscoped.filter(court=1).update(is_paid=True)
```

**Enforcement**: `admin_bypass()` clears automatically on exit. It grants both visibility **and write access**—treat it as full cross-tenant access, not a read-only viewer . All uses are logged with actor, timestamp, and reason.

### 2.5 Configuration Failure Modes (Must Be Prevented)

django-boundary emits warnings that indicate **isolation failure**:

| Warning | Meaning | Enforcement |
|---|---|---|
| `boundary.W003` | Connecting database role is superuser or has `BYPASSRLS` | **Deployment blocker**: Application must connect as a non-superuser role without `BYPASSRLS` |
| `boundary.W009` | `BOUNDARY_SET_DB_SESSION_VAR` is False while RLS is enabled | **Deployment blocker**: RLS depends on the session variable; disabling it is "a genuine isolation failure, not a performance choice"  |

**CI/CD gate**: A startup health check verifies the database role is not superuser and `BOUNDARY_SET_DB_SESSION_VAR` is True. Failure prevents the application from starting.

---

## 3. RBAC: Privilege Escalation Prevention

### 3.1 Action-Based Permissions (Never Role Names)

Views check `user.has_perm("contact.write")`, never `user.role == "Campaign Manager"`. This prevents role-name spoofing and makes permission changes data-driven .

### 3.2 Anti-Escalation Rule (Enforced in Transaction)

django-universal-rbac enforces a **transaction-locked** rule on all role writes:

> "You may create, edit, delete, assign or remove a role only if you hold every permission it has, before and after the change. The Super Admin role counts as holding every permission. Super admins and Django superusers are exempt. This stops both granting yourself power and stripping roles from more powerful users." 

Each write is wrapped in `SELECT ... FOR UPDATE` on the role row, so **concurrent edits cannot slip a permission in** .

**Enforcement**: Attempts to grant a permission the actor does not hold return **403** with message: *"You cannot grant permissions you do not hold."*

### 3.3 Super Admin: The Only Code-Defined Role

Super Admin is the **only role defined in code**. It may do every declared action, holds no permission list, and **cannot be edited or deleted through the API or admin** .

**Enforcement**: Removing the final Super Admin is blocked with error: *"Cannot remove final Super Admin."* Only existing Super Admins can assign or remove the role.

### 3.4 Direct ORM/SQL Writes Bypass RBAC

django-universal-rbac documentation warns:

> "Direct ORM or SQL writes to the RBAC tables skip these rules and the signals. Always use the services." 

**Enforcement**: Database triggers on RBAC tables log all direct writes. Any write not originating from the service layer triggers a **security alert** to Super Admin.

---

## 4. AI Security: Guardrails and Human Gates

### 4.1 OWASP LLM Top 10 2025 Alignment

The system's AI layer is designed against the OWASP LLM Top 10 2025, which introduced **System Prompt Leakage** and expanded **Excessive Agency** as critical risks .

| LLM Risk | Enforcement Mechanism |
|---|---|
| **LLM01 Prompt Injection** | User input separated from system instructions; AI output **never** directly executes database operations. Indirect injection (via uploaded files, web content) is mitigated by treating all external content as untrusted data, not instructions  |
| **LLM02 Sensitive Information Disclosure** | RAG retrieval checks user permissions **before** returning context. Tenant data **never** enters a shared vector store |
| **LLM08 System Prompt Leakage** | System prompts contain **no credentials, no secrets, no tenant identifiers**. The system assumes prompts may be leaked and designs accordingly  |
| **Excessive Agency** | AI generates **drafts only**. SMS and WhatsApp outbound requires **human confirmation**. No autonomous execution of consequential actions |

### 4.2 Human Review Gate (Non-Bypassable)

**SMS**: The Campaign Manager must check *"I have reviewed this content"* before the Pre-Send Compliance Check. The system records `human_reviewed=true` in the AI audit log. Attempting to send without checking returns: *"Human review confirmation required."*

**WhatsApp**: The system generates copy for manual copying. It cannot verify human review, but the AI audit log records the generation event with `human_reviewed=false` until the Manager confirms.

**Enforcement**: The `ai_audit_log` table records `prompt_hash`, `response_hash`, `human_reviewed`, and `human_reviewer_id`. ODPC audits can trace every AI-generated message to a human approver.

### 4.3 Local LLM (Ollama): Data Sovereignty

AI processing runs on **local Ollama** (Llama 3.1). No voter data leaves Kenyan infrastructure. This satisfies the Data Protection Act's integrity and confidentiality principle and avoids cross-border transfer complications .

**Enforcement**: Network egress rules block outbound connections from AI service containers to external LLM APIs. Any attempt to call OpenAI/Anthropic endpoints triggers a **security alert**.

---

## 5. Kenya-Specific Compliance Enforcement

### 5.1 ODPC Registration Gate (Hard Lock)

The Data Protection Act 2019, Section 41 requires "appropriate technical and organisational measures" designed to implement data protection principles effectively . The ODPC's guidance on Privacy-Enhancing Technologies (PETs) explicitly maps **encryption at rest and in transit**, **access control**, and **audit trails** to the Integrity and Confidentiality principle .

**Enforcement mechanism**:

| State | System Behavior |
|---|---|
| Tenant ODPC status = `registered` | SMS module unlocked; full functionality |
| Tenant ODPC status = `pending` | SMS module **locked**; WhatsApp and Contact DB available |
| Tenant ODPC status = `unregistered` | SMS module **locked**; Tenant marked "pending compliance"; Super Admin alerted |

SMS sending is **blocked at the application layer** if ODPC registration is not recorded. This is not a warning—it is a hard gate.

### 5.2 Safaricom SMS Compliance (Application-Layer Enforcement)

Safaricom's Political Messages Approval Form requires :

| Rule | Enforcement |
|---|---|
| **48-hour pre-vetting** | SMS campaign creation records `pre_vetting_submitted_at`; sending is blocked until 48 hours have elapsed |
| **08:00–18:00 window** | Time Window Check blocks sends outside allowed hours; override requires Tenant Owner + Super Admin dual approval, logged |
| **Sponsor name in body** | Content Pre-check validates presence of party/candidate name; missing sponsor name = **send blocked** |
| **Verified opt-in consent** | Consent Validator checks `consent_source` and `consent_date` on every recipient; missing consent = **recipient excluded** |
| **Opt-out mechanism** | Content Pre-check validates STOP/ONDOKA/ACHA keyword presence; missing = **send blocked** |

### 5.3 WhatsApp Prohibition (Platform-Level Enforcement)

WhatsApp's Business Messaging Policy explicitly prohibits political campaigns from using the API . The system's WhatsApp module is **hardcoded to `manual_assist` mode**.

**Enforcement**: The configuration schema rejects any attempt to set `whatsapp.mode = "api"`. The application never calls WhatsApp Business API endpoints. Any code path attempting to do so triggers a **startup failure**.

### 5.4 Data Breach Notification (72-Hour Workflow)

The Data Protection Act requires notification to the Data Commissioner **without undue delay, and in any event within 72 hours** of becoming aware of a breach .

**Enforcement mechanism**:

1. Breach detection module flags anomalous access patterns (e.g., bulk export outside business hours, cross-tenant query attempts).
2. System generates alert with: detected time, affected records count, access pattern description.
3. Tenant Admin confirms breach → **72-hour countdown timer starts**.
4. System provides ODPC notification template; Admin records notification sent timestamp and reference number.
5. Complete breach lifecycle logged; Super Admin notified.

**If the timer expires without notification recorded**: Super Admin receives escalation alert. Tenant status may be set to `suspended` pending ODPC resolution.

---

## 6. Cryptographic Controls

### 6.1 Encryption at Rest and in Transit

The ODPC requires encryption as a **baseline technical measure** for entities processing personal data . Kenya's cloud computing framework requires **TLS 1.2 or higher** for data in transit and **encryption at rest** on cloud storage .

**Enforcement**:

| Control | Implementation |
|---|---|
| **At rest** | PostgreSQL Transparent Data Encryption (TDE) or volume-level encryption; encrypted backups |
| **In transit** | TLS 1.2+ enforced on all endpoints; HSTS enabled; internal service-to-service communication also TLS |
| **Key management** | Keys stored in HSM or managed key service; rotation every 90 days; access logged |
| **Sensitive fields** | Phone numbers, consent metadata encrypted at column level where supported |

### 6.2 Cryptographic Failures (OWASP A04:2025)

OWASP Top 10 2025 ranks Cryptographic Failures at #4, with 3.80% of tested applications exhibiting one or more of its 32 CWEs . The system's controls:

- No custom cryptography. Use Django's `django.core.signing` for tokens, `hashlib` for hashing, and established libraries for encryption.
- Passwords hashed with Argon2 (Django default) or bcrypt.
- API keys and secrets stored in environment variables or secrets manager, **never** in code or config files committed to version control.
- `SECRET_KEY` rotated on any suspected compromise; session invalidation forced.

---

## 7. Logging, Alerting, and Audit

### 7.1 OWASP A09:2025 — Logging Must Raise Alerts

OWASP Top 10 2025 renamed this category from "Logging and Monitoring Failures" to **"Security Logging and Alerting Failures"** to emphasize that logs only help if they raise alerts that someone acts on .

**Enforcement**: The system does not just log—it **alerts**:

| Event | Log Level | Alert Recipient | Response SLA |
|---|---|---|---|
| Cross-tenant access attempt | CRITICAL | Super Admin + Tenant Admin | Immediate |
| Privilege escalation attempt | CRITICAL | Super Admin | Immediate |
| Bulk contact export (>1000 records) | WARNING | Tenant Admin | 1 hour |
| AI call volume spike (>10x baseline) | WARNING | Tenant Admin | 1 hour |
| Failed login (5+ attempts) | WARNING | User + Tenant Admin | Immediate |
| SMS send outside allowed hours (attempted) | CRITICAL | Tenant Admin + Super Admin | Immediate |
| ODPC registration expiry (<30 days) | WARNING | Tenant Owner | Daily until resolved |

### 7.2 Immutable Audit Logs

Kenya's cloud framework requires **tamper-evident audit logs** recording user access, API calls, and privilege changes, sufficient to substantiate compliance during ODPC audits .

**Enforcement**:

- Audit log table is **append-only**. Application database role has `INSERT` and `SELECT` only—**no UPDATE or DELETE**.
- Each entry includes: `timestamp`, `tenant_id`, `user_id`, `action`, `object_type`, `object_id`, `ip_address`, `user_agent`, `outcome`.
- Logs retained for **24 months** (exceeds ODPC minimum).
- Weekly integrity check: hash chain verification detects tampering.

### 7.3 Security Logging Failures (OWASP A09)

The system explicitly prevents:
- Logging of sensitive data (phone numbers masked in logs: `+2547****1234`)
- Log injection (all user input sanitized before logging)
- Log flooding (rate limiting on log writes per user/IP)

---

## 8. Secure Development and Deployment

### 8.1 OWASP ASVS 5.0 Alignment

The OWASP Application Security Verification Standard (ASVS) 5.0 provides the basis for testing technical security controls . The system targets **ASVS Level 2** (standard security for applications handling sensitive data).

**Enforcement in CI/CD**:

| ASVS Chapter | Control | CI/CD Gate |
|---|---|---|
| Authentication | MFA for all admin accounts | Deployment blocked if MFA not enforced |
| Session Management | Session timeout ≤30 min for admin roles | Config check |
| Access Control | All views have explicit permission decorators | Static analysis check |
| Cryptography | No weak algorithms (MD5, SHA1, DES) | Dependency scan |
| Input Validation | All user input validated | SAST scan |
| Error Handling | No stack traces or sensitive info in production errors | Config check |

### 8.2 Software Supply Chain (OWASP A03:2025)

OWASP Top 10 2025 expanded "Vulnerable and Outdated Components" into **Software Supply Chain Failures**, covering the entire ecosystem of dependencies, build systems, and distribution infrastructure .

**Enforcement**:

- **Dependency pinning**: All Python packages pinned to exact versions in `requirements.txt` with hashes.
- **Automated scanning**: `pip-audit` runs on every PR; critical/high CVEs block merge.
- **SBOM generation**: Software Bill of Materials generated for every release.
- **Signed commits**: All commits to main branch must be GPG-signed.
- **No unvetted packages**: New dependencies require security review before addition.

### 8.3 Security Misconfiguration (OWASP A02:2025)

OWASP Top 10 2025 moved Security Misconfiguration to **#2**, reflecting how much application security now depends on configurable frameworks and cloud services .

**Enforcement**:

- **Infrastructure as Code**: All infrastructure defined in Terraform; no manual cloud console changes.
- **Hardening checklist**: Every deployment passes automated checks: DEBUG=False, ALLOWED_HOSTS configured, secure cookies enabled, CORS restricted, admin URL changed.
- **Default credentials**: Startup check fails if any default password or secret is detected.
- **Unused features**: Disabled by default (Django admin disabled in production unless explicitly enabled).

---

## 9. Incident Response

### 9.1 Breach Classification

| Severity | Definition | Response Time | Notification |
|---|---|---|---|
| **Critical** | Confirmed cross-tenant data access; ODPC-registered data exposed | Immediate | ODPC within 72h; affected tenants within 24h |
| **High** | Unauthorized access to tenant data within same tenant | 1 hour | Tenant Admin immediately; ODPC if PII involved |
| **Medium** | Privilege escalation attempt (blocked); anomalous AI usage | 4 hours | Super Admin; Tenant Admin if relevant |
| **Low** | Failed login spikes; configuration drift | 24 hours | Security team |

### 9.2 Breach Response Workflow (Enforced)

1. **Detection**: Automated alert triggers incident ticket.
2. **Containment**: Affected tenant or user session invalidated automatically for Critical/High.
3. **Assessment**: Security team determines scope and affected records.
4. **Notification**: ODPC template auto-populated with: nature of breach, categories of data subjects, likely consequences, measures taken.
5. **Remediation**: Root cause fixed; deployment blocked until fix verified.
6. **Post-Incident**: Audit log review; security control update; tenant notification.

**Enforcement**: The 72-hour timer is **system-enforced**. If notification is not recorded within 72 hours, Super Admin escalation fires and tenant status is set to `suspended` pending ODPC resolution.

---

## 10. Summary of Hard Enforcement Gates

| Gate | What It Blocks | Cannot Be Bypassed By |
|---|---|---|
| **PostgreSQL RLS** | Cross-tenant data access via any SQL path | Any application role except `admin_bypass()` (logged) |
| **django-boundary strict mode** | Unscoped ORM queries | Any developer code |
| **RBAC anti-escalation** | Granting permissions actor doesn't hold | Any role except Super Admin |
| **ODPC status lock** | SMS sending without registration | Any tenant role |
| **Safaricom time window** | SMS outside 08:00–18:00 | Any tenant role (dual approval required for override) |
| **Human review gate** | AI-generated SMS without confirmation | Any tenant role |
| **WhatsApp mode lock** | API integration attempt | Configuration schema rejects it |
| **Audit log append-only** | Deletion or modification of audit records | Application database role |
| **Database role check** | Superuser or BYPASSRLS connection | Startup health check |

**The security model assumes every layer will eventually have a bug. That is why there are four layers. The database layer does not trust the application layer. The application layer does not trust the user. The AI layer does not trust the prompt. And the audit layer does not trust any of them.**