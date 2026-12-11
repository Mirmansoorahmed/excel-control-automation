"""excel_controls — automate Excel control checks with Python.

Reads a workbook, runs declarative control rules (YAML) against it and
reports findings as Markdown and JSON. The input workbook is never
modified: it is opened read-only and only ever read.

Fictional lab project — see README.md. Synthetic data only.
"""

__version__ = "0.1.0"

from .engine import Finding, run_checks
from .rules import Rule, RuleError, load_rules
from .se_auftraege import (
    Auffaelligkeit,
    SEAuftrag,
    SEConfig,
    SEError,
    load_export,
    load_se_config,
    run_se_checks,
    triage_document,
    verify_findings,
)
from .workbook import WorkbookError, WorkbookView

__all__ = [
    "Auffaelligkeit",
    "Finding",
    "Rule",
    "RuleError",
    "SEAuftrag",
    "SEConfig",
    "SEError",
    "WorkbookError",
    "WorkbookView",
    "__version__",
    "load_export",
    "load_rules",
    "load_se_config",
    "run_checks",
    "run_se_checks",
    "triage_document",
    "verify_findings",
]
