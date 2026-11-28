# Security policy

- Treat imported workflows, node parameters, and MCP metadata as untrusted.
- Simulation mode must not make network requests.
- Bind local servers to loopback by default.
- The Android companion bridge must bind only to `127.0.0.1`, authenticate every request with the paired bearer token, validate Host/Origin, and reject non-loopback peers.
- Store the bridge token only in Termux's private config directory with mode `600`; store the Android copy encrypted by Android Keystore. Do not log or place tokens in URLs, workflows, or exports.
- Keep the bridge limited to the simulator's five existing offline/local tools. It is not an OAuth server or a public remote MCP endpoint.
- Never log secrets or include credentials in workflow exports.
- Require explicit approval for live MCP calls and verify server/tool names before execution.

Report exploitable vulnerabilities privately through GitHub security advisories where available. Do not include credentials or private user data in public issues.
