---
id: xpath-to-jpa
group: backend
version: 1.0.0
used_by: [backend-developer]
deterministic_first: xpath_compiler
rules: rules.yaml
---
# xpath-to-jpa

## Purpose
Compile Mendix XPath constraints into JPA Specifications.

## Procedure
1. Parse XPath with the grammar.
2. Compile paths to joins, functions to predicates.
3. Send only unparsable constraints to the model.

## Deterministic tool
Run `xpath_compiler` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
