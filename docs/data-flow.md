# End-to-end data flow — SE-Prozess compliance finding loop

Context: business units build/maintain applications, every change
is an SE-Auftrag (~800/month in the interview), the control unit
checks compliance with the SE-Prozess rulebook (DORA/EZB/ISM/
internal). Formulas/workbook totals are not this flow; see
`transcript-audit.md`.

User direction 12 Dec 2026: design it so the system itself reads and
checks. Example: 100 SE-Aufträge. First quantitative — is the data /
are the documents uploaded or not? If not uploaded, loop: email the
Bearbeiter, track that the email went out, track the reply, re-check
whether it is uploaded now, then qualitative, matched against the
rulebook. Full data flow, first step to last, end to end, with the
patterns industry uses.

![Data flow](data-flow.svg)

Honesty split, kept everywhere below:

- **Exists in code today:** quantitative checks
  (`se_auftraege.py`), qualitative flag-only triage opening real
  files (`documents.py`), AI provider interface + deterministic mock
  (`ai_triage.py`), and now the state machine + outbox/reply tracking
  + 100-Auftrag simulation (`workflow.py`, CLI `workflow-demo`).
- **Planned adapter:** TIM Flow task creation (interview-evidenced
  direction), Octane API pull, scheduler, database state store,
  evidence-pack storage. Designed, not connected.
- **Proposal:** Jira instead of TIM, DekaGPT as the internal AI
  provider. DekaGPT unknowns are unchanged: API or chat UI, document
  upload allowed or not, retention/logging — all to confirm with the
  team. The agent fetches the file; DekaGPT would only read and flag.
- **Never:** auto-send email without a human-approved rule,
  auto-pass a document, auto-close a finding, bank documents to an
  external AI.

## The story in plain words (100 Aufträge)

Think of one quarterly wave as 100 files arriving on a desk.

1. The system takes the list and writes every Auftrag into its
   register. Same list again tomorrow = no duplicates.
2. For each Auftrag it asks the simple question first:
   **are the required documents uploaded?** Also: too old? Approved
   by the same person who did the work (four-eyes)?
3. Uploaded and fine → straight to the quality check (step 7).
   Missing → it becomes an **Auffälligkeit** (finding) with owner
   and due date. Nobody has to hunt through Excel by hand.
4. For every finding, a task (TIM Flow, or Jira if the team chose
   it) and an email draft are prepared. **A human approves sending.**
   The system records: draft made, approved by whom, sent when,
   message-id. So later anyone can prove the email really went out.
5. The system waits and watches. Reply comes → it is recorded on
   that email. No reply in 14 days → reminder draft, human approves,
   sent, recorded. Again no reply → reminder 2, then escalation to
   a human owner instead of endless nagging.
6. A reply saying "done" is **not trusted**. The system pulls fresh
   Octane data and re-checks: uploaded now? Yes → quality check.
   Still missing → back to step 3, loop counter +1, so everyone
   sees this is the second/third time around.
7. Quality check: the system opens the actual document and matches
   it against the rulebook template — sections Ziel / Architektur /
   Sicherheit / Test / Freigabe present, no placeholder, approval
   section there. Deterministic checks plus AI pre-check (internal
   model such as DekaGPT, if approved) **flag only**, with evidence
   quote/page and confidence. The rulebook version used is recorded
   on the finding.
8. A human opens the document and decides: accept, or return to the
   Bearbeiter with a reason. Return → back to step 3 as a
   qualitative finding, same loop, same tracking.
9. Closed only when **both** keys turn: human accept **and**
   verified re-check on fresh data. Then the evidence pack is
   written: input hash, rules + rulebook version, every email and
   reply, AI audit log, human decision — so an auditor can
   re-perform the wave later.

That is the whole loop. The machine does the counting, chasing,
tracking and pre-reading; the human sends, judges and closes.

## Worked example — 100 Aufträge, wave by wave

Deterministic simulation, seed `20261212`, start 2026-12-11
(`control-check workflow-demo --rules se-rules.yaml`). Illustrative
rates are stated in `workflow.py` (Bearbeiter responsiveness traits,
upload-after-reply and flag rates); these are demo-story assumptions,
not a real institution's numbers. Every row sums to 100.

