# Design from scratch — SE-Prozess compliance control

Written 12 Dec 2026 at the owner's direction: design and plan the
whole thing from scratch, according to the compliance-first
understanding in [`transcript-audit.md`](transcript-audit.md).
This document is the single design of record. Older documents
(`architecture.md`, `data-flow.md`, `ai-and-workflow.md`,
`dora-ecb-controls.md`, `tools.md`) remain as detail and evidence;
where they disagree with this document on framing, this document
wins. Formulas/workbook totals are **not** part of this design;
the workbook module is legacy from posting context (see §12).

Honesty split, used throughout:

- **(a) Interview evidence** — Houda Qalouh, 11 Dec 2026,
  timestamped in `transcript-audit.md`.
- **(b) Research** — DORA (EU) 2022/2554, ECB cloud guide,
  EBA guidelines; sources and access dates in
  `dora-ecb-controls.md`. She gave **no concrete DORA example**;
  every article mapping is our research, not her examples.
- **(c) Proposal / assumption** — our design choices, to confirm
  with the owning team. Never presented as her requirements.

Status key: **done** = in code and tested today · **partial** =
design + some code · **planned** = design only, no code claimed.

---

## 0. Rules first — where they sit, and five basic examples

Read this section first. The system exists because rules exist;
every box in the diagram traces back to this layer (green in
[`design-architecture.svg`](design-architecture.svg)):

```text
DORA (EU law) + EZB/ECB (Central Bank supervision) + ISM
  + internal Vorgaben
        -> SE-Prozess rulebook (~88 pages, versioned, 2x/year)
        -> control catalogue (YAML, basis labelled per control)
        -> quantitative rules (box 3) + qualitative template (box 7)
```

### 0.1 Which rules are which

- **DORA is law.** Regulation (EU) 2022/2554, applies since
  17 Jan 2025: ICT risk management (Art. 5-16), incident
  management/reporting (Art. 17-23), resilience testing
  (Art. 24-27), ICT third-party risk (Art. 28-44), information
  sharing (Art. 45) (b; sources in `dora-ecb-controls.md`).
  A bank must follow it; the SE-Prozess is how software
  development complies in daily work.
- **EZB/ECB is the Central Bank supervisor, not a second law
  book.** The European Central Bank supervises large euro-area
  banks (SSM). In the interview "EZB-Anfragen" and evidence for
  EZB-Pruefungen were mentioned (a, 00:33:55, 01:04:56): the
  supervisor asks, the bank must show control evidence. ECB
  publications such as the cloud-outsourcing guide (final
  16 Jul 2025) are **supervisory expectations** — how the ECB
  expects DORA duties to be met — not new law beyond DORA (b).
- **EBA is not ECB.** EBA guidelines (e.g. ICT/security risk
  EBA/GL/2019/04, outsourcing EBA/GL/2019/02) are European
  Banking Authority texts, largely superseded for credit
  institutions by DORA from 2025 (b). They explain background;
  they are never labelled "Central Bank rules" here.
- **ISM + internal Vorgaben** were named by her and never
  explained (a, 00:33:20-00:34:03). No meaning is invented;
  they live inside the rulebook we do not have (§0.3).
- **Honesty:** she gave **no concrete DORA example**; the
  incident-reporting example was Mir's (a). Every article
  mapping below is our research (b), labelled as such.

### 0.2 Five basic control examples, end to end

Each example: rule source -> SE-Auftrag situation -> quantitative
or qualitative -> how automation checks -> human part. Basis:
(a) interview, (b) regulation research, (c) our assumption.

| # | Example | Rule source | Situation | Type | Automation | Human |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Documents uploaded before closure | (a) documents + closure; (b) DORA Art. 8-9 | SE-Auftrag closed, Sicherheitsdokumentation missing | Quantitative 4x/yr | Export check: required document list vs uploaded, due timing from YAML -> Auffaelligkeit | Bearbeiter uploads; Kontrolleinheit verifies fresh data |
| 2 | Order closed within 3 months | (a) 00:29:41-00:30:32 | Order open 7 months, no closure | Quantitative 4x/yr | Age rule: created + 3 calendar months < as-of -> finding; exactly 3 months is due, not overdue | Reminder, reply, escalation; never blind-close |
| 3 | Four-eyes: approver is not the builder | (b) DORA Art. 9 segregation of duties | Freigeber = Bearbeiter on the same order | Quantitative | Field comparison in export -> finding | Verantwortlicher re-approves properly |
| 4 | Security document matches template, not empty paper | (a) qualitative 2x/yr, "Mensch reinschauen"; template sections (c) | Sicherheitskonzept uploaded but Ziel/Sicherheit/Freigabe sections missing, TBD placeholders | Qualitative 2x/yr | Open real PDF/Word, deterministic signals + AI/DekaGPT flag with evidence quote; never auto-pass | Kontrolleinheit reads and decides accept/return |
| 5 | Evidence fresh + ICT provider registered | (b) DORA Art. 11-12, 24-25, 28; ECB cloud guide expectation | Critical application, last backup/security test 18 months ago; cloud provider not in register of information | Quantitative | Freshness + register-presence check per application -> finding | Owner provides test evidence / register entry; exit strategy stays human (catalogue only) |

