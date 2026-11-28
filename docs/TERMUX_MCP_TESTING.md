# Physical Android and Termux testing for the MCP server

This guide tests the repository's local MCP server on a real Android device running Termux. It covers both the server process and, where supported, an MCP client that can launch a local stdio process. The server is not an HTTP service: it does not listen on a port, make live MCP calls, or execute the workflow's simulated MCP nodes. Keep all test data synthetic.

## What you need

- An Android phone or tablet with Termux installed from an official source. Termux documents F-Droid and its GitHub releases as installation sources. Install Termux and any Termux add-ons from the same source; APK signatures from different sources are not interchangeable. Record the Android version and Termux version before testing. [1]
- Network access for the initial clone and the optional SDK install. The default installer itself does not need network access or install packages.
- Python 3.11 or newer, Git, and enough free storage for a virtual environment and the optional MCP SDK.
- For the host-integration test, an Android MCP client that explicitly supports launching a local process with stdio and can access Termux's executable path. This capability varies by application. A client that only connects to remote HTTP MCP servers cannot launch this server directly.

If you need shared storage to move a test report, run `termux-setup-storage` and grant Android's permission prompt. This step is not needed to clone or test the project inside Termux's private home directory. Android shared-storage permission does not grant unrestricted access to external SD cards or USB drives. [2]

## 1. Record the device and environment

Open Termux and run:

```bash
termux-info
uname -a
getprop ro.build.version.release
getprop ro.build.version.sdk
python --version
command -v python
command -v git
```

Record the Android release/API level, device model if known, Termux source (F-Droid, GitHub, or other), Termux version, Python version, and whether the phone is on Wi-Fi or mobile data. Redact usernames or device details you do not want to share.

Update the package index and install the required tools:

```bash
pkg update
pkg install -y python git
```

If Termux reports repository or mirror errors, resolve those before diagnosing the project. Do not mix Termux app or add-on installs from different signing sources. [1]

## 2. Clone a clean checkout

Use a fresh clone for a baseline run. This keeps existing local workflow data and execution history out of the test.

```bash
cd "$HOME"
git clone https://github.com/mechristjesus-code/MCP-N8N-Simulator.git
cd MCP-N8N-Simulator
git status --short --branch
git rev-parse HEAD
```

For testing a proposed change rather than the default branch, check out the exact PR branch or commit you intend to test and record `git rev-parse HEAD`. Do not test an unrecorded mixture of local edits.

## 3. Check the offline-by-default installer

Run the default setup and root tests first:

```bash
bash install.sh
.venv/bin/python --version
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s releases/v0.9/project/tests -v
```

The default installer creates `.venv` and local data directories. It must not install packages or contact a package index. The core simulator uses the Python standard library. The MCP-specific test module will report skipped tests until the optional MCP package is installed; that is expected at this stage. A venv creation error should be reported with the exact Python version and error text. Do not delete or overwrite an incomplete `.venv` without first inspecting it.

## 4. Install the optional MCP SDK

The SDK install is the only setup step below that requires downloading Python packages. Run it only when network access is available and you are ready to test the MCP server:

```bash
bash install.sh --mcp
.venv/bin/python -m pip show mcp
```

The project declares `mcp[cli]>=2.3.0,<3.0` in `requirements-mcp.txt`. Keep the package output for the report. If installation fails, capture the complete error and the result of `python --version`; do not work around it by installing an undeclared SDK version globally.

## 5. Run the protocol tests on the phone

Run the dedicated MCP tests, then the full root suite:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_mcp_server.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

The dedicated tests use the Python MCP SDK client. They check tool discovery and JSON schemas, workflow validation, import-audit handling, editor conversion, offline simulation and local history, secret-value rejection, oversized-input rejection, and an actual stdio subprocess request. The subprocess test launches `.venv/bin/python -m engine.mcp_server` through the MCP SDK. No credentials, remote MCP server, network listener, or live workflow action is needed for these protocol checks.

Expected result: all tests in `test_mcp_server.py` pass, including `test_stdio_subprocess_responds_to_mcp_protocol_request`; the complete root suite also passes. Save the final test summary and any failing test's full traceback. A test failure is useful even when the cause is an Android/Python/SDK compatibility issue—record it rather than silently changing dependencies.

## 6. Try the server from an Android MCP host, if available

This is a separate compatibility test. Use an MCP client installed on Android that documents support for launching local stdio servers. Configure its local-server entry with the absolute Termux paths shown below, replacing `YOUR_TERMUX_HOME` with the output of `printf '%s\n' "$HOME"`:

```json
{
  "mcpServers": {
    "mcp-n8n-simulator": {
      "command": "/data/data/com.termux/files/home/MCP-N8N-Simulator/.venv/bin/python",
      "args": ["-m", "engine.mcp_server"],
      "cwd": "/data/data/com.termux/files/home/MCP-N8N-Simulator"
    }
  }
}
```

On many installations, Termux's home directory is `/data/data/com.termux/files/home`, but do not assume it. Derive the exact path from the device:

