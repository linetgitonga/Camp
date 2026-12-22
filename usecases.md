# Use Case Documentation: AI-Powered Political Campaign Management System for Kenya

## Document Purpose

This document maps every user role in the system to concrete use cases. It is organized by role, with each use case specifying: **actor**, **trigger**, **preconditions**, **main flow**, **alternative/exception flows**, and **postconditions**. The Super Admin role is included as a first-class actor because platform-level operations are distinct from tenant-level campaign work.

The use cases are derived from the system's architectural decisions (multi-tenant isolation via django-boundary, RBAC via django-universal-rbac, pluggable modules via django-stratagem) and Kenya-specific compliance constraints (ODPC registration, Safaricom SMS rules, WhatsApp API prohibition).


## 1. Role Summary and Use Case Index

| Role | Scope | Primary Use Case Count |
|---|---|---|
| **Super Admin** | Platform | 8 |
| **Tenant Owner** | Tenant | 6 |
| **Tenant Admin** | Tenant | 7 |
| **Campaign Manager** | Tenant | 10 |
| **Field Coordinator** | Region | 6 |
| **Volunteer** | Region | 5 |
| **Viewer** | Tenant | 4 |

**Total use cases: 46**


## 2. Super Admin Use Cases (Platform Level)

Super Admin is the only role defined in code and cannot be edited or deleted through the API or admin interface. It holds every declared permission and is exempt from privilege-escalation checks .

### SA-01: Provision a New Tenant

**Actor**: Super Admin
**Trigger**: A new political party, campaign, or independent candidate requests platform access
**Preconditions**: Requester has provided candidate/party name, campaign level (County/Constituency/Ward), and ODPC registration status
**Main Flow**:
1. Super Admin navigates to Tenant Management panel
2. Enters tenant name, slug, campaign level, and initial region hierarchy
3. System creates tenant record with `tenant_id`
4. System creates default Owner role and assigns to first user
5. System applies `_template/config.yaml` to new tenant
6. Super Admin sets module defaults: Contact DB + Consent Manager + WhatsApp Manual Assistant enabled; SMS and AI disabled
**Alternative Flow**: If ODPC status is "unregistered," tenant is marked "pending compliance" and SMS module is locked at the platform level, not just tenant level
**Postcondition**: Tenant is active; Owner receives invitation email; audit log records provisioning event

### SA-02: Toggle a Module Globally

**Actor**: Super Admin
**Trigger**: Platform-wide policy change or security incident
**Preconditions**: Module exists in registry
**Main Flow**:
1. Super Admin opens Module Registry
2. Selects module (e.g., SMS Sender)
3. Sets global availability to disabled
4. System uses django-stratagem `FeatureFlagCondition` to hide module from all tenants
5. Existing tenant-level configurations are preserved but overridden
**Postcondition**: Module unavailable to all tenants; audit log records global toggle

### SA-03: Suspend a Tenant

**Actor**: Super Admin
**Trigger**: ODPC enforcement action, terms violation, or non-payment
**Preconditions**: Tenant is active
**Main Flow**:
1. Super Admin selects tenant and chooses "Suspend"
2. System sets tenant status to `suspended`
3. All user sessions for tenant are invalidated
4. Tenant data remains in database but inaccessible via application layer
5. RLS policies continue to protect data at database layer
**Postcondition**: Tenant users cannot authenticate; data preserved for potential reinstatement or ODPC audit

### SA-04: View Cross-Tenant Compliance Dashboard

**Actor**: Super Admin
**Trigger**: Periodic platform health review or ODPC inquiry
**Preconditions**: Multiple tenants exist
**Main Flow**:
1. Super Admin opens Compliance Overview dashboard
2. System aggregates: ODPC registration status per tenant, consent coverage percentage, SMS send volume, opt-out rate, breach notifications pending
3. Dashboard displays tenant-level breakdown without exposing individual contact data
**Postcondition**: Super Admin has platform-wide compliance visibility; no contact-level PII is displayed

### SA-05: Manage Platform-Level Configuration

