---
id: ac-to-junit
group: testing
version: 1.0.0
used_by: [tester]
deterministic_first: null
rules: null
---
# ac-to-junit

## Purpose
Turn acceptance criteria into API tests.

## Procedure
1. One test per criterion.
2. Use Testcontainers PostgreSQL.
3. Name tests after the story ID.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
