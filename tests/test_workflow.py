"""State-machine loop tests: guards, email tracking, simulation."""

from datetime import date, timedelta

import pytest

from excel_controls.cli import main
from excel_controls.se_auftraege import (
    DocumentExtract,
    load_se_config,
    triage_findings,
)
from excel_controls.workflow import (
    ABGESCHLOSSEN,
    ANTWORT_ERHALTEN,
    DOKUMENT_FEHLT,
    ERINNERT,
    ERNEUT_PRUEFEN,
    ESKALIERT,
    MENSCH_ENTSCHEIDET,
    NEU,
    QUALITATIV_PRUEFUNG,
    QUANT_OK,
    WorkflowCase,
    WorkflowConfig,
    WorkflowError,
    WorkflowStore,
    draft_email,
    evidence_pack,
    load_workflow_config,
    record_email_sent,
    record_reply,
    reminder_due,
    should_escalate,
    simulate_wave,
    transition,
)

TODAY = date(2026, 12, 11)


def _missing_case() -> WorkflowCase:
    case = WorkflowCase(se_id="SE-1", bearbeiter="A. Beispiel")
    transition(case, DOKUMENT_FEHLT, TODAY, reason="docs missing")
    return case


def _remind(case: WorkflowCase, at: date = TODAY) -> None:
    record = draft_email(case, "finding", at, "Dokumente fehlen")
    case.reminder_count += 1
    record_email_sent(case, record, approved_by="Control-Team",
                      sent_at=at, message_id=f"<{case.se_id}-1@x>")
    transition(case, ERINNERT, at, reason="human approved + sent")


def test_happy_path_loop_to_verified_close():
    case = _missing_case()
    _remind(case)
    record_reply(case, TODAY + timedelta(days=5), "hochgeladen")
    transition(case, ANTWORT_ERHALTEN, TODAY + timedelta(days=5),
               actor="bearbeiter")
    transition(case, ERNEUT_PRUEFEN, TODAY + timedelta(days=5))
    case.documents_complete = True
    case.quant_ok = True
    case.verified_recheck = True
    transition(case, QUALITATIV_PRUEFUNG, TODAY + timedelta(days=5))
    transition(case, MENSCH_ENTSCHEIDET, TODAY + timedelta(days=6))
    case.human_decision = "accept"
    case.human_decided_by = "Control-Team"
    transition(case, ABGESCHLOSSEN, TODAY + timedelta(days=6),
               actor="human:Control-Team")
    assert case.state == ABGESCHLOSSEN
    pack = evidence_pack(case)
    assert pack["verified_recheck"] is True
    assert pack["emails"][0]["reply_at"]
    assert len(pack["pack_sha256"]) == 64
    assert [e["to_state"] for e in pack["audit"]] == [
        DOKUMENT_FEHLT, ERINNERT, ANTWORT_ERHALTEN, ERNEUT_PRUEFEN,
        QUALITATIV_PRUEFUNG, MENSCH_ENTSCHEIDET, ABGESCHLOSSEN]


def test_cannot_close_without_human_accept_and_verified_recheck():
    case = WorkflowCase(se_id="SE-2", quant_ok=True,
                        documents_complete=True)
    transition(case, QUANT_OK, TODAY)
    transition(case, QUALITATIV_PRUEFUNG, TODAY)
    transition(case, MENSCH_ENTSCHEIDET, TODAY)
    with pytest.raises(WorkflowError, match="human"):
        transition(case, ABGESCHLOSSEN, TODAY)
    case.human_decision = "accept"
    case.human_decided_by = "Control-Team"
    with pytest.raises(WorkflowError, match="verified re-check"):
        transition(case, ABGESCHLOSSEN, TODAY)


def test_qualitative_before_quantitative_needs_recorded_override():
    case = WorkflowCase(se_id="SE-3")
    transition(case, QUANT_OK, TODAY)  # quant flag not actually set
    with pytest.raises(WorkflowError, match="override"):
        transition(case, QUALITATIV_PRUEFUNG, TODAY)
    case.override_reason = "Process Owner request, sample check"
    case.override_by = "Process Owner"
    transition(case, QUALITATIV_PRUEFUNG, TODAY)
    assert case.state == QUALITATIV_PRUEFUNG


def test_reminder_needs_finding_and_human_approved_sent_email():
    case = WorkflowCase(se_id="SE-4")
    with pytest.raises(WorkflowError, match="not allowed"):
        transition(case, ERINNERT, TODAY)  # NEU -> ERINNERT illegal
    case = _missing_case()
    with pytest.raises(WorkflowError, match="human-approved"):
        transition(case, ERINNERT, TODAY)  # no outbox record yet
    record = draft_email(case, "finding", TODAY, "x")
    with pytest.raises(WorkflowError, match="approver"):
        record_email_sent(case, record, approved_by="",
                          sent_at=TODAY, message_id="<m@x>")


