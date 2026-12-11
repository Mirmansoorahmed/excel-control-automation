"""DORA/ECB-derived controls + AI triage guardrails."""
from datetime import date
from pathlib import Path

import pytest
import yaml

from excel_controls.ai_triage import (
    AITriageResult,
    MockAITriageProvider,
    ai_triage_findings,
    draft_reminder,
    extract_evidence_dates,
    get_provider,
)
from excel_controls.se_auftraege import (
    DocumentExtract,
    SEAuftrag,
    SEConfig,
    load_se_config,
    run_se_checks,
)

ROOT = Path(__file__).resolve().parent.parent
AS_OF = date(2026, 12, 11)
DOCS = ("Architektur", "Sicherheit", "Testkonzept", "Freigabe")


def order(**kw):
    base = dict(se_id="SE-1", application="Depotverwaltung",
                bearbeiter="Anna Berger",
                verantwortlicher="Markus Seidel",
                created=date(2026, 11, 1), status="offen",
                documents=DOCS, criticality="kritisch")
    base.update(kw)
    return SEAuftrag(**base)


def test_four_eyes_self_approval_flags():
    findings = run_se_checks(
        [order(freigeber="Anna Berger")], SEConfig(), AS_OF)
    assert [f.id for f in findings] == ["AFF-SE-1-FOUR-EYES"]


def test_four_eyes_different_approver_clean():
    findings = run_se_checks(
        [order(freigeber="Markus Seidel")], SEConfig(), AS_OF)
    assert findings == []


def test_evidence_freshness_stale_and_missing_deduped_per_app():
    stale = order(se_id="SE-1", evidence_dates=(
        ("Sicherheitstest", date(2025, 1, 1)),
        ("Backuptest", None)))
    same_app = order(se_id="SE-2", evidence_dates=(
        ("Sicherheitstest", date(2025, 1, 1)),
        ("Backuptest", None)))
    findings = run_se_checks([stale, same_app], SEConfig(), AS_OF)
    assert len(findings) == 2  # once per application, not per order
    assert all("EVIDENCE" in f.id for f in findings)


def test_evidence_fresh_clean_and_noncritical_ignored():
    fresh = order(evidence_dates=(
        ("Sicherheitstest", date(2026, 6, 1)),
        ("Backuptest", date(2026, 6, 1))))
    assert run_se_checks([fresh], SEConfig(), AS_OF) == []
    normal = order(criticality="normal", evidence_dates=(
        ("Sicherheitstest", None),))
    assert run_se_checks([normal], SEConfig(), AS_OF) == []


def test_third_party_register_missing_flags_once_per_provider():
    a = order(se_id="SE-1", ict_provider="AlpenNetz AG",
              register_entry="nein")
    b = order(se_id="SE-2", ict_provider="AlpenNetz AG",
              register_entry="nein")
    findings = run_se_checks([a, b], SEConfig(), AS_OF)
    assert len(findings) == 1
    assert findings[0].id.endswith("-THIRD-PARTY")
    ok = order(ict_provider="NordCloud", register_entry="ja")
    assert run_se_checks([ok], SEConfig(), AS_OF) == []


def test_se_rules_yaml_loads_new_controls():
    config = load_se_config(ROOT / "se-rules.yaml")
    assert config.four_eyes is True
    assert config.evidence_freshness[0][0] == "Sicherheitstest"
    assert config.third_party_register_required is True


def test_control_catalogue_structure_and_sources():
    data = yaml.safe_load(
        (ROOT / "controls-catalogue.yaml").read_text(encoding="utf-8"))
    controls = data["controls"]
    assert len(controls) >= 12
    for control in controls:
        assert control["source"]
        assert control["automatable"] in {
            "automate", "triage-flag", "human-only"}
        assert control["evidence_basis"] in {
            "interview", "regulation", "team-to-confirm"}
    sources = " ".join(c["source"] for c in controls)
    assert "DORA" in sources and "EZB" in sources


def test_ai_mock_flags_placeholder_with_evidence():
    extract = DocumentExtract(
        se_id="SE-9", document="Testkonzept",
        text="Ziel Test TBD Freigabe Architektur Sicherheit " * 3,
        sections=("Ziel", "Test"))
    result = MockAITriageProvider().triage(extract, SEConfig())
    assert result.human_review_required is True
    assert any("placeholder" in f for f in result.flags)
    assert result.evidence


def test_ai_result_can_never_disable_human_review():
    with pytest.raises(ValueError):
        AITriageResult(
            se_id="SE-1", document="Architektur",
            document_type_guess="Architektur", flags=(),
            confidence=1.0, evidence="", summary="",
            human_review_required=False)


def test_ai_clean_document_no_finding_but_still_human():
    extract = DocumentExtract(
        se_id="SE-9", document="Architektur",
        text=("Ziel Architektur Sicherheit Test Freigabe "
              "ausführlich beschrieben. " * 5),
        sections=("Ziel", "Architektur", "Sicherheit", "Test",
                  "Freigabe"))
    result = MockAITriageProvider().triage(extract, SEConfig())
    assert result.flags == ()
    assert result.human_review_required is True
    assert ai_triage_findings([extract], SEConfig(), AS_OF) == []


def test_ai_unknown_provider_rejected_and_dates_extracted():
    with pytest.raises(ValueError):
        get_provider("external-api")
    assert extract_evidence_dates("Freigabe am 08.12.2026 erteilt") \
        == (date(2026, 12, 8),)


def test_reminder_draft_never_sends():
    finding = run_se_checks(
        [order(freigeber="Anna Berger")], SEConfig(), AS_OF)[0]
    draft = draft_reminder(finding)
    assert "Anna Berger" in draft
    assert "Kein automatischer Versand" in draft
