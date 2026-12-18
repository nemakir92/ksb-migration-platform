---
id: endpoint-authz
group: security
version: 1.0.0
used_by: [security]
deterministic_first: contract_authz_check
rules: null
---
# endpoint-authz

## Purpose
Check that every endpoint states its allowed roles.

## Procedure
1. Read the contract.
2. Fail endpoints without roles.
3. Cross-check with the role matrix.

## Deterministic tool
Run `contract_authz_check` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
