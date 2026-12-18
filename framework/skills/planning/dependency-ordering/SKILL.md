---
id: dependency-ordering
group: planning
version: 1.0.0
used_by: [planner]
deterministic_first: dependency_sorter
rules: null
---
# dependency-ordering

## Purpose
Order stories by data and security dependencies.

## Procedure
1. Build the dependency graph from entities and roles used.
2. Topologically sort; fail on cycles.
3. Lock stories whose dependencies are not merged.

## Deterministic tool
Run `dependency_sorter` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
