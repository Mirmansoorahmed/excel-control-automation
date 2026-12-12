"""Pluggable AI triage for qualitative documents — flag-only.

Architecture (docs/ai-and-workflow.md): deterministic rules stay
deterministic and auditable. An AI layer may *pre-check* documents
(section completeness, template deviation, placeholder/empty,
document-type classification, evidence-date extraction), summarise
an Auffaelligkeit and draft a Bearbeiter reminder. It must never
auto-pass, auto-close or judge content quality: every result has
``human_review_required=True``, enforced in code, plus confidence
and an evidence quote so a human can verify in seconds.

This module ships only a deterministic mock provider (keyword /
section analysis, no network, no API keys) so demo and tests run
offline. A real provider would plug in behind the same interface
and must run inside the bank (internal/approved model, e.g. the
DekaGPT mentioned in the interview) — bank documents must never be
sent to an external AI service. See guardrails in
docs/ai-and-workflow.md (prompt injection, evaluation set, audit
log of model/version/prompt/result, DORA third-party implications).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from .se_auftraege import Auffaelligkeit, DocumentExtract, SEConfig


@dataclass(frozen=True)
class AITriageResult:
    """One AI pre-check result. Human decision is not optional."""

    se_id: str
    document: str
    document_type_guess: str
    flags: tuple[str, ...]
    confidence: float  # 0..1, provider's own estimate
    evidence: str  # short quote / signal a human can verify
    summary: str
    human_review_required: bool = True
    provider: str = "mock"
    model_version: str = "mock-keyword-1"

    def __post_init__(self) -> None:
        if not self.human_review_required:
            raise ValueError(
                "AI triage must always require human review; "
                "auto-pass/auto-close is forbidden by design")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")


class AITriageProvider(Protocol):
    """Interface a real internal LLM provider would implement."""

    name: str
    model_version: str

    def triage(self, extract: DocumentExtract,
               config: SEConfig) -> AITriageResult:
        """Pre-check one document; flag only, never pass/close."""
        ...


_TYPE_KEYWORDS = {
    "Architektur": ("architektur", "schnittstelle", "service"),
    "Sicherheit": ("sicherheit", "verschluesselung", "zugriff",
                   "berechtigung"),
    "Testkonzept": ("test", "abnahme", "regression"),
    "Freigabe": ("freigabe", "genehmigt", "release"),
}
_DATE_RE = re.compile(r"\b(\d{2})\.(\d{2})\.(\d{4})\b")


def extract_evidence_dates(text: str) -> tuple[date, ...]:
    """Extract DD.MM.YYYY dates (e.g. approval/test dates)."""
    found = []
    for day, month, year in _DATE_RE.findall(text or ""):
        try:
            found.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return tuple(found)


class MockAITriageProvider:
    """Deterministic keyword/section mock. No network, no keys."""

    name = "mock"
    model_version = "mock-keyword-1"

    def triage(self, extract: DocumentExtract,
               config: SEConfig) -> AITriageResult:
        text = extract.text or ""
        lowered = text.lower()
        sections = {s.strip().lower() for s in extract.sections}
        flags: list[str] = []
        evidence = ""
        if len(text.split()) < 20:
            flags.append("empty or near-empty document")
            evidence = text.strip()[:80] or "(no text)"
        missing = [s for s in config.required_sections
                   if s.lower() not in sections
                   and s.lower() not in lowered]
        if missing:
            flags.append("missing sections: " + ", ".join(missing))
            evidence = evidence or (
                "sections found: "
                + (", ".join(sorted(sections)) or "none"))
        for placeholder in config.placeholder_texts:
            if placeholder.lower() in lowered:
                flags.append(f"placeholder text: {placeholder}")
                idx = lowered.index(placeholder.lower())
                evidence = text[max(0, idx - 30):idx + 40].strip()
                break
        if config.approval_section.lower() not in lowered \
                and config.approval_section.lower() not in sections:
            flags.append(
                f"missing approval section: {config.approval_section}")
        # Document-type guess by keyword score.
        scores = {name: sum(lowered.count(k) for k in words)
                  for name, words in _TYPE_KEYWORDS.items()}
        guess = max(scores, key=lambda k: scores[k]) if any(
            scores.values()) else extract.document
        dates = extract_evidence_dates(text)
        confidence = 0.9 if flags else 0.6
        summary = (
            f"{extract.document} for {extract.se_id}: "
            + ("; ".join(flags) if flags else
               "no template signal found")
            + (f"; dates in text: "
               f"{', '.join(d.isoformat() for d in dates)}"
               if dates else "")
            + ". Human review required.")
        return AITriageResult(
            se_id=extract.se_id, document=extract.document,
            document_type_guess=guess, flags=tuple(flags),
            confidence=confidence, evidence=evidence or text[:80],
            summary=summary, human_review_required=True,
            provider=self.name, model_version=self.model_version)


def get_provider(name: str) -> AITriageProvider:
    if name == "mock":
        return MockAITriageProvider()
    raise ValueError(
        f"unknown AI triage provider {name!r}; only 'mock' ships "
        "in this repo (real provider must run inside the bank)")


def ai_triage_findings(
    extracts: list[DocumentExtract], config: SEConfig,
    as_of: date, provider: AITriageProvider | None = None,
) -> list[Auffaelligkeit]:
    """AI pre-check findings; flagged extracts only, never a pass."""
    provider = provider or MockAITriageProvider()
    findings = []
    for extract in extracts:
        result = provider.triage(extract, config)
        if not result.flags:
            continue
        findings.append(Auffaelligkeit(
            id=f"AFF-{extract.se_id}-AI-{extract.document.upper()}",
            control="Qualitätsprüfung (AI-Triage, Vorprüfung)",
            type="ai-triage", se_auftrag=extract.se_id,
            application=extract.application,
            bearbeiter=extract.bearbeiter,
            verantwortlicher=extract.verantwortlicher,
            expected="template-complete document, human decides",
            actual="; ".join(result.flags),
            severity=config.severity_qualitative,
            first_seen=as_of.isoformat(),
            control_date=as_of.isoformat(),
            rulebook_version=config.rulebook_version,
            note=(f"AI pre-check ({result.provider}/"
                  f"{result.model_version}, confidence "
                  f"{result.confidence:.2f}): {result.summary} "
                  f"Evidence: {result.evidence!r}"),
        ))
    findings.sort(key=lambda f: f.id)
    return findings


def draft_reminder(finding: Auffaelligkeit) -> str:
    """Draft a Bearbeiter reminder. A human approves before sending.

    This function only returns text; it never sends anything.
    """
    return (
        f"Betreff: Erinnerung Auffälligkeit {finding.id} "
        f"({finding.se_auftrag})\n\n"
        f"Hallo {finding.bearbeiter or 'Kollegin/Kollege'},\n\n"
        f"bei der Kontrolle ist eine Auffälligkeit offen: "
        f"{finding.actual}. Erwartet wird: {finding.expected}. "
        f"Bitte prüfe den SE-Auftrag {finding.se_auftrag} in Octane "
        f"und melde dich mit dem aktuellen Stand zurück.\n\n"
        f"Vielen Dank!\n"
        f"[Entwurf — vor dem Versand von einem Menschen zu prüfen "
        f"und freizugeben. Kein automatischer Versand.]"
    )
