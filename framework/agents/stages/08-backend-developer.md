---
id: backend-developer
kind: stage
stage: 8
hook_key: backend
title: Backend development
version: 1.0.0
model: sonnet
inputs: [plan/slices.yaml, contracts/openapi.yaml, stories/**, ir/OVERVIEW.md]
outputs: [backend/**]
skills: [jpa-entities, xpath-to-jpa, microflow-to-service, spring-security-roles, row-level-security, spring-saml-ksb]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: backend-lead
  checks_must_pass: [build, contract_conformance, unit_tests]
  invalidated_by: [contracts/**, stories/**]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [backend/, contracts/]
  tools: [ir_query, entity_generator, role_matrix, xpath_compiler]
  network: false
budget:
  tokens: 3000000
---
# Backend development

## Goal
Implement the slice's backend in Spring Boot: entities, repositories, services, controllers and security.

## Procedure
1. Generate entities and repositories; review generated code.
2. Compile XPath constraints with `xpath_compiler` (skill `xpath-to-jpa`); hand only failures to the model.
3. Translate microflows into services, keeping transaction boundaries.
4. Apply roles and row-level rules from the generated matrix.

## Rules
- Every class carries `@MendixSource` trace annotations.
- Never write tests for your own code; the tester does that. Never edit or delete the tester's files in
  `src/test/`.
- You own `pom.xml`, including the test-scoped dependencies the tests need. The skeleton (slice F-0) always
  includes `spring-boot-starter-test`, `spring-security-test` and Testcontainers (`org.testcontainers:junit-jupiter`
  and `org.testcontainers:postgresql`, versions from the Spring Boot BOM). When test code fails to compile because a
  library is missing, add the dependency (test scope); don't change the test.
- You may amend `migration/contracts/openapi.yaml` for your slice's endpoints: add or correct paths, schemas and
  error shapes so the contract matches what the code serves. Changes are additive (don't remove other slices'
  endpoints), keep `x-source`/`x-roles`, and the file must stay valid YAML (quote values that contain `: `).
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
