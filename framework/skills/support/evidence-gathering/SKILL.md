---
id: evidence-gathering
group: support
version: 1.0.0
used_by: [clarification, requirements-analyst]
deterministic_first: ir_query
rules: null
---
# evidence-gathering

## Purpose
Answer questions from evidence, never from reasoning alone.

## Procedure
1. Query the IR (usages, XPath, roles).
2. Query the data profile (counts only).
3. Record the answer with its source.

## Deterministic tool
Run `ir_query` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
