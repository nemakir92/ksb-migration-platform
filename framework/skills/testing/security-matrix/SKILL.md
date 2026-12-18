---
id: security-matrix
group: testing
version: 1.0.0
used_by: [security, tester]
deterministic_first: security_matrix_generator
rules: null
---
# security-matrix

## Purpose
Generate role × endpoint × record access tests.

## Procedure
1. Read roles and rules from the IR.
2. Generate allowed and denied cases.
3. Include direct-ID access cases.

## Deterministic tool
Run `security_matrix_generator` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
