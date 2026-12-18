---
id: parity-testing
group: testing
version: 1.0.0
used_by: [system-tester, tester]
deterministic_first: parity_runner
rules: null
---
# parity-testing

## Purpose
Compare behaviour of the Mendix app and the new app.

## Procedure
1. Record scenarios against the Mendix app.
2. Replay against the new app.
3. Report differences per scenario.

## Deterministic tool
Run `parity_runner` first. The agent only handles what the tool reports it could not do.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
