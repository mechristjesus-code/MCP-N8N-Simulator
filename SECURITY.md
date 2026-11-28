# Security policy

- Treat imported workflows, node parameters, and MCP metadata as untrusted.
- Simulation mode must not make network requests.
- Bind local servers to loopback by default.
- Never log secrets or include credentials in workflow exports.
- Require explicit approval for live MCP calls and verify server/tool names before execution.

Report exploitable vulnerabilities privately through GitHub security advisories where available. Do not include credentials or private user data in public issues.
