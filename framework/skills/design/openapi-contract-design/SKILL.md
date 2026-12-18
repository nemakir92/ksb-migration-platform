---
id: openapi-contract-design
group: design
version: 1.0.0
used_by: [ux-api-designer]
deterministic_first: contract_linter
rules: null
---
# openapi-contract-design

## Purpose
Design the OpenAPI contract from stories.

## Procedure
1. One resource per aggregate.
2. State allowed roles per operation.
3. Use problem+json errors for validation feedback.

## Deterministic tool
Run `contract_linter` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
