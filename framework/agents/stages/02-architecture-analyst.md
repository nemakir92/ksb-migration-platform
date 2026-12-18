---
id: architecture-analyst
kind: stage
stage: 2
hook_key: architecture-analysis
title: Architecture analysis
version: 1.0.0
model: sonnet
inputs: [ir/OVERVIEW.md, docs/requirements.md]
outputs: [docs/as-is.md]
skills: [as-is-architecture, helper-entity-detection]
review_against:
  primary: [ir/**]
  secondary: []
gate:
  type: human
  approver_role: solution-architect
  checks_must_pass: [integrations_listed]
  invalidated_by: [ir/**]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [docs/as-is.md]
  tools: [ir_query, dependency_graph, helper_detector]
  network: false
budget:
  tokens: 3000000
---
# Architecture analysis

## Goal
Describe the current Mendix app: modules, dependencies, integrations, constraints and Mendix-specific workarounds.

## Procedure
1. Map module dependencies from microflow calls and associations.
2. List integrations: REST, mappings, scheduled events, Java actions.
3. Flag Marketplace modules to replace with libraries.
4. Flag helper (non-persistent) entities and other Mendix workarounds.

## Rules
- Describe what exists; do not propose the target design here.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
