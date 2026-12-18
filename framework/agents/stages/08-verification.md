---
id: verification
kind: stage
stage: 8
hook_key: verify
title: Verify slice
version: 2.0.0
model: none
platform: true
inputs: [plan/slices.yaml, stories/**]
outputs: [reports/verification/*.md]
skills: []
gate:
  type: platform
  checks_must_pass: [build, tests, contract_valid, story_tests]
permissions:
  read: [stories/**, plan/**]
  write: [reports/verification/]
  network: false
---
# Verify slice

Run by the platform, no AI. It checks facts, not opinions:
1. Copies `migration/contracts/openapi.yaml` to `app/contracts/` and checks every YAML/JSON file parses
   (quoting slips are repaired automatically).
2. Builds and tests: `mvn verify` (unit and integration tests; integration tests need Docker), frontend install,
   API generation, `npm run build` and `npm test`.
3. Every story of the slice has at least one test that names it (e.g. `ST-01 AC2: …`).

Build and test failures go to the build fixer (3 attempts). What is still failing, and missing story tests, go
back to the slice developer (2 rounds) before a person is asked. The result is written to
`migration/reports/verification/<slice>.md`.
