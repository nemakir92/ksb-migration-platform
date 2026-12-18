---
id: data-mapping
group: database
version: 1.0.0
used_by: [database-engineer]
deterministic_first: null
rules: null
---
# data-mapping

## Purpose
Write data-mapping.yaml from Mendix data to the target schema.

## Procedure
1. One entry per entity: target table, columns, enum maps.
2. Mark helper entities as dropped.
3. Keep IDs; reset sequences after load.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
