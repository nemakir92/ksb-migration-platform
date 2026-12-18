---
id: migration-verification
group: database
version: 1.0.0
used_by: [cutover, database-engineer]
deterministic_first: migration_verifier
rules: null
---
# migration-verification

## Purpose
Verify a rehearsal or final load.

## Procedure
1. Row counts and column checksums per entity.
2. Orphaned foreign keys; field-by-field sample.
3. Old-password sign-in for sample users.

## Deterministic tool
Run `migration_verifier` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
