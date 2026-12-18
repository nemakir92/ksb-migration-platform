---
id: review-loop
group: qa
version: 1.0.0
used_by: [qa-reviewer]
deterministic_first: null
rules: null
---
# review-loop

## Purpose
Review a stage's output before the human gate.

## Procedure
1. Check completeness against inputs.
2. Check consistency with upstream baselines.
3. At most three rounds, then escalate.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
