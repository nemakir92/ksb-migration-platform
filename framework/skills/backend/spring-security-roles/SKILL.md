---
id: spring-security-roles
group: backend
version: 1.0.0
used_by: [backend-developer]
deterministic_first: role_matrix
rules: null
---
# spring-security-roles

## Purpose
Map Mendix user and module roles to Spring Security.

## Procedure
1. Generate the role matrix from the IR.
2. Annotate endpoints from the contract.
3. Never infer roles the IR does not have.

## Deterministic tool
Run `role_matrix` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
