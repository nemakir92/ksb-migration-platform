---
id: mendix-security-to-ac
group: analysis
version: 1.0.0
used_by: [business-analyst]
deterministic_first: ac_generator
rules: rules.yaml
---
# mendix-security-to-ac

## Purpose
Generate acceptance criteria from access rules and XPath constraints.

## Procedure
1. Read entity access rules and module roles.
2. Generate list and direct-access criteria per rule.
3. Mark generated criteria as `derived_by: script`.

## Deterministic tool
Run `ac_generator` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
