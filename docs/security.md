# Security notes

## Threat model

This tool runs on workbooks it did not create. A workbook is
**untrusted input**: it may contain malicious formulas, macros, or
unexpected content. The design treats it as data, never as code.

### 1. Formulas are data, never executed

- openpyxl reads formulas as **text** (`"=SUM(B4:B9)"`). It does not
  calculate them and does not run macros.
- The built-in evaluator (`evaluator.py`) is a small parser for
  arithmetic and three aggregate functions. It can only add, subtract,
  multiply, divide, and sum numbers. There is no `eval()`, no
  `exec()`, no dynamic code loading anywhere in the project.
- A formula outside the evaluator's subset raises `UnknownFormula`
  and the tool falls back to the cached value — it never tries harder.

### 2. Macros never run

`.xlsm` files are accepted for reading, but openpyxl does not execute
VBA macros, and this tool never extracts or runs them. A workbook with
a macro is checked like any other workbook: its cell values and
formulas only.

### 3. No network, no credentials, no secrets

- The tool makes **zero network calls** (no telemetry, no update
  checks, no downloads). It works fully offline.
- There are no credentials, tokens, or secrets in the code, the rules,
  or the demo data. Nothing in the project needs an account or a login.
- Dependencies (openpyxl, PyYAML, pytest) are installed once via pip;
  the tool itself never fetches anything at runtime.

### 4. Filesystem: read one file, write only the named outputs

- Input: exactly the workbook path given on the command line, opened
  read-only (`read_only=True`), never saved. Verified by test with a
  SHA-256 hash before/after.
- Output: only the `--out` / `--json` paths the user names. The tool
  does not invent output paths, does not write next to the input, and
  does not follow a path hidden inside the workbook (no path in the
  workbook is ever used as a filesystem path).
- Output paths are used as given; a path with `..` in it is the user's
  own choice, not something the workbook can inject.

### 5. Input size and robustness

- A malformed or truncated file raises `WorkbookError` → exit 2, no
  partial report, no crash with a stack trace in normal use.
- A rule file that is not valid YAML, or contains an unknown rule type
  or a bad parameter, raises `RuleError` → exit 2, before any check
  runs. A control must never be silently skipped.
- Very large workbooks are bounded by the rules: the engine only reads
  the cells the rules name (a single cell or a range), not the whole
  sheet. There is no unbounded loop over the workbook.

### 6. What this tool does NOT protect against

- It does not validate the *business truth* of a value — only that it
  follows the rules someone wrote. A plausible but wrong number passes
  every check. Controls catch rule violations, not fraud.
- It does not protect the report files: `findings.md` / `findings.json`
  are plain files. If they are audit evidence, the team must store
  them access-controlled (as with any report).
- It does not sandbox openpyxl itself: a deliberately crafted file
  that exploits a parser bug in openpyxl is outside this tool's scope.
  Keep dependencies updated (`pip install -U openpyxl PyYAML`).

## Least privilege, in one line

The tool reads one file, writes at most two files, talks to nobody,
and knows no secrets.