**Actor**: Super Admin
**Trigger**: Infrastructure change, new environment deployment, or security policy update
**Preconditions**: Super Admin has access to `config/app.yaml` and environment overrides
**Main Flow**:
1. Super Admin edits `config/app.yaml` or environment variables
2. Changes include: default LLM model, rate limits, session timeout, allowed origins
3. System reloads configuration (hot reload or restart depending on setting)
4. Audit log records configuration change with diff
**Postcondition**: Platform configuration updated; all tenants subject to new defaults unless tenant-level override exists

### SA-06: Audit Cross-Tenant Security Events

**Actor**: Super Admin
**Trigger**: Automated alert or scheduled security review
**Preconditions**: Security audit log contains events
**Main Flow**:
1. Super Admin opens Security Audit panel
2. Filters by event type: cross-tenant access attempt, privilege escalation attempt, anomalous AI call volume
3. System displays event details: timestamp, user, tenant, action attempted, outcome
4. Super Admin can escalate to tenant Owner or suspend user
**Postcondition**: Security event reviewed and disposition recorded

### SA-07: Manage Super Admin Role Assignment

**Actor**: Super Admin
**Trigger**: New platform administrator onboarding or departure
**Preconditions**: Target user exists in system
**Main Flow**:
1. Super Admin opens User Management
2. Selects user and assigns Super Admin role
3. System uses django-universal-rbac transaction-locked role assignment
4. Only existing Super Admins can assign or remove Super Admin role 
**Alternative Flow**: Attempt to remove last Super Admin is blocked with error "Cannot remove final Super Admin"
**Postcondition**: User has platform-level access; audit log records role change

### SA-08: Generate Platform-Wide AI Usage Report

**Actor**: Super Admin
**Trigger**: ODPC inquiry, cost review, or model performance assessment
**Preconditions**: AI audit log contains records
**Main Flow**:
1. Super Admin opens AI Audit panel
2. Selects date range and filters by module (sentiment, content generation, volunteer matching)
3. System aggregates: total calls, human review rate, average response time, error rate
4. Super Admin can export report as CSV
**Postcondition**: AI usage report generated; no contact-level content is exposed


## 3. Tenant Owner Use Cases (Tenant Level)

Tenant Owner holds all permissions within the tenant and cannot be deleted. This role is the primary point of accountability for ODPC compliance.

### TO-01: Complete Tenant Onboarding and ODPC Registration

**Actor**: Tenant Owner
**Trigger**: First login after tenant provisioning
**Preconditions**: Super Admin has provisioned tenant; Owner has received invitation
**Main Flow**:
1. Owner sets password and completes profile
2. Owner is prompted to enter ODPC registration number and upload certificate
3. System validates format and stores registration metadata
4. Owner configures campaign level and region hierarchy (County/Constituency/Ward)
5. Owner enables modules: Consent Manager (mandatory), WhatsApp Manual Assistant, optionally SMS and AI
**Alternative Flow**: If ODPC number not available, Owner can mark "pending" but SMS module remains locked until provided
**Postcondition**: Tenant is compliance-ready; ODPC status recorded; audit log entry created

### TO-02: Invite and Manage Tenant Admins

**Actor**: Tenant Owner
**Trigger**: Campaign team expansion
**Preconditions**: Owner is authenticated; tenant is active
**Main Flow**:
1. Owner opens Member Management
2. Enters email, selects role (Tenant Admin, Campaign Manager, Field Coordinator, Volunteer, Viewer)
3. Assigns region scope if applicable
4. System sends invitation link valid 72 hours
5. System creates pending user record with role pre-assigned
**Alternative Flow**: If email already exists in another tenant, system creates separate user record scoped to this tenant
**Postcondition**: Invitation sent; pending user visible in member list

### TO-03: Configure Module Toggles for Tenant

**Actor**: Tenant Owner
**Trigger**: Campaign phase change (e.g., moving from persuasion to GOTV)
**Preconditions**: Tenant is active; Owner has `module.configure` permission
**Main Flow**:
1. Owner opens Module Configuration panel
2. Toggles modules on/off: SMS Sender, WhatsApp Manual Assistant, AI Sentiment Monitor, AI Content Generator, Volunteer Manager, Event Manager, Donation Tracker
3. System uses django-stratagem conditions to validate availability (e.g., SMS requires ODPC registered + sender ID configured)
4. Changes take effect immediately for all tenant users
**Alternative Flow**: Attempt to disable Consent Manager or Compliance Auditor returns error "This module is required for regulatory compliance"
**Postcondition**: Module availability updated; audit log records toggle event with actor and timestamp

