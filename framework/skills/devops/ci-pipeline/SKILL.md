---
id: ci-pipeline
group: devops
version: 1.0.0
used_by: [devops, devops-release]
deterministic_first: null
rules: null
---
# ci-pipeline

## Purpose
Create the CI pipeline from the company template.

## Procedure
1. Build, test, scan on every push.
2. Block merge on failures.
3. Publish artifacts.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
