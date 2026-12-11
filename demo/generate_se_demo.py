"""Generate a realistic, seeded synthetic SE-Auftrag export.

FICTIONAL LAB DATA. The company ("RheinMain Wertpapierhaus GmbH"),
applications, people and orders are invented; any resemblance to
real people or systems is coincidental. No real bank data, no real
control list, no real Octane/TIM Flow export format.

Why: the first demo was blocks (620 identical young/complete rows,
40 age-only rows, ...). That proved the rules mechanically but did
not look like work. This version simulates a *population* first and
then cuts the export slice a control team would look at. Findings
emerge from the model + rules in se-rules.yaml; they are not
planted in blocks. Exact boundary decoys live in edge-cases.csv.

Generative model (assumptions for a lab demo, documented so a
reviewer can challenge them; see docs/demo-data.md):
- Population: orders created 2025-12-01..2026-12-11, ~800/month
  with seasonality (Christmas/summer dips, quarter-end spikes).
- Export slice: every order still open on the as-of date (backlog
  for a quarterly quantitative wave) plus orders closed in the
  last 30 days (recent closures still audited for documents).
  Hence ~2,400 rows from a ~9,700-order simulated year.
- Eight fictional finance applications, different criticality,
  owners and DORA-theme *labels* (theme labels only, not a claim
  about any real institution's controls).
- 32 fictional Bearbeiter, different capacity/experience; a few
  overloaded. Overload lengthens closure and raises document gaps,
  so findings cluster as they do in real backlogs.
- Closure time lognormal, median ~38 days before factors,
  sigma 0.8: most close in weeks, a tail stays open many months.
  Status is derived from closure vs as-of, never block-assigned.
- Documents Architektur/Sicherheit/Testkonzept/Freigabe (required)
  plus Betriebskonzept (in export, not required). Each has an
  upload lag (lognormal, document-specific median) and a small
  never-uploaded probability depending on document, application
  criticality and overload. Young orders often miss late documents;
  the control flags that (grace-period debate: docs/phases.md).
- One fixed seed: same code + seed = identical export.

Run: python demo/generate_se_demo.py
"""

from __future__ import annotations

import csv
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
AS_OF = date(2026, 12, 11)
SEED = 20261211
REQUIRED = ["Architektur", "Sicherheit", "Testkonzept", "Freigabe"]
ALL_DOCUMENTS = [*REQUIRED, "Betriebskonzept"]

MONTHLY_VOLUME = [
    (2025, 12, 610), (2026, 1, 740), (2026, 2, 770), (2026, 3, 850),
    (2026, 4, 800), (2026, 5, 830), (2026, 6, 870), (2026, 7, 720),
    (2026, 8, 700), (2026, 9, 880), (2026, 10, 860), (2026, 11, 900),
    (2026, 12, 290),
]

# name, weight, criticality, owner, DORA-theme label,
# closure factor, document-care factor (<1 = more careful)
APPLICATIONS = [
    ("Fondsbuchhaltung", 18, "kritisch", "Petra Lindner",
     "ICT-Risikomanagement", 1.25, 0.7),
    ("Depotverwaltung", 16, "kritisch", "Markus Seidel",
     "ICT-Risikomanagement", 1.2, 0.75),
    ("Orderrouting", 14, "kritisch", "Jens Krawczyk",
     "Resilienztests", 1.15, 0.8),
    ("Zahlungsverkehr", 12, "kritisch", "Sabine Roth",
     "Vorfallbehandlung", 1.1, 0.8),
    ("Kundenportal", 12, "wichtig", "Deniz Yilmaz",
     "Vorfallbehandlung", 0.95, 1.0),
    ("Risiko-Reporting", 10, "wichtig", "Claudia Brenner",
     "ICT-Risikomanagement", 1.05, 0.9),
    ("Stammdaten-Service", 10, "wichtig", "Tomasz Nowak",
     "Drittparteienrisiko", 0.9, 1.1),
    ("Dokumentenarchiv", 8, "normal", "Heike Sommer",
     "Drittparteienrisiko", 0.85, 1.25),
]

