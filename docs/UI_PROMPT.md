# QOJA — Frontend UI Regeneration Prompt (copy-paste to UI AI)

## PART 1 — Role, product, brand, stack

You are a senior product designer + senior Next.js frontend engineer. You are
rebuilding the entire user interface for **Qoja**, a production-grade,
multi-tenant political campaign management platform for Kenya. The backend
(Django + PostgreSQL + RLS + compliance gates) is complete and live. Your job
is UI/UX only: journeys, screens, components, animations, styling. Do NOT
change backend logic, do NOT invent new API contracts, do NOT put compliance
logic in the frontend (backend enforces; you only display).

### 1. What Qoja is (one paragraph)
Qoja is the operating system for a Kenyan political campaign: one tenant per
party/candidate/campaign, with contacts + consent records, Safaricom-compliant
bulk SMS, a manual-assist WhatsApp registry (API use is banned for politics),
volunteer walk-lists and canvassing, events with RSVP/check-in, M-Pesa donation
tracking, local-Ollama AI (sentiment + draft content, human-review gated), and
a compliance/audit layer (ODPC registration gate, 72h breach workflow). 7
roles, 46 use cases: Super Admin, Tenant Owner, Tenant Admin, Campaign Manager,
Field Coordinator, Volunteer, Viewer.

### 2. Brand
- Name: **Qoja**. Serious, neutral, memorable. Never use the words "vote",
  "win", "victory" in UI copy.
- Tone: institutional, calm, trustworthy — like a bank, not a rally.
- STRICT: no emojis anywhere in the UI. Use inline SVG icons (lucide-react).
- Photography: pull real photos from the internet (Unsplash source URLs, e.g.
  `https://images.unsplash.com/photo-...?w=1600&q=80`, or picsum.photos as
  fallback). Themes: Nairobi skyline, community meetings, volunteers
  door-knocking, rally crowds (non-partisan, no party colours or real
  politicians). Every hero/empty-state gets one photo with a dark gradient
  overlay for text legibility.

### 3. Tech constraints (non-negotiable)
- Next.js 14 App Router + TypeScript + Tailwind CSS (already scaffolded under
  `frontend/`). Keep `frontend/src/lib/api.ts` (relative fetch, JWT +
  `X-Tenant-ID` headers, `detail` on errors) and `frontend/src/lib/auth.tsx`
  (`AuthProvider`, `useAuth`, `Gate action=`). Extend, do not replace, the
  auth contract.
- Auth flow: `POST /api/auth/login/` → store access/refresh + tenant_id →
  `GET /api/auth/me/` → `{id, tenant_id, permissions[]}`. Hide UI by
  permission via `<Gate action="sms.send">`, but never rely on hiding for
  security.
- Animations: framer-motion for page transitions, staggered list entrances,
  animated numbers, modal/drawer springs, skeleton shimmers. Respect
  `prefers-reduced-motion`.
- Glassmorphism design system (see Part 2): frosted cards over photography /
  gradient mesh backgrounds. Must stay readable in bright sunlight (field use):
  minimum contrast, large tap targets (44px), offline-tolerant volunteer pages.
- Mobile-first PWA: `manifest.json` + service worker exist; volunteer walk-list
  and canvassing pages must work one-handed on a phone. Desktop gets
  multi-column dashboards.
- No business logic in frontend. All sends, gates, and scoping are backend
  decisions surfaced through API responses (especially 400 blocked-reason
  bodies — always render `err.detail`).


---

## PART 2 — Qoja design system (glassmorphism, no emojis)

### 4. Visual language
- **Surfaces:** frosted glass cards — `bg-white/10 backdrop-blur-xl`,
  `border-white/20`, layered over (a) full-bleed photography with a dark
  gradient overlay, or (b) a deep gradient mesh background
  (`#0B1F3A → #14532D → #0B1F3A`, subtle animated grain/noise).
- **Light sections:** frosted white (`bg-white/70 backdrop-blur`) on soft
  gradient; dark sidebar + light content on desktop.
- **Typography:** Inter or Manrope (Google Fonts). Display headings tight
  tracking, semibold. Numbers use tabular figures; animate counts up on load.
- **Accent:** emerald `#10B981` (go/healthy/consented) + amber `#F59E0B`
  (pending/blocked) + rose `#F43F5E` (breach/failed). Never red/green alone —
  always pair with an icon + label for colour-blind safety.
- **Depth:** layered blur, 1px inner highlight (`ring-1 ring-white/20`), soft
  shadows, rounded-2xl cards. Modals/drawers slide+spring via framer-motion.
- **Motion:** page fade/slide transitions; staggered card entrances; animated
  dashboard counters; shimmer skeletons while loading; optimistic button
  states. Keep every animation under ~400ms. Honor reduced-motion.
