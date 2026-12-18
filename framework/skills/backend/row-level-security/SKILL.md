---
id: row-level-security
group: backend
version: 1.0.0
used_by: [backend-developer]
deterministic_first: null
rules: null
---
# row-level-security

## Purpose
Enforce row-level access rules from XPath.

## Procedure
1. Apply compiled Specifications on every query path.
2. Cover list, get-by-id and counts.
3. Test direct access, not only lists.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