BEARBEITER_NAMES = [
    "Anna Berger", "Lukas Hoffmann", "Mia Schneider", "Paul Wagner",
    "Lea Fischer", "Jonas Weber", "Emma Meyer", "Felix Schulz",
    "Hannah Koch", "Tim Richter", "Laura Klein", "David Wolf",
    "Sarah Neumann", "Jan Schwarz", "Julia Zimmermann",
    "Moritz Krueger", "Nina Hartmann", "Simon Lange", "Marie Werner",
    "Tobias Schmitt", "Katharina Vogel", "Florian Kaiser",
    "Sophie Brandt", "Niklas Fuchs", "Carolin Peters",
    "Stefan Lehmann", "Melanie Graf", "Andreas Busch",
    "Vanessa Horn", "Christian Seifert", "Isabel Frank",
    "Oliver Brandt",
]

# document -> (median upload lag days, base never-uploaded prob.)
DOCUMENT_MODEL = {
    "Architektur": (3, 0.020),
    "Sicherheit": (5, 0.030),
    "Testkonzept": (9, 0.050),
    "Freigabe": (12, 0.025),
    "Betriebskonzept": (21, 0.10),
}

HEADERS = [
    "SE-Auftragsnummer", "Anwendung", "Kritikalität", "DORA-Thema",
    "Bearbeiter", "Verantwortlicher", "Freigeber", "Erstelldatum",
    "Status", "Abschlussdatum", "Dokumente", "ICT-Dienstleister",
    "Register-Eintrag", "Nachweis Sicherheitstest Datum",
    "Nachweis Backuptest Datum",
]
# Fictional ICT providers per application (third-party register story)
PROVIDERS = {
    "Fondsbuchhaltung": "NordCloud Services GmbH",
    "Depotverwaltung": "NordCloud Services GmbH",
    "Orderrouting": "AlpenNetz AG",
    "Zahlungsverkehr": "AlpenNetz AG",
    "Kundenportal": "WebWerk GmbH",
    "Stammdaten-Service": "DatenHaus GmbH",
    "Dokumentenarchiv": "DatenHaus GmbH",
}


@dataclass(frozen=True)
class Bearbeiter:
    name: str
    capacity: float
    experience_years: int
    load_factor: float  # >1 = overloaded


@dataclass(frozen=True)
class SimulatedOrder:
    se_id: str
    application: str
    criticality: str
    dora_theme: str
    bearbeiter: str
    verantwortlicher: str
    created: date
    closure: date
    documents: tuple[str, ...]
    freigeber: str = ""
    ict_provider: str = ""
    register_entry: str = ""
    sicherheitstest: str = ""
    backuptest: str = ""

    @property
    def is_closed(self) -> bool:
        return self.closure <= AS_OF

    def to_row(self, rng: random.Random) -> dict[str, str]:
        if self.is_closed:
            status = rng.choices(
                ["abgeschlossen", "erledigt"], weights=[85, 15])[0]
        else:
            age = (AS_OF - self.created).days
            status = rng.choices(
                ["offen", "in Bearbeitung", "wartend"],
                weights=[45, 43, 30 if age > 180 else 12])[0]
        return {
            "SE-Auftragsnummer": self.se_id,
            "Anwendung": self.application,
            "Kritikalität": self.criticality,
            "DORA-Thema": self.dora_theme,
            "Bearbeiter": self.bearbeiter,
            "Verantwortlicher": self.verantwortlicher,
            "Freigeber": self.freigeber,
            "Erstelldatum": self.created.isoformat(),
            "Status": status,
            "Abschlussdatum": (
                self.closure.isoformat() if self.is_closed else ""),
            "Dokumente": "; ".join(self.documents),
            "ICT-Dienstleister": self.ict_provider,
            "Register-Eintrag": self.register_entry,
            "Nachweis Sicherheitstest Datum": self.sicherheitstest,
            "Nachweis Backuptest Datum": self.backuptest,
        }


