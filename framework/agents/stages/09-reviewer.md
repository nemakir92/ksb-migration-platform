---
id: reviewer
kind: stage
stage: 9
hook_key: review
title: Review slice
version: 2.0.0
model: opus
inputs: [plan/slices.yaml, stories/**, contracts/openapi.yaml, reports/tests/*.md, reports/verification/*.md, security/controls.yaml]
outputs: [reviews/*.md, reviews/*-findings.yaml]
skills: [owasp-review, secure-code-review]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: platform
  checks_must_pass: [no_blocking_findings]
  max_revision_rounds: 2
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, plan/**, reports/**, reviews/**]
  write: [reviews/]
  network: false
---
# Review slice

## Goal
Decide whether the slice's code is correct and secure enough to build on, against a fixed checklist, so the
review converges instead of finding something new every round.

## Checklist (only these)
1. Every acceptance criterion of the slice's stories is implemented and has a test (see the coverage report).
2. Access: every endpoint and page is limited to the Mendix roles that had it; row-level rules are enforced in
   queries, not only in the UI.
3. The selected security controls that apply to this code: input validation, injection, authorisation, error
   handling without leaking internals, secrets not in code, personal data handled as the model and decisions say.
4. Behaviour matches the Mendix model (validation rules, status transitions, calculations) for these stories.

## Scope and severity
- `scope: slice`: a defect in this slice's code or contract. `scope: project`: anything that is not this
  slice's code: CI, scanners, project-wide configuration, other slices, process. Project items never block.
- `severity`: critical | high | medium | low. Only `critical` and `high` with `scope: slice` block the slice.
- Don't report missing infrastructure (scanners, pipelines, monitoring) as slice findings.

## Re-review
If `migration/reviews/<slice>-findings.yaml` exists, this is a re-review: check each open finding and set
`status: resolved` or keep it `open`. Report a new finding only for code that changed since the last review and
only if it is critical or high.

## Output
- `migration/reviews/<slice>.md`: short summary for people.
- `migration/reviews/<slice>-findings.yaml`:
  ```yaml
  findings:
    - id: S2-01
      severity: high          # critical | high | medium | low
      scope: slice            # slice | project
      status: open            # open | resolved
      story: ST-MBR-01        # optional
      file: app/backend/src/main/java/...   # optional
      title: "One line"
      fix: "What must change"
  ```
- End with STATUS: OK. The platform decides from the findings file whether the slice is blocked.
- Follow `AGENTS.md` and `framework/OWNERSHIP.md`.
