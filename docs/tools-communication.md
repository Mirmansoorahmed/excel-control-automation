# How the tools talk to each other + new name suggestions

Written 12 Dec 2026. The old name "Excel Control Automation"
sounds like a file/formula tool. It is not: this is a
**compliance control** for the software-development process
(SE-Prozess). Business units build and maintain applications,
~800 SE-Aufträge per month live in Octane, and a control unit
(Kontrolleinheit) checks the rulebook — quantitative 4x/year,
qualitative 2x/year with a human looking into documents
(`transcript-audit.md`). This page explains the separate
tools-communication chart and proposes names. **No rename has
happened yet — the owner chooses first.**

![How the tools talk to each other](tools-communication.svg)

## The chart in plain words, step by step

Rules sit on top of everything: DORA (EU law) + EZB/ECB
(Central Bank supervision) + ISM + internal Vorgaben become the
SE-Prozess rulebook (~88 pages, versioned, updated 2x/year),
which becomes a control catalogue in YAML. The catalogue feeds
the quantitative rules and the qualitative template. Every
finding can cite the rulebook version it was checked against.

1. **Octane -> Python rules engine.** What passes: the
   SE-Auftrag list — order number, application, Bearbeiter,
   Verantwortlicher, created date, status, which documents are
   uploaded. Format today: CSV/Excel export list (that is what
   the team takes from Octane). Planned: Octane REST API
   (Schnittstelle), read-only service account, incremental pull
   of new/changed orders. Same ingest either way, so findings
   are identical.
2. **How it catches (quantitative).** The Python rules engine
   compares each order against the catalogue: required document
   missing and due, order still open after 3 calendar months,
   Freigeber = Bearbeiter (four-eyes), stale test/backup
   evidence, ICT provider missing from the register. Each hit
   becomes one **Auffälligkeit** — deterministic, same input
   gives same findings, an auditor can re-perform it.
3. **Engine -> findings store.** What passes: findings as
   Excel + JSON (control, order, application, owner, due date,
   expected vs actual, severity, status). The state machine
   tracks each finding through reminder/reply loops with stable
   IDs, so re-runs do not duplicate findings.
4. **Findings -> SharePoint / Outlook / TIM.** What passes: one
   task per finding with owner and due date. Today in their
   team: SharePoint board (licences ending), Q1 manual Outlook
   emails, TIM Flow planned with automatic reminders. In this
   repo the TIM adapter is **planned, not built**; the reminder
   text is drafted by code, a human approves and sends. Nothing
   is auto-sent.
5. **TIM/Outlook -> Bearbeiter.** What passes: reminder email
   naming the missing document or overdue order. The
   Bearbeiter fixes it **in Octane** (uploads the document,
   closes the order) and replies by email.
6. **Reply + fresh data -> re-check.** The reply is tracked
   (sent/reply dates, message-id) but never trusted alone: a
   fresh Octane export/API pull is checked again. Fixed ->
   finding can be verified. Still missing -> loop back to
   reminder; no reply after two 14-day reminders or loop limit
   -> escalated to a human owner.
7. **Document store -> DekaGPT / AI triage (qualitative).**
   What passes: the real PDF/Word document text, opened
   read-only, staying inside the bank. Deterministic signals
   from the engine (empty, missing sections, TBD placeholders)
   plus an AI pre-check. Today the AI provider is a
   deterministic mock; a real internal model (DekaGPT-class) is
   proposed, external AI for bank documents is not.
8. **How it catches (qualitative).** A document that is
   uploaded but empty paper: Ziel/Sicherheit/Freigabe sections
   missing, placeholder text, no approval section. The AI
   passes a **flag + evidence quote + confidence** to the
   human. It never auto-passes and never judges whether the
   content is correct.
9. **Human: Kontrolleinheit decides.** Accept, or return to
   the Bearbeiter with a reason (back into the loop). The
   decision is recorded in the findings store.
10. **Closed + evidence pack.** A finding closes only when the
    human accepted **and** fresh data verifies the fix — never
    blind. The evidence pack keeps input hash, rulebook/rules
    version, emails/replies, AI flags and the human decision,
    so EZB/audit can re-perform the control later.

### Exists today vs planned, per connection

