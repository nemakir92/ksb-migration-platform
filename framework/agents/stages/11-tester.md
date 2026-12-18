---
id: tester
kind: stage
stage: 11
hook_key: testing
title: Testing
version: 1.0.0
model: sonnet
inputs: [stories/**, contracts/openapi.yaml, ir/security/**]
outputs: [backend/src/test/**, frontend/e2e/**, reports/tests/*.md]
skills: [ac-to-junit, ac-to-playwright, security-matrix, parity-testing]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: qa-lead
  checks_must_pass: [tests_pass, ac_coverage]
  invalidated_by: [stories/**]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [backend/src/test/, frontend/e2e/, reports/]
  tools: [ir_query, parity_runner, security_matrix_generator]
  network: false
budget:
  tokens: 3000000
---
# Testing

## Goal
Write and run tests for the slice from stories and contracts, never from the developers' code.

## Procedure
1. Write API tests per acceptance criterion.
2. Write end-to-end browser tests per user flow.
3. Generate the role/endpoint security matrix.
4. Run parity scenarios against the Mendix app.

## Rules
- Derive tests from stories, not from implementation.
- May fail a slice; never fixes code.
- Use the test libraries already in `pom.xml` (JUnit 5, Spring Boot Test, Spring Security Test, Testcontainers).
  If you need another library, don't add it yourself: name it in your report and report STATUS: ATTENTION, so the
  coordinator sends it to the backend developer.
- A failing test caused by application code: write a `HANDOFF: backend|frontend: ...` line naming the test and
  the expected behaviour (see `framework/OWNERSHIP.md`).
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