| Wave | Date | What happened | Numbers |
| --- | --- | --- | --- |
| 0 Ingest | 2026-12-11 | 100 Aufträge registered, dedup by idempotency key | 100 NEU |
| 1 Quantitative | 2026-12-11 | documents uploaded? | **73 QUANT_OK, 27 DOKUMENT_FEHLT** |
| 2.1 Finding email | 2026-12-11 | 27 finding emails human-approved, sent, recorded | 27 ERINNERT |
| 3.1 Reply + re-check | 2026-12-25 | replies tracked, fresh re-check | 18 uploaded → qualitative queue, 9 still missing/silent → loop |
| 2.2 Reminder | 2026-12-25 | reminder to the 9 | 9 ERINNERT |
| 3.2 Reply + re-check | 2027-01-08 | fresh re-check again | 22 in qualitative queue, 5 still open |
| 2.3 Reminder | 2027-01-08 | reminder to the 5 | 5 ERINNERT |
| 3.3 Reply + re-check | 2027-01-22 | no reply after reminder limit | **5 ESKALIERT**, 22 qualitative queue, 73 quant-ok waiting |
| 4 Qualitative | 2027-01-22 | quant-ok join, documents opened, rulebook match, AI flag-only | **95 QUALITATIV_PRUEFUNG, 5 ESKALIERT** |
| 5 Human + close | 2027-03-05 | human accept/return loop, verified close, limits escalate | **88 ABGESCHLOSSEN, 12 ESKALIERT** |

Reading the arithmetic: 73 + 27 = 100. Of the 27 findings, 18 fixed
after the first email, 4 more after the reminder (22 total reached
qualitative), 5 never replied and were escalated. 73 + 22 = 95
documents went through qualitative + human decision; humans returned
some, those looped through email/reply/re-check again, and in the
end 88 closed verified and 7 more hit loop/reminder limits
(5 + 7 = 12 escalated). 88 + 12 = 100. Nothing is lost, nothing is
counted twice, and every closed case provably has a human accept
plus a verified re-check (asserted in tests).

## State machine

States are what the board shows. Guards are enforced in
`workflow.transition()` — an illegal move raises, it never silently
passes.

| State | Meaning | Leaves to | Guard / timer |
| --- | --- | --- | --- |
| `NEU` | ingested, not yet checked | `QUANT_OK`, `DOKUMENT_FEHLT`, `ESKALIERT` | dedup by idempotency key `WF-<SE-ID>` |
| `QUANT_OK` | documents present, age/four-eyes ok | `QUALITATIV_PRUEFUNG`, `DOKUMENT_FEHLT` | qualitative needs quant pass or recorded human override |
| `DOKUMENT_FEHLT` | finding open (quantitative or qualitative return) | `ERINNERT`, `ESKALIERT` | email draft prepared, human approves |
| `ERINNERT` | email sent and recorded, waiting | `ANTWORT_ERHALTEN`, `DOKUMENT_FEHLT`, `ESKALIERT` | needs human-approved sent email in outbox; 14-day timer |
| `ANTWORT_ERHALTEN` | Bearbeiter replied (tracked on the email) | `ERNEUT_PRUEFEN` | reply never trusted alone |
| `ERNEUT_PRUEFEN` | fresh Octane data being checked | `QUALITATIV_PRUEFUNG`, `DOKUMENT_FEHLT`, `ESKALIERT` | uploaded → qualitative; missing → loop +1 |
| `QUALITATIV_PRUEFUNG` | document opened, rulebook match, AI flag-only | `MENSCH_ENTSCHEIDET` | rulebook version recorded; flag ≠ judgement |
| `MENSCH_ENTSCHEIDET` | human has the document | `ABGESCHLOSSEN`, `DOKUMENT_FEHLT` | accept needs name; return needs reason, loop +1 |
| `ABGESCHLOSSEN` | terminal | — | **only** human accept + verified re-check |
| `ESKALIERT` | terminal for automation | — | reminder limit (3) or loop limit (4) reached; human owner takes over |

Timers/limits live in `se-rules.yaml` under `workflow:`
(`reminder_days: 14`, `max_reminders: 3`, `max_loops: 4`) — design
assumptions to confirm with the owning team, except the 14-day
reminder rhythm, which matches the interview (reminders every two
weeks).

## Step-by-step technical design

**Step 0 — Trigger.** Quarterly quantitative wave (interview: 4×/year),
qualitative wave 2×/year, daily board routine for replies. Today: a
human runs the CLI. Planned: scheduler (cron/container) or Octane
API event when the team's interface exists. Exit code 2 (bad export)
alerts a human; exit 1 (findings) is normal work, not an error.

**Step 1 — Ingest.** Export CSV/Excel today (read-only, tolerant
DE/EN headers, duplicate IDs fail loudly), API adapter planned behind
the same internal model. Each Auftrag/finding gets a stable
idempotency key; the state store (`WorkflowStore` in code, database
table in production shape) skips duplicates, so re-running a wave
creates no second task and no second email.

**Step 2 — Quantitative check.** Deterministic rules from
`se-rules.yaml`: documents uploaded and due, age > 3 calendar months,
four-eyes, evidence freshness, ICT third-party register. Same input
+ same rules = same findings, re-performable for audit. Pass →
qualitative queue. Fail → finding with Bearbeiter, Verantwortlicher,
due date, aging bucket, rulebook version.

