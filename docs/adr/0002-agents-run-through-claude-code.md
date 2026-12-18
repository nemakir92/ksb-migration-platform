# 0002: Agents run through Claude Code

**Decision:** each agent step is a `claude -p` run with the agent's Markdown as system prompt, file writes
limited by permission rules to the agent's declared outputs, and no web tools.

**Why:** Claude Code provides the agent loop, file tools and build commands; users sign in with their company
Claude account, so no API key is needed for single-user installs. Shared servers use the API-key provider.

**Consequences:** Claude Code must be installed and signed in on the machine running the platform.
