# Ownership and coordination

Every artifact has exactly one **owner**. Some artifacts may also be changed by a named **co-editor**, within the
limit given. Agents never change anything else. When an agent needs a change in an artifact it doesn't own, it does
not ask a person: it writes a `HANDOFF` line, and the coordinator routes the work to the owner.

The platform enforces this table: each agent's `permissions.write` in its Markdown file matches its rows here, and
Claude Code blocks writes outside them. `python platform/packages/config_loader/loader.py framework` checks that
every artifact here has an owner, that every agent named here exists, and that each agent's outputs are inside its
write paths.

## Artifacts

| Artifact | Owner | Co-editor (limit) | Handoff key |
|---|---|---|---|
| `migration/ir/**`, `inventory.yaml` | platform (stage 0) | none: read-only for every agent | none |
| `migration/docs/requirements.md` | requirements-analyst (1) | none | `requirements` |
| `migration/docs/as-is.md` | architecture-analyst (2) | none | `architecture` |
| `migration/docs/to-be.md`, `docs/adr/` | target-architect (3) | none | `architecture` |
| `migration/stories/` | business-analyst (4) | build-fixer (syntax only) | `stories` |
| `migration/design/` | ux-api-designer (5) | build-fixer (syntax only) | `design` |
| `migration/contracts/openapi.yaml` | ux-api-designer (5) | slice-developer (additive, for its slice); build-fixer (syntax only) | `contract` |
| `migration/plan/` | planner (6) | build-fixer (syntax only) | `plan` |
| `app/` skeleton (build setup, conventions) | platform (applied before the first slice) | slice-developer (adds what stories need); build-fixer | none |
| `app/backend/` incl. Flyway migrations, `app/frontend/`, their tests | slice-developer (7) | build-fixer (to make it build; never what a test checks) | `develop` |
| `app/contracts/openapi.yaml` | platform (copy of `migration/contracts/`) | none | none |
| `migration/data-mapping.yaml`, `migration/reports/tests/` | slice-developer (7) | build-fixer (syntax only) | `develop` |
| `migration/reports/verification/` | verification (8), run by the platform | none | none |
| `migration/reviews/` | reviewer (9) | qa-reviewer, security, documentation, devops (their findings) | `review` |
| `migration/backlog.yaml` (project-wide items) | platform, from reviewer findings | none | none |
| `app/ci/`, `app/deploy/`, `app/.github/`, `app/RELEASE_NOTES.md` | devops-release (10) | build-fixer (to make it build) | `devops` |
| `migration/runbooks/`, `migration/reports/reconciliation.md` | cutover (11), operations (12) | none | none |
| `migration/docs/decisions.md` | platform coordinator | none | none |

## Commands

| Who | May run |
|---|---|
| slice-developer, build-fixer | build and test commands only: `mvn`, `./mvnw`, `npm`, `npx`, `node`, `java` |
| every other agent | no commands |
| platform | stage 8: `mvn verify`; frontend install, API generation, `npm run build`, `npm test` |

Nobody may install software, use the network beyond the build tools' package downloads, or read `source/` and
`migration/.raw-ir/`.

## Build phase, per slice

| Stage | Who | Passes when | On failure |
|---|---|---|---|
| 7 Develop | slice-developer: database, backend, frontend, tests for the slice's stories, building and testing itself | it reports done | a handoff or problem it can't solve |
| 8 Verify | platform (no AI) | build and all tests pass, every YAML/JSON parses, the contract is OpenAPI, every story has a test naming it | build fixer (3 attempts), then back to 7 (2 rounds), then a person |
| 9 Review | reviewer, against a fixed checklist | no open `critical`/`high` finding with `scope: slice` | back to 7 with the findings (2 rounds), then a person; re-reviews only check earlier findings |

Project-wide findings (CI, scanners, configuration, other slices) never block a slice; they go to
`migration/backlog.yaml` and are handled once, at release (stage 10) or by a person.

## Handoff

An agent that needs a change in an artifact it doesn't own ends its reply with one line per request:

```
HANDOFF: <handoff key>: <what must change, and why, in one or two sentences>
```

In a slice, `develop` (also `database`, `backend`, `frontend`, `contract`, `tests`) goes to stage 7 and `review` to
stage 9. During the analysis stages (1–6), a handoff to a later stage is given to that stage when it runs; one to
an earlier stage is recorded in `docs/decisions.md` for the stage-6 checkpoint. A handoff is never a reason for
`STATUS: ATTENTION`.

## When a person is asked

Only when no agent can act:
- something the machine lacks (toolchain, Docker, network, proxy, certificates, command permissions);
- a business fact that is in neither the Mendix model nor the decisions so far, and has no sensible default;
- automatic attempts did not succeed: 3 build-fixer attempts, then 2 coordinator rounds per stage.

## Automatic checks the platform runs

- after every stage, every `.yaml`, `.yml` and `.json` file in the project is parsed. Quoting slips (a plain value
  containing `: `) are repaired by the platform itself; anything else goes to the build fixer (syntax only);
- stage 8 as described above.
