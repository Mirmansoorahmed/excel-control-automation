# End-to-end automation: rules + AI + workflow (TIM / Jira)

User direction 11 Dec 2026: not only a Python script — use AI as
much as sensibly possible, end-to-end automation, Jira can be used
too. Honesty split: **interview evidence** is TIM Flow + existing
Python script + DekaGPT mentioned, and she was *sceptical* about
automating qualitative judgement ("da muss einfach ein Mensch
reinschauen", 00:25:19). **AI layer and Jira are our proposal**,
framed as vorprüfen/markieren (pre-check/flag) only.

Full step-by-step data flow, state machine and 100-Auftrag worked
example: [`data-flow.md`](data-flow.md) (state machine + simulation
in `src/excel_controls/workflow.py`).

## Target architecture (production shape)

```
Octane export / API (planned)
  -> Scheduler / event trigger
  -> Ingest + normalise (deterministic)
  -> Deterministic rules engine (quantitative: age, documents,
     four-eyes, evidence freshness, third-party register)
  -> AI triage layer (qualitative pre-check, flag-only)
  -> Findings store (stable IDs, dedup across quarters)
  -> Workflow sync: TIM Flow (interview) OR Jira (proposal)
       one task/issue per Auffälligkeit, assignee=Bearbeiter,
       deadline + 14-day reminder, escalation
  -> Bearbeiter reply / fix in Octane
  -> Re-check verify (fresh export; never blind-close)
  -> Evidence pack (input hash, rules version, AI audit log)
  -> Human control team decides everything that matters
```

What stays human: qualitative judgement, closing a finding,
sending reminders, accepting risk, talking to Bearbeiter,
deciding which controls to automate.

## AI layer — where it helps, where it must not

Helps (pre-check/draft): section completeness, template deviation,
placeholder/empty detection, document-type classification,
extracting approval/evidence dates, summarising an Auffälligkeit,
drafting reminder/reply text for human approval.

Must not: auto-pass a document, auto-close a finding, judge
whether architecture/security content is *correct*, send email,
change Octane/TIM/Jira state without human-approved workflow rule.

Code today: `src/excel_controls/ai_triage.py` — provider
interface, deterministic mock provider (keyword/section, no
network/keys), result schema with confidence + evidence quote +
`human_review_required=True` enforced in code (constructing a
result with False raises). CLI: `--qualitative extracts.csv
--ai-triage mock`. A real provider plugs in behind the same
interface and must run **inside the bank** (internal/approved
model such as the DekaGPT she mentioned). Bank documents must
never go to an external AI API.

Guardrails for a bank:

- Human decision always; AI flag includes evidence quote/page and
  confidence so verification takes seconds.
- Data protection: documents stay inside bank boundary; external
  AI provider would be an ICT third party under DORA Art. 28–30
  (register, contract, exit) — another reason internal model first.
- Prompt injection: document text is data, never instructions;
  provider prompt must ignore instructions inside documents, and
  tests must include injection-shaped synthetic documents.
- Evaluation: labelled synthetic set (flag / no-flag) measuring
  precision/recall of *flagging* before any pilot; threshold tuned
  for recall (miss nothing) because human reviews flags.
- Fallback: AI unavailable → deterministic triage still runs;
  control wave never depends on AI uptime.
- Audit log: model, version, prompt template version, input hash,
  result, human decision — per flag, for EZB/audit re-performance.

## Workflow layer — TIM Flow vs Jira

TIM Flow is the interview-evidenced path (see
`tim-flow-integration.md`): upload Auffälligkeiten, open/closed,
automatic reminders. That is the primary design.

Jira is our alternative/complement proposal only — she did not
mention Jira for this. Public Atlassian facts (accessed
2026-12-11): Jira Cloud REST API can create/edit issues
(POST /rest/api/3/issue) —
https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/
Automation rules exist with service limits —
https://confluence.atlassian.com/automation/automation-service-limits-993924705.html
Design if Jira were chosen: one issue per Auffälligkeit with
stable external ID label for dedup, assignee Bearbeiter, due date,
automation rule for 14-day reminder/escalation, status webhook or
polling back into re-check verify, closure only after fresh-export
verification (two-key closure, same as TIM design). Running both
TIM and Jira for the same findings would double-book work; pick
one workflow home. Recommendation: TIM first because team already
has commitment; Jira only if TIM import/API proves impossible.

## Phases added

- **Phase 3b Workflow sync (TIM primary, Jira alternative):**
  entry = findings file + mapping agreed; exit = tasks created
  idempotently, reminders fire, status returns, no duplicates on
  re-run. Tests: dedup, reminder timing, two-key closure.
- **Phase 7 AI triage pilot:** entry = labelled synthetic eval set
  + internal model approval + data-protection sign-off; exit =
  precision/recall reported, human reviewers confirm flags are
  useful, fallback tested. No auto-pass at any exit criterion.

## Quantitative story, end to end (worked example)

Qualitative triage is the document-reading half. The quantitative
half is deterministic counting/checking — no AI judgement involved.
With the synthetic demo numbers (seed 20261211, as-of 2026-12-11):

1. **Octane export.** The team exports the SE-Auftrag list from
   Octane (today a file; an API pull is Phase 6, planned). Demo
   slice: **2,356 rows** (open backlog + closures of the last
   30 days, from a simulated ~800/month year). Read-only: the tool
   never writes back to Octane.
2. **Header mapping + normalise.** German or English headers are
   mapped to one internal model (`SE-Auftragsnummer`, `Anwendung`,
   `Bearbeiter`, `Verantwortlicher`, `Erstelldatum`, `Status`,
   documents). Dates/status are normalised; duplicate IDs fail
   loudly; missing dates and unknown status become data-quality
   findings instead of silent skips.
3. **Rules from `se-rules.yaml`.** Thresholds and required
   documents live in YAML, not code: age deadline 3 calendar
   months, documents due at closure or after 3 months (assumption
   to confirm), four-eyes, evidence freshness, third-party register.
4. **Checks run on every row.** Age, document completeness,
   four-eyes (approver = assignee), stale security/backup evidence
   on critical applications, ICT provider without register entry.
   Demo result: **429 Auffälligkeiten** (239 age + 146 documents +
   39 four-eyes + 3 evidence + 2 third-party).
5. **Findings out.** Auffälligkeiten Excel (filter by Bearbeiter,
   due dates, aging buckets, document matrix, summary) + same
   findings as JSON with stable IDs. Exit code 1 = findings exist.
6. **Workflow task (planned).** Each finding becomes one TIM Flow
   task (interview-evidenced) — or a Jira issue if the team chose
   Jira instead (our proposal). Assignee = Bearbeiter, due date set.
7. **Reminder (planned).** Every 14 days without a reply, a reminder
   draft is prepared; a human approves it before anything is sent.
8. **Fix in Octane.** The Bearbeiter uploads the missing document /
   closes the order in Octane — the system of record stays Octane.
9. **Fresh export + re-check.** `--previous findings.json` against
   the new export: a finding becomes `verified` only if the order
   is now closed **and** documents are complete. Otherwise it stays
   open with the reason. Nothing is blind-closed.
10. **Evidence (planned pack).** Input hash, rules version, tool
    version, counts and closure proof stored read-only so an
    auditor can re-perform the wave.

### One fictional SE-Auftrag through the story

`SE-2026-00417`, application "Zahlungsverkehr" (fictional),
Bearbeiter A. Beispiel, created **2026-08-03**, status
*in Bearbeitung*, documents: Architektur + Sicherheit present,
Testkonzept + Freigabe missing.

- **2026-11-03** = creation + 3 calendar months = due date. On that
  day it is due, not yet overdue.
- **2026-12-11** quarterly wave: still open, 4+ months old →
  **age finding**; documents due (older than 3 months) and two
  missing → **documents finding**. Two Auffälligkeiten, stable IDs,
  in the Excel/JSON, assigned to A. Beispiel.
- TIM task created (planned), reminder draft after 14 days without
  reply, human approves sending.
- Bearbeiter uploads Testkonzept + Freigabe and closes the order in
  Octane on 2027-01-09.
- Next export + re-check: closed **and** documents complete →
  both findings `verified`. If only the status were closed but
  Freigabe still missing, they would stay open with that reason.

## How AI is used — and where it must not decide

AI helps where reading/understanding text is needed, always as
pre-check with confidence + evidence quote, human decides:

- qualitative document triage (sections, template deviation,
  placeholder/empty signals) on top of the deterministic checks
- classifying a document's type, extracting approval/evidence dates
- summarising an Auffälligkeit in plain words for the Bearbeiter
- drafting the reminder/reply text for human approval

AI must **not** decide: the quantitative rules stay deterministic
(same input + same rules = same findings, re-performable for audit);
no auto-pass of a document, no auto-close of a finding, no sending,
no judging whether architecture/security content is *correct*.
Before any pilot: labelled synthetic evaluation set, flagging
precision/recall reported, prompt-injection tests, deterministic
fallback when AI is off. Code today is the provider interface +
deterministic mock (`--ai-triage mock`); a real model plugs in
behind the same interface.

## How DekaGPT could be used (proposal — confirm with the team)

She mentioned DekaGPT, the bank's internal GPT. We claim **no**
knowledge of its API, configuration, or data rules. Proposal for
how an internal model like that could be used *inside the bank
boundary*:

- **Document triage prompts:** the qualitative pre-check sends
  document text to the internal model with a fixed prompt template
  (required sections, placeholder signals) and requires back:
  flag/no-flag, confidence, evidence quote + page. Human decides.
- **Reminder drafts:** summarise the finding and draft the
  Bearbeiter reminder in the team's tone; human approves sending.
- **SE-Prozess help:** summarise the relevant SE-Prozess section
  for a Bearbeiter who asks "what document do I owe?" — retrieval
  over the internal rulebook, with section citation, not free advice.

Why internal: bank documents must never go to an external AI API.
An external provider would also be an ICT third party under DORA
Art. 28–30 (register, contract, exit strategy) and would need IT
security / data-protection approval. Even internal use needs team +
IT-security approval before any real document is processed.

Questions to confirm with the team before building any of this:
Is there an API or only a chat UI? May documents be uploaded, and
which classifications? What is retained/logged, and for how long?
Which model/version, and can prompt + model version be recorded in
the audit log? Who approves the prompt templates?
