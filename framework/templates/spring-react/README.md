# {{APP_NAME}}

Migrated from Mendix by the KSB Migration Platform.

| Part | Stack | Build and test |
|---|---|---|
| `backend/` | Spring Boot, JPA, Flyway, PostgreSQL | `mvn -f backend/pom.xml verify` (integration tests need Docker) |
| `frontend/` | React, Vite, TypeScript, typed client from `contracts/openapi.yaml` | `npm --prefix frontend ci && npm --prefix frontend run build && npm --prefix frontend test` |
| `contracts/openapi.yaml` | API contract (copied from the migration workspace) | |

Run everything: `docker compose up --build`, then open http://localhost:3000 (dev users: admin/admin, user/user).

## Conventions
- Database changes only as Flyway migrations in `backend/src/main/resources/db/migration` (`V<n>__<slice>_<what>.sql`).
- Errors are `application/problem+json`; validation errors carry `errors[]` with `field` and `message`.
- Tests name the story they verify, e.g. `@DisplayName("ST-01 AC2: ...")` or `it('ST-01 AC2: ...')`.
