# 0003: Build phase redesign (v0.2)

**Context.** In v0.1 a slice went through five agents (database, backend, frontend, review, tests) with separate
contexts, the agents invented the build setup slice by slice, and an LLM review could raise new blockers every round.
Real runs stalled on missing test libraries, missing generation steps, YAML quoting, unowned files and reviews that
never converged.

**Decision.**
- The platform applies a proven project skeleton (`framework/templates/spring-react/`) before the first slice.
- Per slice: 7 develop (one full-stack agent that builds and tests itself), 8 verify (platform, deterministic:
  structured files, build, all tests, a test per story), 9 review (fixed checklist; only open critical/high findings
  in the slice's own code block; project-wide findings go to `migration/backlog.yaml`; re-reviews only check earlier
  findings).
- Failures route automatically: build fixer → slice developer → a person, with fixed round limits.
- Release stages are renumbered 10–12.

**Consequences.** Fewer agent runs and handoffs per slice; most gates are facts checked by the platform. The slice
developer writes its own tests, so the reviewer checks acceptance-criteria coverage explicitly. Projects built with
v0.1 restart their build phase (stories and plan are kept).
