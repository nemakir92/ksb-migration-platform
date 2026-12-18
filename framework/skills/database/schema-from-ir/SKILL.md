---
id: schema-from-ir
group: database
version: 1.0.0
used_by: [database-engineer]
deterministic_first: ddl_generator
rules: rules.yaml
---
# schema-from-ir

## Purpose
Generate the target schema from the IR.

## Procedure
1. Map attribute types (Decimal → numeric, DateTime UTC → timestamptz).
2. Map associations: Reference → FK, ReferenceSet → join table.
3. Write Flyway migrations.

## Deterministic tool
Run `ddl_generator` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