### TO-04: Review Tenant Compliance Status

**Actor**: Tenant Owner
**Trigger**: Weekly compliance check or ODPC inquiry preparation
**Preconditions**: Tenant has contacts and sending history
**Main Flow**:
1. Owner opens Compliance Dashboard
2. System displays: ODPC registration status and expiry, consent coverage (% contacts with valid consent_source), opt-out rate, SMS sends within allowed hours vs. blocked, pending breach notifications
3. Owner can drill down to contacts missing consent source
4. Owner can export compliance report for ODPC submission
**Postcondition**: Owner has actionable compliance visibility; export available for regulatory purposes

### TO-05: Designate Data Protection Contact

**Actor**: Tenant Owner
**Trigger**: ODPC guidance recommends clear internal leadership for data governance 
**Preconditions**: Tenant has at least one Tenant Admin
**Main Flow**:
1. Owner opens Compliance Settings
2. Selects a Tenant Admin to serve as Data Protection Contact
3. System records contact name and role
4. System includes contact in breach notification workflow
**Postcondition**: Designated contact receives breach alerts and ODPC correspondence templates

### TO-06: Transfer or Delete Tenant

**Actor**: Tenant Owner
**Trigger**: Campaign end or organizational restructuring
**Preconditions**: Owner is authenticated
**Main Flow**:
1. Owner initiates Tenant Deletion
2. System requires confirmation: typing tenant slug and reason
3. System marks tenant as `pending_deletion` with 30-day grace period
4. During grace period, data is read-only and accessible for export
5. After grace period, system anonymizes contact PII while retaining aggregate audit logs
**Alternative Flow**: Owner can cancel deletion within grace period
**Postcondition**: Tenant data either restored or anonymized; audit log retains deletion event permanently


## 4. Tenant Admin Use Cases

Tenant Admin manages day-to-day platform operations within the tenant, including member management and compliance settings, but cannot delete the tenant.

### TA-01: Manage Member Roles and Region Scopes

**Actor**: Tenant Admin
**Trigger**: Staff reassignment or new volunteer coordinator onboarding
**Preconditions**: Target user exists in tenant
**Main Flow**:
1. Admin opens Member Management
2. Selects user and edits role
3. System displays only permissions the Admin holds (anti-escalation rule) 
4. Admin assigns region scope (County/Constituency/Ward)
5. System validates: Admin cannot grant permissions they do not possess
**Alternative Flow**: Attempt to grant a permission the Admin lacks returns 403 with message "You cannot grant permissions you do not hold"
**Postcondition**: User role and scope updated; audit log records change

### TA-02: Configure SMS Sender ID and Compliance Settings

**Actor**: Tenant Admin
**Trigger**: Safaricom approval received for political SMS sender ID
**Preconditions**: Tenant ODPC registration is complete; Safaricom approval documentation available
**Main Flow**:
1. Admin opens SMS Configuration
2. Enters registered sender ID
3. Configures: allowed hours (08:00-18:00 fixed), opt-out keywords (STOP/ONDOKA/ACHA), max messages per contact per day
4. Uploads Safaricom approval reference
5. System validates sender ID format and stores configuration
**Alternative Flow**: If ODPC registration is pending, SMS configuration is saved but module remains locked
**Postcondition**: SMS module ready for use; compliance settings enforced at application layer

### TA-03: Review and Resolve Consent Verification Queue

**Actor**: Tenant Admin
**Trigger**: Contacts imported without complete consent metadata
**Preconditions**: Pending verification queue contains records
**Main Flow**:
1. Admin opens Consent Verification Queue
2. System displays contacts missing `consent_source` or `consent_date`
3. Admin can: (a) add missing metadata if documentation exists, (b) mark as "unverifiable" and exclude from sending, (c) delete record
4. System updates contact status accordingly
**Alternative Flow**: Bulk actions available for contacts from same source
**Postcondition**: Queue reduced; contacts either verified or permanently excluded from outreach

### TA-04: Generate Compliance Report for ODPC

