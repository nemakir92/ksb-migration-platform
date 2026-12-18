---
id: discovery
kind: stage
stage: 0
hook_key: discovery
title: Discovery & extraction
version: 1.0.0
model: none
inputs: [uploads/*.mpk]
outputs: [ir/**, inventory.yaml]
skills: [mendix-model-reading]
review_against:
  primary: [ir/**]
  secondary: []
gate:
  type: human
  approver_role: tech-lead
  checks_must_pass: [ir_schema_valid, inventory_complete]
  invalidated_by: []
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [ir/, inventory.yaml]
  tools: [mendix_extractor]
  network: false
budget:
  tokens: 0
---
# Discovery & extraction

## Goal
Turn the uploaded Mendix package into the extracted model (IR) and an inventory. This stage runs scripts only; no LLM is called.

## Procedure
1. Unpack the .mpk into an isolated folder.
2. Run `mendix_extractor` on the .mpr (MPR v1 or v2).
3. Normalise units into IR files per entity, microflow, page and security rule.
4. Classify modules: custom, Marketplace, company-shared.
5. Write `inventory.yaml` with counts and a complexity score.

## Rules
- Never call an LLM in this stage.
- Never copy production data; the .mpk holds model only.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
