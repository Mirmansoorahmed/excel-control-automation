# DORA + ECB/EZB controls for software development

Purpose: information Mir can learn and speak about, mapped to
SE-Prozess-style controls. **Not** a claim that DekaBank does each
item this way. Interview evidence was only: "Dora, EZB-Anfragen
und ISM … und interne Vorgaben" (00:33:55), SE-Prozess ~88 pages
(00:13:14), updated twice a year (00:32:42). **She gave no concrete
DORA example** — the incident-reporting example (00:33:00) was
Mir's. Every article mapping below is our research, not her
examples. Full audit: `transcript-audit.md`. ISM was not
explained — no meaning is invented here.

## Sources (accessed 2026-12-11)

- DORA, Regulation (EU) 2022/2554, EUR-Lex summary/full text:
  https://eur-lex.europa.eu/legal-content/EN/LSU/?uri=oj:JOL_2022_333_R_0001
  Applies since 17 Jan 2025. Five pillars: ICT risk management
  (Art. 5–16), incident management/reporting (Art. 17–23),
  resilience testing (Art. 24–27), ICT third-party risk
  (Art. 28–44), information sharing (Art. 45).
- ECB Guide on outsourcing cloud services to cloud service
  providers (final 16 Jul 2025), supervisory expectations, not
  legally binding, no rules beyond DORA:
  https://www.bankingsupervision.europa.eu/ecb/pub/pdf/ssm.supervisory_guides202507.en.pdf
  Press release:
  https://www.bankingsupervision.europa.eu/press/pr/date/2025/html/ssm.pr250716~c0401b1b6b.en.html
  Themes: governance + ex-ante risk assessment, availability/
  resilience, ICT/data security, exit strategy, oversight/audit.
- EBA Guidelines on ICT and security risk management
  EBA/GL/2019/04 (historical; largely superseded for credit
  institutions by DORA from 2025 — EBA ≠ ECB, do not mix them):
  https://eba.europa.eu/sites/default/documents/files/documents/10180/2522896/32a28233-12f5-49c8-9bb5-f8744ccb4e92/Final%20Guidelines%20on%20ICT%20and%20security%20risk%20management.pdf
- EBA outsourcing guidelines EBA/GL/2019/02 and DORA subcontracting
  RTS work are the third-party background; ECB cloud guide is the
  EZB supervisory lens on the same DORA duties.

ECB/EZB in plain words: the European Central Bank supervises large
euro-area banks (SSM). "EZB-Anfragen" in the interview most
plausibly means supervisory requests/evidence for ECB (and
Jahresabschluss) audits — she mentioned EZB Prüfungen and
evidence for controls (01:04:56). Exact requests are internal;
we cannot know them.

## Control catalogue mapping

Machine-readable version: `controls-catalogue.yaml` at repo root
(for the team automation review: which controls can really be
automated). Basis labels: **interview** = she said it,
**regulation** = DORA/ECB/EBA text, **team-to-confirm** = assumption.

| Regulation / article | Plain-words demand | Software evidence | SE control type | Tool can | Status |
| --- | --- | --- | --- | --- | --- |
| Interview; DORA Art. 9 | Orders closed on time, change documented | SE-Auftrag status, closure date | Quantitative 4×/yr | Automate | Implemented (age > 3 months) |
| Interview; DORA Art. 8–9 | Required documents exist per change | Architektur/Sicherheit/Testkonzept/Freigabe uploaded | Quantitative | Automate | Implemented |
| Interview | Document content matches template, not empty paper | Opened document vs Vorlage | Qualitative 2×/yr | Triage-flag only | Implemented flag-only + AI mock |
| DORA Art. 9; EBA ICT | Segregation of duties, four-eyes approval | Freigeber ≠ Bearbeiter | Quantitative | Automate | **Implemented now** |
| DORA Art. 24–25 | Resilience/security testing programme, evidence fresh | Sicherheitstest date per critical app | Quantitative | Automate freshness | **Implemented now** (12 months) |
| DORA Art. 11–12 | Backup, restore, recovery tested | Backuptest date per critical app | Quantitative | Automate freshness | **Implemented now** (12 months) |
| DORA Art. 28; ECB cloud guide | ICT providers in register of information | Provider + register entry | Quantitative | Automate presence | **Implemented now** |
| DORA Art. 5–6 | Management body owns ICT risk, framework reviewed | Governance minutes, framework doc | Qualitative | Human only | Catalogue only |
| DORA Art. 8 | Identify/map ICT assets, functions, dependencies | Application inventory, criticality | Quantitative | Triage-flag | Criticality field ingested |
| DORA Art. 9 | Access control, strong authentication, encryption, patching | Access review, patch report | Qualitative/quant. | Triage-flag | Catalogue only |
| DORA Art. 10 | Detect anomalous activity, logging/monitoring | SIEM/log evidence | Qualitative | Human only | Catalogue only |
| DORA Art. 13 | Learn/evolve, training and awareness | Training completion evidence | Quantitative | Automate presence | Catalogue only |
| DORA Art. 17–23 | Classify/report major ICT incidents in timelines | Incident register, report timestamps | Event-driven | Human only | Catalogue only |
| DORA Art. 26 | Threat-led penetration testing where designated | TLPT report | Yearly | Human only | Catalogue only |
| DORA Art. 28–30; ECB guide | Third-party due diligence, contract clauses, exit strategy tested | Contract, exit plan, test evidence | Qualitative | Triage-flag | Catalogue only |
| DORA Art. 45 | Information sharing on threats (voluntary arrangements) | Sharing membership/records | Qualitative | Human only | Catalogue only |
| ISM + internal (interview) | Unknown — inside 88-page SE-Prozess | Unknown | Unknown | Human only | Team-to-confirm |

## What was implemented from this research

Three genuinely export-checkable controls, YAML-configurable in
`se-rules.yaml`, synthetic demo, tests:

1. **Four-eyes** — `Freigeber` equals `Bearbeiter` → Auffälligkeit.
2. **Evidence freshness** — for `kritisch` applications,
   Sicherheitstest / Backuptest evidence missing or older than
   12 months → one finding per application (not per order).
3. **Third-party register** — ICT provider named but register
   entry not `ja` → one finding per application/provider.

Everything else stays catalogue/design until export fields and
team confirmation exist. Inventing fields for incident timelines
or TLPT would be slides, not controls.
