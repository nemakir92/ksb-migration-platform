---
id: as-is-architecture
group: analysis
version: 1.0.0
used_by: [architecture-analyst]
deterministic_first: dependency_graph
rules: null
---
# as-is-architecture

## Purpose
Describe the current app's structure and integrations.

## Procedure
1. Build the module dependency graph.
2. List integrations and scheduled events.
3. Classify Marketplace modules: replace with a library or rebuild.

## Deterministic tool
Run `dependency_graph` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
