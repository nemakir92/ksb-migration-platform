---
id: operations
kind: stage
stage: 14
hook_key: operations
title: Operations and decommission
version: 1.0.0
model: sonnet
inputs: [deploy/**, runbooks/**]
outputs: [runbooks/operations.md, decommission.md]
skills: [runbooks]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: ops-lead
  checks_must_pass: [monitoring_configured]
  invalidated_by: []
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [runbooks/, decommission.md]
  tools: [ir_query]
  network: false
budget:
  tokens: 3000000
---
# Operations and decommission

## Goal
Set up monitoring and hypercare, and plan shutting down the Mendix app.

## Procedure
1. Configure dashboards and alerts.
2. Write the support runbook.
3. Write the Mendix decommission checklist.

## Rules
- Decommission only after the data owner signs off.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
