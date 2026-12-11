# TIM Flow integration — design (planned, not built)

> Naming note: the interview transcript rendered the tool as
> "TEM"; the user corrected this on 11 Dec 2026 — it is **TIM**,
> i.e. TIM Flow by TIM Solutions. This document uses TIM throughout.
>
> **Status: design only.** This code does not integrate with TIM
> Flow today. The adapter below is a generic findings export until
> the owning team confirms its actual TIM process and import route.

Four kinds of statement are kept apart on purpose:
(a) what was said in the interview, (b) what TIM Flow publicly
offers, (c) our proposed adapter design, (d) open questions.

## (a) What was said in the interview

From the interview recording/transcript (11 Dec 2026), in substance:

- Auffälligkeiten (findings) are to be uploaded into the workflow
  tool; the team then sees which are open and which are closed.
- Reminders should go out automatically every two weeks when a
  Bearbeiter does not reply; today reminders are manual.
- The previous board ran on SharePoint, whose licences are ending;
  manual Outlook mail is the interim fallback for Q1.
- Before closing a finding, the team re-checks the SE-Auftrag
  number/status — nothing is closed blindly.
- Scale: roughly 800 SE-Aufträge per month; quantitative controls
  quarterly, qualitative controls twice a year.

No TIM process name, form, field list or API was described, and no
real data or control list was shared. Nothing in (c) may pretend
otherwise.

## (b) What TIM Flow publicly offers

Vendor pages accessed 2026-12-11:

- TIM Solutions, founded 2007; "TIM Flow in 500 companies, 400
  different process topics, 74 countries" (vendor's own figures):
  https://www.tim-solutions.de/en/karriere
- Process automation: digital workflows, intelligent forms with
  dynamic access controls, automatic task distribution, external
  participants via web forms/email/temporary access, substitution
  management, milestones/critical paths/automatic escalations:
  https://www.tim-solutions.de/en/automate
- Feature comparison: BPMN 2.0 graphical workflow designer (or
  process-model import), 100+ workflow events including
  assignments, decisions, **escalations/reminders** and system
  integration; **automatic assignment, deadlines, escalation
  rules**; no-code drag-and-drop forms with dynamic access rights,
  visibility and mandatory fields; automatic (dynamic) task
  assignment to users/groups/delegates; absence/substitution rules;
  connectors including Microsoft SharePoint, SAP/ERP,
  Active Directory/LDAP, **REST APIs / web services**, and
  **file storage / import / export**; role-based visibility,
  automatic notifications on status change, audit log/traceability,
  KPI dashboards; deployment as TIM Cloud, Private Cloud or
  Self-Hosted (on-premise):
  https://www.tim-solutions.de/en/preise

These are vendor marketing/feature statements about the product in
general. They do **not** prove which modules, deployment model or
interfaces any specific customer team has licensed or configured.

## (c) Proposed adapter design (our side)

Goal: findings become TIM Flow tasks without our tool pretending
to be the workflow system, and closure stays evidence-based.

```
control-check findings (Excel/JSON, stable IDs)
        │
        ▼
TIM export adapter (planned)
  - mapping config: finding columns -> TIM form fields
  - one task per Auffälligkeit, idempotency key = finding ID
  - Bearbeiter = assignee, Verantwortlicher = escalation role
  - due date + 14-day reminder/escalation rule in TIM Flow
        │
        ▼
TIM Flow process (team-configured, BPMN + form)
  - Bearbeiter replies / uploads documents in the form
  - status open -> replied -> (team) closed in TIM
        │
        ▼
Status export back -> control-check --previous verify
  - verified only if fresh SE export shows closed + documents
    complete; TIM "closed" alone never verifies a finding
```

Design choices and why:

1. **Start with file import/export, not API.** Public TIM Flow
   material lists both REST APIs and file import/export; which one
   the team may use is unknown. A generic CSV/Excel export with a
   column-mapping config works for a pilot and survives either
   answer; an API client is Phase 3b only after documentation and
   a test tenant exist.
2. **One task per finding, stable ID.** `AFF-<SE-Auftrag>-AGE/DOCS`
   is the idempotency key: re-uploading a quarterly file updates
   instead of duplicating. Grouping by Bearbeiter is a view/filter,
   not a merged task, so each finding closes on its own evidence.
3. **Deadlines/reminders live in TIM Flow.** That is what the
   product publicly does (deadlines, escalations/reminders,
   notifications, substitution). Our tool supplies due date and
   first_seen; it does not send mail itself. Human approval stays
   on the process design and escalation text, not on every reminder.
4. **Roles mirror the board.** Bearbeiter works the task,
   Verantwortlicher is escalation/visibility role, control team
   owns the process and the verify step. Role-based visibility is a
   public TIM Flow feature; exact role names are the team's.
5. **Closure is two-key.** TIM status says the conversation ended;
   `verify_findings` against a fresh SE-Auftrag export says the
   order is closed and documents are complete. Both must agree
   before a finding counts as verified in evidence.
6. **Qualitative findings are human tasks.** Triage flags become
   review tasks with the flag reasons in the form; no TIM
   automation or AI step auto-passes a document in this design.

Planned code (Phase 3): `tim-export.csv` writer + mapping YAML,
status-import reader feeding verify mode, golden-file and
round-trip tests, duplicate-upload idempotency test. No TIM
credentials in this repo, ever; any future API access uses the
team's secret store.

## (d) Open questions for the team

- Exact TIM process/form at the bank: name, fields, mandatory
  fields, who configures the workflow (team, central IT, vendor)?
- Import route available to this team: file import, REST API,
  email/web-form start, or manual entry? Test tenant available?
- Deployment model in use (Cloud / Private Cloud / Self-Hosted)
  and resulting data-protection constraints for Bearbeiter names?
- Reminder/escalation rules they want: 14 days to whom, escalation
  after how many cycles, substitution during absence?
- Status model mapping: their open/replied/closed states vs. our
  open/verified; who may close in TIM, who verifies evidence?
- Retention: how long findings, replies and personal data stay in
  TIM Flow and in our evidence pack?
- Document due-date rule confirmation (see `architecture.md`
  assumptions) — it changes finding volume more than any adapter.

Until these are answered, the honest status is: quantitative and
qualitative logic built and tested on synthetic data; TIM Flow
integration designed against public product capabilities and the
interview description; no claim of a working TIM connection.
