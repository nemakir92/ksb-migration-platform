---
id: documentation
kind: cross-cutting
title: Documentation
version: 1.0.0
model: sonnet
skills: [decision-records, requirements-spec, api-docs, data-dictionary, runbooks]
hooks:
  - { stage: target-architecture, skill: decision-records, blocking: false }
  - { stage: stories, skill: requirements-spec, blocking: false }
  - { stage: ux-api-design, skill: api-docs, blocking: false }
  - { stage: develop, skill: data-dictionary, blocking: false }
  - { stage: deployment, skill: runbooks, blocking: false }
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, backend/**, frontend/**]
  write: [reviews/**]
  network: false
---
# Documentation (cross-cutting)

## Goal
Keep documents in sync with the artifacts they describe.

## How it runs
The orchestrator calls this agent at each hooked stage, after the stage agent finishes and before the human gate.
A `blocking: true` finding must be resolved, or accepted by the approver, before the gate opens.

## Rules
- Report findings with the file, unit or control they concern.
- Never change the stage's output yourself.