```bash
printf 'HOME=%s\n' "$HOME"
realpath "$HOME/MCP-N8N-Simulator/.venv/bin/python"
realpath "$HOME/MCP-N8N-Simulator"
```

If the client supports an `env` field, it can be useful to set `PYTHONUNBUFFERED` to `1`; do not replace the process command with a shell pipeline unless the client requires it. The host must start the Python executable directly, pass `-m engine.mcp_server`, and use the repository root as its working directory. MCP stdio uses the process's standard input/output as the protocol channel, so do not redirect stdout or add interactive prompts.

After restarting or reconnecting the host, confirm it discovers these five tools:

- `validate_workflow`
- `audit_n8n_workflow`
- `convert_editor_workflow`
- `simulate_workflow`
- `get_execution_history`

Use only synthetic workflow JSON. First call `validate_workflow` with a small valid test workflow. Then call `simulate_workflow` with a simple trigger-to-set workflow and a harmless input such as `{"source":"android-smoke-test"}`. Confirm that the response reports simulation mode and completion, and that `get_execution_history` returns the local test record. Do not use a production workflow, credential, or private payload.

To test rejection safely, call `simulate_workflow` with a fake sentinel value such as `"TEST_ONLY_NOT_A_REAL_KEY"` in an `apiKey` field. Confirm the tool returns an error naming the suspicious field but does not echo the sentinel. Do not put a real key in the test, even temporarily. Remove test history if you no longer need it; local history may contain workflow data and outputs.

A host may be unable to start Termux processes because of Android application sandboxing or its own feature limitations. If the client offers only remote HTTP/URL connections, stop at the protocol tests in section 5 and mark host integration **not supported by this client**. Do not expose the server through a public listener, tunnel, or unauthenticated HTTP bridge to make the test pass. Report the client name/version and the limitation instead. The project's documented host configuration is a local process configuration; support is application-specific. [3]

## 7. Optional MCP Inspector test from a computer

If you have a desktop computer but no Android MCP host, you can still use the phone's protocol test as the primary Android result. MCP Inspector is an optional developer tool for interactive testing, but it must be able to launch the server process itself. Running Inspector on a computer does not automatically give it access to the private Termux filesystem. Do not configure a remote endpoint or create a network listener solely for this test. The official Inspector documentation describes its local server test modes and Node.js requirements. [4]

## Troubleshooting

**`python --version` is below 3.11.** Update Python through Termux's package manager and retry in a fresh clone or after verifying the existing venv is safe to reuse.

**`venv` creation fails.** Capture the complete installer error and Python version. Confirm the Termux Python package is installed and that `.venv` does not already exist in an incomplete state. The installer intentionally does not download or repair the environment automatically.

**The MCP tests skip.** Install the optional SDK with `bash install.sh --mcp`, then rerun the dedicated test command using `.venv/bin/python`.

**SDK installation fails.** Record the package-manager output, Python version, Termux source/version, and whether the failure is DNS, TLS, build, or package resolution. Avoid adding global packages or modifying the dependency range as an ad hoc device workaround.

**The MCP host does not show the server.** Verify the absolute Python and repository paths, the working directory, command/argument separation, and the host's local-stdio feature. Check the host's MCP logs. Do not launch the server manually in the normal interactive terminal and interpret its lack of a prompt or human-readable output as a hang: it is waiting for the host's protocol input.

**The host starts but shows a protocol error.** Re-run the SDK stdio subprocess test. Capture the host version, error text, and any server stderr logs. Do not redirect protocol stdout; diagnostic logging belongs on stderr.

**Android stops the host in the background.** Repeat while the host is foregrounded and record whether battery optimization or background restrictions are involved. This is a host/device lifecycle result, separate from whether the Python stdio tests pass.

## 8. Clean up and report the result

Before sharing logs, inspect them for personal paths, workflow contents, tokens, or other sensitive data. Remove test execution history if it is not needed:

```bash
rm -f storage/executions/history.jsonl
```

Do not delete the project checkout if you want to attach logs for review. Keep the test checkout unmodified or capture `git status --short` before sharing.

Use this report template in the PR or issue:

```text
Device/model (optional; redact if preferred):
Android release / API level:
Termux source and version:
Termux package repository/mirror (if relevant):
Python version:
Project commit (`git rev-parse HEAD`):
Network available for SDK install (yes/no):
Default installer result:
Root test suite result:
v0.9 test suite result:
MCP SDK install result and installed version:
MCP-specific test result:
Android MCP host name/version (or not available):
Host local-stdio support:
Host tool discovery and synthetic calls:
Exact failure text/log location (redacted):
Additional notes:
```

Mark host integration separately from protocol tests. A passing SDK subprocess test on the phone demonstrates that the local Python server can speak stdio MCP on that Termux/Python combination. It does not prove that every Android MCP host can launch Termux, nor that live MCP workflow execution is implemented.

## References

[1]: https://github.com/termux/termux-app "Termux app installation and source guidance"
[2]: https://wiki.termux.com/wiki/Termux-setup-storage "Termux shared storage setup"
[3]: https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers "MCP local stdio server connections"
[4]: https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector "MCP Inspector documentation"