**Actor**: Tenant Admin
**Trigger**: ODPC audit request or internal compliance review
**Preconditions**: Tenant has processing history
**Main Flow**:
1. Admin opens Reports panel
2. Selects "ODPC Compliance Report"
3. System generates: data processing purposes, categories of data subjects, recipients, retention periods, security measures, consent statistics, breach history
4. Admin exports as PDF or CSV
**Postcondition**: Report available for ODPC submission; generation event logged

### TA-05: Manage WhatsApp Group Registry

**Actor**: Tenant Admin
**Trigger**: New WhatsApp group created for campaign coordination
**Preconditions**: WhatsApp module is enabled
**Main Flow**:
1. Admin opens WhatsApp Group Registry
2. Enters group name, purpose, member count (≤32), administrator contact
3. System records group metadata (not message content)
4. Admin can mark group as "active" or "archived"
**Postcondition**: Group registry updated; no WhatsApp API interaction occurs

### TA-06: Configure AI Guardrails

**Actor**: Tenant Admin
**Trigger**: AI module enabled; default guardrails need customization
**Preconditions**: AI module is enabled for tenant
**Main Flow**:
1. Admin opens AI Configuration
2. Sets: require human review for SMS (default true, cannot be disabled), require human review for WhatsApp (default true), max tokens per request, allowed AI modules
3. System validates: SMS human review cannot be disabled if SMS module is active
**Alternative Flow**: Attempt to disable SMS human review returns error "Human review is mandatory for SMS to comply with Safaricom requirements"
**Postcondition**: AI guardrails configured; audit log records change

### TA-07: Handle Data Breach Notification Workflow

**Actor**: Tenant Admin
**Trigger**: Breach detection module flags anomalous access pattern
**Preconditions**: Breach detection is active; Data Protection Contact designated
**Main Flow**:
1. System generates breach alert with: detected time, affected records count, access pattern description
2. Admin reviews alert and confirms breach
3. System initiates 72-hour countdown timer
4. Admin uses template to draft ODPC notification
5. Admin records notification sent timestamp and reference number
6. System logs complete breach lifecycle
**Alternative Flow**: If alert is false positive, Admin marks "dismissed" with reason
**Postcondition**: Breach documented; ODPC notification tracked; audit trail complete


## 5. Campaign Manager Use Cases

Campaign Manager is the primary operational role: contacts, events, volunteers, SMS sending, and content generation.

### CM-01: Import Contacts with Consent Metadata

**Actor**: Campaign Manager
**Trigger**: New voter list acquired from party headquarters or field collection
**Preconditions**: CSV file available; Consent Manager module active
**Main Flow**:
1. Manager opens Contact Import
2. Uploads CSV with required columns: name, phone (E.164), region, consent_source, consent_date
3. System validates: phone format, region hierarchy match, consent fields non-empty
4. System previews import: X valid, Y invalid (listed with reasons)
5. Manager confirms import
6. Valid contacts enter database; invalid contacts enter "import error" queue for correction
**Alternative Flow**: If CSV lacks consent columns, entire import is blocked with message "Consent source and date are mandatory for all contacts"
**Postcondition**: Contacts imported with consent metadata; audit log records import batch

### CM-02: Create and Send SMS Campaign

**Actor**: Campaign Manager
**Trigger**: Voter persuasion or GOTV message needs to reach targeted segment
**Preconditions**: SMS module enabled; sender ID configured; contacts have valid consent; current time within 08:00-18:00
**Main Flow**:
1. Manager selects audience: filter by region, support score, consent status
2. System auto-excludes: no consent, opted out, already received 2 messages today
3. Manager composes message or clicks "AI Generate Draft"
4. If AI draft used, Manager reviews and edits
5. Manager clicks "Pre-Send Compliance Check"
6. System runs: consent validation, time window check, content pre-check (sponsor name, opt-out keyword), sender ID check
7. If all pass, Manager confirms send
8. Messages enter queue; `message.sent` events broadcast
**Alternative Flow**: If compliance check fails, system displays specific failures and blocks send until corrected
**Postcondition**: SMS sent; delivery status tracked; opt-out replies auto-processed

### CM-03: Generate AI Content Draft for Social Media

