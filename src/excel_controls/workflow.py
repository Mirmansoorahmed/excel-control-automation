"""End-to-end finding lifecycle: quantitative -> reminder loop ->
reply -> re-check -> qualitative -> human decision -> verified close.

This is the state machine behind docs/data-flow.md. It models the
loop the control team described in general terms (findings board,
reminders every two weeks, re-check before closing) as explicit
states, guards and an audit log, so the story can be tested instead
of only drawn.

Honesty boundaries, enforced in code:

- Nothing here sends email. The outbox records a draft, a human
  approval and a sent timestamp/message-id that a human (or a future
  approved workflow adapter such as TIM Flow) supplies.
- Nothing here connects to Octane, TIM Flow, Jira or DekaGPT.
  Adapters are planned; this module is the deterministic core they
  would plug into.
- A case can reach ABGESCHLOSSEN only from MENSCH_ENTSCHEIDET with
  a recorded human "accept" decision AND a verified re-check
  (fresh data shows documents complete). No auto-close, ever.
- Qualitative checking starts only after the quantitative check
  passed (documents present), unless a human records an explicit
  override with reason. Qualitative flags never auto-pass.
- Re-ingesting the same finding (same idempotency key) is a no-op,
  so a quarterly wave can be re-run without duplicate tasks/emails.

All demo data is synthetic (fictional "RheinMain Wertpapierhaus
GmbH"). The 100-Auftrag simulation is illustrative: seeded,
deterministic, arithmetic-consistent, not a real institution's
numbers.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

# --- States (German, as the team would see them on a board) ----------
NEU = "NEU"
QUANT_OK = "QUANT_OK"
DOKUMENT_FEHLT = "DOKUMENT_FEHLT"
ERINNERT = "ERINNERT"
ANTWORT_ERHALTEN = "ANTWORT_ERHALTEN"
ERNEUT_PRUEFEN = "ERNEUT_PRUEFEN"
QUALITATIV_PRUEFUNG = "QUALITATIV_PRUEFUNG"
MENSCH_ENTSCHEIDET = "MENSCH_ENTSCHEIDET"
ABGESCHLOSSEN = "ABGESCHLOSSEN"
ESKALIERT = "ESKALIERT"

STATES = (
    NEU, QUANT_OK, DOKUMENT_FEHLT, ERINNERT, ANTWORT_ERHALTEN,
    ERNEUT_PRUEFEN, QUALITATIV_PRUEFUNG, MENSCH_ENTSCHEIDET,
    ABGESCHLOSSEN, ESKALIERT,
)
TERMINAL_STATES = (ABGESCHLOSSEN, ESKALIERT)

# Allowed transitions. Guards in transition() add the evidence rules
# (verified re-check, human decision, override) on top of this map.
ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    NEU: (QUANT_OK, DOKUMENT_FEHLT, ESKALIERT),
    QUANT_OK: (QUALITATIV_PRUEFUNG, DOKUMENT_FEHLT),
    DOKUMENT_FEHLT: (ERINNERT, ESKALIERT),
    ERINNERT: (ANTWORT_ERHALTEN, ERINNERT, DOKUMENT_FEHLT, ESKALIERT),
    ANTWORT_ERHALTEN: (ERNEUT_PRUEFEN,),
    ERNEUT_PRUEFEN: (QUALITATIV_PRUEFUNG, DOKUMENT_FEHLT, ESKALIERT),
    QUALITATIV_PRUEFUNG: (MENSCH_ENTSCHEIDET,),
    MENSCH_ENTSCHEIDET: (ABGESCHLOSSEN, DOKUMENT_FEHLT),
    ABGESCHLOSSEN: (),
    ESKALIERT: (),
}


class WorkflowError(ValueError):
    """Raised when a transition breaks a guard. Fail loudly."""


@dataclass(frozen=True)
class WorkflowConfig:
    """Loop timers/limits. Defaults are design assumptions to
    confirm with the owning team, not claimed team rules."""

    reminder_days: int = 14        # interview: reminder every 2 weeks
    max_reminders: int = 3         # then escalate to a human owner
    max_loops: int = 4             # finding->reply->recheck cycles
    rulebook_version: str = (
        "SE-Prozess template v1 (version to confirm with team)")
    required_sections: tuple[str, ...] = (
        "Ziel", "Architektur", "Sicherheit", "Test", "Freigabe")

    def __post_init__(self) -> None:
        if self.reminder_days <= 0 or self.max_reminders <= 0 \
                or self.max_loops <= 0:
            raise WorkflowError(
                "reminder_days/max_reminders/max_loops must be positive")
        if not self.rulebook_version.strip():
            raise WorkflowError("rulebook_version must not be empty")
        if not self.required_sections:
            raise WorkflowError("required_sections must not be empty")


def load_workflow_config(
    path: str | Path | None,
) -> WorkflowConfig:
    """Load loop timers + rulebook from se-rules.yaml.

    Reads ``se_auftraege.workflow`` and
    ``se_auftraege.qualitative`` (required_sections,
    rulebook_version). Unknown workflow keys fail loudly.
    """
    if path is None:
        return WorkflowConfig()
    path = Path(path)
    if not path.is_file():
        raise WorkflowError(f"rule file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise WorkflowError(f"{path}: invalid YAML: {exc}") from exc
    raw = (data or {}).get("se_auftraege", data) or {}
    workflow = raw.get("workflow") or {}
    qualitative = raw.get("qualitative") or {}
    if not isinstance(workflow, dict) or not isinstance(qualitative, dict):
        raise WorkflowError(f"{path}: workflow/qualitative must be maps")
    unknown = set(workflow) - {"reminder_days", "max_reminders",
                               "max_loops"}
    if unknown:
        raise WorkflowError(
            f"{path}: unknown workflow key(s): "
            f"{', '.join(sorted(unknown))}")
    defaults = WorkflowConfig()
    sections = qualitative.get("required_sections")
    return WorkflowConfig(
        reminder_days=workflow.get("reminder_days",
                                   defaults.reminder_days),
        max_reminders=workflow.get("max_reminders",
                                   defaults.max_reminders),
        max_loops=workflow.get("max_loops", defaults.max_loops),
        rulebook_version=str(qualitative.get(
            "rulebook_version", defaults.rulebook_version)),
        required_sections=(tuple(sections) if sections
                           else defaults.required_sections),
    )


@dataclass
class EmailRecord:
    """Outbox record. Draft -> human approval -> sent -> reply.

    This module never sends; ``sent_at``/``message_id`` are recorded
    by the human or a future approved adapter (TIM Flow/Jira/mail).
    """

    kind: str                      # "finding" | "reminder" | "return"
    draft_at: str
    subject: str
    approved_by: str = ""
    sent_at: str = ""
    message_id: str = ""
    reply_at: str = ""
    reply_summary: str = ""


@dataclass
class AuditEvent:
    seq: int
    at: str
    from_state: str
    to_state: str
    actor: str                     # "system" | "human:<name>" | "bearbeiter"
    reason: str


@dataclass
class WorkflowCase:
    """One SE-Auftrag (or one finding) travelling the loop."""

    se_id: str
    bearbeiter: str = ""
    application: str = ""
    state: str = NEU
    loop_count: int = 0
    reminder_count: int = 0
    quant_ok: bool = False
    documents_complete: bool = False
    qualitative_flags: tuple[str, ...] = ()
    human_decision: str = ""       # "accept" | "return" | ""
    human_decided_by: str = ""
    verified_recheck: bool = False
    override_reason: str = ""
    override_by: str = ""
    rulebook_version: str = ""
    emails: list[EmailRecord] = field(default_factory=list)
    audit: list[AuditEvent] = field(default_factory=list)

    @property
    def idempotency_key(self) -> str:
        return f"WF-{self.se_id}"

    def _log(self, at: date, from_state: str, actor: str,
             reason: str) -> None:
        self.audit.append(AuditEvent(
            seq=len(self.audit) + 1, at=at.isoformat(),
            from_state=from_state, to_state=self.state,
            actor=actor, reason=reason))


def transition(
    case: WorkflowCase,
    to_state: str,
    at: date,
    actor: str = "system",
    reason: str = "",
    config: WorkflowConfig | None = None,
) -> WorkflowCase:
    """Move a case, enforcing the map + evidence guards.

    Guards (the point of the design):
    - QUALITATIV_PRUEFUNG needs quant_ok/documents_complete, or a
      recorded human override (override_reason + override_by).
    - ABGESCHLOSSEN needs human_decision == "accept" by a named
      human AND verified_recheck. System alone can never close.
    - ERINNERT needs a finding state first (map) and a recorded,
      human-approved sent email (outbox) for this loop.
    - ESKALIERT is allowed from the map; callers use
      should_escalate() for the timer/loop policy.
    """
    config = config or WorkflowConfig()
    if to_state not in STATES:
        raise WorkflowError(f"unknown state {to_state!r}")
    if to_state not in ALLOWED_TRANSITIONS[case.state]:
        raise WorkflowError(
            f"{case.se_id}: transition {case.state} -> {to_state} "
            "is not allowed")
    if to_state == QUALITATIV_PRUEFUNG:
        override = bool(case.override_reason.strip()
                        and case.override_by.strip())
        if not (case.quant_ok and case.documents_complete) \
                and not override:
            raise WorkflowError(
                f"{case.se_id}: qualitative check before quantitative "
                "pass needs documents complete or a recorded human "
                "override (reason + name)")
    if to_state == ABGESCHLOSSEN:
        if case.human_decision != "accept" \
                or not case.human_decided_by.strip():
            raise WorkflowError(
                f"{case.se_id}: closing needs a recorded human "
                "'accept' decision by a named human")
        if not case.verified_recheck:
            raise WorkflowError(
                f"{case.se_id}: closing needs a verified re-check "
                "(fresh data, documents complete); never blind-close")
    if to_state == ERINNERT:
        sent = [e for e in case.emails if e.sent_at and e.approved_by]
        if not sent:
            raise WorkflowError(
                f"{case.se_id}: reminder state needs a human-approved "
                "sent email recorded in the outbox first")
        if case.reminder_count > config.max_reminders:
            raise WorkflowError(
                f"{case.se_id}: reminder limit "
                f"({config.max_reminders}) exceeded; escalate instead")
    from_state = case.state
    case.state = to_state
    if to_state == DOKUMENT_FEHLT and from_state in (
            ERNEUT_PRUEFEN, MENSCH_ENTSCHEIDET):
        case.loop_count += 1
        case.verified_recheck = False
        case.human_decision = ""
        case.human_decided_by = ""
    case._log(at, from_state, actor, reason)
    return case


def draft_email(case: WorkflowCase, kind: str, at: date,
                subject: str) -> EmailRecord:
    """Create an outbox draft. A human must approve before sending."""
    record = EmailRecord(kind=kind, draft_at=at.isoformat(),
                         subject=subject)
    case.emails.append(record)
    return record


def record_email_sent(case: WorkflowCase, record: EmailRecord,
                      approved_by: str, sent_at: date,
                      message_id: str) -> EmailRecord:
    """Record human-approved sending. Idempotent per message_id:
    recording the same message twice changes nothing."""
    if not approved_by.strip():
        raise WorkflowError(
            f"{case.se_id}: email needs a named human approver; "
            "the system never auto-sends")
    for existing in case.emails:
        if existing.message_id and existing.message_id == message_id:
            return existing
    record.approved_by = approved_by
    record.sent_at = sent_at.isoformat()
    record.message_id = message_id
    return record


def record_reply(case: WorkflowCase, at: date,
                 summary: str) -> EmailRecord:
    """Attach a Bearbeiter reply to the latest sent email."""
    sent = [e for e in case.emails if e.sent_at]
    if not sent:
        raise WorkflowError(
            f"{case.se_id}: reply recorded but no sent email exists")
    record = sent[-1]
    record.reply_at = at.isoformat()
    record.reply_summary = summary
    return record


def reminder_due(case: WorkflowCase, today: date,
                 config: WorkflowConfig | None = None) -> bool:
    """True when reminded, no reply, and reminder_days have passed."""
    config = config or WorkflowConfig()
    if case.state != ERINNERT:
        return False
    sent = [e for e in case.emails if e.sent_at and not e.reply_at]
    if not sent:
        return False
    last_sent = date.fromisoformat(sent[-1].sent_at)
    return today >= last_sent + timedelta(days=config.reminder_days)


def should_escalate(case: WorkflowCase,
                    config: WorkflowConfig | None = None) -> bool:
    config = config or WorkflowConfig()
    return (case.reminder_count >= config.max_reminders
            or case.loop_count >= config.max_loops)


class WorkflowStore:
    """In-memory state store with idempotent ingest.

    Production shape (planned): same contract on a database table
    keyed by idempotency_key, audit events append-only. The lab
    version keeps it in memory so tests/demo run offline.
    """

    def __init__(self) -> None:
        self.cases: dict[str, WorkflowCase] = {}

    def ingest(self, cases: list[WorkflowCase]) -> tuple[int, int]:
        """Add new cases; duplicates by idempotency key are skipped.
        Returns (added, skipped). Re-running a wave is a no-op."""
        added = skipped = 0
        for case in cases:
            if case.idempotency_key in self.cases:
                skipped += 1
                continue
            self.cases[case.idempotency_key] = case
            added += 1
        return added, skipped

    def counts(self) -> dict[str, int]:
        counter = Counter(c.state for c in self.cases.values())
        return {state: counter.get(state, 0) for state in STATES}


def evidence_pack(case: WorkflowCase,
                  config: WorkflowConfig | None = None) -> dict[str, Any]:
    """Per-case evidence summary for audit re-performance.

    Contains the rulebook/template version the qualitative check was
    matched against, every email/reply record, the human decision
    and the full audit trail. A hash over the pack lets a later
    reviewer prove it was not altered after closing.
    """
    config = config or WorkflowConfig()
    pack: dict[str, Any] = {
        "se_id": case.se_id,
        "idempotency_key": case.idempotency_key,
        "final_state": case.state,
        "loop_count": case.loop_count,
        "reminder_count": case.reminder_count,
        "rulebook_version": case.rulebook_version
        or config.rulebook_version,
        "required_sections": list(config.required_sections),
        "qualitative_flags": list(case.qualitative_flags),
        "human_decision": case.human_decision,
        "human_decided_by": case.human_decided_by,
        "verified_recheck": case.verified_recheck,
        "emails": [vars(e) for e in case.emails],
        "audit": [vars(e) for e in case.audit],
    }
    canonical = json.dumps(pack, sort_keys=True, ensure_ascii=False)
    pack["pack_sha256"] = hashlib.sha256(
        canonical.encode("utf-8")).hexdigest()
    return pack


# --- 100-Auftrag simulation (illustrative, seeded) -------------------
#
# Story model, stated so the numbers are explainable: 100 SE-Aufträge
# enter one quarterly wave. Each Bearbeiter has a responsiveness trait
# drawn once (responsive / slow / silent). Documents may be missing at
# ingest; after a reply the upload may still be incomplete; the
# qualitative pre-check flags template signals on some documents; a
# human accepts or returns. Timers are simulated in 14-day steps.
# Rates below are assumptions for the demo story, not measurements.

_BEHAVIOURS = (("responsive", 0.60), ("slow", 0.25), ("silent", 0.15))
_REPLY_P = {"responsive": 0.90, "slow": 0.45, "silent": 0.05}
_UPLOAD_AFTER_REPLY_P = 0.85
_QUAL_FLAG_P = 0.35
_HUMAN_RETURN_FLAGGED_P = 0.55
_HUMAN_RETURN_CLEAN_P = 0.05


@dataclass
class SimulationResult:
    waves: list[dict[str, Any]] = field(default_factory=list)
    cases: list[WorkflowCase] = field(default_factory=list)
    seed: int = 0
    order_count: int = 0

    def final_counts(self) -> dict[str, int]:
        counter = Counter(c.state for c in self.cases)
        return {s: counter.get(s, 0) for s in STATES}


def simulate_wave(
    order_count: int = 100,
    seed: int = 20261212,
    start: date = date(2026, 12, 11),
    config: WorkflowConfig | None = None,
) -> SimulationResult:
    """Run the full loop on synthetic Aufträge, wave by wave.

    Deterministic for a given seed. Every case ends ABGESCHLOSSEN or
    ESKALIERT; wave snapshots always sum to order_count.
    """
    config = config or WorkflowConfig()
    rng = random.Random(seed)
    store = WorkflowStore()
    behaviour: dict[str, str] = {}
    cases: list[WorkflowCase] = []
    for i in range(1, order_count + 1):
        se_id = f"SE-2026-{i:05d}"
        roll, acc, trait = rng.random(), 0.0, "silent"
        for name, weight in _BEHAVIOURS:
            acc += weight
            if roll <= acc:
                trait = name
                break
        behaviour[se_id] = trait
        cases.append(WorkflowCase(
            se_id=se_id,
            bearbeiter=f"Bearbeiter {1 + (i % 12):02d} (fiktiv)",
            application="Zahlungsverkehr (fiktiv)",
            rulebook_version=config.rulebook_version,
        ))
    store.ingest(cases)
    # Idempotency proof inside the demo: re-ingest changes nothing.
    store.ingest(cases)
    result = SimulationResult(seed=seed, order_count=order_count,
                              cases=cases)

    def snapshot(label: str, at: date, note: str) -> None:
        counts = store.counts()
        assert sum(counts.values()) == order_count
        result.waves.append({"wave": label, "at": at.isoformat(),
                             "counts": counts, "note": note})

    today = start
    snapshot("0 Ingest", today,
             f"{order_count} SE-Aufträge ingested (NEU), dedup by "
             "idempotency key")

    # Step 2: quantitative check — documents uploaded or not?
    for case in cases:
        case.documents_complete = rng.random() < 0.72
        case.quant_ok = case.documents_complete
        if case.quant_ok:
            transition(case, QUANT_OK, today,
                       reason="quantitative: documents complete, "
                              "age/four-eyes ok")
        else:
            transition(case, DOKUMENT_FEHLT, today,
                       reason="quantitative: required documents "
                              "missing -> Auffälligkeit")
    snapshot("1 Quantitativ", today,
             "documents present -> QUANT_OK, missing -> "
             "DOKUMENT_FEHLT (finding)")

    # Steps 3-5: reminder loop until qualitative or escalation.
    # Cases already QUANT_OK go straight to qualitative in step 6.
    for round_no in range(1, config.max_loops + 2):
        pending = [c for c in cases if c.state == DOKUMENT_FEHLT]
        if not pending:
            break
        for case in pending:
            if should_escalate(case, config):
                transition(case, ESKALIERT, today, actor="human:Control-Team",
                           reason="loop/reminder limit reached, "
                                  "human owner takes over")
                continue
            kind = "finding" if case.reminder_count == 0 else "reminder"
            record = draft_email(
                case, kind, today,
                f"Auffälligkeit {case.se_id}: Dokumente fehlen")
            case.reminder_count += 1
            record_email_sent(
                case, record, approved_by="Control-Team (fiktiv)",
                sent_at=today,
                message_id=f"<{case.se_id}-{case.reminder_count}"
                           "@example.invalid>")
            transition(case, ERINNERT, today,
                       reason=f"email {kind} approved by human and "
                              "sent (recorded, not auto-sent)")
        snapshot(f"2.{round_no} Erinnert", today,
                 "finding email/reminder sent (human approved), "
                 "sent timestamp + message-id recorded")
        today += timedelta(days=config.reminder_days)
        for case in [c for c in cases if c.state == ERINNERT]:
            if rng.random() < _REPLY_P[behaviour[case.se_id]]:
                record_reply(case, today,
                             "Bearbeiter: Dokumente hochgeladen "
                             "(behauptet)")
                transition(case, ANTWORT_ERHALTEN, today,
                           actor="bearbeiter",
                           reason="reply received, tracked on the "
                                  "sent email record")
                transition(case, ERNEUT_PRUEFEN, today,
                           reason="reply claims fixed -> fresh "
                                  "re-check, never trust the reply")
                if rng.random() < _UPLOAD_AFTER_REPLY_P:
                    case.documents_complete = True
                    case.quant_ok = True
                    case.verified_recheck = True
                    transition(case, QUALITATIV_PRUEFUNG, today,
                               reason="re-check: documents now "
                                      "complete -> qualitative")
                else:
                    case.documents_complete = False
                    case.quant_ok = False
                    transition(case, DOKUMENT_FEHLT, today,
                               reason="re-check: still missing -> "
                                      "loop back, loop_count +1")
            elif should_escalate(case, config):
                transition(case, ESKALIERT, today,
                           actor="human:Control-Team",
                           reason=f"no reply after "
                                  f"{case.reminder_count} reminders, "
                                  "escalated to human owner")
            else:
                # No reply yet: back to finding state for next
                # reminder round (timer: reminder_days passed).
                transition(case, DOKUMENT_FEHLT, today,
                           reason=f"no reply within "
                                  f"{config.reminder_days} days -> "
                                  "next reminder due")
        snapshot(f"3.{round_no} Antwort+Recheck", today,
                 "replies tracked, re-check on fresh data: uploaded "
                 "-> qualitative, still missing -> loop, silent -> "
                 "reminder/escalation")

    # Step 6-7: qualitative (flag-only) + human decision, with
    # return loop back into the reminder cycle (bounded).
    for case in cases:
        if case.state == QUANT_OK:
            case.verified_recheck = True
            transition(case, QUALITATIV_PRUEFUNG, today,
                       reason="quantitative ok -> open documents, "
                              "match against rulebook template")
    snapshot("4 Qualitativ", today,
             "documents opened, deterministic + AI pre-check flags "
             "only, matched against rulebook sections")
    guard = 0
    while any(c.state in (QUALITATIV_PRUEFUNG, DOKUMENT_FEHLT)
                  for c in cases):
        guard += 1
        if guard > config.max_loops + 4:
            break
        for case in [c for c in cases
                     if c.state == QUALITATIV_PRUEFUNG]:
            flagged = rng.random() < _QUAL_FLAG_P
            case.qualitative_flags = (
                ("missing required section: Test",) if flagged else ())
            transition(case, MENSCH_ENTSCHEIDET, today,
                       reason="pre-check done (flag-only), human "
                              "opens document and decides")
            return_p = (_HUMAN_RETURN_FLAGGED_P if flagged
                        else _HUMAN_RETURN_CLEAN_P)
            if rng.random() < return_p \
                    and case.loop_count < config.max_loops:
                case.human_decision = "return"
                case.human_decided_by = "Control-Team (fiktiv)"
                transition(case, DOKUMENT_FEHLT, today,
                           actor="human:Control-Team",
                           reason="human returned document with "
                                  "reason -> loop back to finding")
            else:
                case.human_decision = "accept"
                case.human_decided_by = "Control-Team (fiktiv)"
                if not case.verified_recheck:
                    case.verified_recheck = case.documents_complete
                transition(case, ABGESCHLOSSEN, today,
                           actor="human:Control-Team",
                           reason="human accept + verified re-check "
                                  "-> closed, evidence pack written")
        # Returned cases re-enter the reminder loop once per pass.
        # All return emails go out the same day; the 14-day timer
        # advances once per pass, not once per case.
        returned = [c for c in cases if c.state == DOKUMENT_FEHLT]
        for case in returned:
            if should_escalate(case, config):
                transition(case, ESKALIERT, today,
                           actor="human:Control-Team",
                           reason="loop limit after qualitative "
                                  "return, escalated")
                continue
            record = draft_email(
                case, "return", today,
                f"Auffälligkeit {case.se_id}: Dokument zurück")
            case.reminder_count += 1
            record_email_sent(
                case, record, approved_by="Control-Team (fiktiv)",
                sent_at=today,
                message_id=f"<{case.se_id}-ret{case.loop_count}-"
                           f"{case.reminder_count}@example.invalid>")
            transition(case, ERINNERT, today,
                       reason="return email human-approved and sent")
        if any(c.state == ERINNERT for c in cases):
            today += timedelta(days=config.reminder_days)
        for case in [c for c in cases if c.state == ERINNERT]:
            if rng.random() < _REPLY_P[behaviour[case.se_id]]:
                record_reply(case, today,
                             "Bearbeiter: korrigiert hochgeladen")
                transition(case, ANTWORT_ERHALTEN, today,
                           actor="bearbeiter", reason="reply tracked")
                transition(case, ERNEUT_PRUEFEN, today,
                           reason="fresh re-check after correction")
                case.documents_complete = True
                case.quant_ok = True
                case.verified_recheck = True
                transition(case, QUALITATIV_PRUEFUNG, today,
                           reason="documents complete again -> "
                                  "qualitative re-check")
            elif should_escalate(case, config):
                transition(case, ESKALIERT, today,
                           actor="human:Control-Team",
                           reason="no reply after qualitative return")
            else:
                transition(case, DOKUMENT_FEHLT, today,
                           reason="no reply -> reminder due again")
    snapshot("5 Mensch+Abschluss", today,
             "human accept + verified -> ABGESCHLOSSEN, returned -> "
             "loop, limits -> ESKALIERT")
    return result


def render_simulation(result: SimulationResult) -> str:
    lines = [
        f"Workflow simulation: {result.order_count} SE-Aufträge "
        f"(synthetic, seed {result.seed})",
        "wave | at | " + " | ".join(STATES),
    ]
    for wave in result.waves:
        counts = wave["counts"]
        lines.append(
            f"{wave['wave']} | {wave['at']} | "
            + " | ".join(str(counts[s]) for s in STATES))
        lines.append(f"  {wave['note']}")
    final = result.final_counts()
    lines.append(
        f"Final: {final[ABGESCHLOSSEN]} abgeschlossen, "
        f"{final[ESKALIERT]} eskaliert, "
        f"total {sum(final.values())}")
    return "\n".join(lines)
