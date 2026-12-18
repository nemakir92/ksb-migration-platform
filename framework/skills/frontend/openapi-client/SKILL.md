---
id: openapi-client
group: frontend
version: 1.0.0
used_by: [frontend-developer]
deterministic_first: client_generator
rules: null
---
# openapi-client

## Purpose
Generate the typed API client from the contract.

## Procedure
1. Regenerate on every contract change.
2. Never hand-edit generated code.
3. Fail the build if the client is stale.

## Deterministic tool
Run `client_generator` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
