# Decisions (ADRs)

## ADR-1: openpyxl for reading workbooks — not xlwings, not VBA, not pandas alone

**Context.** The tool must read `.xlsx` files, see both formulas and
values, and run on any machine (Linux CI included).

**Decision.** Use **openpyxl** in read-only mode.

**Alternatives considered.**
- **xlwings:** drives a real Excel via COM. Needs Excel installed,
  Windows/macOS, a GUI session. Impossible in a Linux CI runner and
  fragile on a server. Rejected.
- **VBA macros in the workbook:** the classic way Excel users automate
  checks. Rejected for three reasons: macros are a security risk (they
  execute code from the document), they are not version-controlled as
  code, and they cannot be tested in CI. A macro also *changes* the
  workbook it checks — the opposite of the read-only guarantee here.
- **pandas alone:** great for values, but it drops formulas and
  formatting. A control that asks "is this cell a formula or a pasted
  value?" (`no_hardcode`) is impossible with pandas alone. Rejected as
  the only reader; openpyxl keeps both layers visible.

**Consequence.** The tool runs anywhere Python runs, needs no Excel,
and can tell a formula from a literal — which is the core of two of
the five rule types.

## ADR-2: Rules in YAML — not hardcoded in Python

**Context.** Control criteria change: a new check rule, a new limit, a
new sheet. The person who defines a control is often not the person
who wrote the tool.

**Decision.** Rules live in a YAML file (`rules.yaml`); the engine only
knows rule *types*.

**Why.** Adding a control becomes a config change that can be reviewed
in a diff, instead of a code change. The loader validates strictly, so
a typo fails loudly (exit 2) instead of silently skipping a control.
This mirrors how real control work is organised: the rulebook is a
document, the checker is a machine.

**Consequence.** A genuinely new *kind* of check still needs code (a
new checker function + tests) — deliberately, so new check logic is
reviewed and tested, not smuggled in through config.

## ADR-3: Read-only by design

**Context.** A control tool that modifies the evidence it checks
destroys the evidence.

**Decision.** The workbook is opened with `read_only=True` and never
saved. The CLI only writes the report files the user names.

**Consequence.** Verified by test (`test_cli_never_modifies_input`):
SHA-256 of the input before and after a run is identical. If a future
feature ever needs to write into a workbook (e.g. an annotated copy),
it must write a *new* file and leave the input untouched.

## ADR-4: Local-only, no network

**Context.** Control data can be sensitive (amounts, names of
approvers). A tool that phones home is a non-starter in a bank.

**Decision.** No network calls at all: no downloads, no telemetry, no
update checks. Dependencies are installed once via pip; the tool itself
only touches the local filesystem.

**Consequence.** The tool is trivially air-gappable and its behaviour
is fully reproducible offline.

## ADR-5: Exit codes for CI gating (0 / 1 / 2)

**Context.** A manual run is read by a human; a scheduled run is read
by a pipeline. Both must be able to tell "passed" from "failed" from
"broken input" without parsing text.

**Decision.** `0` = PASS (no findings), `1` = FAIL (findings exist),
`2` = error (missing file, invalid YAML, invalid rule, missing sheet).
This follows the usual Unix convention (e.g. `pytest`, `grep`).

**Consequence.** A CI step can gate on the exit code directly, and the
JSON report gives the pipeline the details.

## ADR-6: Minimal built-in formula evaluator — not a full Excel engine

**Context.** To check a total or a formula result, the tool must know
what a formula *means*. A full Excel formula engine is a large
dependency and a large attack surface.

**Decision.** A small recursive-descent evaluator for the subset
control checks need (`SUM`/`AVERAGE`/`COUNT`, arithmetic, cell refs).
Anything else falls back to the value Excel cached at save time; if
there is none, the value is "unknown" and the check reports that
instead of guessing.

**Consequence.** Honest limits (documented in the README): complex
formulas are not evaluated, only reported. The evaluator is ~200 lines,
fully tested, and cannot execute arbitrary code — it only does
arithmetic on numbers.


## ADR-7: Quantitative automation, qualitative triage only

**Context.** Two control kinds exist side by side: quantitative
checks (documents uploaded? order closed in time?) and qualitative
checks (is the document content right, checked against a template?).
**Decision.** Automate the quantitative checks fully. For the
qualitative side, automate only *triage*: flag empty documents,
missing sections, placeholders and missing approval sections for a
human reviewer. The triage result is always "human review
required" — there is no auto-pass path in the code.
**Why.** A script can count presence; it cannot judge whether a
security concept is good. Claiming otherwise would be dishonest and,
in a bank, dangerous. Marking candidates honestly still saves the
human from opening every document blind.
**Consequence.** `triage_document()` returns flags + a fixed
decision string; tests assert a clean extract is still not passed.

## ADR-8: Closure only after re-check against fresh data

**Context.** A Bearbeiter replies "done" — closing the
Auffälligkeit on trust alone would make the board meaningless.
**Decision.** `verify_findings()` marks a finding `verified` only
when a fresh export shows the SE-Auftrag closed **and** its
required documents complete. Every other case stays `open` with a
recorded reason. Qualitative findings are never verified by an
export.
**Consequence.** The board state is always backed by data, and the
reason trail shows why something is still open.