**Actor**: Campaign Manager
**Trigger**: Need to create Facebook or TikTok post for campaign event
**Preconditions**: AI Content Generator module enabled
**Main Flow**:
1. Manager opens Content Generator
2. Selects format: Facebook post, TikTok caption, WhatsApp broadcast copy
3. Enters topic/keywords and tone (formal, conversational, urgent)
4. System calls local Ollama model with guardrails
5. AI returns draft with compliance notes (e.g., "Consider including candidate name")
6. Manager edits and copies to external platform manually
**Alternative Flow**: If Ollama is unavailable, system returns error "AI service unavailable; please compose manually"
**Postcondition**: Draft generated; AI audit log records call with human_reviewed=false until Manager confirms

### CM-04: Review AI-Generated SMS Draft Before Sending

**Actor**: Campaign Manager
**Trigger**: AI Content Generator used for SMS campaign
**Preconditions**: AI module enabled; SMS module enabled
**Main Flow**:
1. Manager clicks "AI Generate Draft" in SMS composer
2. System displays AI draft with compliance warnings
3. Manager reviews and edits
4. Manager explicitly checks "I have reviewed this content" checkbox
5. System records `human_reviewed=true` in AI audit log
6. Manager proceeds to Pre-Send Compliance Check
**Alternative Flow**: If Manager attempts to send without checking review box, system blocks with "Human review confirmation required"
**Postcondition**: AI draft human-reviewed; audit trail links AI generation to human approval

### CM-05: Create Walk List and Assign to Volunteer

**Actor**: Campaign Manager
**Trigger**: Canvassing shift scheduled for weekend
**Preconditions**: Volunteer Manager module enabled; contacts in target region exist
**Main Flow**:
1. Manager opens Walk List Builder
2. Selects region (Ward/Constituency) and filters (support score, last contact date)
3. System displays matching contacts on map/list
4. Manager selects contacts and creates named walk list
5. Manager assigns walk list to one or more volunteers
6. System notifies volunteers via in-app notification and optional SMS
**Postcondition**: Walk list created; volunteers see assignment on mobile PWA

### CM-06: Record Canvassing Result on Behalf of Volunteer

**Actor**: Campaign Manager
**Trigger**: Volunteer reported result via phone/WhatsApp but did not log in app
**Preconditions**: Contact exists; Manager has `contact.write` permission
**Main Flow**:
1. Manager searches contact by name or phone
2. Opens contact record
3. Adds canvassing entry: result (support/oppose/undecided/not home), notes, timestamp
4. System updates `support_score` based on result
5. If result is "oppose" and previous was "support," system flags "churn risk" for AI sentiment review
**Postcondition**: Contact record updated; audit log records Manager as actor

### CM-07: Create and Manage Event

**Actor**: Campaign Manager
**Trigger**: Rally or community meeting scheduled
**Preconditions**: Event Manager module enabled
**Main Flow**:
1. Manager opens Event Creation
2. Enters: event name, date/time, location (County/Constituency/Ward), capacity
3. System generates RSVP link and QR code
4. Manager shares link via WhatsApp (manual copy) or SMS (if module enabled)
5. As RSVPs arrive, system tracks attendance list
6. On event day, Manager uses QR check-in
**Postcondition**: Event created; RSVP tracking active; check-in records available

### CM-08: Review Sentiment Analysis Results

**Actor**: Campaign Manager
**Trigger**: Social media comments or SMS replies exported and uploaded for analysis
**Preconditions**: AI Sentiment Monitor enabled; data uploaded
**Main Flow**:
1. Manager exports Facebook comments CSV or SMS reply text
2. Uploads to Sentiment Analysis panel
3. System calls local Ollama model for batch analysis
4. Displays: sentiment distribution (positive/neutral/negative), key themes, confidence scores
5. Manager can drill down to individual texts
6. Manager can add negative themes to "pending response" queue
**Postcondition**: Sentiment report available; themes extracted; optional response queue populated

### CM-09: Assign Volunteer to Task

