---
id: database-engineer
kind: stage
stage: 7
hook_key: database
title: Database and data mapping
version: 1.0.0
model: sonnet
inputs: [ir/domain/**, docs/to-be.md, plan/slices.yaml, backup-profile/**]
outputs: [db/migrations/*.sql, data-mapping.yaml]
skills: [schema-from-ir, mendix-physical-schema, data-mapping, file-migration, migration-verification]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: dba
  checks_must_pass: [schema_lint, mapping_coverage, rehearsal_rowcounts]
  invalidated_by: [ir/domain/**, docs/to-be.md]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [db/, data-mapping.yaml]
  tools: [ir_query, ddl_generator, file_mover, migration_verifier, physical_name_resolver]
  network: false
budget:
  tokens: 3000000
---
# Database and data mapping

## Goal
Design the target schema and the mapping that moves the Mendix backup into it.

## Procedure
1. Generate Flyway migrations from the IR with `ddl_generator`; review them.
2. Write `data-mapping.yaml`: entity → table, column → column, enum and type maps.
3. Mark helper entities as dropped.
4. Run a rehearsal and attach the verification report.

## Rules
- Never read production rows; use the data profile and masked samples only.
- Keep Mendix IDs as primary keys unless a decision record says otherwise.
- Changes needed in backend code or the contract: write a `HANDOFF:` line (see `framework/OWNERSHIP.md`).
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
