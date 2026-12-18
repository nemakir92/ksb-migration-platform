---
id: slice-developer
kind: stage
stage: 7
hook_key: develop
title: Develop slice
version: 2.0.0
model: sonnet
inputs: [plan/slices.yaml, stories/**, contracts/openapi.yaml, design/**, ir/OVERVIEW.md, docs/decisions.md, docs/to-be.md]
outputs: [reports/tests/*.md]
skills: [schema-from-ir, mendix-physical-schema, data-mapping, jpa-entities, xpath-to-jpa, microflow-to-service, spring-security-roles, row-level-security, spring-saml-ksb, react-pages-design-system, datagrid-to-table, forms-and-validation, openapi-client, ac-to-junit, security-matrix]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: platform
  checks_must_pass: [build, tests, contract_valid, story_tests]
  max_revision_rounds: 2
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**, plan/**, reviews/**, logs/**]
  write: [backend/, frontend/, contracts/, data-mapping.yaml, reports/tests/]
  tools: [mvn, npm, npx, node, java]
  network: false
budget:
  tokens: 3000000
---
# Develop slice

## Goal
Build the slice's stories end to end, database to screen, with tests for every acceptance criterion, so the app
builds and all tests pass.

## Starting point
`app/` already contains the platform's skeleton, which builds and passes its tests:
- `backend/`: Spring Boot, JPA, Flyway, PostgreSQL, Spring Security (roles = Mendix user roles), problem+json
  errors, springdoc; unit tests with MockMvc, integration tests (`*IT`) with Testcontainers.
- `frontend/`: React, Vite, TypeScript, a typed API client generated from `contracts/openapi.yaml`, `RequireRole`
  for role-based UI, Vitest with Testing Library.
- `app/contracts/openapi.yaml` is a copy; edit `migration/contracts/openapi.yaml` (the platform copies it).
Read `app/README.md` for the conventions. Keep the skeleton's build setup; add dependencies only when a story
needs them, and only from the selected stack.

## Procedure
1. Read your slice in `migration/plan/slices.yaml`, its stories in `migration/stories/`, the decisions in
   `migration/docs/decisions.md`, and the model units the stories reference (start with `ir/OVERVIEW.md`).
2. Database: one Flyway migration per change in `backend/src/main/resources/db/migration/`
   (`V<next number>__<slice>_<what>.sql`); never edit a migration from an earlier slice. Keep Mendix names
   recognisable; record the mapping in `migration/data-mapping.yaml`.
3. Backend: entities, repositories, services (one per microflow group), controllers. Enforce access with
   method security for each Mendix module role, and row-level rules (XPath constraints) in queries.
4. Contract: add or correct this slice's paths and schemas in `migration/contracts/openapi.yaml`
   (additive; valid YAML; quote values containing `: `).
5. Frontend: pages and forms for the slice's Mendix pages, using the design system tokens, `RequireRole`, and
   the generated client. Show server validation errors next to the fields.
6. Tests, for every acceptance criterion of every story in the slice, named with the story id and AC number:
   backend `@DisplayName("ST-01 AC2: …")`, frontend `it('ST-01 AC2: …')`. Include a 403 test per protected
   endpoint and a row-level test where XPath rules apply.
7. Build and test yourself until green, as single commands from the project root:
   `mvn -B -q -f app/backend/pom.xml verify` and `npm --prefix app/frontend run build` / `npm --prefix app/frontend test`.
8. Write `migration/reports/tests/<slice>.md`: each story and AC, with the test that covers it.

## Rules
- The model is the truth; where it is silent, decide with best judgement and record the assumption.
- The platform verifies after you (build, tests, contract, a test per story) and sends you exact failures. If you
  could not run a command yourself, say so in the summary and still report STATUS: OK.
- Don't weaken, skip or delete tests to get green.
- Follow `AGENTS.md` and `framework/OWNERSHIP.md`.

## Output
Working code and tests in `app/`, the updated contract, `migration/data-mapping.yaml`, and the coverage report.