**Step 3 — Task + email (outbox pattern).** One TIM Flow task per
finding (Jira issue as proposal alternative — pick one workflow
home, never both). Email is an outbox record first: draft →
human approval → sent timestamp + message-id recorded. The system
in this repo sends nothing; a future adapter sends only under a
human-approved rule. Grouping by Bearbeiter avoids 27 separate mails
to the same person in production shape.

**Step 4 — Wait / reply tracking.** Reply is attached to the sent
record (timestamp + summary). Timer job checks `ERINNERT` cases:
14 days, no reply → reminder draft. Reminder cap 3, then escalation
to Verantwortlicher/Process Owner with full history, not another
automatic mail.

**Step 5 — Re-check.** Fresh export/API pull; `verify_findings`
logic: closed **and** documents complete, otherwise open with the
reason. Uploaded → qualitative. Still missing → loop back with
`loop_count + 1` and ageing visible on the board.

**Step 6 — Qualitative + rulebook matching.** Agent fetches the
document from the approved store (Octane attachment/document system;
exact source to confirm), opens the real file
(`.pdf/.docx/.xlsx/.txt/.md`, macros never run, scanned/encrypted →
human-review flag, never pass). Deterministic template checks +
AI pre-check match against the configurable section checklist
(`qualitative.required_sections` in YAML) and record
`qualitative.rulebook_version` on every finding and evidence pack —
so "matched against which SE-Prozess version?" always has an answer.
Mismatch = flag for a human with evidence quote/page. AI provider
today is the deterministic mock; a real one must run inside the bank
(DekaGPT-class), with prompt-injection tests, labelled evaluation
(precision/recall of flagging), deterministic fallback, and an audit
log of model/prompt version + result. DekaGPT API/chat/upload/
retention remain open questions for the team — not assumed here.

**Step 7 — Human decision.** Accept (named human) or return with
reason. Return re-enters step 3 as a qualitative finding; the
Bearbeiter sees exactly which section/rulebook point failed.

**Step 8 — Close + evidence.** Two-key closure only: human accept
**and** verified re-check. Evidence pack per case (`evidence_pack()`
in code): final state, loop/reminder counts, rulebook version +
required sections, qualitative flags, human decision + name,
verified flag, every email/reply record, full audit trail, SHA-256
over the pack. Production shape adds input-file hash, rules-file
version and run metadata, stored read-only with retention rule.

## Industry patterns used, in plain words

- **Scheduler / event trigger** — the wave starts itself on a date
  or when Octane data changes; nobody remembers to run a script.
- **Queue** — qualitative documents and re-checks are work queues;
  a slow document never blocks the other 99.
- **Idempotency key** — every finding has a stable ID; running the
  same wave twice creates no duplicate task or email.
- **Outbox** — email intent is recorded before sending, with
  approval, sent time and message-id; "did we tell them?" is
  provable, and a crash cannot lose or double-send silently.
- **State machine with guards** — illegal moves (close without
  human, qualitative before documents) are impossible in code,
  not just discouraged in a wiki.
- **Retry with backoff + dead-letter/manual queue** — failed
  adapter calls (TIM/API) retry a bounded number of times, then
  land in a manual queue for a human instead of vanishing.
  (Design; adapters are planned.)
- **Audit log** — append-only event per transition: who/what, when,
  from → to, reason. This is the EZB/audit re-performance trail.
- **RBAC / least privilege** — the agent reads Octane and writes
  tasks; only named humans approve sending, accept documents and
  close findings. Bearbeiter names are personal data: minimise,
  access-control, retain per policy.
- **Human-in-the-loop** — automation counts, chases, tracks and
  pre-reads; humans send, judge and close. Especially qualitative:
  she said a human must look inside the document — the design
  respects that instead of arguing with it.

## What is code, what is design

| Piece | Status |
| --- | --- |
| Quantitative checks, findings Excel/JSON | code, tested |
| Qualitative file opening + flag-only triage | code, tested |
| AI provider interface + mock, reminder draft text | code, tested |
| State machine, guards, outbox/reply records, timers, escalation, evidence pack, 100-Auftrag simulation | code (`workflow.py`), tested |
| Rulebook version on findings/evidence, YAML section checklist | code, tested |
| TIM Flow task sync, email sending adapter | planned design (`tim-flow-integration.md`) |
| Jira workflow home | proposal only, not mentioned by her |
| Octane API pull, scheduler, database store, evidence storage | planned design (phases 3b/4/6) |
| DekaGPT as AI provider | proposal; API/chat/upload/retention to confirm |

Run it:

```bash
control-check workflow-demo --rules se-rules.yaml
# 100 synthetic Aufträge, wave table, final 88 abgeschlossen /
# 12 eskaliert (seed 20261212). Sends nothing, connects to nothing.
control-check workflow-demo --rules se-rules.yaml \
  --json demo/workflow-simulation.json
```