def _bearbeiter_pool(rng: random.Random) -> list[Bearbeiter]:
    pool = []
    for name in BEARBEITER_NAMES:
        capacity = round(rng.uniform(0.7, 1.4), 2)
        experience = rng.randint(1, 14)
        load = rng.lognormvariate(math.log(1.0), 0.28)
        load *= 1.0 - min(experience, 10) * 0.012
        pool.append(Bearbeiter(name, capacity, experience, round(load, 2)))
    return pool


def _created_date(rng: random.Random, year: int, month: int) -> date:
    last_day = AS_OF.day if (year, month) == (2026, 12) else 28
    days = [date(year, month, d) for d in range(1, last_day + 1)]
    weights = []
    for day in days:
        weight = 0.06 if day.weekday() >= 5 else 1.0
        if month in (3, 6, 9, 11) and day.day >= 24:
            weight *= 1.7
        if month == 12 and day.day >= 22:
            weight *= 0.35
        weights.append(weight)
    return rng.choices(days, weights=weights)[0]


def simulate_population(seed: int = SEED) -> list[SimulatedOrder]:
    rng = random.Random(seed)
    pool = _bearbeiter_pool(rng)
    assignment_weights = [b.capacity for b in pool]
    app_weights = [a[1] for a in APPLICATIONS]
    raw = []
    sequence = 0
    for year, month, volume in MONTHLY_VOLUME:
        for _ in range(volume):
            sequence += 1
            created = _created_date(rng, year, month)
            (app_name, _w, criticality, owner, dora,
             closure_factor, care_factor) = rng.choices(
                APPLICATIONS, weights=app_weights)[0]
            person = rng.choices(pool, weights=assignment_weights)[0]
            median_days = 38 * closure_factor * person.load_factor
            closure_days = int(rng.lognormvariate(
                math.log(median_days), 0.8))
            closure = created + timedelta(
                days=max(2, min(closure_days, 540)))
            documents = []
            for document, (lag_median, never_base) in \
                    DOCUMENT_MODEL.items():
                never_p = min(0.35, never_base * care_factor
                              * (0.7 + 0.5 * person.load_factor))
                if rng.random() < never_p:
                    continue
                lag = int(rng.lognormvariate(math.log(lag_median), 0.7))
                uploaded = created + timedelta(days=max(0, lag))
                # Closed orders complete their documents to close
                # (unless never uploaded); open orders show what has
                # been uploaded by the snapshot date.
                if closure <= AS_OF or uploaded <= AS_OF:
                    documents.append(document)
            # Four-eyes: approver is usually the owner, sometimes
            # another senior; rarely (overloaded, small team) the
            # Bearbeiter approves own work -> finding emerges.
            roll = rng.random()
            if roll < 0.015 + 0.02 * max(0.0, person.load_factor - 1):
                freigeber = person.name
            elif roll < 0.85:
                freigeber = owner
            else:
                freigeber = rng.choice(
                    [a[3] for a in APPLICATIONS if a[3] != owner])
            provider = PROVIDERS.get(app_name, "")
            # Register entry is provider-level, not per order:
            # one fictional provider is missing from the register.
            register = ""
            if provider:
                register = "nein" if provider == "AlpenNetz AG" else "ja"
            # Evidence dates are application-level (last security /
            # backup test for the application), same for its orders.
            _ev = {
                "Fondsbuchhaltung": ("2026-03-15", "2026-09-01"),
                "Depotverwaltung": ("2025-08-20", "2026-10-05"),
                "Orderrouting": ("2026-06-10", "2025-07-01"),
                "Zahlungsverkehr": ("", "2026-08-18"),
            }
            sicherheitstest, backuptest = _ev.get(app_name, ("", ""))
            raw.append((created, sequence, SimulatedOrder(
                se_id="", application=app_name, criticality=criticality,
                dora_theme=dora, bearbeiter=person.name,
                verantwortlicher=owner, created=created,
                closure=closure, documents=tuple(documents),
                freigeber=freigeber, ict_provider=provider,
                register_entry=register,
                sicherheitstest=sicherheitstest, backuptest=backuptest)))
    raw.sort(key=lambda item: (item[0], item[1]))
    return [
        SimulatedOrder(
            se_id=f"SE-2026-{index:05d}", application=o.application,
            criticality=o.criticality, dora_theme=o.dora_theme,
            bearbeiter=o.bearbeiter, verantwortlicher=o.verantwortlicher,
            created=o.created, closure=o.closure, documents=o.documents,
            freigeber=o.freigeber, ict_provider=o.ict_provider,
            register_entry=o.register_entry,
            sicherheitstest=o.sicherheitstest, backuptest=o.backuptest)
        for index, (_c, _s, o) in enumerate(raw, start=1)
    ]


