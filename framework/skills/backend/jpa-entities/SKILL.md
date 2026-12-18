---
id: jpa-entities
group: backend
version: 1.0.0
used_by: [backend-developer]
deterministic_first: entity_generator
rules: null
---
# jpa-entities

## Purpose
Generate JPA entities and repositories.

## Procedure
1. Generate from IR and schema.
2. Add @MendixSource trace annotations.
3. Keep generated code separate from hand-written code.

## Deterministic tool
Run `entity_generator` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
