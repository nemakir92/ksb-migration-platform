---
id: mendix-physical-schema
group: database
version: 1.0.0
used_by: [database-engineer]
deterministic_first: physical_name_resolver
rules: null
---
# mendix-physical-schema

## Purpose
Resolve Mendix model names to physical tables and columns.

## Procedure
1. Read mendixsystem$entity, $attribute and $association.
2. Never guess table names.
3. Handle inheritance tables that share one ID.

## Deterministic tool
Run `physical_name_resolver` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
