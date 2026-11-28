# Contributing

1. Keep tests offline and deterministic.
2. Add tests for each new node, importer mapping, and runtime behavior.
3. Never commit credentials, private exports, or execution history.
4. Network access, live MCP calls, publishing, and external side effects must be opt-in and approval-gated.
5. Update `docs/COMPATIBILITY.md` when capability status changes.
6. Preserve historical releases; use migrations rather than silently rewriting old workflow formats.
