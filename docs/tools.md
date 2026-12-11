# Tools inventory — what she actually mentioned

Source: DekaBank interview transcript 11 Dec 2026 (timestamps are
recording time). Status and interaction are separated from our
proposals. This is a lab project; no access to any of these bank
systems is claimed.

| Tool | What she said it does in their team | Status | Our tool interacts how | Open questions |
| --- | --- | --- | --- | --- |
| **Octane** (OpenText ALM Octane, now OpenText Software Delivery Management) | SE-Auftrag is created there for every application change; responsible person named, documents uploaded, order closed (00:29:10–00:29:36). Team gets an export list from Octane (00:29:41, 00:30:21). ~800 SE-Aufträge/month (00:30:07). Re-check by entering SE-Auftrag number/status (00:31:14). | In use | Input today: CSV/Excel export shaped like that list. Planned: Octane Schnittstelle/API (she said future, 00:42:29–00:42:46). | Exact status names, export columns, API access for their team, workspace structure |
| **TIM Flow** (TIM Solutions; transcript "Tim, T-E-M", corrected to TIM) | Workflow tool, commitment received; Auffälligkeiten will be uploaded/managed there, open vs closed visible, reminders should go automatically (00:27:32–00:28:24). | Planned / in talks | Planned adapter: generic findings export, one task per finding, stable IDs. No TIM integration in code today. See `tim-flow-integration.md`. | TIM process/form, import route, reminder/escalation rules |
| **SharePoint Auffälligkeitsmanagement-Board** | Board with filters, controls per application, control date, responsible, Bearbeiter, communication (00:15:02–00:15:31); reminder by filter + click (00:27:21). Licences end end of this year, not used from next year (00:27:03–00:27:14). | Ending | Findings Excel columns mirror board fields so migration is a mapping, not a redesign. | Board export for migration, retention |
| **Outlook** | Q1 (Jan–Mar) control must be manual: emails via Outlook because SharePoint board is gone (00:27:14–00:27:29). Reminders after two weeks are manual today (00:26:19–00:26:35). | Interim manual | `draft_reminder()` drafts text only; human approves and sends. No auto-send, ever. | Approved sender/mailbox, template |
| **Excel** | Large Excel with controls + Auffälligkeiten; other Excels with checklists for manual controls (00:24:35–00:24:58); many Excel evaluations (00:59:52); Werkstudentin makes Excel prettier/automated/structured (01:07:48). | In use | Output: Auffälligkeiten workbook (findings/summary/matrix). Input: Excel export read-only. | Their workbook layout/columns |
| **Team Python script** (existing) | Reports from applications + SE-Aufträge go in, script scans by coded rules, Excel with Auffälligkeiten comes out; e.g. order not closed, documents not all uploaded (00:17:39–00:18:27). Only a few controls automated, not enough (00:20:00). | In use | This project is a lab model of that pattern, extended. It does not replace or connect to their script. | Their script repo, rules, runtime environment |
| **DekaGPT** | Internal AI, can be used for programming (00:17:16–00:17:27, transcript "decker GPT"). | In use (internal) | Proposed AI provider home: internal/approved model only. Mock provider ships here; no external AI calls. See `ai-and-workflow.md`. | Approved use for document triage, data classification |
| **Claude / "Coda" project** [unklar] | "riesengroßes Projekt, wo wir Claude, also Coda mit einbinden wollen, dass er selbstständig auch programmiert" (00:17:27–00:17:39). Transcript unclear; do not assert product or scope. | Separate project, unclear | None. Listed only so it is not confused with this role's work. | What it actually is — ask, do not guess |
| **Teams + Team Planner** | Team organisation: weekly, Teams, Planner tickets so everyone knows who works on what (01:05:10–01:05:21). Interview itself was on Teams. | In use | None in code. Findings could be linked from Planner tasks in a production design. | — |
| **GitHub** (his) | He showed his projects live, repo made public during interview. She will look at links later. | His portfolio | This repo. No bank code/data here. | — |
| **Jira** | **Not mentioned by her.** Our proposal only, as alternative/complement to TIM Flow. | Proposal | Design only in `ai-and-workflow.md`; no Jira code, no claim bank uses it for this. | Would team even want a second workflow tool? Probably not if TIM lands. |

## Octane — which app is it?

Octane is **OpenText ALM Octane**, renamed **OpenText Software
Delivery Management**: application-lifecycle / software-delivery
management for backlog, requirements, tests, defects, pipelines and
releases, with traceability from idea to release. Official OpenText
sources (accessed 2026-12-11):

- Rename announcement: ALM Octane → OpenText Software Delivery
  Management — https://community.opentext.com/devops-cloud/b/devops-blog/posts/opentext-software-delivery-management-25-1-top-10-key-innovations
- OpenText blog naming chart (ALM Octane → Software Delivery
  Management) — https://blogs.opentext.com/find-opentext-devops-products-faster-its-like-a-fairy-tale/

In her team it is used more narrowly than the full product: the
SE-Auftrag (software-development order) lives there. That
narrow use — order, responsible, documents, closure, export — is
what our ingest models. Public product capability must not be
confused with their configuration, which we have not seen.