def export_slice(population: list[SimulatedOrder]) -> list[SimulatedOrder]:
    cutoff = AS_OF - timedelta(days=30)
    return [o for o in population if not o.is_closed or o.closure > cutoff]


def generate_rows(seed: int = SEED) -> list[dict[str, str]]:
    rng = random.Random(seed + 1)  # status wording only
    return [o.to_row(rng) for o in export_slice(simulate_population(seed))]


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    next_month = date(year + (month == 12), month % 12 + 1, 1)
    last = (next_month - date(year, month, 1)).days
    return date(year, month, min(day.day, last))


def expected_findings(rows: list[dict[str, str]]) -> dict[str, int]:
    """Independent count from rows (does not import the tool)."""
    closed = {"abgeschlossen", "erledigt", "geschlossen", "closed"}
    age = docs = flagged = four = evidence = third = 0
    seen_ev: set = set()
    seen_third: set = set()
    for row in rows:
        created = date.fromisoformat(row["Erstelldatum"])
        present = {d.strip() for d in row["Dokumente"].split(";")
                   if d.strip()}
        is_age = (row["Status"].strip().lower() not in closed
                  and AS_OF > _add_months(created, 3))
        is_docs = (any(d not in present for d in REQUIRED)
                   and (row["Status"].strip().lower() in closed
                        or AS_OF > _add_months(created, 3)))
        is_four = bool(row.get("Freigeber")) and \
            row["Freigeber"] == row["Bearbeiter"]
        is_evidence = 0
        if row.get("Kritikalität") == "kritisch":
            for col in ("Nachweis Sicherheitstest Datum",
                        "Nachweis Backuptest Datum"):
                key = (row["Anwendung"], col)
                if key in seen_ev:
                    continue
                seen_ev.add(key)
                val = row.get(col, "")
                if not val or AS_OF > _add_months(
                        date.fromisoformat(val), 12):
                    is_evidence += 1
        tkey = (row["Anwendung"], row.get("ICT-Dienstleister", ""))
        is_third = bool(row.get("ICT-Dienstleister")) and \
            tkey not in seen_third and \
            row.get("Register-Eintrag", "").lower() != "ja"
        seen_third.add(tkey)
        age += is_age
        docs += is_docs
        four += is_four
        evidence += is_evidence
        third += is_third
        flagged += bool(is_age or is_docs or is_four
                        or is_evidence or is_third)
    total = age + docs + four + evidence + third
    return {"rows": len(rows), "age_findings": age,
            "document_findings": docs, "four_eyes_findings": four,
            "evidence_findings": evidence,
            "third_party_findings": third,
            "total_findings": total,
            "flagged_orders": flagged}


def summary_stats(rows: list[dict[str, str]]) -> dict:
    expected = expected_findings(rows)
    buckets: Counter[str] = Counter()
    for row in rows:
        created = date.fromisoformat(row["Erstelldatum"])
        for limit, label in ((1, "0-1"), (3, "1-3"), (6, "3-6"),
                             (12, "6-12")):
            if AS_OF <= _add_months(created, limit):
                buckets[label] += 1
                break
        else:
            buckets[">12"] += 1
    missing_rate = {}
    for document in ALL_DOCUMENTS:
        missing = sum(
            document not in {d.strip()
                             for d in r["Dokumente"].split(";")}
            for r in rows)
        missing_rate[document] = round(missing / len(rows), 4)
    return {
        **expected,
        "findings_rate_of_orders": round(
            expected["flagged_orders"] / len(rows), 4),
        "status": dict(sorted(Counter(
            r["Status"] for r in rows).items())),
        "aging_buckets": dict(sorted(buckets.items())),
        "missing_rate_by_document": missing_rate,
        "applications": dict(Counter(
            r["Anwendung"] for r in rows).most_common()),
        "distinct_bearbeiter": len({r["Bearbeiter"] for r in rows}),
    }


