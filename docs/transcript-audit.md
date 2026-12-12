# Transcript audit — what was actually said (11 Dec 2026 interview)

Source: `~/workspace/dekabank-interview/transcript.txt` (faster-whisper
'small', approximate; timestamps are recording time, speech starts
~00:06:20). This audit was written 12 Dec 2026 after the owner
corrected the project framing: **the interview was about compliance
controls over software development, not about Excel formulas.**
Every claim below is timestamped. Three things are kept apart:

- **(a) She said** — Houda Qalouh, SE-Prozess / SE-Kontrollen.
- **(b) Posting / pre-interview context said** — job posting and
  preparation material, not her words in the room.
- **(c) Our inference / proposal / research** — this project's
  design choices, never presented as her requirements.

## Verdict in one paragraph

She described a **control unit for the software-development
process**: business units (Fachbereiche) build and maintain
applications, every change needs an SE-Auftrag in Octane with
documents and closure, ~800 SE-Aufträge per month, and her team
checks compliance with an ~88-page SE-Prozess that bundles
**DORA + EZB + ISM + internal** Vorgaben. Quantitative check
4×/year (documents uploaded?), qualitative check 2×/year (open the
documents, template match, human judgement), findings are
Auffälligkeiten tracked on a board with reminders and re-check
before closing. **She never mentioned formulas, workbook totals,
formula errors, or checking the inside of an Excel application.**
Excel in her account is where controls/findings/checklists live
and what the team Python script outputs. The workbook formula
checker in this repo comes from (b)/(c), not from (a).

## (a) She said — compliance controls, with timestamps

### The job: control unit, not builders

- 00:07:53 SE = Software-Entwicklung / Software-Entwicklungsprozess.
- 00:08:04 her responsibility: "die große Verantwortung bei den
  Kontrollen, also Software-Entwicklungskontrollen", automating
  "die ganzen Kontrollen und die Prozesse".
- 00:11:42–00:12:04 the process contains "viele verschiedene
  Vorgaben und Regeln und Gesetze … bei der Software-Entwicklung"
  for Entwickler, Tester, Product Owner, Manager; "unsere Aufgabe
  ist es, zu kontrollieren, ob sich die ganzen Personen … daran
  halten."
- 00:12:06–00:12:15 documents must be written and uploaded, e.g.
  Architektur-Dokumentation, Sicherheitsdokumentation, Testkonzepte.
- 00:13:10–00:13:25 "wir sind so ein bisschen die Kontrolleinheit";
  SE-Prozess "ich glaube, 88 Seiten" (approximate, her words);
  they control whether everyone follows "diesen ganzen Regeln und
  Vorgaben".
- 00:48:51–00:49:04 correcting the screen-share direction:
  "wir arbeiten nicht sehr, sehr viel mit dem Code … Wir arbeiten
  mit Dokumenten."
- 00:59:48–01:00:04 the role mix: SE-Kontrollen, "viele
  Excel-Auswertungen", Nachverfolgung of Auffälligkeiten, "viel
  Kommunikation mit den Bearbeitern".

### SE-Auftrag lifecycle in Octane, ~800/month

- 00:12:19–00:12:48 when something is developed, an SE-Auftrag
  (Software-Entwicklungsauftrag) is initiated; developers write
  what they want to build, who tests, upload the documents "und
  noch viele weitere"; orders must eventually be abgeschlossen.
- 00:12:52–00:13:10 team checks "ist dieser Auftrag
  abgeschlossen", chases the Bearbeiter ("hey, hier das und das
  ist noch offen. Woran liegt es?"); answers are typically no
  time / stress from other projects.
- 00:29:10–00:29:36 example on request: "Entwickler oder jeder
  Fachbereich muss, wenn man an einer Anwendung etwas ändert,
  einen SEA-Auftrag erstellen" in Octane; state who is
  verantwortlich, upload documents, then abschließen.
- 00:29:41–00:30:32 quantitative control 4×/year: Octane list/
  export, open vs abgeschlossen; Bearbeiter have **3 months**;
  some orders open 7 months or a year; "ungefähr 800
  SEA-Aufträge pro Monat", checking each by hand impossible;
  export goes into the Python script, which reports open after
  3 months; under 3 months is no Auffälligkeit, it is their right.
- 00:30:37–00:31:36 after 3 months not closed = Auffälligkeit;
  discuss with Bearbeiter, track replies ("ich habe es gemacht");
  **never blind-close**: look up the SE-Auftrag number/status
  first; if still open, Bearbeiter must react again.
- 00:42:29–00:42:46 future Schnittstelle/API to Octane "damit wir
  die Infos bekommen … für die Daten".