def test_email_sent_recording_is_idempotent_per_message_id():
    case = _missing_case()
    record = draft_email(case, "finding", TODAY, "x")
    first = record_email_sent(case, record, "Control-Team", TODAY,
                              "<m1@x>")
    again = record_email_sent(case, record, "Control-Team", TODAY,
                              "<m1@x>")
    assert first is again
    assert len([e for e in case.emails if e.message_id]) == 1


def test_reply_without_sent_email_fails():
    with pytest.raises(WorkflowError, match="no sent email"):
        record_reply(_missing_case(), TODAY, "antwort")


def test_reminder_timer_and_escalation_limits():
    config = WorkflowConfig(reminder_days=14, max_reminders=3,
                            max_loops=4)
    case = _missing_case()
    _remind(case)
    assert not reminder_due(case, TODAY + timedelta(days=13), config)
    assert reminder_due(case, TODAY + timedelta(days=14), config)
    case.reminder_count = 3
    assert should_escalate(case, config)
    transition(case, ESKALIERT, TODAY + timedelta(days=14),
               actor="human:Control-Team")
    with pytest.raises(WorkflowError, match="not allowed"):
        transition(case, DOKUMENT_FEHLT, TODAY)  # terminal


def test_recheck_still_missing_loops_back_with_counter():
    case = _missing_case()
    _remind(case)
    record_reply(case, TODAY, "erledigt (behauptet)")
    transition(case, ANTWORT_ERHALTEN, TODAY, actor="bearbeiter")
    transition(case, ERNEUT_PRUEFEN, TODAY)
    transition(case, DOKUMENT_FEHLT, TODAY,
               reason="fresh data: still missing")
    assert case.loop_count == 1
    assert case.verified_recheck is False


def test_human_return_loops_back_and_clears_decision():
    case = WorkflowCase(se_id="SE-5", quant_ok=True,
                        documents_complete=True,
                        verified_recheck=True)
    transition(case, QUANT_OK, TODAY)
    transition(case, QUALITATIV_PRUEFUNG, TODAY)
    transition(case, MENSCH_ENTSCHEIDET, TODAY)
    case.human_decision = "return"
    case.human_decided_by = "Control-Team"
    transition(case, DOKUMENT_FEHLT, TODAY,
               actor="human:Control-Team")
    assert case.loop_count == 1
    assert case.human_decision == ""


def test_store_ingest_is_idempotent():
    store = WorkflowStore()
    cases = [WorkflowCase(se_id=f"SE-{i}") for i in range(5)]
    assert store.ingest(cases) == (5, 0)
    assert store.ingest(cases) == (0, 5)  # re-run = no duplicates
    assert store.counts()[NEU] == 5


def test_simulation_100_arithmetic_and_determinism():
    result = simulate_wave(order_count=100, seed=20261212)
    again = simulate_wave(order_count=100, seed=20261212)
    assert result.waves == again.waves
    for wave in result.waves:
        assert sum(wave["counts"].values()) == 100
    quant = result.waves[1]["counts"]
    assert quant[QUANT_OK] == 73
    assert quant[DOKUMENT_FEHLT] == 27
    final = result.final_counts()
    assert final[ABGESCHLOSSEN] == 88
    assert final[ESKALIERT] == 12
    assert sum(final.values()) == 100
    # Every closed case really has human accept + verified re-check.
    for case in result.cases:
        if case.state == ABGESCHLOSSEN:
            assert case.human_decision == "accept"
            assert case.human_decided_by
            assert case.verified_recheck
        assert case.rulebook_version


def test_simulation_other_seeds_all_terminal():
    for seed in (1, 7, 42):
        final = simulate_wave(seed=seed).final_counts()
        assert final[ABGESCHLOSSEN] + final[ESKALIERT] == 100


def test_workflow_config_from_yaml(tmp_path):
    path = tmp_path / "se-rules.yaml"
    path.write_text(
        "se_auftraege:\n"
        "  qualitative:\n"
        "    required_sections: [Ziel, Test]\n"
        "    rulebook_version: 'SE-Prozess v9 (test)'\n"
        "  workflow:\n"
        "    reminder_days: 10\n"
        "    max_reminders: 2\n"
        "    max_loops: 3\n", encoding="utf-8")
    config = load_workflow_config(path)
    assert config.reminder_days == 10
    assert config.rulebook_version == "SE-Prozess v9 (test)"
    assert config.required_sections == ("Ziel", "Test")
    assert load_se_config(path).rulebook_version == \
        "SE-Prozess v9 (test)"


def test_rulebook_version_recorded_on_qualitative_finding():
    config = load_se_config(None)
    findings = triage_findings(
        [DocumentExtract(se_id="SE-9", document="Architektur",
                         text="kurz")], config, TODAY)
    assert findings
    assert findings[0].rulebook_version == config.rulebook_version
    assert findings[0].to_dict()["rulebook_version"]


def test_cli_workflow_demo(tmp_path, capsys):
    out = tmp_path / "sim.json"
    assert main(["workflow-demo", "--orders", "100",
                 "--json", str(out)]) == 0
    text = capsys.readouterr().out
    assert "73" in text and "88 abgeschlossen" in text
    assert out.is_file()
    assert main(["workflow-demo", "--orders", "0"]) == 2