EXPECTED = expected_findings(generate_rows())

EDGE_CASE_ROWS = [
    {"SE-Auftragsnummer": "SE-EDGE-001", "Anwendung": "Depotverwaltung",
     "Kritikalität": "kritisch", "DORA-Thema": "ICT-Risikomanagement",
     "Bearbeiter": "Anna Berger", "Verantwortlicher": "Markus Seidel",
     "Erstelldatum": "2026-09-11", "Status": "offen",
     "Abschlussdatum": "", "Dokumente": "; ".join(REQUIRED)},
    {"SE-Auftragsnummer": "SE-EDGE-002", "Anwendung": "Depotverwaltung",
     "Kritikalität": "kritisch", "DORA-Thema": "ICT-Risikomanagement",
     "Bearbeiter": "Anna Berger", "Verantwortlicher": "Markus Seidel",
     "Erstelldatum": "2026-09-10", "Status": "offen",
     "Abschlussdatum": "", "Dokumente": "; ".join(REQUIRED)},
    {"SE-Auftragsnummer": "SE-EDGE-003", "Anwendung": "Orderrouting",
     "Kritikalität": "kritisch", "DORA-Thema": "Resilienztests",
     "Bearbeiter": "Lukas Hoffmann", "Verantwortlicher": "Jens Krawczyk",
     "Erstelldatum": "2026-01-15", "Status": "abgeschlossen",
     "Abschlussdatum": "2026-03-02", "Dokumente": "; ".join(REQUIRED)},
    {"SE-Auftragsnummer": "SE-EDGE-004", "Anwendung": "Orderrouting",
     "Kritikalität": "kritisch", "DORA-Thema": "Resilienztests",
     "Bearbeiter": "Lukas Hoffmann", "Verantwortlicher": "Jens Krawczyk",
     "Erstelldatum": "2026-01-15", "Status": "abgeschlossen",
     "Abschlussdatum": "2026-03-02",
     "Dokumente": "Architektur; Sicherheit"},
]

for _edge in EDGE_CASE_ROWS:
    _edge.update({
        "Freigeber": _edge["Verantwortlicher"],
        "ICT-Dienstleister": "", "Register-Eintrag": "",
        "Nachweis Sicherheitstest Datum": "2026-06-01",
        "Nachweis Backuptest Datum": "2026-06-01",
    })