**Actor**: Campaign Manager
**Trigger**: Phone banking session or data entry task needs staffing
**Preconditions**: Volunteer Manager enabled; volunteers exist
**Main Flow**:
1. Manager opens Task Assignment
2. Creates task: title, description, due date, required skills
3. System suggests volunteers based on: region match, availability, past task completion
4. Manager selects volunteer(s) and confirms assignment
5. Volunteer receives notification
**Postcondition**: Task assigned; volunteer sees task in mobile PWA

### CM-10: Export Donation and Spending Report

**Actor**: Campaign Manager
**Trigger**: Internal financial review or party headquarters request
**Preconditions**: Donation Tracker enabled; transactions recorded
**Main Flow**:
1. Manager opens Financial Reports
2. Selects date range and report type (donations, spending, reconciliation)
3. System generates CSV/XLSX with: date, amount, donor/expense category, M-Pesa reference
4. Manager downloads report
**Postcondition**: Report exported; no external reporting obligation exists in Kenya for campaign spending 


## 6. Field Coordinator Use Cases

Field Coordinator operates at Region scope (County/Constituency/Ward) and manages volunteers and canvassing within that scope.

### FC-01: View Region-Scoped Dashboard

**Actor**: Field Coordinator
**Trigger**: Daily check-in
**Preconditions**: Coordinator assigned to at least one region
**Main Flow**:
1. Coordinator logs in
2. Dashboard displays only data within assigned region: contact count, support rate, volunteer activity, upcoming events
3. All queries automatically filtered by `region_scope`
**Alternative Flow**: Attempt to access URL for another region returns 403 "Access restricted to assigned region"
**Postcondition**: Coordinator has region-specific operational visibility

### FC-02: Assign Walk Lists to Volunteers in Region

**Actor**: Field Coordinator
**Trigger**: Canvassing shift planning
**Preconditions**: Walk lists exist for Coordinator's region; volunteers assigned to region
**Main Flow**:
1. Coordinator opens Walk List Assignment
2. System displays only walk lists within Coordinator's region
3. Coordinator selects walk list and assigns to volunteer(s) in same region
4. System validates: volunteer's region scope matches walk list region
**Alternative Flow**: Attempt to assign walk list from another region returns 403
**Postcondition**: Walk list assigned; volunteer notified

### FC-03: Review Volunteer Canvassing Progress

**Actor**: Field Coordinator
**Trigger**: Mid-shift check or end-of-day review
**Preconditions**: Volunteers have logged canvassing results
**Main Flow**:
1. Coordinator opens Volunteer Progress panel
2. System displays: doors knocked per volunteer, contact rate, support/oppose breakdown
3. Coordinator can drill down to individual contact records within region
4. Coordinator can flag volunteers with zero activity for follow-up
**Postcondition**: Coordinator has real-time field visibility

### FC-04: Approve Volunteer Contact Edits

**Actor**: Field Coordinator
**Trigger**: Volunteer requested correction to a contact record
**Preconditions**: Volunteer submitted edit request; Coordinator has `contact.write` permission
**Main Flow**:
1. Coordinator opens Pending Edits queue
2. Reviews volunteer's proposed change with reason
3. Coordinator approves or rejects
4. If approved, contact record updated; audit log records both volunteer request and Coordinator approval
**Postcondition**: Contact record corrected with approval trail

### FC-05: Manage Region Event Check-In

**Actor**: Field Coordinator
**Trigger**: Event occurring in Coordinator's region
**Preconditions**: Event exists; Coordinator assigned to event region
**Main Flow**:
1. Coordinator opens Event Check-In on mobile PWA
2. Scans attendee QR codes or searches by phone number
3. System marks attendee as checked-in
4. Coordinator can view real-time attendance count
**Postcondition**: Attendance recorded; event dashboard updated

### FC-06: Escalate Compliance Concern to Tenant Admin

**Actor**: Field Coordinator
**Trigger**: Coordinator notices contact without consent source or suspicious data
**Preconditions**: Coordinator has `compliance.audit.view` permission
**Main Flow**:
1. Coordinator opens contact record and clicks "Flag for Compliance Review"
2. Enters reason: missing consent, untraceable source, opt-out not honored
3. System creates compliance ticket and notifies Tenant Admin
4. Coordinator can track ticket status
**Postcondition**: Compliance concern escalated; ticket visible to Admin


## 7. Volunteer Use Cases

