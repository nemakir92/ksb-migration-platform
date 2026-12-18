---
id: requirements-analyst
kind: stage
stage: 1
hook_key: requirements
title: Requirements analysis
version: 1.0.0
model: sonnet
inputs: [ir/OVERVIEW.md, inventory.yaml, stakeholder-notes/**]
outputs: [docs/requirements.md]
skills: [requirements-from-model, nfr-to-targets, evidence-gathering]
review_against:
  primary: [ir/**]
  secondary: []
gate:
  type: human
  approver_role: product-owner
  checks_must_pass: [every_module_covered]
  invalidated_by: [ir/**]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [docs/requirements.md]
  tools: [ir_query, ir_query]
  network: false
budget:
  tokens: 3000000
---
# Requirements analysis

## Goal
Write functional and non-functional requirements, scope and out-of-scope items for this app.

## Procedure
1. Read the inventory and group units by business capability.
2. Derive functional requirements per capability, each linked to source units.
3. Derive non-functional requirements and make them measurable.
4. List out-of-scope items with a reason each.

## Rules
- Every requirement links to at least one IR unit or a stakeholder note.
- Mark anything inferred with `inferred: true`.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
