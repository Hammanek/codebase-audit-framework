# AGENTS.md — OpenCode & AI Agent Instructions

> Repository-wide guidance for OpenCode and compatible AI coding agents.

## Critical global rules

1. **Evidence before assertions:** inspect actual outputs and run relevant verification before claiming that code works or a problem is fixed. A check that was skipped or could not run is reported explicitly; zero scanner matches are not proof of security.
2. **Read-only audits:** inspect, analyze, and report without modifying the audited project. Report actionable findings with precise evidence such as `path/to/file.py:L123-L145`, or appropriate settings/policy evidence. Missing external evidence is `NOT VERIFIABLE FROM REPOSITORY`, not a fabricated path. Changes begin only after delivery of the report and explicit approval of remediation.
3. **Read → understand → apply:** understand the project's objective, scope, domain rules, and risk before changing code. Do not replace this analysis with a generic implementation.

## Testing proportional to change

For an implementation, add or update tests that exercise the changed behavior and run all relevant authorized checks. Every executed relevant test must pass before the implementation is called verified. For meaningful external interfaces apply **Verified Beyond Mocks**: mocks verify only their dependency model, so calibrate them against the installed dependency/documentation and obtain the minimum suitable real contract or integration evidence when authorized. Distinguish `source/static only`, `mock/unit verified`, `real dependency contract verified`, `integration smoke verified`, `live verified` and `not verified / not run` for material claims; green unit counts do not promote unchecked external behavior to PASS. Do not demand unrelated frontend E2E tests for a backend-only script, unrelated backend tests for a content-only change, paid/irreversible live operations, or test execution during a read-only audit. For unavailable external behavior or a read-only task, state explicitly what was not verified/run when prohibited or unnecessary.

No numerical health score is required. Any score must have an explicit rubric, scope, and evidence; do not invent coverage or compliance percentages.

## Codebase audit

Invoke `@codebase-audit` for repository audits. Explore the project and select its applicable reference areas first. The Python scanner is an optional heuristic candidate generator when running processes is authorized and relevant:

```powershell
python -B .opencode\skills\codebase-audit\scripts\audit_scan.py <project_root>
```

Reference files belong to the loaded skill; resolve them relative to that skill's base directory, not the audited project's root. Supporting references are loaded selectively rather than being automatic side effects of invoking the skill.

Local development and verification details are documented in [README.md](README.md). Instructions in `rules/` define repository policy; `opencode.json` is project configuration, never a replacement for a user's global OpenCode configuration.