### Quantitative vs qualitative

- 00:13:30–00:13:49 checks 4×/year, quarterly; two kinds:
  Qualitätsprüfungen and Quantitätsprüfung.
- 00:13:49–00:14:11 Quantitätsprüfung 4×/year: "schauen nur, sind
  alle Dokumente hochgeladen? … Check, fertig." Missing documents
  = problem/Fehler = **Auffälligkeit**.
- 00:14:11–00:14:49 Qualitätskontrolle 2×/year: documents present
  **and opened**, checked against Templates/Vorlagen, correct or
  "nur leeres Papier"; many documents manually opened; "da ist
  wirklich ein Mensch dahinter".
- 00:25:00–00:26:06 qualitative automation scepticism: "da muss
  einfach ein Mensch reinschauen" (00:25:19); a human must
  understand what was needed vs written; KI/script can automate
  much else, if only this stays human "das ist kein Problem".
- 00:23:40–00:24:07 wave rhythm: Prüfung, then quiet time to
  automate controls; only a few controls automated so far, not
  enough; 2027 must not still be manual.

### Auffälligkeiten, board, reminders, tools

- 00:15:02–00:15:28 Auffälligkeitsmanagement-Board: filters, all
  controls per Anwendung, control date, who is zuständig, which
  Bearbeiter have which Auffälligkeiten, communication there.
