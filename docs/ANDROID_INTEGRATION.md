# Android integration: Termux, TermuxHub, and MCP-N8N-Simulator

The practical integration is a connected workflow across separate Android components, not a merged APK. Each component has a different role:

- **Termux** supplies the Android Linux shell and Python runtime where this repository is installed.
- **MCP-N8N-Simulator** supplies local workflow validation, import auditing, conversion, simulation, and an optional MCP server over stdio.
- **TermuxHub** can help users discover the repository through its catalog, if its maintainers accept a listing. It is a read-only index; it does not install, launch, or configure the MCP server. [1] [2]
- **An MCP host/client** must launch and communicate with the stdio server. It is a separate application and must support starting local Termux processes. [3]

## Current end-to-end use

1. Find the project from its GitHub repository or, after an accepted listing, through TermuxHub. Treat the catalog entry as a link to project documentation, not as an installer or trust guarantee.
2. In Termux, clone the repository and run `bash install.sh`. This prepares the offline environment without installing packages or contacting remote services.
3. When network access is available and the user wants the MCP server, run `bash install.sh --mcp`. This explicitly installs the optional MCP SDK.
4. Configure an MCP host that supports local stdio to start the server. The checked-in `scripts/run_mcp_server.sh` resolves the repo root and virtual environment. In a Termux host configuration, invoke it through the absolute Termux Bash executable, for example `command -v bash`, with the script path as its argument. The host must keep stdin and stdout connected to the child process for the MCP protocol.
5. Use the MCP host's tool UI to call the simulator's local tools. Workflow simulation remains offline; it does not perform live HTTP or MCP actions.

The MCP server launch command is a process boundary, not an HTTP endpoint. Do not expose it through a public port or tunnel. Do not redirect the protocol's stdout.

## Why a third-party Android app cannot simply attach to stdio

Termux documents a `RUN_COMMAND` intent for authorized third-party apps. It requires the app to request `com.termux.permission.RUN_COMMAND`, the user to grant that permission, and Termux's `allow-external-apps` setting to be enabled. Termux also documents a way to return a command result to the calling app, but the documented mechanism is a command invocation/result flow, not a persistent bidirectional stdin/stdout stream. A long-running MCP stdio session needs that live bidirectional stream. Therefore this intent is not, by itself, a proven bridge for an MCP host to own this server's stdio session. [4]

A native Android app that truly combines a workflow UI and MCP tools would need to be developed as a separate client application with a deliberately designed local process/IPC boundary. It would need explicit permission UX, lifecycle handling, output/error capture, user-approved actions, secure data storage, and device testing. This repository does not currently contain that Android client, and TermuxHub is not that client. Avoid copying either third-party app's source into this project as a shortcut.

## Safe next steps toward a single app experience

The reviewable integration steps are:

1. Use the Termux launcher and physical-device guide to verify setup and SDK stdio behavior on real devices.
2. Submit a minimal TermuxHub catalog listing only after its maintainers' requirements and thumbnail conflict are resolved; a listing is optional discoverability, not runtime integration.
3. If a one-app Android UX is still the goal, define a separate companion app project. First prototype and test the MCP client/process boundary on a physical device. Do not add an unauthenticated HTTP listener to the simulator as a shortcut.
4. Only after the bridge is demonstrated, connect a mobile UI to approved local tools and preserve the existing offline simulation and reviewable-PR model.

## References

[1]: https://github.com/maazm7d/TermuxHub "TermuxHub read-only discovery catalog"
[2]: https://github.com/maazm7d/TermuxHub/blob/main/CONTRIBUTING.md "TermuxHub catalog contribution process"
[3]: https://github.com/mechristjesus-code/MCP-N8N-Simulator/blob/main/docs/MCP_SERVER.md "MCP-N8N-Simulator stdio server"
[4]: https://github.com/termux/termux-app/wiki/RUN_COMMAND-Intent "Termux RUN_COMMAND intent and permissions"
