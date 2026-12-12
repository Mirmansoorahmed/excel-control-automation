"""Real document-file opening for qualitative triage (flag-only).

The control team opens documents manually twice a year and checks them
against templates. This module does the mechanical pre-check on the
actual files — .pdf, .docx, .xlsx, .txt, .md — and flags template
signals (empty, missing sections, placeholder, missing approval,
no extractable text). It never judges content and never auto-passes:
even a clean file stays "human review required".

Safety: macros/formulas never execute, external links are never
fetched, zip-based formats (.docx/.xlsx) are guarded against zip
bombs, files above a size limit are flagged instead of parsed, and
manifest paths must stay under the manifest directory (no path
traversal). Corrupt/encrypted/unsupported files become triage
findings for a human, they do not crash the run.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .se_auftraege import (
    Auffaelligkeit,
    DocumentExtract,
    SEConfig,
    SEError,
    _csv_dialect,
    _normalize,
    triage_document,
)

MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MiB per document, configurable
MAX_ZIP_ENTRIES = 2_000
MAX_ZIP_UNCOMPRESSED = 200 * 1024 * 1024
SUPPORTED_SUFFIXES = {".pdf", ".docx", ".xlsx", ".txt", ".md"}


@dataclass(frozen=True)
class DocumentFile:
    """One real file mapped to an SE-Auftrag + document type."""

    se_id: str
    document: str
    path: Path
    application: str = ""
    bearbeiter: str = ""
    verantwortlicher: str = ""


@dataclass(frozen=True)
class ExtractedDocument:
    text: str
    sections: tuple[str, ...] = ()
    word_count: int = 0
    pages: int | None = None
    sheets: int | None = None
    error: str = ""  # non-empty -> flag for human, never pass


def _guard_zip(path: Path) -> str:
    """Return an error string if the zip looks like a bomb, else ''."""
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                return f"zip has {len(infos)} entries (limit {MAX_ZIP_ENTRIES})"
            total = sum(i.file_size for i in infos)
            if total > MAX_ZIP_UNCOMPRESSED:
                return (f"zip uncompressed size {total} bytes exceeds "
                        f"limit {MAX_ZIP_UNCOMPRESSED}")
    except zipfile.BadZipFile:
        return "corrupt zip container"
    return ""


def _extract_pdf(path: Path) -> ExtractedDocument:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ExtractedDocument(
            "", error="pypdf not installed; cannot extract PDF text")
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            # Try empty password only; never guess credentials.
            try:
                if reader.decrypt("") == 0:
                    return ExtractedDocument(
                        "", pages=len(reader.pages),
                        error="PDF is encrypted; human must open it")
            except Exception:
                return ExtractedDocument(
                    "", error="PDF is encrypted; human must open it")
        texts = []
        for page in reader.pages:
            texts.append(page.extract_text() or "")
        text = "\n".join(texts)
        return ExtractedDocument(
            text, word_count=len(text.split()), pages=len(reader.pages))
    except Exception as exc:  # corrupt PDF must flag, not crash the run
        return ExtractedDocument("", error=f"PDF unreadable: {exc}")


def _extract_docx(path: Path) -> ExtractedDocument:
    guard = _guard_zip(path)
    if guard:
        return ExtractedDocument("", error=guard)
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names:
                return ExtractedDocument(
                    "", error="docx without word/document.xml")
            xml = archive.read("word/document.xml")
            # Headings live in styles; paragraph text is enough for
            # template-section triage. External rels are never fetched.
        root = ElementTree.fromstring(xml)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs: list[str] = []
        headings: list[str] = []
        for para in root.iter(f"{{{ns['w']}}}p"):
            style = para.find(f".//{{{ns['w']}}}pStyle")
            style_val = ""
            if style is not None:
                style_val = style.get(f"{{{ns['w']}}}val", "")
            text = "".join(
                node.text or "" for node in para.iter(f"{{{ns['w']}}}t"))
            if text.strip():
                paragraphs.append(text.strip())
                if "heading" in style_val.lower() or \
                        "berschrift" in style_val.lower():
                    headings.append(text.strip())
        text = "\n".join(paragraphs)
        return ExtractedDocument(
            text, sections=tuple(headings), word_count=len(text.split()))
    except Exception as exc:
        return ExtractedDocument("", error=f"docx unreadable: {exc}")


def _extract_xlsx(path: Path) -> ExtractedDocument:
    guard = _guard_zip(path)
    if guard:
        return ExtractedDocument("", error=guard)
    try:
        from openpyxl import load_workbook
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            texts: list[str] = []
            for sheet in workbook.worksheets:
                texts.append(str(sheet.title))
                for row in sheet.iter_rows(values_only=True):
                    for value in row:
                        if isinstance(value, str) and value.strip():
                            texts.append(value.strip())
            text = "\n".join(texts)
            return ExtractedDocument(
                text, word_count=len(text.split()),
                sheets=len(workbook.sheetnames))
        finally:
            workbook.close()
    except Exception as exc:
        return ExtractedDocument("", error=f"xlsx unreadable: {exc}")


def extract_document(
    path: str | Path, max_bytes: int = MAX_FILE_BYTES,
) -> ExtractedDocument:
    """Extract text from one document file; errors become flags."""
    path = Path(path)
    if not path.is_file():
        return ExtractedDocument("", error=f"file not found: {path.name}")
    size = path.stat().st_size
    if size > max_bytes:
        return ExtractedDocument(
            "", error=f"file too large: {size} bytes (limit {max_bytes})")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        return ExtractedDocument(
            "", error=f"unsupported file type {suffix!r}; human must open it")
    if suffix == ".pdf":
        result = _extract_pdf(path)
    elif suffix == ".docx":
        result = _extract_docx(path)
    elif suffix == ".xlsx":
        result = _extract_xlsx(path)
    else:
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
        result = ExtractedDocument(text, word_count=len(text.split()))
    if not result.error and not result.text.strip():
        # Scanned-image PDF / empty file: no text layer to triage.
        return ExtractedDocument(
            result.text, result.sections, result.word_count,
            result.pages, result.sheets,
            error="no extractable text (empty or scanned image); "
                  "human must open it")
    return result


def load_document_manifest(path: str | Path) -> list[DocumentFile]:
    """Load manifest CSV mapping real files to SE-Auftrag/document.

    Columns: se_auftrag, dokument, pfad/path, anwendung, bearbeiter,
    verantwortlicher. Paths are resolved relative to the manifest
    directory and must stay under it (path-traversal guard).
    """
    path = Path(path)
    if not path.is_file():
        raise SEError(f"Document manifest not found: {path}")
    base = path.resolve().parent
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    dialect = _csv_dialect(text)
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise SEError(f"{path}: empty document manifest")
    files: list[DocumentFile] = []
    for raw_row in reader:
        row = {_normalize(k): (v or "").strip()
               for k, v in raw_row.items() if k}
        se_id = row.get("seauftrag") or row.get("id") or row.get("seid")
        rel = row.get("pfad") or row.get("path") or row.get("datei") \
            or row.get("file")
        if not se_id or not rel:
            continue
        resolved = (base / rel).resolve()
        if base not in resolved.parents and resolved != base:
            raise SEError(
                f"{path}: manifest path escapes manifest directory: {rel}")
        files.append(DocumentFile(
            se_id=se_id,
            document=row.get("dokument") or row.get("document") or "",
            path=resolved,
            application=row.get("anwendung") or row.get("application", ""),
            bearbeiter=row.get("bearbeiter", ""),
            verantwortlicher=(row.get("verantwortlicher")
                              or row.get("responsible", "")),
        ))
    if not files:
        raise SEError(f"{path}: no document rows in manifest")
    return files


def scan_document_dir(path: str | Path) -> list[DocumentFile]:
    """Scan a folder of files named ``SE-12345__Architektur.pdf``.

    The part before ``__`` is the SE-Auftrag id, the part after is
    the document type. Files not matching the pattern are included
    with empty ids so they get flagged, never silently skipped.
    """
    root = Path(path)
    if not root.is_dir():
        raise SEError(f"Document directory not found: {root}")
    files: list[DocumentFile] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_file():
            continue
        match = re.match(r"^(.+?)__(.+)$", entry.stem)
        if match:
            se_id, document = match.group(1), match.group(2)
        else:
            se_id, document = "", entry.stem
        files.append(DocumentFile(se_id, document, entry.resolve()))
    if not files:
        raise SEError(f"{root}: no files in document directory")
    return files


def document_file_findings(
    files: list[DocumentFile],
    config: SEConfig | None = None,
    as_of: date | None = None,
    max_bytes: int = MAX_FILE_BYTES,
) -> list[Auffaelligkeit]:
    """Triage real files; every problem is a flag, never a pass."""
    config = config or SEConfig()
    as_of = as_of or date.today()
    findings: list[Auffaelligkeit] = []
    seen: dict[str, int] = {}
    for doc_file in files:
        extracted = extract_document(doc_file.path, max_bytes)
        flags: list[str] = []
        if extracted.error:
            flags.append(extracted.error)
        else:
            result = triage_document(DocumentExtract(
                se_id=doc_file.se_id, document=doc_file.document,
                text=extracted.text, sections=extracted.sections,
                application=doc_file.application,
                bearbeiter=doc_file.bearbeiter,
                verantwortlicher=doc_file.verantwortlicher,
            ), config)
            flags.extend(result.flags)
            if extracted.word_count < 20:
                flags.append(
                    f"near-empty document ({extracted.word_count} words)")
        flags = list(dict.fromkeys(flags))
        if not flags:
            continue  # clean: no finding, and still no auto-pass
        meta = []
        if extracted.pages is not None:
            meta.append(f"{extracted.pages} page(s)")
        if extracted.sheets is not None:
            meta.append(f"{extracted.sheets} sheet(s)")
        meta.append(f"{extracted.word_count} words")
        raw_id = (f"AFF-{doc_file.se_id or 'UNKNOWN'}-QUAL-"
                  f"{_normalize(doc_file.document) or 'document'}")
        seen[raw_id] = seen.get(raw_id, 0) + 1
        finding_id = raw_id if seen[raw_id] == 1 else \
            f"{raw_id}-{seen[raw_id]}"
        findings.append(Auffaelligkeit(
            id=finding_id,
            control="Qualitätsprüfung (Triage, Mensch entscheidet)",
            type="qualitative-triage",
            se_auftrag=doc_file.se_id,
            application=doc_file.application,
            bearbeiter=doc_file.bearbeiter,
            verantwortlicher=doc_file.verantwortlicher,
            expected=("readable document, template sections present, "
                      "no placeholder, approval section present — "
                      "human review required"),
            actual="; ".join(flags) + " — human review required",
            severity=config.severity_qualitative,
            first_seen=as_of.isoformat(),
            control_date=as_of.isoformat(),
            rulebook_version=config.rulebook_version,
            note=(f"File {doc_file.path.name} ({', '.join(meta)}). "
                  "Triage only: automation opens and marks, a human "
                  "decides. No content judgement, no auto-pass."),
        ))
    return findings


def summarise_extracted(extracted: ExtractedDocument) -> dict[str, Any]:
    return {
        "word_count": extracted.word_count,
        "pages": extracted.pages,
        "sheets": extracted.sheets,
        "error": extracted.error,
    }
