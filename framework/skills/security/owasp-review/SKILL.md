---
id: owasp-review
group: security
version: 1.0.0
used_by: [code-security-reviewer, security]
deterministic_first: null
rules: null
---
# owasp-review

## Purpose
Review code against OWASP risks and the project's controls.

## Procedure
1. Read static-analysis findings.
2. Check input handling, auth and secrets.
3. Map each finding to a control.

## Examples
See `examples/`: one good and one bad example, each with input and expected output.
