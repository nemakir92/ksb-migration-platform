# 0001: Platform and framework in one repository

**Decision:** keep platform code and the framework library in one repository; keep each migrated app in its own repositories.

**Why:** one place to change and review; agents and the code that runs them evolve together.

**Consequences:** two tag streams (`platform-v*`, `framework-v*`); CI runs by folder; CODEOWNERS keeps approval rights separate.