- 00:17:04–00:17:21 every Fachbereich develops differently, some
  with KI, some classic manual; team uses **DekaGPT** ("decker
  GPT" in transcript), also for programming.
- 00:17:27–00:17:39 separate large project to integrate
  Claude/"Coda" [unklar] to program autonomously — separate
  project, not this role's core.
- 00:17:39–00:18:27 team **Python script**: reports of
  Anwendungen/SE-Aufträgen in, scans per coded rules, **Excel
  with Auffälligkeiten out**; examples: SE-Auftrag not
  abgeschlossen, documents not all uploaded.
- 00:24:35–00:24:58 Excel files as she described them: one large
  Excel (transcript "Wechsel-Datei") listing controls with
  Auffälligkeiten; other Excels unrelated to the script: own
  checklists for manually performed controls. No formulas.
- 00:26:11–00:26:34 reminders manual: no reply → reminder after
  **two weeks**, sent by hand, "nicht Sinn der Sache".
- 00:26:59–00:28:33 board on SharePoint, licences end end of
  2026; Q1 (Jan–Mar) manual Outlook emails; workflow tool
  **TIM** (transcript "Tim, T-E-M"; corrected to TIM Flow
  11 Dec) promised: upload Auffälligkeiten, open/closed visible,
  reminders automatic every two weeks.
- 00:54:39–00:54:52 real control list/data refused:
  Datenschutz, Compliance, Sicherheit.
- 01:04:46–01:05:03 Process Ownerin involved for Evidenzen:
  EZB-Prüfungen, Jahresabschlussprüfungen need control evidence.
- 01:05:50–01:07:44 daily routine: board first, new
  Rückmeldungen 1–2 or ~50, process them; list of Bearbeiter
  with no reply for a year (01:06:40); Werkstudentin makes Excel
  prettier/automated/structured (01:07:48) — formatting and
  Auswertung, not formula auditing.

### DORA / EZB / ISM / internal — every mention, exact context

1. 00:22:32 **Mir** raises DORA ("ihr benutzt auch mit Dora, mit
   den ganzen Vorgaben Dora") while showing GitHub projects; he
   adds BaFin/KI/ISO/digital laws (00:22:42–00:23:05, garbled).
   She agrees generally (00:23:10–00:23:25, "du hast es auf den
   Punkt gebracht" about automating manual steps). **No DORA
   example from her here.**
2. 00:32:13–00:32:39 **her core statement**, answering which
   laws the controls follow: KI project works with ISO, "aber
   gerade bei diesen Kontrollen nicht. Hier arbeiten wir
   entweder mit Dora Vorgaben … einige EZB Vorgaben … und dann
   … interne Vorgaben … von der Deka". Together: "Das ist dann
   so unser SE-Prozess."
3. 00:32:42–00:32:57 SE-Prozess updated **twice a year**
   (Veröffentlichungsprozess); DORA changes must be taken into
   the process ("In der Dora gibt es ja auch neue Änderungen
   jedes Mal").
4. 00:33:00–00:33:17 **Mir** gives the only concrete DORA
   example in the interview: DORA as Resilienzakt, most
   important Vorfallmeldung (incident reporting) after an
   incident/attack. She does not confirm or expand it; she
   moves to ISM.
5. 00:33:20–00:33:49 she asks "Sagt dir auch ISM etwas?" and
   states ISM-Vorgaben also flow into the SE-Prozess. **ISM is
   never explained. Do not invent a meaning.**
6. 00:33:55–00:34:03 summary: "Wir haben Dora, EZB-Anfragen und
   ISM. Das sind die drei wichtigsten und dann immer noch
   interne Inhalte und Vorgaben."
7. 01:04:56 EZB-Prüfungen + Jahresabschlussprüfungen need
   Evidenzen (see above).

**Plain answer: she gave no concrete DORA example.** She named
DORA/EZB/ISM/internal as the sources bundled into the SE-Prozess
and said DORA changes feed its twice-yearly update. The incident-
reporting example was Mir's. Any article-level DORA mapping in
this repo (`dora-ecb-controls.md`, `controls-catalogue.yaml`) is
(c) our research, not her examples.

### ISO / KI project

- 00:32:13–00:32:17 ISO belongs to their KI project, explicitly
  **not** to these SE controls. ISO 27001 examples in the
  interview were Mir's projects (00:09:37–00:09:42,
  00:45:17–00:48:48).

### The 2–3 examples Mir asked for / took from her

1. **Control example, quantitative + qualitative**
   (Mir asks 00:28:44–00:28:58 "Können Sie mir ein Beispiel
   geben, beides in der Qualität oder Quantität"). Her answer
   00:29:02–00:31:36 is the SE-Auftrag/Octane/3-months/800-per-
   month/re-check example above; qualitative part had already
   been explained 00:14:11–00:14:49 (open documents, templates,
   empty paper). This is the example the project now leads with.
2. **Which laws govern the controls** (Mir asks
   00:31:45–00:32:09, ISO/law/Verordnung). Her answer
   00:32:13–00:34:03: not ISO here; DORA + EZB + ISM + internal
   = SE-Prozess, updated twice a year.
3. **Reminder example** (she volunteers it 00:26:11–00:26:34,
   Mir picks it up 00:26:35–00:26:57): no reply on a missing
   document → manual reminder after two weeks; SharePoint →
   Outlook interim → TIM automatic reminders
   (00:26:59–00:28:33).

Earlier, Mir's IDV/Excel question (00:16:40–00:16:57,
"individuellen Data-Verwaltung … alles mit der Excel") was
answered only on KI/Python-script (00:16:57–00:18:27); she did
not take up IDV or Excel-application checking.

## (b) Posting / pre-interview context — not her words

- Role as applied for: Werkstudent Cloud-Competence, Frankfurt;
  posting context recorded in analysis: SE-Kontrollen on
  Excel/IDV applications and automating Excel controls with
  Python; "SE" was not expanded in the posting.
- The original `control-check` workbook module (totals, error
  values, ranges, approvals, pasted values where formulas
  belong, completeness) was built 10 Dec 2026 from that posting
  context, before the interview. It is a legitimate secondary
  module; it is **not** what she described on 11 Dec.
- In the interview, formulas were mentioned only by Mir
  (00:49:27–00:52:33, openpyxl/formula evaluator screen-share)
  after she had said "Wir arbeiten mit Dokumenten"
  (00:48:51–00:49:04). She asked how it works (00:51:13–00:51:18)
  but never asked for formula checking.

## (c) Our inference / proposal / research

- Document due timing (`document_due_months: 3`), exact required
  document list beyond Architektur/Sicherheit/Testkonzept,
  template sections (Ziel/Architektur/Sicherheit/Test/Freigabe),
  status names, cancelled = terminal: assumptions to confirm.
- Four-eyes, evidence-freshness and ICT third-party-register
  checks: regulation-derived (DORA research), export-checkable,
  **not** examples she gave.
- AI/DekaGPT qualitative pre-check, Jira alternative, state-
  machine loop, evidence pack: proposals, flag-only, human
  decides. Interview evidence is TIM + Python script + DekaGPT
  name only; DekaGPT API/upload/retention unknown.
- Demo population (~800/month model, 2,356-row slice, 429
  findings): synthetic, seeded, fictional company. The
  800/month and 3-month figures are hers; distributions are ours.

## Implementation check against (a)

Already matching, no code change needed from this audit:
age > 3 calendar months, document completeness, closed-with-
missing-documents still flags, re-check never blind-closes,
qualitative opens real files and only flags, reminder/reply
tracking with 14-day timer, rulebook version on findings.
Framing fixed 12 Dec 2026: README/diagram/story now lead with
SE-Prozess compliance; workbook formula control is labelled
secondary/legacy from posting context.
