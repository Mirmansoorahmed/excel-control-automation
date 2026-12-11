"""Real document-file triage: pdf/docx/xlsx/txt, flag-only."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demo"))

from generate_demo_documents import COMPLETE, write_docx, write_pdf  # noqa: E402

from excel_controls.documents import (  # noqa: E402
    DocumentFile,
    document_file_findings,
    extract_document,
    load_document_manifest,
    scan_document_dir,
)
from excel_controls.se_auftraege import SEConfig, SEError  # noqa: E402

AS_OF = date(2026, 12, 11)


def test_pdf_text_extracted_and_clean_not_flagged(tmp_path):
    path = tmp_path / "SE-1__Architektur.pdf"
    write_pdf(path, COMPLETE)
    extracted = extract_document(path)
    assert extracted.error == ""
    assert extracted.pages == 1
    assert "Architektur" in extracted.text
    findings = document_file_findings(
        [DocumentFile("SE-1", "Architektur", path)], SEConfig(), AS_OF)
    assert findings == []  # no flag, and still no auto-pass anywhere


def test_scanned_pdf_no_text_flagged_never_passed(tmp_path):
    path = tmp_path / "SE-2__Freigabe.pdf"
    write_pdf(path, "")
    findings = document_file_findings(
        [DocumentFile("SE-2", "Freigabe", path)], SEConfig(), AS_OF)
    assert len(findings) == 1
    assert "no extractable text" in findings[0].actual
    assert "human review required" in findings[0].actual


def test_docx_headings_and_placeholder(tmp_path):
    path = tmp_path / "SE-3__Architektur.docx"
    write_docx(path, "Ziel\nTBD\nArchitektur\nTODO\n")
    extracted = extract_document(path)
    assert "Ziel" in extracted.sections
    findings = document_file_findings(
        [DocumentFile("SE-3", "Architektur", path)], SEConfig(), AS_OF)
    assert len(findings) == 1
    assert "placeholder" in findings[0].actual


def test_corrupt_and_unsupported_flag_not_crash(tmp_path):
    bad = tmp_path / "SE-4__Sicherheit.pdf"
    bad.write_bytes(b"not a pdf at all")
    weird = tmp_path / "SE-5__Sicherheit.exe"
    weird.write_bytes(b"MZ")
    findings = document_file_findings(
        [DocumentFile("SE-4", "Sicherheit", bad),
         DocumentFile("SE-5", "Sicherheit", weird)], SEConfig(), AS_OF)
    assert len(findings) == 2
    assert all("human review required" in f.actual for f in findings)


def test_oversized_file_flagged_not_parsed(tmp_path):
    path = tmp_path / "SE-6__Architektur.txt"
    path.write_text(COMPLETE * 100, encoding="utf-8")
    findings = document_file_findings(
        [DocumentFile("SE-6", "Architektur", path)], SEConfig(), AS_OF,
        max_bytes=10)
    assert "too large" in findings[0].actual


def test_manifest_path_traversal_rejected(tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "SE-Auftrag;Dokument;Pfad\nSE-1;Architektur;../secret.pdf\n",
        encoding="utf-8")
    with pytest.raises(SEError, match="escapes"):
        load_document_manifest(manifest)


def test_scan_dir_pattern_and_unmatched_flagged(tmp_path):
    write_pdf(tmp_path / "SE-7__Architektur.pdf", COMPLETE)
    (tmp_path / "random.txt").write_text("", encoding="utf-8")
    files = scan_document_dir(tmp_path)
    assert {(f.se_id, f.document) for f in files} == {
        ("SE-7", "Architektur"), ("", "random")}
    findings = document_file_findings(files, SEConfig(), AS_OF)
    assert len(findings) == 1  # only the unmatched empty file
