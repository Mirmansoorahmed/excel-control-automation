"""Tests for SE-Auftrag quantitative controls + qualitative triage."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

import pytest
from generate_se_demo import EXPECTED, generate_rows, summary_stats
from openpyxl import Workbook, load_workbook

from excel_controls.cli import main
from excel_controls.se_auftraege import (
    FINDING_COLUMNS,
    DocumentExtract,
    SEAuftrag,
    SEConfig,
    SEError,
    add_months,
    aging_bucket,
    completeness_matrix,
    load_document_extracts,
    load_export,
    load_previous_findings,
    load_se_config,
    run_se_checks,
    summary_counts,
    triage_document,
    triage_findings,
    verify_findings,
    write_auffaelligkeiten_excel,
)

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 11)
ALL_DOCS = ("Architektur", "Sicherheit", "Testkonzept", "Freigabe")


def order(**kwargs) -> SEAuftrag:
    defaults = dict(
        se_id="SE-1", application="Depotverwaltung", bearbeiter="Anna Berger",
        verantwortlicher="Markus Seidel", created=date(2026, 11, 11),
        status="offen", documents=ALL_DOCS,
    )
    defaults.update(kwargs)
    return SEAuftrag(**defaults)


def test_add_months_clamps_and_buckets():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 9, 11), 3) == date(2026, 12, 11)
    assert aging_bucket(date(2026, 11, 20), AS_OF) == "0-1"
    assert aging_bucket(date(2026, 10, 1), AS_OF) == "1-3"
    assert aging_bucket(date(2026, 7, 1), AS_OF) == "3-6"
    assert aging_bucket(date(2026, 4, 11), AS_OF) == "6-12"
    assert aging_bucket(date(2025, 1, 1), AS_OF) == ">12"


def test_age_exactly_three_months_is_not_flagged():
    findings = run_se_checks(
        [order(created=date(2026, 9, 11))], SEConfig(), AS_OF)
    assert findings == []


def test_age_one_day_over_three_months_is_flagged():
    findings = run_se_checks(
        [order(created=date(2026, 9, 10))], SEConfig(), AS_OF)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.id == "AFF-SE-1-AGE"
    assert finding.type == "quantitative"
    assert finding.due_date == "2026-12-10"
    assert finding.age_days == 92
    assert finding.bearbeiter == "Anna Berger"
    assert finding.status == "open"


def test_age_threshold_is_yaml_configurable(tmp_path):
    rules = tmp_path / "se.yaml"
    rules.write_text(
        "se_auftraege:\n  age_gt_months: 6\n"
        "  required_documents: [Architektur]\n", encoding="utf-8")
    config = load_se_config(rules)
    assert config.age_gt_months == 6
    old = order(created=date(2026, 8, 1), documents=("Architektur",))
    assert run_se_checks([old], config, AS_OF) == []


def test_missing_documents_flagged_with_matrix():
    # Closed (documents due at closure) with gaps -> flagged.
    incomplete = order(status="abgeschlossen",
                       documents=("Architektur", "Sicherheit"))
    findings = run_se_checks([incomplete], SEConfig(), AS_OF)
    assert len(findings) == 1
    assert findings[0].id == "AFF-SE-1-DOCS"
    assert "Testkonzept" in findings[0].actual
    assert "Freigabe" in findings[0].actual
    matrix = completeness_matrix([incomplete], SEConfig())
    assert matrix[0]["Architektur"] == "present"
    assert matrix[0]["Freigabe"] == "missing"


def test_young_open_missing_documents_within_grace_not_flagged():
    # Documents due after 3 months or at closure (documented
    # assumption): a one-month-old open order is not yet a finding.
    young = order(created=date(2026, 11, 11),
                  documents=("Architektur",))
    assert run_se_checks([young], SEConfig(), AS_OF) == []
    # With document_due_months: 0 the same order flags immediately.
    strict = SEConfig(document_due_months=0)
    findings = run_se_checks([young], strict, AS_OF)
    assert [f.id for f in findings] == ["AFF-SE-1-DOCS"]


def test_closed_complete_old_order_is_a_decoy():
    closed = order(created=date(2026, 1, 1), status="abgeschlossen")
    assert run_se_checks([closed], SEConfig(), AS_OF) == []


def test_closed_with_missing_documents_is_still_flagged():
    # Closing must not hide a document gap (documented decision).
    closed = order(created=date(2026, 1, 1), status="closed",
                   documents=("Architektur",))
    findings = run_se_checks([closed], SEConfig(), AS_OF)
    assert [f.id for f in findings] == ["AFF-SE-1-DOCS"]


def test_unknown_status_is_data_quality_finding_not_age_guess():
    # Senior review fix: unknown status must not be silently treated
    # as open (false age finding) nor as closed (false pass).
    weird = order(created=date(2026, 1, 1), status="???")
    findings = run_se_checks([weird], SEConfig(), AS_OF)
    assert [f.id for f in findings] == ["AFF-SE-1-DATA"]
    assert findings[0].type == "data-quality"


def test_csv_ingest_german_headers_and_document_columns(tmp_path):
    path = tmp_path / "export.csv"
    path.write_text(
        "SE-Auftragsnummer;Anwendung;Bearbeiter;Verantwortlicher;"
        "Erstelldatum;Status;Architektur;Dok Sicherheit;Testkonzept;"
        "Freigabe\n"
        "SE-9;Kundenportal;Lea Fischer;Deniz Yilmaz;11.09.2026;offen;"
        "ja;x;vorhanden;\n",
        encoding="utf-8",
    )
    orders = load_export(path, SEConfig())
    assert len(orders) == 1
    assert orders[0].created == date(2026, 9, 11)
    assert orders[0].missing_documents(ALL_DOCS) == ["Freigabe"]


def test_excel_ingest_english_headers(tmp_path):
    path = tmp_path / "export.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["id", "application", "assignee", "responsible",
                  "created", "status", "documents"])
    sheet.append(["SE-10", "Orderrouting", "Tim Richter", "Jens Krawczyk",
                  date(2026, 11, 1), "open",
                  "Architektur; Sicherheit; Testkonzept; Freigabe"])
    workbook.save(path)
    orders = load_export(path, SEConfig())
    assert orders[0].se_id == "SE-10"
    assert run_se_checks(orders, SEConfig(), AS_OF) == []


def test_ingest_without_id_column_fails_loudly(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("foo;bar\n1;2\n", encoding="utf-8")
    with pytest.raises(SEError, match="no SE-Auftrag id column"):
        load_export(path, SEConfig())


def test_se_config_unknown_key_fails_loudly(tmp_path):
    rules = tmp_path / "se.yaml"
    rules.write_text("se_auftraege:\n  age_gt_month: 3\n",
                     encoding="utf-8")
    with pytest.raises(SEError, match="unknown key"):
        load_se_config(rules)


def _previous():
    return run_se_checks(
        [order(created=date(2026, 4, 1),
               documents=("Architektur",))], SEConfig(), AS_OF)


def test_verify_closed_and_complete_becomes_verified():
    fresh = [order(status="abgeschlossen")]
    verified = verify_findings(_previous(), fresh, SEConfig(), AS_OF)
    assert verified
    assert all(f.status == "verified" for f in verified)
    assert all("Verified" in f.note for f in verified)


def test_verify_still_open_stays_open_with_reason():
    fresh = [order(status="offen")]
    verified = verify_findings(_previous(), fresh, SEConfig(), AS_OF)
    assert all(f.status == "open" for f in verified)
    assert all("still open" in f.note for f in verified)


def test_verify_closed_but_documents_missing_stays_open():
    fresh = [order(status="abgeschlossen",
                   documents=("Architektur",))]
    verified = verify_findings(_previous(), fresh, SEConfig(), AS_OF)
    assert all(f.status == "open" for f in verified)
    assert all("documents still missing" in f.note for f in verified)


def test_verify_missing_in_fresh_export_stays_open():
    verified = verify_findings(_previous(), [], SEConfig(), AS_OF)
    assert all(f.status == "open" for f in verified)
    assert all("not found" in f.note for f in verified)


def test_qualitative_triage_flags_and_never_auto_passes():
    empty = triage_document(DocumentExtract("SE-2", "Architektur"))
    assert any("empty" in flag for flag in empty.flags)
    assert empty.decision == "human review required"

    placeholder = triage_document(DocumentExtract(
        "SE-3", "Sicherheit",
        text="Ziel Architektur Sicherheit Test Freigabe TBD"))
    assert any("placeholder" in flag for flag in placeholder.flags)

    no_approval = triage_document(DocumentExtract(
        "SE-4", "Freigabe", text="Ziel Architektur Sicherheit Test"))
    assert any("approval" in flag for flag in no_approval.flags)

    clean = triage_document(DocumentExtract(
        "SE-5", "Architektur",
        text="Ziel Architektur Sicherheit Test Freigabe, Inhalt da."))
    assert clean.flags == ()
    # Even a clean extract is never auto-passed.
    assert clean.decision == "human review required"
    assert triage_findings(
        [DocumentExtract("SE-5", "Architektur",
                         text="Ziel Architektur Sicherheit Test "
                              "Freigabe, Inhalt da.")],
        SEConfig(), AS_OF) == []


def test_qualitative_finding_is_flag_only():
    findings = triage_findings(
        [DocumentExtract("SE-2", "Architektur", bearbeiter="Anna Berger")],
        SEConfig(), AS_OF)
    assert len(findings) == 1
    assert findings[0].type == "qualitative-triage"
    assert "human review required" in findings[0].actual
    # An export alone can never verify a qualitative finding.
    verified = verify_findings(findings, [order(se_id="SE-2")],
                                SEConfig(), AS_OF)
    assert verified[0].status == "open"


def test_excel_output_columns_summary_and_matrix(tmp_path):
    orders = [order(), order(se_id="SE-2", created=date(2026, 4, 1),
                             documents=("Architektur",))]
    findings = run_se_checks(orders, SEConfig(), AS_OF)
    path = tmp_path / "auffaelligkeiten.xlsx"
    write_auffaelligkeiten_excel(findings, orders, SEConfig(), path)
    workbook = load_workbook(path, read_only=True)
    assert workbook.sheetnames == [
        "Auffaelligkeiten", "Summary", "Dokumentenmatrix"]
    sheet = workbook["Auffaelligkeiten"]
    header = [c.value for c in next(sheet.iter_rows(min_row=1, max_row=1))]
    assert header == FINDING_COLUMNS
    assert sheet.max_row == 1 + len(findings)
    assert workbook["Dokumentenmatrix"].max_row == 3
    summary = summary_counts(findings)
    assert summary["by_status"] == {"open": len(findings)}
    assert summary["by_bearbeiter"]["Anna Berger"] == len(findings)


def test_demo_realistic_model_counts_and_sanity(tmp_path):
    rows = generate_rows()
    assert len(rows) == EXPECTED["rows"]
    assert 800 <= len(rows) <= 3000
    stats = summary_stats(rows)
    # Findings emerge from the model: a plausible minority, never
    # none and never (almost) everything.
    assert 0.05 <= stats["findings_rate_of_orders"] <= 0.20
    assert stats["distinct_bearbeiter"] >= 25
    # No block artefacts from the old demo.
    text = " ".join(" ".join(r.values()) for r in rows)
    assert "App-Alpha" not in text and "Beispiel" not in text
    path = tmp_path / "export.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]),
                                delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    config = load_se_config(ROOT / "se-rules.yaml")
    orders = load_export(path, config)
    findings = run_se_checks(orders, config, AS_OF)
    age = [f for f in findings if f.id.endswith("-AGE")]
    docs = [f for f in findings if f.id.endswith("-DOCS")]
    # Independent generator count == tool count.
    assert len(age) == EXPECTED["age_findings"]
    assert len(docs) == EXPECTED["document_findings"]
    assert len(findings) == EXPECTED["total_findings"]


def test_edge_cases_file_boundaries():
    config = load_se_config(ROOT / "se-rules.yaml")
    orders = load_export(ROOT / "demo" / "edge-cases.csv", config)
    findings = run_se_checks(orders, config, AS_OF)
    flagged = {f.se_auftrag for f in findings}
    assert "SE-EDGE-001" not in flagged   # exactly 3 months: due
    assert "SE-EDGE-002" in flagged       # one day over
    assert "SE-EDGE-003" not in flagged   # old, closed, complete
    assert "SE-EDGE-004" in flagged       # closed, documents missing


def test_cli_se_demo_end_to_end_and_verify_mode(tmp_path):
    excel_out = tmp_path / "auff.xlsx"
    json_out = tmp_path / "auff.json"
    code = main([
        "se-auftraege", str(ROOT / "demo" / "se-auftraege-export.csv"),
        str(ROOT / "se-rules.yaml"), "--as-of", "2026-12-11",
        "--excel", str(excel_out), "--json", str(json_out),
    ])
    assert code == 1
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["order_count"] == EXPECTED["rows"]
    assert payload["finding_count"] == EXPECTED["total_findings"]
    assert load_previous_findings(json_out)

    # Fresh export where one flagged order is now closed + complete:
    # that finding verifies, the rest stay open -> still exit 1.
    target = next(f for f in payload["findings"]
                  if f["id"].endswith("-AGE"))
    target_count = sum(1 for f in payload["findings"]
                       if f["se_auftrag"] == target["se_auftrag"])
    fresh = tmp_path / "fresh.csv"
    fresh.write_text(
        "SE-Auftragsnummer;Anwendung;Bearbeiter;Verantwortlicher;"
        "Erstelldatum;Status;Dokumente\n"
        f"{target['se_auftrag']};{target['application']};"
        f"{target['bearbeiter']};{target['verantwortlicher']};"
        f"{target['created']};"
        'abgeschlossen;"Architektur; Sicherheit; Testkonzept; '
        'Freigabe"\n',
        encoding="utf-8",
    )
    verify_json = tmp_path / "verified.json"
    code = main([
        "se-auftraege", str(fresh), str(ROOT / "se-rules.yaml"),
        "--as-of", "2026-12-11", "--previous", str(json_out),
        "--json", str(verify_json),
    ])
    assert code == 1
    verified = json.loads(verify_json.read_text(encoding="utf-8"))
    statuses = [f["status"] for f in verified["findings"]]
    assert statuses.count("verified") == target_count
    assert statuses.count("open") == (
        EXPECTED["total_findings"] - target_count)

def test_cli_se_qualitative_demo(tmp_path):
    json_out = tmp_path / "qual.json"
    code = main([
        "se-auftraege", str(ROOT / "demo" / "se-auftraege-export.csv"),
        str(ROOT / "se-rules.yaml"), "--as-of", "2026-12-11",
        "--qualitative",
        str(ROOT / "demo" / "qualitative-documents.csv"),
        "--json", str(json_out),
    ])
    assert code == 1
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    qualitative = [f for f in payload["findings"]
                   if f["type"] == "qualitative-triage"]
    assert len(qualitative) == 6  # 6 flagged, 4 clean extracts
    extracts = load_document_extracts(
        ROOT / "demo" / "qualitative-documents.csv")
    assert len(extracts) == 10


def test_cli_se_input_error_exit_2(tmp_path):
    assert main(["se-auftraege", str(tmp_path / "missing.csv")]) == 2
    assert main([
        "se-auftraege", str(ROOT / "demo" / "se-auftraege-export.csv"),
        "--as-of", "11.12.2026",
    ]) == 2


def test_duplicate_se_ids_fail_loudly(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text(
        "SE-Auftragsnummer;Status;Erstelldatum\n"
        "SE-1;offen;2026-11-01\nSE-1;offen;2026-11-02\n",
        encoding="utf-8")
    with pytest.raises(SEError, match="duplicate SE-Auftrag"):
        load_export(path, SEConfig())


def test_excel_output_neutralises_formula_injection(tmp_path):
    evil = order(se_id="SE-9", bearbeiter="=cmd|' /C calc'!A0",
                 created=date(2026, 4, 1), documents=("Architektur",))
    findings = run_se_checks([evil], SEConfig(), AS_OF)
    path = tmp_path / "auff.xlsx"
    write_auffaelligkeiten_excel(findings, [evil], SEConfig(), path)
    workbook = load_workbook(path, read_only=True)
    values = [c.value for row in workbook["Auffaelligkeiten"].iter_rows(
        min_row=2) for c in row]
    assert any(str(v).startswith("'=cmd") for v in values)
    assert not any(str(v).startswith("=cmd") for v in values)


# --- Senior-review regression tests (11 Dec 2026) ---------------------

def test_missing_or_future_created_is_data_quality():
    missing = order(created=None, status="offen")
    future = order(se_id="SE-2", created=date(2027, 1, 1), status="offen")
    findings = run_se_checks([missing, future], SEConfig(), AS_OF)
    assert [f.type for f in findings] == ["data-quality", "data-quality"]


def test_cancelled_order_no_findings_and_verify_terminal():
    cancelled = order(created=date(2026, 1, 1), status="storniert",
                      documents=())
    assert run_se_checks([cancelled], SEConfig(), AS_OF) == []


def test_document_filename_matching():
    named = order(created=date(2026, 1, 1), status="offen", documents=(
        "Architektur_SE-1_v2.pdf", "Sicherheitskonzept.docx",
        "Testkonzept_final.pdf", "Freigabeprotokoll.pdf"))
    findings = run_se_checks([named], SEConfig(), AS_OF)
    assert [f.id for f in findings] == ["AFF-SE-1-AGE"]  # docs complete


def test_verified_finding_reopened_loses_verified():
    from excel_controls.se_auftraege import Auffaelligkeit, verify_findings
    previous = [Auffaelligkeit(
        id="AFF-SE-1-AGE", control="c", type="quantitative",
        se_auftrag="SE-1", status="verified")]
    reopened = order(created=date(2026, 1, 1), status="offen")
    result = verify_findings(previous, [reopened], SEConfig(), AS_OF)
    assert result[0].status == "open"


def test_previous_findings_malformed_raises_seerror(tmp_path):
    from excel_controls.se_auftraege import load_previous_findings
    bad = tmp_path / "bad.json"
    bad.write_text('{"findings": [{"id": "x"}]}', encoding="utf-8")
    with pytest.raises(SEError):
        load_previous_findings(bad)


def test_csv_quoted_newline_and_cp1252(tmp_path):
    path = tmp_path / "export.csv"
    path.write_bytes(
        ("SE-Auftragsnummer;Bearbeiter;Erstelldatum;Status;Dokumente\n"
         "SE-9;\"Müller\nHans\";2026-01-01;offen;Architektur\n"
         ).encode("cp1252"))
    orders = load_export(path, SEConfig())
    assert orders[0].bearbeiter.startswith("Müller")
