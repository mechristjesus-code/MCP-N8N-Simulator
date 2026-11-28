# TermuxHub discovery-catalog integration

[TermuxHub](https://github.com/maazm7d/TermuxHub) is a community Android app that indexes Termux tools using metadata. It is separate from the official [Termux project](https://github.com/termux). TermuxHub describes itself as a read-only discovery index: it does not host, distribute, or execute the listed tools. Its app reads catalog metadata and repository README content from GitHub and caches catalog data locally. [1] [2]

A listing can improve discovery of MCP-N8N-Simulator for Termux users, but it is not an installer integration or MCP connection. TermuxHub does not launch this repository's Python process, configure an MCP client, or turn the stdio server into an Android service. Users still clone and review this repository, follow its local setup instructions, and configure a compatible MCP host separately. Server support on a physical Android device remains subject to the testing in [the Termux MCP testing guide](TERMUX_MCP_TESTING.md).

## Proposed listing content

These are draft details to use if a maintainer chooses to propose a listing. They are not a claim that TermuxHub has accepted or published the project.

- **Name:** MCP-N8N-Simulator
- **Description:** Offline-first Python workflow simulator with an optional local stdio MCP server for Termux.
- **Category:** Utilities & Dev
- **Repository:** `https://github.com/mechristjesus-code/MCP-N8N-Simulator`
- **Author:** `mechristjesus-code`
- **Root required:** `false`
- **Install steps:**

  ```bash
  pkg update -y
  pkg install -y python git
  git clone https://github.com/mechristjesus-code/MCP-N8N-Simulator.git
  cd MCP-N8N-Simulator
  bash install.sh
  # Optional MCP server dependency; needs internet/package-index access.
  bash install.sh --mcp
  ```

The default install intentionally prepares the project without installing packages or contacting remote services. `bash install.sh --mcp` is an explicit optional network-dependent step. Do not place the MCP SDK install in an unconditional command sequence. The server command `.venv/bin/python -m engine.mcp_server` should be launched by an MCP host that supports local stdio; it is not a foreground human-facing CLI command or a network daemon. [3]

Do not invent a catalog ID or publication date. The catalog's metadata rules require a unique stable ID and a date, so use the values assigned or approved by its maintainers. Its contribution guide also contains conflicting thumbnail instructions: the field table says leave `thumbnail` empty, while a later section says a matching 16:9 WebP thumbnail is mandatory. Confirm the current rule with maintainers before preparing a submission. Follow their latest contribution requirements and review the exact metadata diff before opening a pull request. [2]

## Submission and badge workflow

TermuxHub's project asks contributors to propose listings by editing its `metadata/metadata.json` and following its contribution guide. Its automated workflow enriches approved metadata with GitHub statistics and repository README content. [2] [4]

1. First run the physical device test plan in [TERMUX_MCP_TESTING.md](TERMUX_MCP_TESTING.md), and record which Android/Python/Termux combination passed. Do not describe mobile host compatibility as verified unless that host was actually tested.
2. Review the live [TermuxHub contribution rules](https://github.com/maazm7d/TermuxHub/blob/main/CONTRIBUTING.md). Confirm the category, metadata schema, unique ID, thumbnail requirement, date format, and PR format before preparing a submission.
3. Submit a small, reviewable PR to the TermuxHub repository only if the project meets its current listing criteria. Its maintainers control the catalog and decide whether to accept the entry.
4. If the listing is accepted and an ID is assigned, optionally add TermuxHub's “Open in Termux Hub” badge to this README using the link and asset documented by TermuxHub. Do not add a badge before the listing exists; an invented or unassigned ID would be a broken deep link. [1]

No TermuxHub application code, workflows, or third-party catalog data are copied into this repository. The relationship is an optional link for discovery, with the source repository remaining authoritative for installation and project behavior.

## References

[1]: https://github.com/maazm7d/TermuxHub "TermuxHub project and app-link information"
[2]: https://github.com/maazm7d/TermuxHub/blob/main/CONTRIBUTING.md "TermuxHub listing contribution requirements"
[3]: https://github.com/mechristjesus-code/MCP-N8N-Simulator/blob/main/docs/MCP_SERVER.md "MCP-N8N-Simulator local MCP server setup"
[4]: https://github.com/maazm7d/TermuxHub/blob/main/DATA_PIPELINE.md "TermuxHub metadata pipeline documentation"
