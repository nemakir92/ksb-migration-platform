---
id: security-requirements
group: security
version: 1.0.0
used_by: [security]
deterministic_first: profile_resolver
rules: null
---
# security-requirements

## Purpose
Turn the project's security profiles into requirements.

## Procedure
1. Load effective controls (baseline + overlays).
2. Write a requirement per control that applies.
3. Flag conflicts with the migration plan.

## Deterministic tool
Run `profile_resolver` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
