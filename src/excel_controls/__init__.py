"""excel_controls — automate Excel control checks with Python.

Reads a workbook, runs declarative control rules (YAML) against it and
reports findings as Markdown and JSON. The input workbook is never
modified: it is opened read-only and only ever read.

Fictional lab project — see README.md. Synthetic data only.
"""

__version__ = "0.1.0"

from .engine import Finding, run_checks
from .rules import Rule, RuleError, load_rules
from .workbook import WorkbookError, WorkbookView

__all__ = [
    "Finding",
    "Rule",
    "RuleError",
    "WorkbookError",
    "WorkbookView",
    "__version__",
    "load_rules",
    "run_checks",
]