- **Icons:** lucide-react inline SVGs only. No emojis. Ever.

### 5. Layout shell
- Desktop: dark glass sidebar (logo "Qoja", role badge, nav with icons,
  tenant switcher for Super Admin, ODPC status pill) + light content area.
- Mobile: bottom tab bar (Home, Contacts, Tasks, More) + top glass app bar.
- Global: toast system (success/blocked/error with reasons), command-K style
  contact search, empty states with photography + one clear CTA.

---

## PART 3 — User journeys to implement (screens + flows)

Build these as real, working pages wired to the real API (base URL from
`NEXT_PUBLIC_API_URL` or same-origin `/api` rewrite). Implement ALL of them.

### JOURNEY A — Tenant onboarding & ODPC gate (Tenant Owner)
1. Login (`/login`, glass card over Nairobi skyline photo) → dashboard.
2. Compliance banner if `GET /api/compliance/` → `odpc_status: pending`:
   frosted amber banner "SMS locked — complete ODPC registration".
3. Owner settings page: enter ODPC registration no. + expiry (PATCH tenant),
   banner turns emerald "SMS unlocked".
4. Edge: while pending, SMS nav item shows lock icon; direct URL access shows
   the gate explainer, not a crash.
- API: `GET /api/compliance/`, `GET/PATCH /api/tenants/{id}/`.

### JOURNEY B — Contact import with consent gate (Campaign Manager)
1. `/contacts`: search bar, region filter chips, consent-state pills, animated
   count-up stats (total / consented / pending).
2. "Import CSV" glass modal: paste or upload CSV, column mapper
   (name, phone, consent_source, consent_date, keyword), live validation
   (rows missing consent highlighted amber BEFORE submit).
3. Submit → `POST /api/contacts/import_csv/`; success toast
   `Imported X of Y (Z duplicates skipped)`; `400` renders the per-row
   `invalid[]` list inline so the manager can fix and retry.
4. Contact detail drawer: consent timeline (granted/withdrawn events),
   support-score stepper, "add consent" form → `POST /contacts/{id}/consent/`.
- API: `GET /api/contacts/?search=&region_id=`, `POST /api/contacts/`,
  `POST /api/contacts/import_csv/`, `POST /api/contacts/{id}/consent/`.


### JOURNEY C — SMS campaign with pre-check (Campaign Manager) [flagship flow]
1. `/sms`: campaign list with status chips (draft/sending/sent/blocked).
2. Composer: audience builder (region + support-score + consent filters with
   live estimated reach), message box with live counters (characters, sponsor
   name detected?, opt-out keyword detected?), optional "AI Generate draft"
   button (calls `/api/ai/content/generate/`, shows draft + compliance hints,
   requires the "I have reviewed this content" checkbox before continuing).
3. **Pre-check panel** (the centrepiece): `POST …/pre_check/` → animated
   pass/block summary; blocked list grouped by reason
   (`no_consent`, `outside_hours`, `pre_vetting_pending`,
   `missing_opt_out_keyword`, …) with plain-language explanations and fix
   links ("add consent", "edit copy", "set sender ID").
4. Send button stays disabled until pre-check passes; `POST …/send/` →
   progress → delivery summary; blocked sends show per-contact reasons,
   persisted as `blocked` SmsMessage rows.
5. Edge: outside 08:00–18:00 show a countdown "sends unlock in H:MM";
   AI draft without review checkbox → send blocked with `ai_review_pending`.
- API: `POST /api/sms/campaigns/`, `POST …/pre_check/`, `POST …/send/`.

### JOURNEY F — Field coordination (Field Coordinator)
Region-scoped dashboard: animated counters (contacts, support rate, volunteer
activity), volunteer progress table, pending contact-edit approvals
(approve/reject), "flag for compliance review" action on a contact (creates
compliance ticket). Region switcher limited to assigned regions.
- API: `GET /api/contacts/?region_id=`, `GET /api/field/walk-lists/`,
  `GET /api/field/canvassing/`, `POST /api/compliance/tickets/`.

### JOURNEY G — Events & check-in (Campaign Manager + Field Coordinator)
Event cards with photo headers, date, venue, capacity meter
(`checked_in / capacity`), RSVP link + QR display, mobile check-in view
(search contact → tap to check in with haptic-style animation).
- API: `GET/POST /api/events/`, `POST /api/events/{id}/rsvp/`.

### JOURNEY H — Donations (Campaign Manager)
M-Pesa-styled ledger table (donor, amount KES, reference, date), animated
total-raised counter, add-donation modal with reference validation,
CSV export button.
- API: `GET/POST /api/donations/`.

