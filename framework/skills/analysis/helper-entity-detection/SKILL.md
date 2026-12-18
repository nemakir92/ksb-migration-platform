---
id: helper-entity-detection
group: analysis
version: 1.0.0
used_by: [architecture-analyst, business-analyst]
deterministic_first: helper_detector
rules: null
---
# helper-entity-detection

## Purpose
Find non-persistent helper entities that are view models, not data.

## Procedure
1. Select entities with Persistable = false.
2. Check usage: only in pages, charts or temporary microflows.
3. Propose DTO or UI state instead of a table.

## Deterministic tool
Run `helper_detector` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
