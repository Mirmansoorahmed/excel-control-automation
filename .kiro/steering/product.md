# Product steering — Excel Control Automation (`control-check`)

## What this is

A **fictional lab / portfolio project with synthetic data only**
(fictional company "RheinMain Wertpapierhaus GmbH"). No real users,
no real bank data, no production use, no certification.

It automates the *logic* of Excel / software-development-process
control work in a financial-services team:

1. **Workbook mode** — read an Excel workbook read-only, run YAML
   control rules (totals, error values, ranges, missing approval,
   pasted values where formulas belong, completeness), write
   Markdown/JSON findings, exit 0/1/2 for CI.
2. **SE-Auftrag mode** (`control-check se-auftraege`) — ingest a
   CSV/Excel export of software-development orders (SE-Aufträge),
   flag Auffälligkeiten: age over deadline (quantitative, quarterly
   logic), missing due documents, four-eyes self-approval, stale
   security/backup evidence, missing ICT third-party register entry.
3. **Qualitative triage (flag-only)** — actually open document files
   (.pdf/.docx/.xlsx/.txt/.md), flag empty / missing-section /
   placeholder / missing-approval signals for a human. Never a pass.
4. **AI pre-check (mock in code)** — provider interface +
   deterministic mock; a real model would run inside the bank only.

## Core principle — never weaken this

**Automation pre-checks and flags; a human decides.**
Quantitative checks can be automated. Qualitative judgement stays
with the human. Nothing auto-passes a document, auto-closes a
finding, or auto-sends a reminder/email. Re-check (`--previous`)
verifies a finding only when a fresh export shows the order closed
**and** documents complete — never blind-close.

## Honesty rules for every agent working here

- Never claim DekaBank (or any real bank) internal configuration,
  formats, APIs, status names, document lists, or access. The
  interview-evidenced tools are Octane, TIM Flow, SharePoint board
  (licences ending), Outlook manual reminders, Excel, the team's
  Python script, DekaGPT, Teams/Planner — see `docs/tools.md`.
- **TIM Flow** is interview-evidenced. **Jira and the AI layer are
  our proposals** and must always be labelled as such.
- Do not invent a meaning for internal abbreviations (e.g. "ISM").
- Demo data is a seeded synthetic model, not planted blocks and
  not a real institution's numbers (`docs/demo-data.md`).
- Counts must stay in sync everywhere (README, docs, demo output):
  currently 106 tests; demo 2,356 rows, 429 quantitative findings,
  434 with document files, 443 with qualitative + AI mock. Search
  for the old count before finishing any change.
- CV/application text: max 2 short bullets per project, **no test
  numbers, scan results, or pass/fail counts** in CV text.
- `interview-story.md` is local interview preparation with draft
  CV bullets — **never publish it** to GitHub.
