---
id: file-migration
group: database
version: 1.0.0
used_by: [database-engineer]
deterministic_first: file_mover
rules: null
---
# file-migration

## Purpose
Move FileDocument contents from the backup's tree/ folder.

## Procedure
1. Match file rows to files in tree/.
2. Copy to object storage with hashes.
3. Report missing files.

## Deterministic tool
Run `file_mover` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