# Fictional German document excerpts for flag-only triage.
QUALITATIVE_ROWS = [
    ("SE-2026-04117", "Architektur",
     "Ziel: Ablösung der bisherigen Schnittstelle zur Depotverwaltung. "
     "Architektur: Zwei Services mit Queue dazwischen. Sicherheit: "
     "Zugriff nur über Service-Account. Test: Lasttest mit "
     "Produktionsvolumen. Freigabe: durch Anwendungsowner erteilt.",
     "Ziel; Architektur; Sicherheit; Test; Freigabe",
     "Depotverwaltung", "Anna Berger", "Markus Seidel"),
    ("SE-2026-05230", "Sicherheit",
     "Ziel: Neue Rollen für das Kundenportal. Sicherheit: "
     "Zwei-Faktor-Anmeldung für Admins. Architektur: unverändert. "
     "Freigabe: liegt vor.",
     "Ziel; Sicherheit; Architektur; Freigabe",
     "Kundenportal", "Lea Fischer", "Deniz Yilmaz"),
    ("SE-2026-06102", "Testkonzept",
     "Ziel: Regressionstests für das Orderrouting. Test: TBD, "
     "Testfälle werden nachgereicht. Architektur: siehe Anhang. "
     "Sicherheit: keine Änderung. Freigabe: offen.",
     "Ziel; Test; Architektur; Sicherheit; Freigabe",
     "Orderrouting", "Tim Richter", "Jens Krawczyk"),
    ("SE-2026-03874", "Freigabe",
     "Ziel: Anpassung der Fondsbuchhaltung an neue Buchungslogik. "
     "Architektur: Batch bleibt, Regeln neu. Sicherheit: "
     "Vier-Augen-Prinzip. Test: Abnahme durch Fachbereich.",
     "Ziel; Architektur; Sicherheit; Test",
     "Fondsbuchhaltung", "Mia Schneider", "Petra Lindner"),
    ("SE-2026-07055", "Architektur", "", "",
     "Stammdaten-Service", "Jan Schwarz", "Tomasz Nowak"),
    ("SE-2026-07491", "Sicherheit",
     "Ziel: Verschlüsselung der Archivdaten. Architektur: "
     "Schlüsselverwaltung über HSM. Sicherheit: Rotation alle "
     "90 Tage. Test: Wiederherstellung geprobt. Freigabe: "
     "Sicherheitsbeauftragter hat zugestimmt.",
     "Ziel; Architektur; Sicherheit; Test; Freigabe",
     "Dokumentenarchiv", "Sophie Brandt", "Heike Sommer"),
    ("SE-2026-08120", "Testkonzept",
     "Testkonzept Platzhalter — Inhalt folgt nach Workshop.", "Test",
     "Risiko-Reporting", "David Wolf", "Claudia Brenner"),
    ("SE-2026-08563", "Architektur",
     "Ziel: Neue Zahlungsverkehrsstrecke. Architektur: "
     "Ereignisgesteuert, idempotente Verarbeitung. Sicherheit: "
     "Signierte Nachrichten. Test: Chaos-Test im Vorproduktiven. "
     "Freigabe: Architekturboard 12.11.2026.",
     "Ziel; Architektur; Sicherheit; Test; Freigabe",
     "Zahlungsverkehr", "Sarah Neumann", "Sabine Roth"),
    ("SE-2026-08902", "Sicherheit",
     "Ziel: Berechtigungen im Risiko-Reporting bereinigen. "
     "Sicherheit: Nur Leserechte für Fachbereich. Test: "
     "Stichprobe mit 20 Nutzern. Freigabe: Owner informiert.",
     "Ziel; Sicherheit; Test; Freigabe",
     "Risiko-Reporting", "Marie Werner", "Claudia Brenner"),
    ("SE-2026-09177", "Freigabe",
     "Ziel: Portal-Release Dezember. Architektur: Keine "
     "Strukturänderung. Sicherheit: Penetrationstest ohne "
     "kritische Funde. Test: Abnahmeprotokoll angehängt. "
     "Freigabe: Release-Manager, 08.12.2026.",
     "Ziel; Architektur; Sicherheit; Test; Freigabe",
     "Kundenportal", "Felix Schulz", "Deniz Yilmaz"),
]


def _write_csv(path: Path, headers: list[str],
               rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    population = simulate_population()
    rows = generate_rows()
    _write_csv(HERE / "se-auftraege-export.csv", HEADERS, rows)
    _write_csv(HERE / "edge-cases.csv", HEADERS, EDGE_CASE_ROWS)
    with (HERE / "qualitative-documents.csv").open(
            "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["SE-Auftrag", "Dokument", "Text", "Abschnitte",
                         "Anwendung", "Bearbeiter", "Verantwortlicher"])
        writer.writerows(QUALITATIVE_ROWS)
    print(f"Population simulated: {len(population)} orders "
          f"(2025-12-01..{AS_OF}, seed {SEED})")
    print(f"Wrote se-auftraege-export.csv ({len(rows)} rows, synthetic "
          "slice: open backlog + closures of last 30 days)")
    print(f"Wrote edge-cases.csv ({len(EDGE_CASE_ROWS)} rows)")
    print(f"Wrote qualitative-documents.csv "
          f"({len(QUALITATIVE_ROWS)} extracts)")
    print(json.dumps(summary_stats(rows), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
