# Contributing

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Run the tests

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests demo
```

## Add a control rule

A new control for an existing rule type is just a new entry in
`rules.yaml` — no code change. See `docs/controls.md`.

A new rule *type* needs three small pieces:

1. Register its required parameters in `_RULE_PARAMS`
   (`src/excel_controls/rules.py`).
2. Write a checker `_check_<type>(view, rule) -> list[Finding]` in
   `src/excel_controls/engine.py` and add it to `_CHECKERS`.
   Findings carry an English and a German message, expected vs. actual.
3. Add pass + fail tests in `tests/test_engine.py`.

## Ground rules

- The input workbook is **read-only** — never write to it.
- Formulas are data, never executed; macros never run.
- A malformed rule fails loudly; never silently skip a control.
- Demo data stays fictional and synthetic.
