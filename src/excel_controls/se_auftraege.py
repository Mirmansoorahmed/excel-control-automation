"""SE-Auftrag quantitative controls + qualitative triage (flag-only).

This module checks an *export* of SE-Aufträge (software-development
orders) — e.g. a CSV/Excel list exported from a workflow tool. It does
NOT connect to Octane or any other system, and it contains no real bank
data, control lists or internal documents. All demo data is synthetic
and belongs to the fictional "RheinMain Wertpapierhaus GmbH".

Two kinds of control are modelled, and they are kept apart on purpose:

- **Quantitative** (automatable): Is the SE-Auftrag still open after
  the configured deadline (default: 3 calendar months)? Are all
  required documents uploaded? A violation is an *Auffälligkeit*
  (finding) with Bearbeiter, Verantwortlicher, application, age and
  due date — the columns a follow-up board needs.
- **Qualitative triage** (flag-only, never a judgement): A document
  extract is pre-checked for template signals — empty text, missing
  required sections/headings, placeholder text, missing approval
  section. The result is always "human review required". This module
  never auto-passes a document and never claims to judge content;
  a human opens the document and decides.

Closure is never blind: :func:`verify_findings` marks a previous
Auffälligkeit as verified only when a *fresh* export shows the
SE-Auftrag closed **and** its documents complete. Otherwise it stays
open, with the reason recorded.

The input export is only ever read, never modified. Formulas in an
Excel export are read as cached values (``data_only=True``); macros
never run. No network, no credentials.
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from .rules import SEVERITIES

CLOSED_STATUSES = {
    "abgeschlossen", "geschlossen", "closed", "erledigt", "fertig",
    "done", "complete", "completed",
}
OPEN_STATUSES = {
    "offen", "open", "in bearbeitung", "in progress", "neu", "new",
    "wartend", "waiting", "in pruefung", "in prüfung", "review",
}
CANCELLED_STATUSES = {
    "storniert", "abgebrochen", "cancelled", "canceled", "verworfen",
    "rejected", "abgelehnt",
}
MAX_EXPORT_BYTES = 50 * 1024 * 1024
MAX_ZIP_ENTRIES = 2000
MAX_ZIP_UNCOMPRESSED = 200 * 1024 * 1024
_TRUE_VALUES = {"ja", "yes", "x", "1", "true", "vorhanden", "y", "ok"}

# Canonical field -> accepted header spellings (German + English).
# Headers are compared after normalisation (lowercase, umlauts folded,
# spaces/underscores/hyphens removed), so "SE-Auftragsnummer",
# "se_auftrag_nr" style variants and "SE Auftrag Nummer" all match.
_HEADER_ALIASES: dict[str, set[str]] = {
    "se_id": {
        "seauftrag", "seauftragsnummer", "seauftragnummer", "seid",
        "auftragsnummer", "auftragnummer", "id", "nummer", "nr",
        "seauftragnr", "ticket", "ticketnummer",
    },
    "application": {
        "anwendung", "application", "app", "system", "anwendungsname",
    },
    "bearbeiter": {
        "bearbeiter", "bearbeiterin", "assignee", "bearbeitung",
        "zustaendig", "zuständig",
    },
    "verantwortlicher": {
        "verantwortlicher", "verantwortliche", "responsible",
        "verantwortung", "owner",
    },
    "created": {
        "erstellt", "erstelldatum", "created", "createddate",
        "anlage", "anlegedatum", "erstellungsdatum", "datum",
    },
    "status": {"status", "zustand", "state"},
    "documents": {
        "dokumente", "documents", "hochgeladenedokumente",
        "dokumentenliste", "uploads", "anhänge", "anhaenge",
    },
    "control": {"kontrolle", "control", "kontrollname"},
    "control_date": {
        "kontrolldatum", "controldate", "prüfdatum", "pruefdatum",
        "kontrolltermin",
    },
    "freigeber": {"freigeber", "approver", "genehmiger", "freigabevon"},
    "criticality": {"kritikalitaet", "kritikalität", "criticality",
                    "kritisch"},
    "ict_provider": {"ictdienstleister", "dienstleister", "provider",
                     "ictprovider", "drittanbieter"},
    "register_entry": {"registereintrag", "register", "registerentry",
                       "iminformationsregister"},
}

FINDING_COLUMNS = [
    "id", "control", "type", "se_auftrag", "application", "bearbeiter",
    "verantwortlicher", "created", "age_days", "due_date",
    "aging_bucket", "expected", "actual", "severity", "status",
    "first_seen", "control_date", "rulebook_version", "note",
]

DEFAULT_REQUIRED_DOCUMENTS = [
    "Architektur", "Sicherheit", "Testkonzept", "Freigabe",
]
DEFAULT_REQUIRED_SECTIONS = [
    "Ziel", "Architektur", "Sicherheit", "Test", "Freigabe",
]
DEFAULT_PLACEHOLDERS = ["tbd", "todo", "lorem ipsum", "xxx", "platzhalter"]


class SEError(ValueError):
    """Raised for malformed exports, rule files or previous findings."""


def _csv_dialect(text: str) -> csv.Dialect:
    """Deterministic delimiter choice from the header line.

    csv.Sniffer is fragile on German exports whose document-list
    column contains semicolons inside quotes; counting delimiters
    in the header line is predictable and testable.
    """
    first = text.splitlines()[0] if text.splitlines() else ""
    counts = {d: first.count(d) for d in (";", ",", "\t")}
    delimiter = max(counts, key=lambda d: counts[d])
    if counts[delimiter] == 0:
        delimiter = ";"

    class _Dialect(csv.excel):
        pass
    _Dialect.delimiter = delimiter
    return _Dialect()


def _normalize(text: Any) -> str:
    """Fold a header/token for tolerant matching."""
    value = unicodedata.normalize("NFKD", str(text or ""))
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = value.replace("ß", "ss").lower()
    return re.sub(r"[^a-z0-9]", "", value)


def add_months(day: date, months: int) -> date:
    """Add calendar months, clamping the day (31 Jan + 1m -> 28/29 Feb)."""
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    last_day = (next_month - date(year, month, 1)).days
    return date(year, month, min(day.day, last_day))


def aging_bucket(created: date, as_of: date) -> str:
    """Aging bucket by calendar months: 0-1, 1-3, 3-6, 6-12, >12."""
    for limit, label in ((1, "0-1"), (3, "1-3"), (6, "3-6"),
                         (12, "6-12")):
        if as_of <= add_months(created, limit):
            return label
    return ">12"


@dataclass(frozen=True)
class SEConfig:
    """YAML-configurable quantitative + triage rules (C1)."""

    control: str = "Quantitätsprüfung SE-Aufträge"
    age_gt_months: int = 3
    # Documents are due at closure or after this many calendar
    # months, whichever comes first.  Assumption to confirm with
    # the control team (see docs/phases.md): without a due date,
    # every brand-new order would be a document finding.  Set to
    # 0 to flag missing documents immediately.
    document_due_months: int = 3
    required_documents: tuple[str, ...] = tuple(DEFAULT_REQUIRED_DOCUMENTS)
    severity_age: str = "high"
    severity_documents: str = "high"
    severity_qualitative: str = "medium"
    required_sections: tuple[str, ...] = tuple(DEFAULT_REQUIRED_SECTIONS)
    placeholder_texts: tuple[str, ...] = tuple(DEFAULT_PLACEHOLDERS)
    approval_section: str = "Freigabe"
    # Rulebook/template version qualitative checks are matched
    # against. Recorded on every finding/evidence pack so a later
    # reviewer knows which SE-Prozess version applied. The exact
    # internal version must be confirmed with the owning team.
    rulebook_version: str = (
        "SE-Prozess template v1 (version to confirm with team)")
    # DORA/ECB-derived controls (docs/dora-ecb-controls.md).
    four_eyes: bool = True
    severity_four_eyes: str = "high"
    # (evidence name, max age months, criticalities it applies to)
    evidence_freshness: tuple[tuple[str, int, tuple[str, ...]], ...] = (
        ("Sicherheitstest", 12, ("kritisch",)),
        ("Backuptest", 12, ("kritisch",)),
    )
    severity_evidence: str = "high"
    third_party_register_required: bool = True
    severity_third_party: str = "high"

    def __post_init__(self) -> None:
        for name in ("age_gt_months", "document_due_months"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) \
                    or value < 0:
                raise SEError(f"{name} must be a non-negative integer")
        for name in ("severity_age", "severity_documents",
                     "severity_qualitative", "severity_four_eyes",
                     "severity_evidence", "severity_third_party"):
            if getattr(self, name) not in SEVERITIES:
                raise SEError(
                    f"{name} must be one of {', '.join(SEVERITIES)}"
                )
        if not self.required_documents:
            raise SEError("required_documents must not be empty")
        for name in ("required_documents", "required_sections"):
            values = getattr(self, name)
            if not values or not all(
                    isinstance(v, str) and v.strip() for v in values):
                raise SEError(f"{name} must be non-empty strings")
            if len({_normalize(v) for v in values}) != len(values):
                raise SEError(f"{name} contains duplicates")
        if not str(self.control).strip():
            raise SEError("control must not be empty")
        for ev_name, ev_months, _crit in self.evidence_freshness:
            if not str(ev_name).strip() or not isinstance(ev_months, int) \
                    or isinstance(ev_months, bool) or ev_months <= 0:
                raise SEError("evidence_freshness entries need a name "
                              "and positive max_age_months")
        if not str(self.approval_section).strip():
            raise SEError("approval_section must not be empty")
        if not str(self.rulebook_version).strip():
            raise SEError("rulebook_version must not be empty")


def load_se_config(path: str | Path | None) -> SEConfig:
    """Load SE rules from YAML, or return defaults when path is None.

    Accepted shape::

        se_auftraege:
          control: "Quantitätsprüfung SE-Aufträge"
          age_gt_months: 3
          required_documents: [Architektur, Sicherheit, Testkonzept]
          qualitative:
            required_sections: [Ziel, Architektur, Sicherheit, Test]
            placeholder_texts: [tbd, todo]
            approval_section: Freigabe

    Unknown keys fail loudly — a typo must never silently skip a rule.
    """
    if path is None:
        return SEConfig()
    path = Path(path)
    if not path.is_file():
        raise SEError(f"SE rule file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise SEError(f"SE rule file {path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise SEError(f"SE rule file {path}: expected a mapping")
    raw = data.get("se_auftraege", data)
    if not isinstance(raw, dict):
        raise SEError(f"SE rule file {path}: 'se_auftraege' must be a mapping")
    qualitative = raw.get("qualitative") or {}
    if not isinstance(qualitative, dict):
        raise SEError(f"SE rule file {path}: 'qualitative' must be a mapping")
    allowed = {
        "control", "age_gt_months", "document_due_months",
        "required_documents", "severity_age",
        "severity_documents", "severity_qualitative", "qualitative",
        "version", "workflow", "four_eyes", "severity_four_eyes",
        "evidence_freshness", "severity_evidence", "third_party",
        "severity_third_party",
    }
    unknown = set(raw) - allowed
    if unknown:
        raise SEError(
            f"SE rule file {path}: unknown key(s): {', '.join(sorted(unknown))}"
        )
    unknown_q = set(qualitative) - {
        "required_sections", "placeholder_texts", "approval_section",
        "rulebook_version",
    }
    if unknown_q:
        raise SEError(
            f"SE rule file {path}: unknown qualitative key(s): "
            f"{', '.join(sorted(unknown_q))}"
        )

    def _str_list(value: Any, key: str) -> tuple[str, ...] | None:
        if value is None:
            return None
        if not isinstance(value, list) or not all(
            isinstance(v, str) and v.strip() for v in value
        ):
            raise SEError(f"SE rule file {path}: '{key}' must be a list "
                          "of non-empty strings")
        return tuple(value)

    evidence_raw = raw.get("evidence_freshness")
    evidence = None
    if evidence_raw is not None:
        if not isinstance(evidence_raw, list):
            raise SEError(f"SE rule file {path}: 'evidence_freshness' "
                          "must be a list")
        parsed = []
        for item in evidence_raw:
            if not isinstance(item, dict) or set(item) - {
                    "name", "max_age_months", "criticalities"}:
                raise SEError(f"SE rule file {path}: evidence_freshness "
                              "entries need name/max_age_months/"
                              "criticalities only")
            crit = item.get("criticalities") or []
            if not isinstance(crit, list) or not all(
                    isinstance(c, str) for c in crit):
                raise SEError(f"SE rule file {path}: criticalities "
                              "must be a list of strings")
            parsed.append((str(item.get("name", "")),
                           item.get("max_age_months"), tuple(crit)))
        evidence = tuple(parsed)
    third = raw.get("third_party") or {}
    if not isinstance(third, dict) or set(third) - {"register_required"}:
        raise SEError(f"SE rule file {path}: 'third_party' may only "
                      "contain register_required")
    defaults = SEConfig()
    return SEConfig(
        control=str(raw.get("control", defaults.control)),
        age_gt_months=raw.get("age_gt_months", defaults.age_gt_months),
        document_due_months=raw.get(
            "document_due_months", defaults.document_due_months),
        required_documents=(
            _str_list(raw.get("required_documents"), "required_documents")
            or defaults.required_documents
        ),
        severity_age=raw.get("severity_age", defaults.severity_age),
        severity_documents=raw.get(
            "severity_documents", defaults.severity_documents
        ),
        severity_qualitative=raw.get(
            "severity_qualitative", defaults.severity_qualitative
        ),
        required_sections=(
            _str_list(qualitative.get("required_sections"),
                      "required_sections")
            or defaults.required_sections
        ),
        placeholder_texts=(
            _str_list(qualitative.get("placeholder_texts"),
                      "placeholder_texts")
            or defaults.placeholder_texts
        ),
        approval_section=str(
            qualitative.get("approval_section", defaults.approval_section)
        ),
        rulebook_version=str(
            qualitative.get("rulebook_version",
                            defaults.rulebook_version)
        ),
        four_eyes=bool(raw.get("four_eyes", defaults.four_eyes)),
        severity_four_eyes=raw.get(
            "severity_four_eyes", defaults.severity_four_eyes),
        evidence_freshness=(evidence if evidence is not None
                            else defaults.evidence_freshness),
        severity_evidence=raw.get(
            "severity_evidence", defaults.severity_evidence),
        third_party_register_required=bool(third.get(
            "register_required",
            defaults.third_party_register_required)),
        severity_third_party=raw.get(
            "severity_third_party", defaults.severity_third_party),
    )


@dataclass(frozen=True)
class SEAuftrag:
    """One row of an SE-Auftrag export, normalised."""

    se_id: str
    application: str = ""
    bearbeiter: str = ""
    verantwortlicher: str = ""
    created: date | None = None
    status: str = ""
    documents: tuple[str, ...] = ()
    control: str = ""
    control_date: str = ""
    freigeber: str = ""
    criticality: str = ""
    ict_provider: str = ""
    register_entry: str = ""
    # (evidence name, date or None) for columns present in export
    evidence_dates: tuple[tuple[str, date | None], ...] = ()

    @property
    def status_kind(self) -> str:
        """closed | open | cancelled | unknown (never guessed)."""
        value = self.status.strip().lower()
        if value in CLOSED_STATUSES:
            return "closed"
        if value in CANCELLED_STATUSES:
            return "cancelled"
        if value in OPEN_STATUSES:
            return "open"
        return "unknown"

    @property
    def is_closed(self) -> bool:
        return self.status_kind == "closed"

    @property
    def is_cancelled(self) -> bool:
        return self.status_kind == "cancelled"

    def _has_document(self, required_doc: str) -> bool:
        # Real exports carry file names like
        # "Architektur_SE-123_v2.pdf", not the bare type name.
        # Match when the required type appears inside the uploaded
        # name (normalised), e.g. sicherheit in sicherheitskonzept.
        needle = _normalize(required_doc)
        return any(needle in _normalize(d) for d in self.documents)

    def present_documents(self, required: tuple[str, ...]) -> list[str]:
        return [d for d in required if self._has_document(d)]

    def missing_documents(self, required: tuple[str, ...]) -> list[str]:
        return [d for d in required if not self._has_document(d)]


@dataclass(frozen=True)
class Auffaelligkeit:
    """One finding, in the columns a follow-up board needs (C2/B1)."""

    id: str
    control: str
    type: str  # "quantitative" | "qualitative-triage"
    se_auftrag: str
    application: str = ""
    bearbeiter: str = ""
    verantwortlicher: str = ""
    created: str = ""
    age_days: int | None = None
    due_date: str = ""
    aging_bucket: str = ""
    expected: str = ""
    actual: str = ""
    severity: str = "high"
    status: str = "open"  # open | closed | verified
    first_seen: str = ""
    control_date: str = ""
    rulebook_version: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _parse_date(value: Any, context: str) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d",
                "%d.%m.%y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    raise SEError(f"{context}: cannot parse date {value!r} "
                  "(expected YYYY-MM-DD or DD.MM.YYYY)")


def _split_documents(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value if str(v).strip()]
    return [p.strip() for p in re.split(r"[;|,]", str(value)) if p.strip()]


def _rows_to_orders(
    headers: list[Any], rows: list[list[Any]], config: SEConfig,
    source: str,
) -> list[SEAuftrag]:
    """Map raw rows to SEAuftrag via tolerant header matching (A1).

    Document presence can come from a ``documents`` list column and/or
    one column per required document (header = document name, or
    ``Dok <name>`` / ``doc_<name>``) with ja/yes/x/1/vorhanden values.
    """
    field_by_col: dict[int, str] = {}
    doc_by_col: dict[int, str] = {}
    evidence_by_col: dict[int, str] = {}
    evidence_norm = {_normalize(n): n
                     for n, _m, _c in config.evidence_freshness}
    required_norm = {_normalize(d): d for d in config.required_documents}
    for index, header in enumerate(headers):
        norm = _normalize(header)
        if not norm:
            continue
        for field_name, aliases in _HEADER_ALIASES.items():
            if norm in {_normalize(a) for a in aliases}:
                if field_name in field_by_col.values():
                    raise SEError(
                        f"{source}: duplicate column for {field_name!r} "
                        f"(header {header!r}); refusing to guess")
                field_by_col[index] = field_name
                break
        else:
            # Per-document column: "Architektur", "Dok Architektur",
            # "doc_architektur", "Dokument Sicherheit", ...
            stripped = re.sub(r"^(dok|doc|dokument)", "", norm)
            ev_match = [orig for en, orig in evidence_norm.items()
                        if en in norm]
            if ev_match:
                evidence_by_col[index] = ev_match[0]
            elif norm in required_norm:
                doc_by_col[index] = required_norm[norm]
            elif stripped in required_norm:
                doc_by_col[index] = required_norm[stripped]
    if "se_id" not in field_by_col.values():
        raise SEError(
            f"{source}: no SE-Auftrag id column found "
            f"(headers: {[str(h) for h in headers]}). Expected e.g. "
            "'SE-Auftragsnummer', 'SE-Auftrag' or 'id'."
        )
    orders: list[SEAuftrag] = []
    for row_number, row in enumerate(rows, start=2):
        values: dict[str, Any] = {}
        documents: list[str] = []
        evidence: list[tuple[str, date | None]] = []
        for index, value in enumerate(row):
            if index in field_by_col:
                values[field_by_col[index]] = value
            if index in doc_by_col and str(value or "").strip().lower() \
                    in _TRUE_VALUES:
                documents.append(doc_by_col[index])
            if index in evidence_by_col:
                evidence.append((evidence_by_col[index], _parse_date(
                    value, f"{source} row {row_number}")))
        se_id = str(values.get("se_id") or "").strip()
        if not se_id:
            continue  # blank separator row in the export
        documents.extend(_split_documents(values.get("documents")))
        # De-duplicate, keep order.
        documents = list(dict.fromkeys(documents))
        orders.append(SEAuftrag(
            se_id=se_id,
            application=str(values.get("application") or "").strip(),
            bearbeiter=str(values.get("bearbeiter") or "").strip(),
            verantwortlicher=str(
                values.get("verantwortlicher") or "").strip(),
            created=_parse_date(
                values.get("created"), f"{source} row {row_number}"),
            status=str(values.get("status") or "").strip(),
            documents=tuple(documents),
            control=str(values.get("control") or "").strip(),
            control_date=str(values.get("control_date") or "").strip(),
            freigeber=str(values.get("freigeber") or "").strip(),
            criticality=str(values.get("criticality") or "").strip(),
            ict_provider=str(values.get("ict_provider") or "").strip(),
            register_entry=str(
                values.get("register_entry") or "").strip(),
            evidence_dates=tuple(evidence),
        ))
    seen: set[str] = set()
    duplicates: list[str] = []
    for order in orders:
        if order.se_id in seen and order.se_id not in duplicates:
            duplicates.append(order.se_id)
        seen.add(order.se_id)
    if duplicates:
        raise SEError(
            f"{source}: duplicate SE-Auftrag id(s): "
            f"{', '.join(sorted(duplicates)[:10])}. "
            "Refusing to guess which row is authoritative.")
    return orders


def load_export(
    path: str | Path, config: SEConfig | None = None,
) -> list[SEAuftrag]:
    """Load an SE-Auftrag export (.csv or .xlsx/.xlsm), read-only (A1)."""
    config = config or SEConfig()
    path = Path(path)
    if not path.is_file():
        raise SEError(f"Export file not found: {path}")
    if path.stat().st_size > MAX_EXPORT_BYTES:
        raise SEError(f"{path}: export too large "
                      f"({path.stat().st_size} bytes, limit "
                      f"{MAX_EXPORT_BYTES})")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        raw_bytes = path.read_bytes()
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            # German Excel exports are often cp1252; umlauts in
            # Bearbeiter names must not crash the control.
            text = raw_bytes.decode("cp1252")
        dialect = _csv_dialect(text)
        # StringIO, not splitlines: quoted fields may contain
        # newlines and must survive parsing.
        reader = csv.reader(io.StringIO(text), dialect)
        rows = [row for row in reader if any(c.strip() for c in row)]
        if not rows:
            raise SEError(f"{path}: empty CSV export")
        return _rows_to_orders(rows[0], rows[1:], config, str(path))
    if suffix in {".xlsx", ".xlsm"}:
        try:
            with zipfile.ZipFile(path) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_ZIP_ENTRIES or sum(
                        i.file_size for i in infos) > MAX_ZIP_UNCOMPRESSED:
                    raise SEError(f"{path}: Excel zip too large "
                                  "(possible zip bomb)")
        except zipfile.BadZipFile as exc:
            raise SEError(f"{path}: corrupt Excel file") from exc
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook[workbook.sheetnames[0]]
            raw = [list(row) for row in sheet.iter_rows(values_only=True)]
        finally:
            workbook.close()
        raw = [r for r in raw if any(c is not None and str(c).strip()
                                      for c in r)]
        if not raw:
            raise SEError(f"{path}: empty Excel export")
        return _rows_to_orders(raw[0], raw[1:], config, str(path))
    raise SEError(f"{path}: unsupported export type {suffix!r} "
                  "(expected .csv or .xlsx)")


def _finding_base(
    order: SEAuftrag, config: SEConfig, as_of: date,
    first_seen: dict[str, str] | None,
) -> dict[str, Any]:
    age_days = (as_of - order.created).days if order.created else None
    due = (add_months(order.created, config.age_gt_months)
           if order.created else None)
    return {
        "control": order.control or config.control,
        "se_auftrag": order.se_id,
        "application": order.application,
        "bearbeiter": order.bearbeiter,
        "verantwortlicher": order.verantwortlicher,
        "created": order.created.isoformat() if order.created else "",
        "age_days": age_days,
        "due_date": due.isoformat() if due else "",
        "aging_bucket": (aging_bucket(order.created, as_of)
                         if order.created else ""),
        "first_seen": (first_seen or {}).get(order.se_id,
                                             as_of.isoformat()),
        "control_date": order.control_date or as_of.isoformat(),
        "rulebook_version": config.rulebook_version,
    }


def run_se_checks(
    orders: list[SEAuftrag],
    config: SEConfig | None = None,
    as_of: date | None = None,
    first_seen: dict[str, str] | None = None,
) -> list[Auffaelligkeit]:
    """Quantitative checks: age > threshold (A3) + missing docs (A4).

    Boundary: an SE-Auftrag created exactly ``age_gt_months`` calendar
    months before ``as_of`` is due that day, not overdue — no finding.
    One day later it is an Auffälligkeit.

    Closed orders: no age finding (the work is done), but missing
    required documents are still flagged. Reason: the quantitative
    control asks "are all documents uploaded?"; closing an order must
    not hide a document gap, and the re-check before closing
    (:func:`verify_findings`) requires closed *and* complete.

    Open orders: missing documents are flagged once the document
    due date (``document_due_months`` after creation) has passed.
    Before that, documents may legitimately still be in progress;
    flagging every new order would flood the board with noise.
    This due-date assumption must be confirmed with the team that
    owns the control; set ``document_due_months: 0`` for immediate
    flagging.
    """
    config = config or SEConfig()
    as_of = as_of or date.today()
    findings: list[Auffaelligkeit] = []
    seen_ids: Counter[str] = Counter()
    seen_evidence: set[tuple[str, str]] = set()
    seen_third: set[tuple[str, str]] = set()
    for order in orders:
        base = _finding_base(order, config, as_of, first_seen)
        problems = []
        if order.status_kind == "unknown":
            problems.append(
                f"unknown/empty status {order.status!r}; cannot tell "
                "open from closed, team must confirm status names")
        if order.created is None:
            problems.append("missing creation date; age and document "
                            "due date cannot be checked")
        elif order.created > as_of:
            problems.append(
                f"creation date {order.created.isoformat()} is after "
                f"control date {as_of.isoformat()}")
        if problems:
            findings.append(Auffaelligkeit(
                id=f"AFF-{order.se_id}-DATA", type="data-quality",
                expected="known status and plausible creation date",
                actual="; ".join(problems),
                severity="medium", **base))
            continue
        if order.is_cancelled:
            continue  # terminal; assumption documented, confirm w/ team

        def make_id(suffix: str, se_id: str = order.se_id) -> str:
            raw = f"AFF-{se_id}-{suffix}"
            seen_ids[raw] += 1
            return raw if seen_ids[raw] == 1 else f"{raw}-{seen_ids[raw]}"

        if order.created and not order.is_closed:
            due = add_months(order.created, config.age_gt_months)
            if as_of > due:
                findings.append(Auffaelligkeit(
                    id=make_id("AGE"), type="quantitative",
                    expected=(f"closed within {config.age_gt_months} "
                              f"months (by {due.isoformat()})"),
                    actual=(f"still open ({order.status or 'no status'}), "
                            f"age {base['age_days']} days"),
                    severity=config.severity_age, **base,
                ))
        missing = order.missing_documents(config.required_documents)
        documents_due = order.is_closed or (
            order.created is not None and as_of > add_months(
                order.created, config.document_due_months))
        if missing and documents_due:
            findings.append(Auffaelligkeit(
                id=make_id("DOCS"), type="quantitative",
                expected=("required documents uploaded: "
                          + ", ".join(config.required_documents)),
                actual="missing: " + ", ".join(missing),
                severity=config.severity_documents, **base,
            ))
        # Four-eyes / segregation of duties (DORA Art. 9, EBA ICT):
        # approver must not be the person who did the work.
        if config.four_eyes and order.freigeber and order.bearbeiter \
                and _normalize(order.freigeber) == _normalize(
                    order.bearbeiter):
            findings.append(Auffaelligkeit(
                id=make_id("FOUR-EYES"), type="quantitative",
                expected="Freigeber different from Bearbeiter "
                         "(four-eyes principle)",
                actual=f"Bearbeiter and Freigeber both "
                       f"{order.bearbeiter!r}",
                severity=config.severity_four_eyes, **base))
        # Evidence freshness (DORA Art. 24-25 testing, Art. 11-12
        # backup/recovery): only where export carries the column.
        ev_dates = dict(order.evidence_dates)
        for ev_name, max_months, crits in config.evidence_freshness:
            if ev_name not in ev_dates:
                continue
            if crits and _normalize(order.criticality) not in {
                    _normalize(c) for c in crits}:
                continue
            ev_date = ev_dates[ev_name]
            # Evidence is application-level: one finding per
            # application + evidence type, not per SE-Auftrag.
            ev_key = (_normalize(order.application), ev_name)
            if ev_key in seen_evidence:
                continue
            seen_evidence.add(ev_key)
            if ev_date is None or as_of > add_months(ev_date, max_months):
                findings.append(Auffaelligkeit(
                    id=make_id("EVIDENCE-" + _normalize(ev_name).upper()),
                    type="quantitative",
                    expected=f"{ev_name} evidence not older than "
                             f"{max_months} months",
                    actual=(f"{ev_name} evidence "
                            + (ev_date.isoformat() if ev_date
                               else "missing")),
                    severity=config.severity_evidence, **base))
        # ICT third-party register (DORA Art. 28): provider named
        # but no register entry recorded.
        third_key = (_normalize(order.application),
                     _normalize(order.ict_provider))
        if config.third_party_register_required and order.ict_provider \
                and third_key not in seen_third \
                and order.register_entry.strip().lower() \
                not in _TRUE_VALUES:
            seen_third.add(third_key)
            findings.append(Auffaelligkeit(
                id=make_id("THIRD-PARTY"), type="quantitative",
                expected="ICT provider in register of information "
                         "(DORA Art. 28)",
                actual=f"provider {order.ict_provider!r}, register "
                       f"entry {order.register_entry or 'missing'!r}",
                severity=config.severity_third_party, **base))
    findings.sort(key=lambda f: f.id)
    return findings


def completeness_matrix(
    orders: list[SEAuftrag], config: SEConfig | None = None,
) -> list[dict[str, str]]:
    """Required-document present/missing matrix per SE-Auftrag (B3)."""
    config = config or SEConfig()
    rows: list[dict[str, str]] = []
    for order in orders:
        present = {_normalize(d)
                   for d in order.present_documents(config.required_documents)}
        row = {
            "se_auftrag": order.se_id,
            "application": order.application,
            "bearbeiter": order.bearbeiter,
            "status": order.status,
        }
        for document in config.required_documents:
            row[document] = ("present" if _normalize(document) in present
                             else "missing")
        rows.append(row)
    return rows


# --- Qualitative triage: flag-only, human decides (A16/B6) -----------

@dataclass(frozen=True)
class DocumentExtract:
    """Metadata/text extract of one document, for triage only."""

    se_id: str
    document: str
    text: str = ""
    sections: tuple[str, ...] = ()
    application: str = ""
    bearbeiter: str = ""
    verantwortlicher: str = ""


@dataclass(frozen=True)
class TriageResult:
    """Triage outcome. ``decision`` is never a pass — by design."""

    se_id: str
    document: str
    flags: tuple[str, ...]
    decision: str = "human review required"


def triage_document(
    extract: DocumentExtract, config: SEConfig | None = None,
) -> TriageResult:
    """Pre-check one document extract against template signals.

    Flags: empty text, missing required section/heading, placeholder
    text, missing approval section. Even with no flags the decision
    stays "human review required" — triage can mark, never judge.
    """
    config = config or SEConfig()
    flags: list[str] = []
    text = extract.text or ""
    haystack = _normalize(text + " " + " ".join(extract.sections))
    if not text.strip() and not extract.sections:
        flags.append("empty document (no text, no sections)")
    for section in config.required_sections:
        if _normalize(section) not in haystack:
            flags.append(f"missing required section: {section}")
    lowered = text.lower()
    for placeholder in config.placeholder_texts:
        if placeholder.lower() in lowered:
            flags.append(f"placeholder text found: {placeholder!r}")
    if _normalize(config.approval_section) not in haystack:
        flags.append(
            f"missing approval section: {config.approval_section}")
    # De-duplicate (approval section is usually also a required one).
    flags = list(dict.fromkeys(flags))
    return TriageResult(extract.se_id, extract.document, tuple(flags))


def triage_findings(
    extracts: list[DocumentExtract],
    config: SEConfig | None = None,
    as_of: date | None = None,
) -> list[Auffaelligkeit]:
    """Auffälligkeiten for flagged extracts; clean ones get no finding
    but also no pass — they simply stay with the human reviewer."""
    config = config or SEConfig()
    as_of = as_of or date.today()
    findings: list[Auffaelligkeit] = []
    seen_ids: Counter[str] = Counter()
    for extract in extracts:
        result = triage_document(extract, config)
        if not result.flags:
            continue
        raw_id = f"AFF-{extract.se_id}-QUAL-{_normalize(extract.document)}"
        seen_ids[raw_id] += 1
        findings.append(Auffaelligkeit(
            id=raw_id if seen_ids[raw_id] == 1
            else f"{raw_id}-{seen_ids[raw_id]}",
            control="Qualitätsprüfung (Triage, Mensch entscheidet)",
            type="qualitative-triage",
            se_auftrag=extract.se_id,
            application=extract.application,
            bearbeiter=extract.bearbeiter,
            verantwortlicher=extract.verantwortlicher,
            expected=("template sections present, no placeholder, "
                      "approval section present — human review required"),
            actual="; ".join(result.flags) + " — human review required",
            severity=config.severity_qualitative,
            first_seen=as_of.isoformat(),
            control_date=as_of.isoformat(),
            rulebook_version=config.rulebook_version,
            note="Triage only: automation marks, a human decides. "
                 "No content judgement, no auto-pass.",
        ))
    return findings


def load_document_extracts(path: str | Path) -> list[DocumentExtract]:
    """Load qualitative extracts from CSV.

    Columns (German/English): se_auftrag/id, dokument/document,
    text, abschnitte/sections (';'-separated), anwendung/application,
    bearbeiter, verantwortlicher/responsible.
    """
    path = Path(path)
    if not path.is_file():
        raise SEError(f"Document extract file not found: {path}")
    raw_bytes = path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("cp1252")
    dialect = _csv_dialect(text)
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise SEError(f"{path}: empty document extract CSV")
    extracts: list[DocumentExtract] = []
    for raw in reader:
        row = {_normalize(k): (v or "").strip()
               for k, v in raw.items() if k}
        se_id = row.get("seauftrag") or row.get("id") or row.get("seid")
        if not se_id:
            continue
        sections = tuple(
            s.strip() for s in re.split(
                r"[;|]", row.get("abschnitte") or row.get("sections") or "")
            if s.strip()
        )
        extracts.append(DocumentExtract(
            se_id=se_id,
            document=row.get("dokument") or row.get("document") or "",
            text=row.get("text") or "",
            sections=sections,
            application=row.get("anwendung") or row.get("application", ""),
            bearbeiter=row.get("bearbeiter", ""),
            verantwortlicher=(row.get("verantwortlicher")
                              or row.get("responsible", "")),
        ))
    return extracts


# --- Re-check before closing: never blind-close (A9) ------------------

def verify_findings(
    previous: list[Auffaelligkeit],
    fresh_orders: list[SEAuftrag],
    config: SEConfig | None = None,
    as_of: date | None = None,
) -> list[Auffaelligkeit]:
    """Verify previous Auffälligkeiten against a fresh export (A9).

    A quantitative finding becomes ``verified`` only if the fresh
    export shows its SE-Auftrag closed **and** all required documents
    present. In every other case it stays ``open`` with the reason in
    ``note``: not in fresh export, still open, or documents still
    missing. Qualitative-triage findings are never verified by an
    export alone — a human must look at the document.
    """
    config = config or SEConfig()
    as_of = as_of or date.today()
    fresh = {order.se_id: order for order in fresh_orders}
    verified: list[Auffaelligkeit] = []
    for finding in previous:
        # Even previously verified findings are re-checked: an order
        # can be reopened, and a stale "verified" must not survive.

        if finding.type == "qualitative-triage":
            verified.append(replace(
                finding, status="open",
                note="Not verified: qualitative triage needs a human "
                     "document review, an export cannot close it.",
            ))
            continue
        order = fresh.get(finding.se_auftrag)
        if order is None:
            verified.append(replace(
                finding, status="open",
                note=(f"Not verified on {as_of.isoformat()}: SE-Auftrag "
                      "not found in fresh export."),
            ))
            continue
        missing = order.missing_documents(config.required_documents)
        if order.is_cancelled:
            verified.append(replace(
                finding, status="verified",
                note=(f"Verified on {as_of.isoformat()}: fresh export "
                      "shows cancelled/storniert (terminal status; "
                      "assumption to confirm with the team)."),
            ))
        elif order.is_closed and not missing:
            verified.append(replace(
                finding, status="verified",
                note=(f"Verified on {as_of.isoformat()}: fresh export "
                      "shows closed and documents complete."),
            ))
        elif not order.is_closed:
            verified.append(replace(
                finding, status="open",
                note=(f"Not verified on {as_of.isoformat()}: SE-Auftrag "
                      f"still open ({order.status or 'no status'})."),
            ))
        else:
            verified.append(replace(
                finding, status="open",
                note=(f"Not verified on {as_of.isoformat()}: closed but "
                      f"documents still missing: {', '.join(missing)}."),
            ))
    return verified


def load_previous_findings(path: str | Path) -> list[Auffaelligkeit]:
    """Load a previous findings JSON written by this tool."""
    path = Path(path)
    if not path.is_file():
        raise SEError(f"Previous findings file not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SEError(f"{path}: not valid JSON: {exc}") from exc
    raw = data.get("findings") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise SEError(f"{path}: expected a findings list")
    findings: list[Auffaelligkeit] = []
    known = set(FINDING_COLUMNS)
    required = {"id", "control", "type", "se_auftrag"}
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise SEError(f"{path}: finding entries must be objects")
        missing_keys = required - set(item)
        if missing_keys:
            raise SEError(
                f"{path}: finding #{index} missing "
                f"{', '.join(sorted(missing_keys))}")
        if item.get("type") not in {
                "quantitative", "qualitative-triage", "data-quality"}:
            raise SEError(f"{path}: finding #{index} unknown type "
                          f"{item.get('type')!r}")
        if item.get("status", "open") not in {
                "open", "closed", "verified"}:
            raise SEError(f"{path}: finding #{index} unknown status "
                          f"{item.get('status')!r}")
        findings.append(Auffaelligkeit(**{
            k: v for k, v in item.items() if k in known
        }))
    return findings


# --- Output: Auffälligkeiten Excel + summary + JSON (A2/C2/B5) -------

def summary_counts(
    findings: list[Auffaelligkeit],
) -> dict[str, dict[str, int]]:
    """Counts by Bearbeiter/application/control/status/age/severity."""
    dimensions = {
        "by_bearbeiter": "bearbeiter",
        "by_application": "application",
        "by_control": "control",
        "by_status": "status",
        "by_aging_bucket": "aging_bucket",
        "by_severity": "severity",
        "by_type": "type",
    }
    summary: dict[str, dict[str, int]] = {}
    for label, attribute in dimensions.items():
        counter = Counter(
            str(getattr(f, attribute) or "(empty)") for f in findings
        )
        summary[label] = dict(sorted(counter.items()))
    return summary


def render_se_json(
    findings: list[Auffaelligkeit],
    source_name: str,
    config: SEConfig,
    as_of: date,
    order_count: int,
) -> dict[str, Any]:
    return {
        "tool": "excel_controls.se_auftraege",
        "generated_at": datetime.now().astimezone().isoformat(),
        "source_export": source_name,
        "as_of": as_of.isoformat(),
        "order_count": order_count,
        "control": config.control,
        "age_gt_months": config.age_gt_months,
        "document_due_months": config.document_due_months,
        "required_documents": list(config.required_documents),
        "rulebook_version": config.rulebook_version,
        "required_sections": list(config.required_sections),
        "finding_count": len(findings),
        "open_count": sum(1 for f in findings if f.status == "open"),
        "summary": summary_counts(findings),
        "findings": [f.to_dict() for f in findings],
        "note": ("Synthetic/lab data only. Qualitative triage flags "
                 "for human review; it never auto-passes a document."),
    }


_HEADER_FILL = PatternFill("solid", fgColor="D9E2F3")
_HEADER_FONT = Font(bold=True)


def _style_sheet(sheet: Any, widths: list[int]) -> None:
    sheet.freeze_panes = "A2"
    if sheet.max_row >= 1 and sheet.max_column >= 1:
        sheet.auto_filter.ref = (
            f"A1:{get_column_letter(sheet.max_column)}{sheet.max_row}"
        )
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cell in sheet[1]:
        cell.font = _HEADER_FONT
        cell.fill = _HEADER_FILL


def _excel_safe(value: Any) -> Any:
    """Neutralise spreadsheet formula injection in output cells.

    Export fields are untrusted text; a Bearbeiter named '=cmd|...'
    must land in the findings workbook as text, never as a formula.
    """
    if isinstance(value, str) and value.lstrip(" \t\r\n")[:1] in {
            "=", "+", "-", "@", "|"}:
        return "'" + value
    return value


def write_auffaelligkeiten_excel(
    findings: list[Auffaelligkeit],
    orders: list[SEAuftrag],
    config: SEConfig,
    path: str | Path,
) -> None:
    """Write Auffälligkeiten workbook: findings + summary + matrix."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Auffaelligkeiten"
    sheet.append(FINDING_COLUMNS)
    for finding in findings:
        data = finding.to_dict()
        sheet.append([_excel_safe(data[column])
                      for column in FINDING_COLUMNS])
    _style_sheet(sheet, [22, 30, 20, 14, 18, 16, 18, 12, 10, 12, 12,
                         42, 42, 10, 10, 12, 12, 30, 42])

    summary_sheet = workbook.create_sheet("Summary")
    summary_sheet.append(["dimension", "value", "count"])
    for dimension, counts in summary_counts(findings).items():
        for value, count in counts.items():
            summary_sheet.append(
                [dimension, _excel_safe(value), count])
    _style_sheet(summary_sheet, [22, 42, 10])

    matrix = completeness_matrix(orders, config)
    matrix_sheet = workbook.create_sheet("Dokumentenmatrix")
    matrix_columns = ["se_auftrag", "application", "bearbeiter", "status",
                      *config.required_documents]
    matrix_sheet.append(matrix_columns)
    for row in matrix:
        matrix_sheet.append([_excel_safe(row[column])
                             for column in matrix_columns])
    _style_sheet(matrix_sheet, [14, 18, 16, 14]
                 + [16] * len(config.required_documents))

    workbook.save(path)


@dataclass
class SEResult:
    findings: list[Auffaelligkeit] = field(default_factory=list)
    orders: list[SEAuftrag] = field(default_factory=list)
