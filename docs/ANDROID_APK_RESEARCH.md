# Android APK and authenticated MCP bridge research

Research date: 2026-11-28.

## MCP Python SDK

The official MCP Python SDK supports stdio, Streamable HTTP, and SSE. It requires Python 3.11 or newer. The repository currently declares `mcp[cli]>=2.3.0,<3.0`. [1]

The pinned SDK 2.3.0 negotiates MCP protocol version `2025-11-25` in the repository's live bridge test. The companion therefore begins with that version and uses the version returned by the server in subsequent `MCP-Protocol-Version` headers. Do not assume that the newest protocol date documented elsewhere is the version negotiated by this dependency range. [1] [7]

The official SDK authorization guide documents MCPServer's `token_verifier=` together with `auth=AuthSettings(...)` for authenticated Streamable HTTP. `TokenVerifier.verify_token` receives the presented token and must return an `AccessToken` or `None`; requests without an accepted token are rejected with HTTP 401 before tool handling. The SDK says authorization applies to HTTP transports, not stdio. Its docs describe OAuth 2.1 resource-server authentication, not a purpose-built local pairing protocol. [2]

This means a local APK pairing token would require careful adaptation. Do not present a static token as OAuth 2.1-compliant or weaken the standard remote-authentication expectations. Any implementation must be limited to loopback and must have an explicit local pairing/permission model, token rotation/revocation, origin/host validation, and tests proving unauthorized requests cannot invoke tools.

## Termux command launch boundary

Termux's official RUN_COMMAND intent allows an authorized external Android app to request a command in the Termux context. The calling app must request `com.termux.permission.RUN_COMMAND`, the user grants it, and Termux's `allow-external-apps` property must be enabled. Java callers can request command-result delivery; `am startservice` cannot return results. The docs explicitly allow `$PREFIX/` and `~/` prefixes in `RUN_COMMAND_PATH` and `RUN_COMMAND_WORKDIR`; the app's `$PREFIX/bin/bash` command path is therefore supported. The documentation describes a command/result flow. It does not document a persistent, bidirectional stdin/stdout stream suitable for owning an MCP stdio session. [3]

The Termux shared constants source confirms the documented intent action `com.termux.RUN_COMMAND`, service class `com.termux.app.RunCommandService`, and command/result extra keys used by the app. The app uses an explicit one-shot mutable `PendingIntent` only for the short pairing command result; long-running bridge startup does not request the result callback. [8]

Do not use RUN_COMMAND as proof that a mobile app can hold the MCP subprocess open. Test its version, command permissions, lifecycle, and result callbacks on physical Android before implementing a bridge on top of it.

## Local MCP security

MCP security guidance recommends authentication for HTTP transports and highlights the risk of leaving local servers accessible on localhost. A bridge must bind only to loopback, authenticate each request, reject unexpected Host/Origin values, avoid public interfaces/tunnels, and keep its capability scope limited to the simulator's existing local tools. It must not imply that the offline simulator performs live MCP or HTTP actions. [4]

## Third-party repositories

TermuxHub describes itself as a read-only discovery index. Its Android app reads catalog metadata and README files from its GitHub project; it does not execute tools. A listing is therefore a discovery link only. It cannot provide the companion app's MCP client or server lifecycle. [5]

The official Termux app repository is a separate Android terminal project. Do not copy either app into MCP-N8N-Simulator to claim integration. Use their documented user-facing links and APIs, respect their licenses, and keep upstream code unchanged unless a distinct fork/relicense decision is made. [6]

## Sources

[1] https://github.com/modelcontextprotocol/python-sdk "Official MCP Python SDK"
[2] https://py.sdk.modelcontextprotocol.io/run/authorization/ "MCP Python SDK authorization"
[3] https://github.com/termux/termux-app/wiki/RUN_COMMAND-Intent "Termux RUN_COMMAND intent"
[4] https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices "MCP security best practices"
[5] https://github.com/maazm7d/TermuxHub "TermuxHub project"
[6] https://github.com/termux/termux-app "Official Termux app source"
[7] https://py.sdk.modelcontextprotocol.io/api/mcp/server/ "Official MCP Python SDK server API"
[8] https://raw.githubusercontent.com/termux/termux-app/master/termux-shared/src/main/java/com/termux/shared/termux/TermuxConstants.java "Termux shared RUN_COMMAND constants"