| Connection | What passes | Format | Status |
| --- | --- | --- | --- |
| Octane -> engine | SE-Auftrag list | CSV/Excel export | exists (synthetic demo export); REST API planned |
| Rules catalogue -> engine/AI | thresholds, document list, template sections | YAML | exists |
| Engine -> findings store | Auffälligkeiten | Excel + JSON, state machine | exists |
| Findings -> TIM | 1 task/finding, owner, due | TIM task | planned (SharePoint ending, Outlook interim in their team) |
| TIM/Outlook -> Bearbeiter | reminder email | email, human approves | draft exists, sending human |
| Bearbeiter -> findings/Octane | reply; fix uploaded in Octane | email + Octane | reply tracking exists; Octane write is theirs, never ours |
| Fresh Octane data -> engine | re-check list | export today, API planned | exists (export), API planned |
| Document store -> AI triage | document text | PDF/Word read-only | exists (local files, mock AI); real DekaGPT proposed |
| AI -> human | flag + evidence + confidence | finding record | exists (mock), human_review_required always |
| Human -> findings/evidence | accept/return decision; evidence pack | record + hash | exists |

## New name suggestions (owner chooses, nothing renamed yet)

Criteria: compliance, not Excel/formula; no claim it is a
DekaBank internal product; no AI overclaim; speakable in a
German interview; clean repo slug and CLI name.

| # | Name | Meaning | Pros | Cons | Repo slug | CLI |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **SE-Prozess Compliance Control** | Software-development-process compliance control, exactly what she described | Instantly clear to her team; matches README/design language already | Long; "SE" needs one explaining sentence | `se-prozess-compliance-control` | `se-control` |
| 2 | **Kontrolleinheit Control Loop** | The control unit's finding/reminder/re-check loop | Names the team and the loop, the heart of the design | Kontrolleinheit is long for English readers | `kontrolleinheit-control-loop` | `control-loop` |
| 3 | **Auffälligkeit Loop** | Finding loop — every hit becomes an Auffälligkeit that loops until verified | Short, memorable, her exact word | Umlaut in slug; needs explaining outside German banking | `auffaelligkeit-loop` | `auffaelligkeit` |
| 4 | **SE Compliance Harness** | A harness that holds SE orders against the rules | Short, engineering feel, portfolio-friendly | "Harness" is jargon; less clear to a recruiter | `se-compliance-harness` | `se-harness` |
| 5 | **Regelwerk Control** | Rulebook control — checks against the ~88-page rulebook | Rules-first story in two words | Generic; could be any rulebook | `regelwerk-control` | `regelwerk` |
| 6 | **SE-Auftrag Compliance Checker** | Checks SE-Aufträge for compliance | Very concrete, no jargon | "Checker" sounds small; qualitative/human part hidden | `se-auftrag-compliance-checker` | `se-check` |
| 7 | **Compliance Control Loop (SE)** | English version of #2 | Clear internationally, loop included | Loses the German team vocabulary | `compliance-control-loop-se` | `control-loop` |
| 8 | **Vorgaben Control** | Vorgaben = the requirements (DORA/EZB/ISM/internal) | Her word for the rule sources | Too vague alone | `vorgaben-control` | `vorgaben` |
| 9 | **SE Process Assurance** | Assurance over the SE process, audit-flavoured | Professional, thesis-adjacent (AI assurance) | "Assurance" can overclaim audit sign-off | `se-process-assurance` | `se-assurance` |
| 10 | **Finding Loop — SE Compliance** | English finding loop with SE compliance subtitle | Clear + loop, good GitHub title | Two-part name, slug long | `finding-loop-se-compliance` | `finding-loop` |

### Recommendation

**Primary: #1 SE-Prozess Compliance Control**
(`se-prozess-compliance-control`, CLI `se-control`). It says
exactly what the interview was about, a German interviewer
understands it without explanation, and the repo already leads
with this phrase, so the rename is mostly the slug. One
explaining sentence covers "SE": Software-Entwicklungsprozess.

**Fallback: #3 Auffälligkeit Loop** (`auffaelligkeit-loop`) if
a short, memorable portfolio name is preferred over a
descriptive one — her own word for a finding, and the loop
(reminder, reply, re-check, human decision) is the real
invention here.

### Rename plan (only after owner approval)

1. GitHub repo rename `excel-control-automation` ->
   chosen slug. GitHub redirects old URLs, but update every
   link anyway: README, docs, CV/interview story, and the
   thank-you email link if it has not been sent yet (send the
   new link; the old one redirects, so an already-sent email
   still works).
2. Python package `src/excel_controls/` -> e.g.
   `src/se_control/`; CLI `control-check` -> chosen CLI name,
   keeping `control-check` as a deprecated alias for one
   release so old commands in docs do not break silently.
3. `pyproject.toml` name/description, README title, diagram
   titles, `.kiro` steering, CHANGELOG entry.
4. Re-run tests + demo, verify counts unchanged, push, read
   back the renamed repo.
5. Workbook formula module keeps its legacy label inside the
   repo; it does not need the new name.
