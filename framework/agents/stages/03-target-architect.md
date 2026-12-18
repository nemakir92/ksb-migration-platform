---
id: target-architect
kind: stage
stage: 3
hook_key: target-architecture
title: Target architecture
version: 1.0.0
model: opus
inputs: [docs/as-is.md, docs/requirements.md, project/settings.yaml]
outputs: [docs/to-be.md, docs/adr/*.md]
skills: [target-architecture-ksb, decision-records, threat-modeling-stride]
review_against:
  primary: [ir/**]
  secondary: []
gate:
  type: human
  approver_role: enterprise-architect
  checks_must_pass: [stack_matches_settings, security_profile_applied]
  invalidated_by: [docs/as-is.md, project/settings.yaml]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [docs/to-be.md, docs/adr/]
  tools: [ir_query]
  network: false
budget:
  tokens: 3000000
---
# Target architecture

## Goal
Define the target architecture on the project's selected stack and security profiles, with a decision record per significant choice.

## Procedure
1. Read the selected stack and security profiles from project settings.
2. Design packages, services and the API surface.
3. Decide authentication, data migration approach and shared libraries.
4. Write one decision record per choice, with options considered.

## Rules
- Only use stack options the project has selected.
- Never lower a security control; propose a waiver instead.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