Volunteer operates at Region scope with limited permissions: view assigned tasks, record canvassing results.

### V-01: View Assigned Walk List on Mobile

**Actor**: Volunteer
**Trigger**: Volunteer logs in to mobile PWA
**Preconditions**: Volunteer has been assigned at least one walk list
**Main Flow**:
1. Volunteer authenticates
2. Dashboard displays assigned walk lists with contact counts
3. Volunteer selects a walk list
4. System displays contacts in order: name, address, phone, support score, last contact date
**Postcondition**: Volunteer has actionable canvassing list

### V-02: Record Door-to-Door Canvassing Result

**Actor**: Volunteer
**Trigger**: Volunteer completes a door knock
**Preconditions**: Contact is in assigned walk list
**Main Flow**:
1. Volunteer selects contact from walk list
2. Records result: support / oppose / undecided / not home
3. Optional: adds notes or voice memo (AI transcribes if enabled)
4. System updates contact `support_score` and logs timestamp
5. Contact marked green in walk list (contacted in last 24 hours)
**Alternative Flow**: If contact not home, Volunteer can mark "not home" and schedule retry
**Postcondition**: Contact record updated; walk list progress updated

### V-03: Use Voice Memo for Canvassing Notes

**Actor**: Volunteer
**Trigger**: Volunteer prefers speaking rather than typing
**Preconditions**: AI module enabled; volunteer device has microphone
**Main Flow**:
1. Volunteer clicks "Record Voice Note" on contact record
2. Records brief message (e.g., "Supporter, concerned about road construction")
3. System sends audio to local Ollama for transcription
4. Transcription displayed for volunteer review
5. Volunteer confirms or edits transcription
6. Text saved to contact notes
**Alternative Flow**: If AI unavailable, volunteer can type notes manually
**Postcondition**: Notes saved; AI audit log records transcription with human_reviewed status

### V-04: View Personal Canvassing Statistics

**Actor**: Volunteer
**Trigger**: Volunteer wants to track own progress
**Preconditions**: Volunteer has logged at least one contact
**Main Flow**:
1. Volunteer opens "My Stats"
2. System displays: doors knocked today, total contacts, support/oppose/undecided breakdown, contact rate
3. Comparison to previous shift optional
**Postcondition**: Volunteer has self-service progress visibility

### V-05: Search Contacts Within Assigned Region

**Actor**: Volunteer
**Trigger**: Volunteer needs to find a specific contact or address
**Preconditions**: Volunteer has region scope
**Main Flow**:
1. Volunteer uses search bar
2. Enters name, phone, or address
3. System returns only contacts within volunteer's assigned region
**Alternative Flow**: Search for contact outside region returns "No results found" (does not reveal existence)
**Postcondition**: Volunteer can locate contacts within scope


## 8. Viewer Use Cases

Viewer has read-only access to dashboards and reports within the tenant. No write permissions.

### VW-01: View Tenant Dashboard

**Actor**: Viewer
**Trigger**: Login
**Preconditions**: Viewer is authenticated
**Main Flow**:
1. Viewer logs in
2. Dashboard displays: contact count, consent coverage, module status, recent activity summary
3. No edit buttons or action controls are visible
**Postcondition**: Viewer has situational awareness without modification capability

### VW-02: View Contact List (Read-Only)

**Actor**: Viewer
**Trigger**: Need to review contact data
**Preconditions**: Viewer has `contact.read` permission
**Main Flow**:
1. Viewer opens Contact List
2. System displays contacts with filters: region, support score, consent status
3. Viewer can view individual contact details
4. No edit, delete, or export buttons visible
**Postcondition**: Viewer can review data; no changes possible

### VW-03: View Sentiment Analysis Reports

**Actor**: Viewer
**Trigger**: Need to understand public sentiment trends
**Preconditions**: AI Sentiment Monitor has generated reports
**Main Flow**:
1. Viewer opens Sentiment Dashboard
2. System displays trend chart and theme breakdown
3. Viewer can view historical reports
4. No "generate new analysis" or "add to response queue" controls visible
**Postcondition**: Viewer has read-only access to sentiment insights

### VW-04: View Compliance Status (Read-Only)

