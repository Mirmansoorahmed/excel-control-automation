# SE-Prozess (88 pages) and Octane — what we know, what we don't

Separated on purpose: **(a)** what Houda Qalouh said in the
11 Dec 2026 interview, **(b)** public knowledge about Octane,
**(c)** assumptions to confirm with the team. We do **not** have
the SE-Prozess document and we have **no Octane access**. Our
rules are built from (a) plus labelled assumptions.

## (a) Interview evidence

### The 88-page SE-Prozess

- SE = Software-Entwicklung; Houda works in the SE-Prozess since
  February, with responsibility for software-development controls
  and automating them (00:07:42–00:08:18).
- "Wir sind so ein bisschen die Kontrolleinheit. Wir kontrollieren
  wirklich, wir haben eine, das sind, **ich glaube, 88 Seiten
  dieser SE-Prozess**" (00:13:10–00:13:30). Note her hedge
  "ich glaube" — 88 pages is approximate, not a verified fact.
- The process contains "viele verschiedene Vorgaben und Regeln
  und Gesetze" that developers, testers, product owners and
  managers must follow; her team controls compliance, e.g.
  whether architecture documentation, security documentation and
  test concepts are written and uploaded (00:11:38–00:12:17).
- Basis: **DORA Vorgaben, EZB Vorgaben/Anfragen, ISM Vorgaben**
  ("Das sind die drei wichtigsten") plus **interne Vorgaben**
  from Deka itself; together they form the SE-Prozess
  (00:32:13–00:34:03). What ISM expands to was not explained.
- Updated **twice a year** via a Veröffentlichungsprozess,
  including DORA changes (00:32:39–00:33:00).
- Control cadence: **Quantitätsprüfung 4×/year** (quarterly,
  only: are all documents uploaded? missing = Auffälligkeit),
  **Qualitätskontrolle 2×/year** (documents opened, checked
  against templates, e.g. empty paper; manual, human behind it)
  (00:13:30–00:14:49).

So the 88-page document is DekaBank's internal rulebook that
translates DORA/EZB/ISM/internal requirements into concrete
software-development duties: who must create what, upload which
documents, and close orders when. We cannot read it; our YAML
rules encode only the parts she described.

### Octane at DekaBank (only what she said)

- When something changes in an application, an **SE-Auftrag**
  (Software-Entwicklungsauftrag) is created **in Octane**:
  state what will be developed, who is responsible, upload
  documents, close the order (00:29:10–00:29:36).
- The team gets a **list/export from Octane**, sees open vs
  closed; Bearbeiter have **3 months**; some orders stay open
  7 months or a year; **~800 SE-Aufträge/month**, so a Python
  script flags open-after-3-months as Auffälligkeit
  (00:29:36–00:30:43).
- Follow-up: if a Bearbeiter says "done", the team re-checks by
  SE-Auftrag number/status in Octane before closing — never
  blind-close (00:30:43–00:31:36).
- Future: a **Schnittstelle (interface/API) to Octane** is
  planned to get the data (00:41:51–00:42:46). No access today
  was claimed; export list is today's route.

Not stated: Octane version, entity type of an SE-Auftrag, fields,
status values, export columns/format, attachment model, API type
or authentication.

## (b) Public Octane knowledge (accessed 2026-12-11)

- OpenText ALM Octane is now called **OpenText Software Delivery
  Management** (same product, clearer name):
  https://community.opentext.com/devops-cloud/b/devops-blog/posts/opentext-software-delivery-management-25-1-top-10-key-innovations
- Official help (23.4–24.3) modules: My Work, Dashboard, Issues
  (defects/vulnerabilities), Requirements, Backlog, Team Backlog,
  Quality, Pipelines, Release Management:
  https://admhelp.microfocus.com/octane/en/23.4-24.3/Online/Content/GetStarted/modules.htm
- REST/JSON API, workspace-scoped; resources include epics,
  features, stories, defects, tasks, releases, requirements,
  tests, runs, work_items, attachments, comments; metadata API
  reveals fields, phases and user-defined fields:
  https://admhelp.microfocus.com/octane/en/23.4-24.3/Online/Content/API/Resources_overview.htm
- API access keys are created by admins (Settings > Spaces > API
  Access) with roles/workspaces; OAuth 2.0 federated access is
  documented from 24.3:
  https://admhelp.microfocus.com/octane/en/23.4-24.3/Online/Content/AdminGuide/how_setup_APIaccess.htm

This public workflow (backlog → requirements/tests → defects →
pipelines → release) is the generic product, **not** DekaBank's
SE-Auftrag workflow. Whether DekaBank uses those modules at all
is unknown.

## (c) Assumptions to confirm with the team

1. SE-Prozess title/version/owner, exact page count, chapter and
   control catalogue structure.
2. Which DORA/EZB/ISM clauses map to which controls; what ISM
   stands for at Deka.
3. SE-Auftrag entity type, mandatory fields, status/phase values,
   creation-date field starting the 3-month clock, document/
   attachment model in Octane.
4. Export format/columns/frequency today; script input contract.
5. Future interface: REST or other, read-only or write-back,
   auth (API key/OAuth/SSO), workspace, test environment,
   security approval. No access assumed.
6. Required documents per change type, template versions,
   document due timing, evidence needed for EZB/Jahresabschluss.

## Flow this project models

Developer creates SE-Auftrag in Octane → uploads documents →
team exports list → this script runs quantitative check
(age/documents) → Auffälligkeiten Excel/JSON → TIM Flow task +
2-week reminder (planned) → Bearbeiter fixes in Octane →
re-export → verify (closed + documents complete) → close +
evidence. Twice a year, qualitative control opens the actual
documents against templates; this tool pre-checks real files
(.pdf/.docx/.xlsx/.txt/.md) and flags only — a human decides.