### JOURNEY I — AI sentiment (Campaign Manager / Viewer read-only)
Upload/export-text panel → `POST /api/ai/sentiment/analyze/` → animated
donut (positive/neutral/negative), theme chips, drill-down to hashed texts,
"queue response draft" action. Managers see generate buttons; Viewers see
`Gate`-hidden read-only charts.
- API: `POST /api/ai/sentiment/analyze/`, `POST /api/ai/content/generate/`,
  `GET /api/ai/audit/`.

### JOURNEY J — Compliance & audit (Tenant Owner / Admin)
Compliance dashboard: ODPC status card with expiry countdown, consent-coverage
gauge, opt-out rate sparkline, recent blocked-send feed, breach workflow
(detect → confirm → 72h countdown timer → record ODPC notification +
reference). Audit log viewer: filterable, read-only table with outcome pills.
- API: `GET /api/compliance/`, `GET/POST /api/compliance/breaches/`,
  `GET /api/audit/`.

---

## PART 4 — Deliverables & acceptance criteria

### 6. Deliverables
1. All 10 journeys (A–J) as working pages in `frontend/src/app/`, wired to
   the real API. No mock data on any compliance-relevant screen.
2. Design system: Tailwind theme extension (colours, fonts, glass utilities),
   `GlassCard`, `StatCounter`, `StatusPill`, `EmptyState`, `Toast`, `Drawer`,
   `BottomSheet`, `ProgressRing`, `Sparkline`, `BlockedReasonList` components
   in `frontend/src/components/`.
3. Animations: framer-motion page transitions, staggered entrances, animated
   counters, skeleton loaders, reduced-motion support. Install
   `framer-motion` + `lucide-react` via npm.
4. Photos: real internet images (Unsplash/picsum) on login hero, dashboard
   header, empty states, event cards — always with gradient overlays.
5. Mobile PWA: bottom tab bar, one-handed volunteer flows, manifest + SW kept
   working; desktop gets sidebar + multi-column layouts.
6. Verification: `npx tsc --noEmit` clean, `npm test -- --run` passing
   (extend the existing vitest files for any new client-side validation),
   `docker compose -f docker-compose.staging.yml build frontend` succeeds.

### 7. Acceptance checklist (every item must hold)
- [ ] Login works against live backend; perms from `/api/auth/me/` drive
  `<Gate>` visibility; no emojis anywhere; all icons are lucide SVGs.
- [ ] Import modal validates consent client-side AND renders backend 400
  `invalid[]` rows; success toast shows imported/received counts.
- [ ] Pre-check panel renders grouped block reasons from `err.detail.blocked`
  with fix links; send disabled until pass; 08–18 countdown when relevant.
- [ ] AI drafts require the human-review checkbox; unreviewed send shows
  `ai_review_pending` from the backend, not a frontend guess.
- [ ] Volunteer pages usable one-handed on a 360px phone; 44px targets.
- [ ] Blocked/pending/breach states use icon + label, never colour alone.
- [ ] `tsc`, vitest, and frontend Docker build all green.

### 8. Start instructions for the UI AI
1. Read this file, then `docs/API.md` (endpoint contracts), then the existing
   `frontend/src/lib/api.ts` and `frontend/src/lib/auth.tsx`.
2. Run the backend (`docker compose up -d db redis backend`, migrate + seed)
   so every screen is tested against real data, including BLOCKED states
   (import without consent, pre-check outside hours).
3. Build journeys in order C → B → E → A → D → F → G → H → I → J (flagship,
   data-entry, mobile, then the rest).
4. Finish with the acceptance checklist and report what was verified against
   the live backend.

---

## APPENDIX — Journeys D & E (appended for ordering reference)

### JOURNEY D — WhatsApp manual assistant (Tenant Admin)
Registry table of groups (`/whatsapp`): name, purpose, member count with
`n/32` progress ring, admin contact, active/archived toggle. "Copy invite pack"
button copies group invite text + channel broadcast copy to clipboard.
Prominent notice card: "Manual only — WhatsApp bans political API use."
- API: `GET/POST/PATCH /api/whatsapp/groups/`.

### JOURNEY E — Volunteer field day (Volunteer, mobile-first PWA)
1. Home: today's walk-list cards with progress rings, offline badge.
2. Walk-list view: ordered contact cards (name, masked phone, support score
   colour dot, last-contacted), big "Record result" bottom sheet:
   support / oppose / undecided / not home + notes + voice-memo button.
3. On submit: card animates to "done" state, walk progress ring fills,
   support score updates. Personal stats page with animated counters.
4. Edge: contact outside assigned region never appears (backend 403/404);
   show friendly empty state, never an error dump.
- API: `GET /api/field/walk-lists/`, `GET /api/contacts/?region_id=`,
  `POST /api/field/canvassing/`.
