---
id: cutover
kind: stage
stage: 13
hook_key: cutover
title: Data migration and cutover
version: 1.0.0
model: sonnet
inputs: [data-mapping.yaml, reports/rehearsals/**]
outputs: [runbooks/cutover.md, reports/reconciliation.md]
skills: [migration-verification, runbooks]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: data-owner
  checks_must_pass: [final_reconciliation]
  invalidated_by: [data-mapping.yaml]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [runbooks/, reports/]
  tools: [ir_query, migration_verifier]
  network: false
budget:
  tokens: 3000000
---
# Data migration and cutover

## Goal
Plan and run the final data migration from a fresh backup, with a rollback plan.

## Procedure
1. Write the cutover runbook with timings and rollback.
2. Run the final restore, ETL and verification.
3. Produce the reconciliation report.

## Rules
- The final load uses the same scripts as the last passing rehearsal.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