Examples 1, 2, 4 are her controls (a). Examples 3 and 5 are
regulation-derived and export-checkable (b) — implemented, but
never presented as examples she gave. Full catalogue:
`controls-catalogue.yaml` (13 controls, basis labelled),
mapping in `dora-ecb-controls.md`.

**Automating both kinds in one loop:** quantitative checks are
fully deterministic Python rules over the export/API data — same
input, same findings, auditor can re-perform. Qualitative checks
open the real document and use deterministic signals plus an
AI/DekaGPT pre-check that only flags (confidence + evidence
quote, `human_review_required` always). Both write findings into
the **same findings store and state machine** (§7), so reminder,
reply, re-check, human decision and evidence work identically
for both. The difference is only who may decide: a quantitative
finding can be verified by fresh data; a qualitative finding can
only be decided by a human who looked.

### 0.3 The 88-page SE-Prozess: we do not have it — how matching works

Plainly: **we do not have the 88-page rulebook and no Octane
access** (`se-prozess-and-octane.md`). She described it; she
refused the real control list/data for Datenschutz/Compliance/
Sicherheit (a, 00:54:39). So matching is designed, not claimed:

1. **Extract obligations.** With the rulebook in hand (pilot,
   Phase 5), each obligation becomes one catalogue entry:
   rulebook section + version, DORA/EZB/ISM/internal source,
   evidence required, quantitative or qualitative, automatable /
   flag-only / human-only, owner role, frequency.
2. **Encode what is checkable.** Quantitative obligations become
   YAML rules (thresholds, document lists); qualitative ones
   become template section checklists. Anything needing
   judgement stays human-only in the catalogue — visible, not
   silently dropped.
3. **Findings cite the rule.** Every Auffaelligkeit records
   control id + `rulebook_version` (+ section once known), so a
   Bearbeiter sees *which rule* and an auditor can re-perform
   the wave under that version.
4. **Rulebook updates 2x/year (a):** diff old vs new catalogue,
   review YAML changes like code, re-run, keep old waves under
   their recorded version. A rule change never rewrites history.
5. **Until then:** synthetic template only (sections
   Ziel/Architektur/Sicherheit/Test/Freigabe (c)), assumptions
   listed in §11, questions to the team before any pilot.

Worked matching example — **fictional clauses, labelled as such**
(not quotes from the real rulebook):

| Fictional clause | Catalogue control | Check | Finding cites |
| --- | --- | --- | --- |
| "§4.2 Every change uploads architecture + security documents before closure" (fictional) | CTRL-DOCS-COMPLETE, quantitative | Export: documents present + due | Rulebook vX §4.2, DORA Art. 8-9 |
| "§5.1 Orders close within 3 months or are escalated" (fictional; 3 months itself is (a)) | CTRL-AGE-3M, quantitative | Age rule on created date | Rulebook vX §5.1 |
| "§6.3 Security concept follows template T-SICH, approval section mandatory" (fictional) | CTRL-QUAL-TEMPLATE, qualitative flag-only | Open file, section/placeholder signals, human decides | Rulebook vX §6.3, template T-SICH |

### 0.4 Tools she mentioned — structure built around them first

Her tools first (a, full inventory `tools.md`); our proposals
(Jira, AI adapter shape) are secondary and labelled (c).
Generic icons in the diagram mark the tool per step; no vendor
logos are used.

| Tool (icon) | Step | How the check/work happens | Status |
| --- | --- | --- | --- |
| Octane (database) | 1, 6 | SE-Auftrag lives there; export list today, Schnittstelle/API planned (a); re-check by number/status | In use; API planned |
| Python script (check) | 2-3 | Their script scans reports by coded rules, Excel out (a); this project models that pattern, extended | In use (theirs); lab model here |
| Excel (list) | 4 | Controls/Auffaelligkeiten list, checklists, script output, Auswertungen (a); findings Excel/JSON here | In use |
| SharePoint board -> Outlook -> TIM (bell) | 5 | Board licences end, Q1 manual Outlook emails, then TIM upload + automatic 14-day reminders (a) | Ending -> interim -> planned |
| Email (envelope) | 5-6 | Reminder after 2 weeks, reply tracked, reply never trusted without fresh data (a) | Manual today; drafts here, human sends |
| Documents PDF/Word (document) | 7 | Qualitative: open the file, template match, empty paper (a) | In use; flag-only triage here |
| DekaGPT (document/AI) | 7 | Internal AI mentioned for programming (a); document-triage use is our proposal (c), mock here | In use internal; triage unconfirmed |
| Human Kontrolleinheit (person) | 8 | Decides accept/return, talks to Bearbeiter (a) | Always human |
| Teams + Planner | Team organisation, weekly, who works on what (a) | Not a control-system component; findings may be linked in production (c) | In use |
| Claude/"Coda" project [unklar] | Separate large project, transcript unclear (a) | None — listed so it is not confused with this role | Separate, unclear |
| Jira | Not mentioned by her | Alternative workflow only if team chooses (c) | Proposal only |

