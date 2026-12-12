# Tasks — SE controls automation

Run tasks in order; review each change before the next.
Done items reflect actual code today (106 tests passing).
Aligned 12 Dec 2026 to `docs/design-from-scratch.md` phases 0–7:
Phase 0 scratch design done; Phases 1–2 done; Phase 3 workflow
sync planned; Phase 4 partial; Phase 5 planned; Phase 6 planned;
Phase 7 AI pilot partial (mock). Workbook tasks are legacy,
outside the main compliance design.

## Done (Phase 0 scratch design, Phases 1–2, DORA/ECB controls, AI mock)

- [x] 1. Architecture, data model, phases plan (`docs/phases.md`)
- [x] 2. Workbook control rules engine + CLI exit codes 0/1/2
- [x] 3. SE-Auftrag ingest (DE/EN headers) + age/document checks
- [x] 4. Realistic seeded synthetic demo data + independent count test
- [x] 5. Re-check verify mode (never blind-close)
- [x] 6. Qualitative triage opening real document files (flag-only)
- [x] 7. Senior-review fixes: silent-skip, unknown status, CSV
      parsing, formula cycle, size/zip guards, formula injection
- [x] 8. Tools inventory + DORA/ECB control catalogue
      (`docs/tools.md`, `docs/dora-ecb-controls.md`,
      `controls-catalogue.yaml`)
- [x] 9. Four-eyes, evidence-freshness, ICT third-party register
      controls (YAML-configurable)
- [x] 10. AI provider interface + deterministic mock
      (`--ai-triage mock`, human-review enforced) + reminder drafts
- [x] 11. Kiro steering + spec files (this folder) and
      Copilot/Kiro development workflow docs
- [x] 11b. Scratch design of record + diagram
      (`docs/design-from-scratch.md`,
      `docs/design-architecture.svg`) — compliance flow only,
      workbook module legacy/secondary

## Next (Phase 3/3b — workflow sync, TIM primary / Jira proposal)

- [ ] 12. Generic workflow export writer (`tim-export.csv`) with
      column-mapping config and stable finding IDs
      _Requirements: 4_
- [ ] 13. Idempotency test: same findings exported twice = same IDs,
      no duplicate board items _Requirements: 4_
- [ ] 14. Reminder-draft list grouped by Bearbeiter (14-day cycle),
      human approval step, tool never sends _Requirements: 4_
- [ ] 15. Status import back into re-check verify (two-key closure)
      _Requirements: 3, 4_
- [ ] 16. Jira alternative design note kept labelled as proposal;
      implement only if the team chooses Jira over TIM
      _Requirements: 4_

## Later (Phases 4–7)

- [ ] 17. Run metadata + evidence pack (input hash, rules/tool
      version, as-of, counts) _Requirements: 7_
- [ ] 18. Findings dedup across quarters (first_seen/last_seen,
      new/still-open/verified diff) _Requirements: 7_
- [ ] 19. Bad-row quarantine + streaming ingest for very large
      exports _Requirements: 1, 7_
- [ ] 20. Labelled synthetic AI evaluation set + precision/recall
      report + prompt-injection tests _Requirements: 5_
- [ ] 21. Internal-model AI provider behind existing interface
      (only with data-protection sign-off) _Requirements: 5_
- [ ] 22. Octane API adapter interface + mock contract tests
      (only with team interface documentation) _Requirements: 6_
- [ ] 23. Pilot/UAT evidence pack checklist + sign-off record
      _Requirements: 7_

## Every task, always

- [ ] Tests pass (`pytest -q`), ruff clean, demo counts in sync
      across README/docs, honesty rules in
      `.kiro/steering/product.md` respected
