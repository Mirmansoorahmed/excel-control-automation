"""Tests for the CLI: exit codes, reports, read-only guarantee."""

import hashlib
import json
from pathlib import Path

import pytest
from generate_demo import build_workbook  # noqa: E402

from excel_controls.cli import main

ROOT = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture()
def demo_pair(tmp_path):
    clean = tmp_path / "clean.xlsx"
    broken = tmp_path / "broken.xlsx"
    build_workbook(broken=False).save(clean)
    build_workbook(broken=True).save(broken)
    return clean, broken


def test_cli_clean_exits_zero(demo_pair, tmp_path):
    clean, _ = demo_pair
    md = tmp_path / "findings.md"
    js = tmp_path / "findings.json"
    code = main([str(clean), str(ROOT / "rules.yaml"),
                 "--out", str(md), "--json", str(js)])
    assert code == 0
    assert "no findings" in md.read_text().lower()
    data = json.loads(js.read_text())
    assert data["result"] == "PASS"
    assert data["finding_count"] == 0


def test_cli_broken_exits_one_and_writes_reports(demo_pair, tmp_path):
    _, broken = demo_pair
    md = tmp_path / "findings.md"
    js = tmp_path / "findings.json"
    code = main([str(broken), str(ROOT / "rules.yaml"),
                 "--out", str(md), "--json", str(js)])
    assert code == 1
    assert "FAIL" in md.read_text()
    data = json.loads(js.read_text())
    assert data["result"] == "FAIL"
    assert data["finding_count"] == 5
    assert data["counts_by_severity"] == {
        "critical": 1, "high": 3, "medium": 1, "low": 0,
    }


def test_cli_prints_to_stdout_without_out(capsys, demo_pair):
    clean, _ = demo_pair
    code = main([str(clean), str(ROOT / "rules.yaml")])
    assert code == 0
    assert "PASS" in capsys.readouterr().out


def test_cli_missing_workbook_exits_two(tmp_path):
    code = main([str(tmp_path / "nope.xlsx"), str(ROOT / "rules.yaml")])
    assert code == 2


def test_cli_malformed_yaml_exits_two(demo_pair, tmp_path):
    clean, _ = demo_pair
    bad = tmp_path / "bad.yaml"
    bad.write_text("rules: [unclosed", encoding="utf-8")
    code = main([str(clean), str(bad)])
    assert code == 2


def test_cli_never_modifies_input(demo_pair, tmp_path):
    _, broken = demo_pair
    before = _sha256(broken)
    code = main([str(broken), str(ROOT / "rules.yaml"),
                 "--out", str(tmp_path / "f.md")])
    assert code == 1
    assert _sha256(broken) == before
