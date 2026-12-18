---
id: system-regression
group: testing
version: 1.0.0
used_by: [system-tester]
deterministic_first: null
rules: null
---
# system-regression

## Purpose
Run the whole-app regression after each merge.

## Procedure
1. Build and start in containers.
2. Run all suites.
3. Publish results to the Development board.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
