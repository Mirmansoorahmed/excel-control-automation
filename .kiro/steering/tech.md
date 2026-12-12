# Tech steering

## Stack (from `pyproject.toml`, actual code inventory)

- Python >= 3.10 (developed/tested on 3.12), setuptools, `src/` layout
- Dependencies: `openpyxl>=3.1`, `PyYAML>=6.0`, `pypdf>=4.0`
- Dev: `pytest>=8.0`, `ruff>=0.6` (line length 88, target py310,
  lint select E,F,W,I,UP,B)
- Entry point: `control-check = excel_controls.cli:main`
  (exit 0 = pass, 1 = findings, 2 = error)
- No network calls, no credentials, no secrets in this repo.
  Macros/formulas in input files are data, never executed.

## Modules (`src/excel_controls/`)

| Module | Responsibility |
| --- | --- |
| `cli.py` | CLI, subcommands, exit codes |
| `rules.py` | YAML rule loading + strict validation |
| `workbook.py` | read-only .xlsx access, formula resolution |
| `evaluator.py` | minimal safe formula evaluation (SUM, arithmetic) |
| `engine.py` | one checker per workbook rule type -> findings |
| `report.py` | Markdown + JSON reporters |
| `se_auftraege.py` | SE-Auftrag ingest (DE/EN headers), quantitative checks, re-check, qualitative triage, Excel output |
| `documents.py` | open real document files, flag-only template signals |
| `ai_triage.py` | AI provider interface + deterministic mock, `human_review_required=True` enforced |

## Rules of the codebase

- Rules live in YAML (`rules.yaml`, `se-rules.yaml`,
  `controls-catalogue.yaml`), not hardcoded in code. New control =
  new YAML entry first, code only for a new rule *type*.
- Input files are untrusted: size/zip guards, duplicate-ID loud
  failure, Excel formula-injection neutralised in output, path
  traversal guard on document manifests. Keep these guards.
- Silent skipping is a defect: missing dates, unknown status,
  unreadable documents become findings / human-review flags,
  never a quiet pass (see `docs/senior-review.md`).
- Assumptions are configurable and labelled (e.g.
  `document_due_months: 3`, to confirm with the owning team).

## Verify before reporting done

```bash
.venv/bin/python -m pytest -q          # 106 passed at time of writing
.venv/bin/ruff check src tests demo tools
python demo/generate_se_demo.py        # seeded, deterministic
python demo/generate_demo_documents.py
```

Run the README demo commands from a clean state and check the
counts (429 / 434 / 443, exit 1) still match the docs.
