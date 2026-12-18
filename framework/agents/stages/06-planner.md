---
id: planner
kind: stage
stage: 6
hook_key: planning
title: Implementation planning
version: 1.0.0
model: sonnet
inputs: [stories/**, contracts/openapi.yaml, docs/to-be.md]
outputs: [plan/slices.yaml]
skills: [slice-planning, dependency-ordering]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: tech-lead
  checks_must_pass: [no_dependency_cycles]
  invalidated_by: [stories/**, contracts/**]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [plan/]
  tools: [ir_query, dependency_sorter]
  network: false
budget:
  tokens: 3000000
---
# Implementation planning

## Goal
Order stories into buildable slices, starting with the foundation slice, with dependencies and estimates.

## Procedure
1. Slice `F-0` (Foundation) comes first. The platform provides a project skeleton that already builds and has
   tests, CI and docker-compose; F-0 adds what every slice needs on top of it: sign-in as the Mendix app does it
   (e.g. SAML via KSB_Login, local accounts), the user roles, navigation and layout. It has no stories of its own
   unless sign-in or role stories exist.
2. Order stories by data and security dependencies.
3. Group stories into vertical slices: each slice builds its stories end to end (database, backend, frontend,
   tests) and is reviewed on its own. Aim for 2–5 stories per slice that share entities or pages.
4. Estimate each slice from complexity scores.

## Rules
- A story may not come before a story it depends on.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
