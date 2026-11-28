# Contributing

## GitHub contribution flow

Create a focused branch for each change, run the same tests locally that GitHub Actions runs, then push the branch and open a pull request against `main`. For example:

```bash
git switch -c fix/short-description
bash install.sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s releases/v0.9/project/tests -v
git add <changed-files>
git commit -m "Describe the change"
git push -u origin fix/short-description
```

Review the diff and wait for the pull request checks to finish before asking for review. Use synthetic fixtures; never put credentials, private workflow exports, or production data in issues, commits, or CI. The default installer is offline; `bash install.sh --mcp` is only needed to install the optional MCP SDK and requires package-index network access. If using Codespaces, run the same test commands in its terminal; Codespaces configuration and other GitHub automation are maintained separately from runtime code.

1. Keep tests offline and deterministic.
2. Add tests for each new node, importer mapping, and runtime behavior.
3. Never commit credentials, private exports, or execution history.
4. Network access, live MCP calls, publishing, and external side effects must be opt-in and approval-gated.
5. Update `docs/COMPATIBILITY.md` when capability status changes.
6. Preserve historical releases; use migrations rather than silently rewriting old workflow formats.
