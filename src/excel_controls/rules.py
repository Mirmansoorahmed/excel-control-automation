"""Control rules: declarative, YAML-loaded, validated.

A rule is one control check against a workbook: an ``id``, a ``type``,
a human-readable description (English + German), a ``severity`` and the
parameters the type needs. Rules live in YAML so a new control is a
config change, not a code change — exactly how the DekaBank-style
workflow works: a new check rule is added to the rule file, reviewed,
and the next run picks it up.

Validation is strict on purpose: a typo in a rule file must fail loudly
before any check runs, never silently skip a control.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

SEVERITIES = ("critical", "high", "medium", "low")

# rule type -> required parameters (besides id/type/description/severity)
_RULE_PARAMS: dict[str, set[str]] = {
    "totals_tie": {"sheet", "total_cell", "sum_range"},
    "no_error": {"sheet", "range"},
    "range_bound": {"sheet", "range"},
    "approval_present": {"sheet", "range"},
    "no_hardcode": {"sheet", "range"},
    "completeness": {"sheet", "range"},
}

_OPTIONAL_PARAMS: dict[str, set[str]] = {
    "totals_tie": {"tolerance"},
    "range_bound": {"min", "max"},
}


class RuleError(ValueError):
    """Raised for malformed rule files or invalid rules."""


@dataclass(frozen=True)
class Rule:
    id: str
    type: str
    description: str
    description_de: str
    severity: str
    params: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.type not in _RULE_PARAMS:
            raise RuleError(
                f"Rule {self.id!r}: unknown type {self.type!r} "
                f"(known: {', '.join(sorted(_RULE_PARAMS))})"
            )
        if self.severity not in SEVERITIES:
            raise RuleError(
                f"Rule {self.id!r}: severity must be one of "
                f"{', '.join(SEVERITIES)}, got {self.severity!r}"
            )
        missing = _RULE_PARAMS[self.type] - self.params.keys()
        if missing:
            raise RuleError(
                f"Rule {self.id!r} ({self.type}): missing parameter(s): "
                f"{', '.join(sorted(missing))}"
            )
        allowed = (
            _RULE_PARAMS[self.type]
            | _OPTIONAL_PARAMS.get(self.type, set())
            | {"description", "description_de"}
        )
        unknown = set(self.params) - allowed
        if unknown:
            raise RuleError(
                f"Rule {self.id!r} ({self.type}): unknown parameter(s): "
                f"{', '.join(sorted(unknown))}"
            )
        if self.type == "range_bound" and not (
            "min" in self.params or "max" in self.params
        ):
            raise RuleError(
                f"Rule {self.id!r} (range_bound): needs at least one of "
                "'min' or 'max'"
            )
        if self.type == "totals_tie":
            tolerance = self.params.get("tolerance", 0.01)
            if not isinstance(tolerance, (int, float)) or tolerance < 0:
                raise RuleError(
                    f"Rule {self.id!r} (totals_tie): 'tolerance' must be a "
                    f"non-negative number, got {tolerance!r}"
                )


def load_rules(path: str | Path) -> list[Rule]:
    """Load and validate a YAML rule file.

    Accepted shapes: a mapping with a ``rules:`` list, or a bare list of
    rules. Raises :class:`RuleError` on any problem.
    """
    path = Path(path)
    if not path.is_file():
        raise RuleError(f"Rule file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RuleError(f"Rule file {path} is not valid YAML: {exc}") from exc
    if isinstance(data, dict):
        raw_rules = data.get("rules")
        if raw_rules is None:
            raise RuleError(f"Rule file {path}: missing top-level 'rules:' list")
    elif isinstance(data, list):
        raw_rules = data
    else:
        raise RuleError(
            f"Rule file {path}: expected a mapping with 'rules:' or a list, "
            f"got {type(data).__name__}"
        )
    if not isinstance(raw_rules, list) or not raw_rules:
        raise RuleError(f"Rule file {path}: 'rules:' must be a non-empty list")
    rules: list[Rule] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_rules):
        if not isinstance(raw, dict):
            raise RuleError(f"Rule #{index + 1}: must be a mapping, got {raw!r}")
        rule_id = raw.get("id")
        if not rule_id or not isinstance(rule_id, str):
            raise RuleError(f"Rule #{index + 1}: missing string 'id'")
        if rule_id in seen:
            raise RuleError(f"Duplicate rule id: {rule_id!r}")
        seen.add(rule_id)
        try:
            rules.append(
                Rule(
                    id=rule_id,
                    type=raw.get("type", ""),
                    description=raw.get("description", ""),
                    description_de=raw.get("description_de", ""),
                    severity=raw.get("severity", ""),
                    params={
                        k: v
                        for k, v in raw.items()
                        if k
                        not in {
                            "id", "type", "description",
                            "description_de", "severity",
                        }
                    },
                )
            )
        except RuleError as exc:
            raise RuleError(f"Rule file {path}: {exc}") from exc
    return rules
