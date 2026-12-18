---
id: microflow-to-service
group: backend
version: 1.0.0
used_by: [backend-developer]
deterministic_first: null
rules: null
---
# microflow-to-service

## Purpose
Translate a microflow into a Spring service method.

## Procedure
1. Read the flattened microflow from the IR.
2. One transaction per microflow; keep error handlers.
3. Validation feedback becomes a validation error response.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
