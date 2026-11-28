# Connected Android companion

The Android companion is a separate native APK project under `android-companion/`. It connects three independent components through supported boundaries:

- **Termux** remains the required Python runtime and owns the MCP simulator process.
- **MCP-N8N-Simulator** supplies the five local/offline MCP tools.
- **TermuxHub** remains a discovery catalog; the app links to the upstream project but does not copy, bundle, install, or execute its code.

The companion starts Termux commands using Termux's documented `RUN_COMMAND` service and connects to a separate Streamable HTTP MCP bridge bound only to `127.0.0.1`. The original stdio server remains unchanged. This HTTP bridge uses an app-specific bearer token; it is not an OAuth 2.1 authorization server or a general remote MCP endpoint.

## Build the APK

The sandbox has no Android SDK or Gradle installation, so the checked-in GitHub Actions workflow builds the debug APK. After the `android-companion-apk` workflow completes on the PR branch, download the **MCP-N8N Companion debug APK** artifact from that workflow run. It is a review/test artifact, not a signed production release. The workflow can also be started with `workflow_dispatch`.

The app is native Android/Kotlin and uses Android's standard UI toolkit. It has no embedded Termux or TermuxHub sources. Source is reviewable alongside the Python bridge in this repository.

## Termux setup and pairing

Install Termux from an official source and keep its signing source consistent with any Termux add-ons. PR #2 is still unmerged, so the current preview APK needs the `feat/local-first-mvp` repository branch in Termux. The companion's setup button copies this branch-specific command. After that PR is merged, use the normal `main` branch instead. Or use these commands manually, changing the target folder if needed:

```bash
pkg install -y python git
cd "$HOME"
git clone --branch feat/local-first-mvp --single-branch https://github.com/mechristjesus-code/MCP-N8N-Simulator.git
cd MCP-N8N-Simulator
bash install.sh --mcp
```

The `--mcp` install requires network access to the configured Python package index. It installs the MCP SDK and Uvicorn. The offline CLI does not need these optional packages.

Enable the official Termux external-command setting by adding this line to `~/.termux/termux.properties`:

```text
allow-external-apps = true
```

Then run `termux-reload-settings` or restart Termux. In Android Settings, grant the companion's **Run commands in Termux environment** permission. Termux requires both this permission and `allow-external-apps`; command-result callbacks require Termux 0.109 or newer. The official API accepts `$PREFIX/` in the command path, so the app launches `$PREFIX/bin/bash` and passes the bridge script as its first argument. [1]

In the companion, set the repository folder (default `~/MCP-N8N-Simulator`), tap **Create pairing token**, then **Start local MCP bridge**. The pairing command creates a random token in Termux's private `$HOME/.config/mcp-n8n-simulator/companion.token` file with mode `600`; the containing directory is mode `700`. Termux returns the token once to the app, which encrypts it using Android Keystore AES-GCM. The app does not display or log the token.

The bridge listens at `http://127.0.0.1:8765/mcp`. It requires the bearer token on every request, checks the loopback peer and exact Host, rejects unexpected Origin values, and binds to IPv4 loopback only. Do not change it to `0.0.0.0`, expose it through a tunnel, forward the port, or place the token in a URL or workflow. The custom pairing token is app-specific authentication and is not advertised as OAuth. The bridge loads the token from the private file for each request, so rotation or revocation takes effect immediately.

Use **Rotate pairing token** to replace the token and store the replacement only after Termux confirms success; a failed rotation leaves the app's previous token unchanged. **Revoke pairing token** clears the app copy and active connection only after Termux confirms revocation (or reports no active token). **Stop local MCP bridge** reports Termux's result. The stop command uses a private lock and Linux pidfd signaling when available; if safe signaling is unavailable, it refuses to signal a PID and the bridge must be stopped from its Termux session. Android may stop background Termux processes under battery or lifecycle restrictions; reconnecting after such a stop requires starting the bridge again.

## Tools and safety boundary

After connection, the APK discovers and calls only the same five tools exposed over stdio:

- `validate_workflow`
- `audit_n8n_workflow`
- `convert_editor_workflow`
- `simulate_workflow`
- `get_execution_history`

Tool calls operate on data entered in the app and on the simulator's local execution-history store. No Android permissions for contacts, files, camera, or location are requested. The app has no editable endpoint field. Workflow `mcp_tool` and `http_mock` nodes still use offline simulation behavior; the bridge does not enable live MCP calls, external HTTP calls, or arbitrary shell execution.

The token is a local paired secret shared by Termux and this app. Anyone with access to the Termux private files can retrieve or replace it. Uninstalling the app removes its Keystore key; the user can rotate the token from the companion pairing controls or revoke it from Termux.

## Upstream repositories

The app includes links to the [official Termux app source](https://github.com/termux/termux-app), [TermuxHub](https://github.com/maazm7d/TermuxHub), and this simulator repository. These are source/discovery links only. TermuxHub does not install or launch the bridge, and neither upstream project is merged into this APK. The Termux RUN_COMMAND interface is used for explicit command launches, not as an assumed persistent stdio stream. [1] [2]

## Validation status

Python tests exercise unauthenticated rejection, token creation/rotation/revocation and permissions, host/origin/peer validation, MCP initialize, tool discovery, offline tool invocation, immediate live token invalidation, and authenticated bridge stopping. Android client code enforces an immutable allowlist of the same five local tools. GitHub Actions builds and uploads the debug APK. These checks do not prove device compatibility. A physical Android/Termux test is still required for the `RUN_COMMAND` permission flow and callbacks, background process lifecycle, emulator/device loopback, Android Keystore persistence, APK installation, and battery behavior. Do not claim end-to-end Android support until those tests pass on a recorded device/Termux combination. Use the checklist in [TERMUX_MCP_TESTING.md](TERMUX_MCP_TESTING.md).

## References

[1]: https://github.com/termux/termux-app/wiki/RUN_COMMAND-Intent "Termux RUN_COMMAND API, permissions and result callbacks"
[2]: https://github.com/maazm7d/TermuxHub "TermuxHub discovery catalog"