**Kiro and Copilot are build tools, not system components.**
This project can be built *with* the Kiro agent (`.kiro/` specs)
and reviewed with GitHub Copilot; neither runs inside the
compliance system, neither appears as a diagram box, and the
bank system design above needs neither. Development routes are
documented only in README/`testing.md`.

### 0.5 Octane API — how data would come

She said a Schnittstelle/API to Octane is planned to get the
data (a, 00:42:29-00:42:46); today the route is an export list.
Public Octane facts (b, official OpenText help, accessed
2026-12-11/12; detail in `se-prozess-and-octane.md`): REST/JSON
API, workspace-scoped; resources include work_items, features,
stories, defects, tasks, requirements, tests, attachments,
comments; metadata API reveals fields/phases/user-defined
fields; paging via `limit`/`offset`/`total_count`
(https://admhelp.microfocus.com/octane/en/25.1-25.3/Online/Content/API/Paging.htm);
API access keys are admin-created with roles/workspaces, OAuth
2.0 federated access documented from 24.3.

Adapter design (c), so export today and API later share one
ingest and identical findings:

1. **Authenticate** with a read-only service account / API key
   from the bank secret store (never in repo); least privilege,
   one workspace.
2. **Discover** via metadata API which entity type an
   SE-Auftrag is and which fields carry status, Bearbeiter,
   Verantwortlicher, created/closed dates, document links.
3. **Pull incrementally:** filter by modified date since last
   run, page with `limit`/`offset` until `total_count` is
   exhausted, sort stable by id; respect server limits with
   backoff on 429/5xx (exact rate limits unverified — confirm).
4. **Documents:** attachment metadata first (name, type,
   uploaded date) for the quantitative check; file content only
   for the qualitative wave, into the bank-internal document
   store, never to external AI.
5. **Normalise** API entities into the same internal model as
   the CSV/Excel export (§4); contract test: same data via
   export and via API mock -> identical findings.
6. **Fallback:** export list stays the supported route until
   the interface, test environment and security approval exist.

DekaBank unknowns to confirm (never guessed): Octane version,
SE-Auftrag entity type and status/phase values, document/
attachment model and storage location, auth method, workspace,
read-only vs write-back, rate limits, test environment.

---

## 1. Problem in one paragraph

Business units (Fachbereiche) build and maintain applications.
Every change needs a software-development order (SE-Auftrag) in
Octane: who is responsible, the required documents uploaded
(architecture, security, test concept, approval), and the order
closed — about **800 SE-Aufträge per month** (a). A control unit
(Kontrolleinheit) checks compliance with the SE-Prozess, an
~88-page rulebook bundling **DORA + EZB + ISM + internal Vorgaben**,
updated twice a year (a). The quantitative check runs 4×/year
(are all documents uploaded? is the order closed within
3 months?), the qualitative check 2×/year (open the documents,
match against templates, human judgement — "da muss einfach ein
Mensch reinschauen") (a). Failures become Auffälligkeiten,
tracked with owners, reminders after two weeks, replies, and
re-check before closing — never blind-close (a). Today this runs
on a SharePoint board whose licences end, a manual Outlook
interim, Excel lists/checklists, and a team Python script that
automates only a few controls; a TIM Flow workflow tool is
promised (a). At 800 orders a month nobody can check by hand, so
the system must itself read, check, remind, track and re-check —
while the human keeps every decision that matters.

## 2. Principles

1. **Human decides.** Qualitative judgement, closing a finding,
   sending a reminder, accepting risk, talking to a Bearbeiter:
   human. Automation pre-checks and flags (a, c).
2. **Quantitative is deterministic.** Same input + same rules =
   same findings, every quarter, re-performable by an auditor.
   No AI in the quantitative path.
3. **AI is flag-only.** Qualitative pre-check may mark empty /
   missing-section / placeholder documents with evidence quote
   and confidence. It never auto-passes, auto-closes or sends.
4. **Never blind-close.** A reply saying "done" is not proof.
   Closure needs two keys: human accept **and** fresh Octane
   data verifying the fix (a).
5. **Evidence/auditability.** Every run records input hash,
   rules/rulebook version, tool version, counts, decisions.
   EZB and Jahresabschluss audits consume this evidence (a).
6. **Data stays in the bank.** Bank documents never go to an
   external AI. Internal/approved model only (DekaGPT was
   mentioned (a); API/upload/retention unknown — confirm).
7. **Synthetic demo only.** This repo is a fictional lab project:
   invented company, seeded synthetic data, no real bank data,
   no production use, no access to Octane/TIM/DekaGPT claimed.
8. **Fail loudly, never silently.** Bad export, duplicate IDs,
   unknown status, missing date, unreadable document → loud
   error or data-quality/human-review finding, never a silent
   pass.
9. **Rules are data, reviewed like code.** Thresholds, document
   lists, templates and timers live in versioned YAML, changed
   through review — because the rulebook itself changes twice
   a year (a).

## 3. Actors and roles

| Actor | Role in the loop | System touchpoints |
| --- | --- | --- |
| Fachbereich Bearbeiter | Builds/maintains the application, creates the SE-Auftrag, uploads documents, closes it, replies to findings | Octane; receives reminder; replies |
| Verantwortlicher / Freigeber | Accountable for the change; approves (four-eyes: ≠ Bearbeiter, (b/c)) | Octane approval; escalation target |
| Kontrolleinheit | Owns the controls: runs waves, reviews flags, decides accept/return, chases, escalates | This system; TIM board; evidence pack |
| Process Owner | Owns the SE-Prozess rulebook and its twice-yearly update; sign-off for evidence (a) | Rulebook version; pilot/UAT sign-off |
| EZB / Jahresabschlussprüfer | Evidence consumer: re-performs a wave from the evidence pack (a) | Read-only evidence pack |
| Werkstudent operator | Runs the wave, prepares Excel/Auswertungen, drafts reminders, keeps lists structured (a) | CLI; findings Excel; reminder drafts |

No actor is replaced by the system. The system removes hunting,
counting, reminding and re-checking by hand — not judgement.

## 4. Domain model

```text
Application 1───n SE-Auftrag 1───n Document/Evidence
                       │                │
Control ───────────────┤                │
                       ▼                ▼
                 Finding (Auffälligkeit) ──n Reminder/Reply
                       │
                       ▼
                   Decision ──► EvidencePack (per wave/run)
```

| Entity | Key fields | Notes |
| --- | --- | --- |
| **Application** | id, name, criticality, owner, ICT provider(s) | Criticality/provider drive evidence-freshness and register checks (b/c) |
| **SE-Auftrag** | id (stable, from Octane), application id, title/change type, Bearbeiter, Verantwortlicher/Freigeber, status (open/closed/cancelled/unknown), created, due (created + 3 months (a)), closed_at | Unknown status = data-quality finding, never guessed open |
| **Document/Evidence** | SE-Auftrag id, type (Architektur/Sicherheit/Testkonzept/Freigabe/…), present?, uploaded_at, file ref, rulebook/template version, sections found, placeholder flags | Presence is quantitative; content signals are qualitative flag-only |
| **Control** | id, name, type (quantitative/qualitative), frequency (4×/2× per year (a)), source basis (interview / DORA article / ECB-EBA / internal — labelled), automatable (automate / triage-flag / human-only), owner role, rulebook version | Catalogue: `controls-catalogue.yaml`, `dora-ecb-controls.md` |
| **Finding / Auffälligkeit** | stable id (`AFF-<SE-Auftrag>-<control>`), control id, SE-Auftrag, application, Bearbeiter, Verantwortlicher, expected vs actual, severity, state (see §7), first_seen, last_seen, loop count, rulebook version | Stable id = idempotency key across waves and workflow uploads |
| **Reminder/Reply** | finding id, draft text, approved_by, sent_at, message-id, reply_at, reply summary | Outbox pattern: system records, human sends (or approves an approved rule) |
| **Decision** | finding id, decider (named human), accept/return, reason, decided_at, verified_against (fresh export hash) | Two-key closure: decision + verification |
| **EvidencePack** | run id, wave, input hash, rules file + version, rulebook version, tool version, as-of date, counts, findings, decisions, AI audit log (model/version/prompt/result) | Read-only, retention per bank policy (confirm) |

IDs are stable and content-derived where possible so re-running a
wave, re-uploading findings, or re-checking replies never creates
duplicates.

## 5. Control catalogue design

### 5.1 Quantitative rules (deterministic, 4×/year (a))

| Rule | Check | Basis | Status |
| --- | --- | --- | --- |
| Age | Open longer than 3 calendar months → Auffälligkeit; exactly 3 months is due that day, not overdue | (a) 00:29:41–00:30:32 | done |
| Document completeness | Required documents missing **and due** (at closure or after `document_due_months`, default 3 (c)); closed-with-missing still flags | (a) documents + closure; due timing (c) | done |
| Four-eyes | Freigeber = Bearbeiter → finding | (b) DORA Art. 9 / segregation of duties | done |
| Evidence freshness | Critical application: security-test / backup-test evidence missing or older than configured months (default 12 (c)) → one finding per application | (b) DORA Art. 11–12, 24–25 | done |
| ICT third-party register | Provider named, register entry not confirmed → one finding per application/provider | (b) DORA Art. 28, ECB cloud guide | done |
| Data quality | Duplicate IDs fail loudly; missing date / unknown status → data-quality finding | (c) senior-review hardening | done |

### 5.2 Qualitative template checks (2×/year, flag-only (a))

Open the real document file (pdf/docx/xlsx/txt/md; macros never
executed) and flag: empty/near-empty, missing required sections
(Ziel/Architektur/Sicherheit/Test/Freigabe (c) — exact template
to confirm), placeholders (TBD/TODO/…), missing approval
section. Scanned/encrypted/corrupt/oversized → human-review
flag, never a pass. Clean document → no flag **and no pass**;
the human decision remains required. AI/DekaGPT pre-check sits
behind the same flag-only contract: confidence + evidence quote,
`human_review_required` always true. Status: deterministic
triage + document opening done; AI provider is a mock today,
real internal model planned (Phase 7).

### 5.3 DORA/EZB mapping and rulebook versioning

Interview evidence is only: controls follow DORA + EZB + ISM +
internal Vorgaben, bundled as the SE-Prozess, updated twice a
year, ISO belongs to a separate KI project (a). ISM was never
explained — no meaning is invented. Article-level mapping
(DORA Art. 5–16 ICT risk, 17–23 incidents, 24–27 testing,
28–44 third-party; ECB cloud guide as supervisory expectation;
EBA ≠ ECB) is research (b), in `dora-ecb-controls.md` +
`controls-catalogue.yaml` (13 controls, basis labelled
interview/regulation/team-to-confirm).

Rulebook versioning: every finding and evidence pack records
`rulebook_version` (YAML `qualitative.rulebook_version`) and the
rules-file version. When the SE-Prozess updates (2×/year (a)),
rules change through reviewed YAML diffs; old waves stay
re-performable under their recorded version. A rule change
never rewrites history.

## 6. System architecture from scratch

Diagram: [`design-architecture.svg`](design-architecture.svg)
(PNG copy `design-architecture.png`, generator
`tools/make_design_diagram.py`). Solid = in code today,
dashed = planned adapter. Compliance flow only; the legacy
workbook module is not in the picture (§12). Separate chart
of how the tools communicate and how a finding is caught,
plus new name suggestions pending owner choice (old slug
"excel-control-automation" sounds like a formula tool):
[`tools-communication.md`](tools-communication.md).

| Component | Responsibility | Status |
| --- | --- | --- |
| Octane export ingest | CSV/Excel export list (today); DE/EN header mapping, date/status normalisation, validation, dedup, size/zip guards | done (`se_auftraege.py`) |
| Octane API adapter | Pull instead of export when the team's Schnittstelle exists (a: future); same internal model, mock contract tests, secrets only via team store | planned (Phase 6) |
| Rules engine | Deterministic quantitative checks from `se-rules.yaml`; findings with stable IDs, severity, owner, due date | done |
| Document reader + triage | Opens real files, deterministic template signals, flag-only | done (`documents.py`) |
| AI/DekaGPT triage adapter | Provider interface; mock today; real internal model only with sign-off; confidence + evidence, prompt-injection guard, deterministic fallback | partial (`ai_triage.py` mock) |
| Findings store + state machine | Finding lifecycle, guards, loop counter, timers, escalation, idempotent ingest | done in-memory + simulation (`workflow.py`); persistent store planned |
| TIM Flow workflow adapter | One task per Auffälligkeit, open/closed, 14-day reminders (a direction); generic export + column mapping first, no guessed format | planned (Phase 3) |
| Jira adapter | Alternative only if the team chooses it; **not mentioned by her** (c) | proposal only |
| Email outbox + reply tracking | Draft → human approve → sent record (message-id) → reply record → re-check queue; system never sends by itself | done as records/drafts; sending integration planned |
| Re-check verify | Fresh export/API data; verified only if closed + documents complete; qualitative never verified by export | done |
| Evidence pack | Input hash, rules/rulebook/tool versions, counts, findings, decisions, AI audit log; read-only storage | partial (hash + simulation pack); storage planned |
| Reporting / dashboard | Findings Excel/JSON, summary, document matrix, ageing, wave diff (new/still-open/verified) | done Excel/JSON; dashboard planned |
| Audit log | Append-only record of runs, rule versions, decisions, AI calls | partial (run metadata); planned as store |
| Scheduler / queue | Quarterly wave + daily board routine triggers; queue between ingest/check/notify; retry with backoff, dead-letter/manual queue | planned (Phase 4) |
| RBAC / retention / deployment | Least-privilege access (Bearbeiter names are personal data), retention rules, deployment **inside the bank** boundary; no external AI, no secrets in repo | design only (Phase 4/5) |

Failure modes are designed, not discovered: bad export → exit 2,
no partial upload; duplicate IDs → loud failure; unknown status
→ data-quality finding; unreadable document → human-review flag;
AI unavailable → deterministic triage still runs; workflow tool
down → findings export waits in outbox, IDs stay stable;
reminder spam → grouping by Bearbeiter, cap, human approval.

## 7. Data-flow loop and state machine

The 100-Auftrag story (full version: `data-flow.md`, simulation
in `workflow.py`, seed 20261212):

1. **Ingest** 100 SE-Aufträge, validate, dedup into the register.
2. **Quantitative check:** documents uploaded? too old?
   four-eyes? → 73 pass, 27 become Auffälligkeiten.
3. **Finding → task + email draft** (TIM planned); human approves
   sending; sent timestamp + message-id recorded.
4. **Reply tracking:** reply recorded; no reply in 14 days (a) →
   reminder; again no reply → escalation to a human owner.
5. **Re-check fresh data:** a "done" reply is never trusted.
   Uploaded now → qualitative; still missing → loop back,
   loop counter +1. (Simulation: 18 fixed first round, 4 more
   second, 5 never replied → escalated.)
6. **Qualitative check:** open the real file, match against the
   rulebook template, AI flags only. (73 + 22 = 95 documents.)
7. **Human decides:** accept, or return with reason → back into
   the loop at step 3.
8. **Close + evidence:** only human accept **and** verified
   re-check. Simulation end state: 88 closed verified,
   12 escalated, total 100 — every wave sums to 100.

States: `NEU → QUANT_OK | DOKUMENT_FEHLT → ERINNERT →
ANTWORT_ERHALTEN → ERNEUT_PRUEFEN → QUALITATIV_PRUEFUNG →
MENSCH_ENTSCHEIDET → ABGESCHLOSSEN`, with `ESKALIERT` reachable
on reminder/loop limit. Guards enforced in code: no qualitative
before quantitative pass without a recorded override; no
reminder without a human-approved sent record; no close without
named human accept + verified re-check. Timers: 14-day reminder
cycle (a), configurable loop/reminder limits (c), escalation
instead of endless nagging.

## 8. Phases plan 0–7

Status is honest against current code: **reuse** = keep as is,
**rebuild** = replace behind the same contract, **discard** =
remove from the main design.

| Phase | Theme | Status vs code |
| --- | --- | --- |
| 0 | Design & domain model (this document) | done — reuse |
| 1 | Quantitative controls + synthetic data story | done — reuse |
| 2 | Qualitative flag-only triage, real files | done — reuse |
| 3 | Workflow sync: TIM primary, Jira proposal | planned — build adapter; state machine/outbox reuse |
| 4 | Production hardening: scheduler, store, RBAC, retention | partial — rebuild in-memory store as persistent |
| 5 | Pilot / UAT + audit evidence pack | planned |
| 6 | Octane API adapter | planned — design only until interface docs exist |
| 7 | AI triage pilot, internal model only | partial — mock reuse; real provider behind interface |

### Phase 0 — Design & domain model
- **Goal:** one design everyone can argue about before more code.
- **Deliverables:** this document, diagram, domain model,
  control catalogue, open-questions list.
- **Entry:** transcript audit read. **Exit:** a reviewer can
  trace one SE-Auftrag from Octane to verified closure and name
  every assumption.
- **Tests:** diagram boxes checked against code inventory;
  assumptions listed once (§11).
- **Risks:** designing for imagined formats. **Not claimed:**
  any real Octane/TIM/DekaGPT configuration.

### Phase 1 — Quantitative controls + synthetic data
- **Goal:** repeatable quarterly wave on data that behaves like
  a backlog (~800/month story, seasonality, closure tail,
  upload lag), not planted blocks.
- **Deliverables:** ingest, rules engine, findings Excel/JSON,
  seeded demo (2,356-row slice, 429 findings), edge-case decoys.
- **Entry:** Phase 0 model. **Exit:** independent generator count
  = tool count; exact 3-month boundary tested; findings rate in
  a plausible band.
- **Tests:** unit, integration, data-validation (see §9).
- **Risks:** synthetic distributions are assumptions.
  **Not claimed:** demo numbers are any real institution's.

### Phase 2 — Qualitative flag-only triage
- **Goal:** human reviewer starts with the suspicious documents.
- **Deliverables:** real-file opening, template signals,
  rulebook version on findings, AI provider interface + mock.
- **Entry:** Phase 1 findings format. **Exit:** empty/placeholder/
  missing-section flag; clean never auto-passes; export alone
  never verifies a qualitative finding.
- **Tests:** triage units, demo documents, guard tests.
- **Risks:** false confidence. **Not claimed:** content judgement;
  template completeness ≠ quality.

### Phase 3 — Workflow sync (TIM primary, Jira proposal)
- **Goal:** findings live where follow-up happens; reminder loop
  closes without auto-sending. Sequence follows her timeline
  (a): SharePoint board ends -> Q1 manual Outlook interim ->
  TIM upload with automatic reminders. Findings fields mirror
  the board so each step is a mapping, not a redesign; Jira
  stays proposal-only (c).
- **Deliverables:** generic workflow export + column mapping,
  stable IDs, reminder drafts grouped by Bearbeiter, status
  import into re-check (two-key closure).
- **Entry:** team confirms TIM import contract (synthetic sample
  is enough). **Exit:** round-trip export → simulated status →
  verify closes only verified; re-upload creates no duplicates.
- **Tests:** golden-file export, idempotency, reminder timing.
- **Risks:** guessed format, reminder spam. **Not claimed:**
  TIM access/API; Jira only if the team chooses it.

### Phase 4 — Production hardening
- **Goal:** quarterly wave runs unattended, repeatably, provably
  at ~800/month (~9,600/year — small data; governance is the
  hard part).
- **Deliverables:** scheduler/queue, persistent findings store
  with first_seen/last_seen wave diff, run metadata + audit log,
  RBAC, retention, backup/restore drill.
- **Entry:** Phase 3 contract known. **Exit:** two consecutive
  waves, stable IDs, diff report; bad export fails loudly with
  no partial upload.
- **Tests:** performance 800/9,600/50,000 rows, idempotency,
  failure modes. **Not claimed:** production system today.

### Phase 5 — Pilot / UAT + audit evidence
- **Goal:** a human checker trusts the output in a real wave;
  an auditor can re-perform it.
- **Deliverables:** pilot on one application/quarter with
  parallel manual sample, UAT script, read-only evidence pack,
  Process Owner sign-off recorded outside the tool.
- **Entry:** Phase 4 metadata; pilot scope agreed. **Exit:**
  sample re-performance matches; false-flag log reviewed;
  evidence pack accepted for one wave.
- **Risks:** easy-scope pilot over-generalised. **Not claimed:**
  audit opinion.

### Phase 6 — Octane API adapter
- **Goal:** replace manual export with the team's Schnittstelle
  (a: planned) without changing rules or findings.
- **Deliverables:** adapter interface, synthetic mock, contract
  tests; pulled dataset = same dataset as CSV → identical
  findings.
- **Entry:** interface documentation + test environment from the
  team. Until then design only. **Not claimed:** Octane access
  or API knowledge.

### Phase 7 — AI triage pilot (internal model only)
- **Goal:** measure whether AI flagging helps human reviewers.
- **Deliverables:** labelled synthetic evaluation set,
  precision/recall report, prompt-injection tests, internal
  provider behind the existing interface, AI audit log.
- **Entry:** data-protection sign-off, approved internal model
  (DekaGPT-class), deterministic fallback tested with AI off.
  **Exit:** flagging quality reported; reviewers confirm flags
  help; no auto-pass/auto-close at any exit criterion.
- **Risks:** document prompt injection, external-AI leakage.
  **Not claimed:** DekaGPT API/upload/retention — all to confirm.

**Reuse / rebuild / discard:** reuse ingest, rules engine,
document triage, AI interface + mock, workflow state machine,
synthetic data story, tests. Rebuild: in-memory findings store →
persistent store (Phase 4); export ingest → API adapter behind
the same model (Phase 6). Discard from the main design: workbook
formula checking (§12) and any Jira-first framing — TIM is the
interview-evidenced path.

## 9. Testing strategy

- **Unit:** age boundary (exactly 3 months), document due date,
  four-eyes, freshness, register, state-machine guards, loop
  counter, escalation, idempotency, formula-injection and
  size/zip/path guards. Current suite: **106 tests passing**,
  ruff clean; demo counts 429 quantitative / 434 with document
  files / 443 with qualitative + AI mock, exit 1.
- **Integration:** CSV/Excel ingest (DE/EN headers, cp1252,
  quoted newlines), CLI exit codes 0/1/2, re-check verify,
  workflow-demo simulation arithmetic (every wave sums to 100).
- **Contract (planned):** Octane/TIM/Jira adapters against
  synthetic mocks and golden files; same data via CSV and via
  adapter → identical findings; duplicate upload → one task.
- **Synthetic data story:** one fictional company, seeded
  generative model (~800/month, Christmas/summer dips,
  quarter-end spikes, lognormal closure, upload lag, overload
  correlation); findings emerge, independent generator count =
  tool count; clean cases and near-miss decoys included.
- **AI evaluation:** labelled synthetic documents (flag/no-flag),
  precision/recall of *flagging* tuned for recall (miss nothing,
  human reviews flags), prompt-injection documents, AI-off
  fallback test.
- **UAT:** Kontrolleinheit runs a wave on synthetic-then-pilot
  data, parallel manual sample, false-flag log, sign-off.
- **Audit re-performance:** evidence pack alone (input hash,
  rules/rulebook/tool versions, counts, decisions) reproduces
  the wave; checked in Phase 5.

Development routes (owner's build tools — **not** components of
the system above, see §0.4): Muse here, GitHub Copilot
in VS Code (review prompts in `testing.md`), Kiro agent with
`.kiro/` steering + specs. The project is built *with* Kiro;
Kiro does not run *in* the compliance system. "IQ" was mentioned by the owner;
exact name still to confirm — not documented further.

## 10. Production plan

- **Pilot scope:** one application or one quarterly wave,
  parallel manual check on a sample, human approves every
  reminder and every closure. No big-bang rollout.
- **Rollout waves:** quantitative wave quarterly (4×/year (a)),
  qualitative wave twice a year (a), daily board routine for
  replies (1–2 or ~50 a day (a)) between waves; quiet periods
  used to automate the next controls (a).
- **Metrics:** missing-document rate, ageing buckets (0–1 / 1–3 /
  3–6 / 6–12 / >12 months), reply time, reminder count per
  finding, loop count, escalation rate, false-flag rate
  (qualitative/AI), verified-closure rate, wave diff
  (new/still-open/verified). Metrics describe the process,
  never rank individual Bearbeiter publicly.
- **Governance:** rules YAML reviewed like code; rulebook
  version recorded per wave; control catalogue reviewed with
  the Process Owner when the SE-Prozess updates (2×/year (a));
  AI prompt/model changes versioned in the audit log; access
  reviews for the findings store (personal data).
- **Deployment:** inside the bank boundary, scheduled job or
  container, input drop with checksum, alert on exit 2 vs 1,
  backup + restore drill. This repo stays a synthetic lab model
  of that shape — it is not the production system.

## 11. Open questions for the team

1. Octane: exact status names, export columns, document list per
   change type, API/Schnittstelle documentation and access?
2. Documents: due at creation, at closure, or after N months?
   Exact required list beyond Architektur/Sicherheit/Testkonzept?
3. Qualitative templates: exact sections per document type?
   Sampling or full population at 2×/year?
4. TIM Flow: process/form, import route (file/API), mandatory
   fields, reminder/escalation rules, retention?
5. ISM: what does it stand for here, and how do DORA/EZB/ISM
   clauses map to SE-Prozess sections? (Never guessed here.)
6. SE-Prozess: current rulebook version identifier to record?
7. DekaGPT: API or chat UI, document upload allowed, data
   classification, retention/logging, approved triage use?
8. Email: approved sender/mailbox and reminder template? Who may
   approve an automatic-reminder rule?
9. Evidence: retention period and storage for evidence packs;
   what EZB/Jahresabschluss audits actually request?
10. Jira: wanted at all if TIM lands? (Proposal only.)
11. Reminder/loop limits before escalation, and escalation owner
    per Fachbereich?
12. Personal data: lawful basis/retention for Bearbeiter names in
    findings, board and evidence pack?

## 12. Legacy workbook module

The workbook formula checker (`control-check workbook.xlsx
rules.yaml`: totals, error values, ranges, approvals, pasted
values, completeness) came from the job-posting Excel/IDV
context, before the interview. She never asked for formula
checking; Excel in her account is control lists, checklists and
script output (a). It therefore stays in the repo as a clearly
labelled secondary/legacy module with its own tests, is **not**
in the scratch architecture diagram, and is not part of the
compliance design above. Removing it entirely is a possible
future cleanup; keeping it labelled is honest about the
project's history and costs nothing in the main flow.

## 13. What this design does not claim

No real bank data, no production use, no Octane/TIM/Jira/DekaGPT
access or configuration, no real control list, no ISM meaning,
no concrete DORA example from the interview, no auto-pass,
auto-close or auto-send, and no claim that template completeness
equals document quality. Demo numbers are synthetic and seeded;
the 800/month, 3-month, 4×/2×-per-year and 14-day figures are
hers (a), the distributions around them are ours (c).
