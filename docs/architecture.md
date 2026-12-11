# Architecture

## Components

```
┌────────────────┐     ┌───────────────┐     ┌──────────────────┐
│  rules.yaml    │     │ workbook.xlsx │     │  control-check   │
│  (YAML rules)  │     │ (read-only)   │     │  CLI (cli.py)    │
└───────┬────────┘     └───────┬───────┘     └────────┬─────────┘
        │                      │                      │
        ▼                      ▼                      ▼
┌───────────────┐     ┌──────────────────┐   ┌──────────────────┐
│ rules.py      │     │ workbook.py      │   │ engine.py        │
│ load +        │     │ WorkbookView:    │   │ one checker per  │
│ validate      │     │ formulas +       │   │ rule type,       │
│ (strict: bad  │     │ cached values,   │   │ returns Findings │
│  rule = exit  │     │ minimal formula  │   │ sorted by        │
│  2, never     │     │ evaluator        │   │ severity         │
│  silent skip) │     │ (evaluator.py)   │   │                  │
└───────────────┘     └──────────────────┘   └────────┬─────────┘
                                                      │
                                                      ▼
                                            ┌──────────────────┐
                                            │ report.py        │
                                            │ findings.md      │
                                            │ findings.json    │
                                            │ exit 0 / 1 / 2   │
                                            └──────────────────┘
```

### `cli.py` — entry point
Parses arguments, loads rules, opens the workbook, runs the engine,
writes reports. Owns the exit-code contract: **0** = no findings,
**1** = findings, **2** = input/usage error. Prints a one-line verdict
to stdout/stderr so a human or a CI log can see the result at a glance.

### `rules.py` — rule loader
Parses YAML with `yaml.safe_load` (never `yaml.load`), validates every
rule: known type, known severity, all required parameters present, no
unknown parameters, unique ids, `range_bound` needs at least one bound,
`tolerance` must be a non-negative number. Any violation raises
`RuleError` → CLI exit 2. A control must never fail silently.

### `workbook.py` — read-only workbook access
Opens the file twice with openpyxl in `read_only=True` mode:
- `data_only=False` → the formulas as written (`=SUM(B4:B9)`)
- `data_only=True` → the values Excel cached when it last saved

`WorkbookView.cell(sheet, address)` returns a `CellInfo`:
`formula` (or `None`), `cached` value, and the resolved `value`
(evaluated formula, else cached value, else the literal). The file on
disk is never written — the tests prove it with a SHA-256 hash.

### `evaluator.py` — minimal, safe formula evaluation
A recursive-descent parser for a small subset: cell refs (`B4`, `B$10`),
`SUM` / `AVERAGE` / `COUNT` over a range, `+ - * /`, parentheses, unary
minus, numeric literals. Division by zero returns the Excel error
string `#DIV/0!` (so `no_error` can flag it) instead of raising.
Anything outside the subset raises `UnknownFormula` and the caller
falls back to the cached value. Formulas are **data**, never executed;
macros are never touched (openpyxl does not run them).

### `engine.py` — check engine
One function per rule type, each returning a list of `Finding`s
(one per violated cell). A `Finding` carries: `rule_id`, `rule_type`,
`severity`, `sheet`, `cell`, an English and a German message, and
`expected` vs. `actual`. Findings are sorted by severity
(critical → high → medium → low), then rule, then cell.

### `report.py` — reporters
`render_markdown` (human report: summary counts + one section per
finding) and `render_json` (machine report: same data structured).
Both take the same finding list, so the two reports can never disagree.

## Data flow, step by step

1. **Load rules.** `rules.yaml` is parsed and fully validated. A bad
   rule file stops the run before any workbook is opened.
2. **Open the workbook (read-only).** Two views: formulas and cached
   values. Missing file / wrong type / missing sheet → exit 2.
3. **Run the checks.** For each rule, the matching checker reads only
   the cells the rule names (a single cell, or a range). Formula cells
   are resolved by the evaluator; unknown formulas fall back to cached
   values.
4. **Collect findings.** One finding per violated cell. Non-numeric or
   empty cells are skipped by rules that cannot judge them (`range_bound`
   skips text; `no_hardcode` skips empty cells) — a rule only flags what
   it can prove.
5. **Report.** Markdown and/or JSON are written; the CLI prints the
   verdict and exits 0 (PASS) or 1 (FAIL).

## What happens when a new rule is added?

1. Add one entry to `rules.yaml` (id, type, severity, description,
   sheet, range/cells). No code change.
2. Re-run `control-check`. The loader validates the new rule; a typo
   fails loudly with exit 2.
3. If the rule needs a **new rule type** (not just new parameters),
   that is a code change: add the type to `rules.py` (`_RULE_PARAMS`)
   and one checker function in `engine.py`, plus tests. The type list
   is deliberately small and explicit — a new type is a reviewable,
   testable change, not a config edit.

## What happens when a check fails in CI?

Exit code 1 stops the pipeline (or marks the step failed). The JSON
report is the machine-readable artifact: `finding_count`,
`counts_by_severity`, and the per-finding `rule_id` / `sheet` / `cell`
let a pipeline post the result, open a ticket, or block a release.
The Markdown report is what the human reviewer reads.
