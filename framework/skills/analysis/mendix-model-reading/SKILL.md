---
id: mendix-model-reading
group: analysis
version: 1.0.0
used_by: [discovery]
deterministic_first: mendix_extractor
rules: null
---
# mendix-model-reading

## Purpose
Read a Mendix .mpr (MPR v1 SQLite or v2 folder) and produce IR files.

## Procedure
1. Decode BSON units; skip the leading type marker in arrays.
2. Walk containers with a visited set (the project unit contains itself).
3. Emit one IR file per entity, microflow, page, access rule.

## Deterministic tool
Run `mendix_extractor` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
