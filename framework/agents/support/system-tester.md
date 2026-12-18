---
id: system-tester
kind: support
title: System tester
version: 1.0.0
model: none
skills: [system-regression, parity-testing, performance-tests]
triggered_by: [story_merged]
permissions:
  read: [ir/**, stories/**, framework/**, reports/**]
  write: [reports/system/**]
  network: false
---
# System tester

## Goal
After every merged story, build the whole app and run the full regression, security and parity suites.

## Procedure
1. Build and start the app in containers.
2. Run integration, end-to-end, security-matrix and parity suites.
3. Unlock the Run app button only when all pass.

## Rules
- Runs on the merged main branch, never on a story branch.