**Actor**: Viewer
**Trigger**: Need to verify tenant compliance posture
**Preconditions**: Viewer has `compliance.audit.view` permission
**Main Flow**:
1. Viewer opens Compliance Dashboard
2. System displays: ODPC status, consent coverage, opt-out rate
3. No export or configuration controls visible
**Postcondition**: Viewer has compliance visibility without ability to modify settings


## 9. Use Case to Module Mapping

| Use Case | Contact DB | Consent Mgr | SMS | WhatsApp Asst | AI Sentiment | AI Content | Volunteer | Event | Donation | Compliance |
|---|---|---|---|---|---|---|---|---|---|---|
| SA-01 Provision Tenant | ✓ | ✓ | | | | | | | | ✓ |
| SA-02 Toggle Module | | | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TO-01 Onboarding | ✓ | ✓ | | ✓ | | | | | | ✓ |
| TO-03 Configure Modules | | | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TO-04 Compliance Review | | ✓ | ✓ | | | | | | | ✓ |
| CM-01 Import Contacts | ✓ | ✓ | | | | | | | | ✓ |
| CM-02 Send SMS | ✓ | ✓ | ✓ | | | | | | | ✓ |
| CM-03 AI Content Draft | | | | | | ✓ | | | | |
| CM-05 Walk List | ✓ | | | | | | ✓ | | | |
| CM-07 Create Event | ✓ | | | | | | | ✓ | | |
| CM-08 Sentiment Review | | | | | ✓ | | | | | |
| FC-02 Assign Walk List | ✓ | | | | | | ✓ | | | |
| V-02 Canvassing Result | ✓ | | | | | | ✓ | | | |
| VW-03 Sentiment View | | | | | ✓ | | | | | |


## 10. Critical Cross-Cutting Use Case Constraints

### 10.1 Consent Gate (Applies to CM-02, CM-07, FC-02, V-02)

Every use case that involves contacting a voter or recording a contact interaction must pass through the Consent Manager. A contact without `consent_source` and `consent_date` cannot be:
- Included in an SMS audience
- Assigned to a walk list
- Used for event invitations via SMS
- Recorded as "contacted" in canvassing

**Exception**: Manual WhatsApp outreach (copying a link and sharing it yourself) does not pass through the system, so consent gate cannot be enforced at the application layer. The Tenant Admin's WhatsApp Group Registry (TA-05) exists to document group membership on a best-effort basis.

### 10.2 ODPC Registration Gate (Applies to SA-01, TO-01, TA-02, CM-02)

SMS sending is locked until:
1. Tenant Owner enters ODPC registration number (TO-01)
2. Tenant Admin configures sender ID (TA-02)
3. Super Admin does not override global SMS lock (SA-02)

If ODPC registration expires or is revoked, Super Admin can suspend SMS at platform level (SA-02) or suspend tenant entirely (SA-03).

### 10.3 Human Review Gate (Applies to CM-02, CM-03, CM-04, CM-08)

AI-generated content cannot be sent without explicit human confirmation:
- SMS: Manager must check "I have reviewed this content" before Pre-Send Compliance Check
- WhatsApp copy: Manager copies text manually; system cannot verify human review, but AI audit log records generation event
- Sentiment analysis: Results are informational; no automated action taken

### 10.4 Region Scope Gate (Applies to FC-01 through FC-06, V-01 through V-05)

All queries for Field Coordinator and Volunteer automatically inject `AND region_id IN (user.assigned_regions)`. Attempts to access objects outside scope return 403. This is enforced at both ORM layer (custom manager) and object-level permission checks.


## 11. Summary

This use case documentation maps **46 use cases across 7 roles** to the system's pluggable module architecture. The critical design principle is that **compliance gates are non-bypassable**: consent validation, ODPC registration status, time windows, and human review for AI-generated SMS cannot be disabled by any tenant role. Super Admin retains platform-level control to suspend tenants or toggle modules globally, but cannot override tenant-level compliance settings without explicit action recorded in audit logs.

The use cases also reflect Kenya-specific realities: WhatsApp is manual-only (no API), SMS requires Safaricom pre-vetting and ODPC registration, and contact data without traceable consent is unusable. These constraints are encoded as architectural gates, not policy suggestions.