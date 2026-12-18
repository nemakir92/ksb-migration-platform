---
id: devops-release
kind: stage
stage: 10
hook_key: deployment
title: Deployment and release
version: 1.0.0
model: sonnet
inputs: [docs/to-be.md, backend/**, frontend/**]
outputs: [ci/**, deploy/**, RELEASE_NOTES.md]
skills: [ci-pipeline, container-images, release-notes]
review_against:
  primary: [stories/**]
  secondary: [ir/**, contracts/openapi.yaml]
gate:
  type: human
  approver_role: platform-lead
  checks_must_pass: [image_scan, pipeline_green]
  invalidated_by: [docs/to-be.md]
  max_revision_rounds: 3
permissions:
  read: [ir/**, docs/**, stories/**, contracts/**, design/**]
  write: [ci/, deploy/, RELEASE_NOTES.md]
  tools: [ir_query]
  network: false
budget:
  tokens: 3000000
---
# Deployment and release

## Goal
Build the CI/CD pipeline, container images and release notes for the app.

## Procedure
1. Create pipeline from the company template.
2. Build and scan container images.
3. Write release notes from merged stories.

## Rules
- Secrets come from the vault; never commit them.
- Follow `AGENTS.md` (hard rules apply to every agent).

## Output
Write only to the paths in `permissions.write`. Every artifact carries trace links to its sources.
