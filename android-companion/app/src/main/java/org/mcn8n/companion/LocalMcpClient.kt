package org.mcn8n.companion

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicInteger

class LocalMcpClient(private val token: String) {
    private val endpoint = URL("http://127.0.0.1:8765/mcp")
    private val requestId = AtomicInteger(1)
    private var initialized = false
    private var protocolVersion = "2025-11-25"

    fun connectAndListTools(): List<String> {
        val init = JSONObject()
            .put("protocolVersion", protocolVersion)
            .put("capabilities", JSONObject())
            .put("clientInfo", JSONObject().put("name", "MCP-N8N-Companion").put("version", "0.1.0"))
        val result = rpc("initialize", JSONObject().put("params", init), protocolHeader = false)
        val negotiated = result.optString("protocolVersion")
        if (negotiated.isBlank()) throw IllegalStateException("MCP server did not negotiate a protocol version.")
        protocolVersion = negotiated
        notifyInitialized()
        initialized = true
        return listTools()
    }

    fun listTools(): List<String> {
        requireInitialized()
        val result = rpc("tools/list", JSONObject(), protocolHeader = true)
        val entries = result.optJSONArray("tools") ?: JSONArray()
        return (0 until entries.length()).mapNotNull { index ->
            entries.optJSONObject(index)?.optString("name")?.takeIf { it in ALLOWED_TOOLS }
        }.distinct()
    }

    fun callTool(name: String, arguments: JSONObject): String {
        requireInitialized()
        require(name in ALLOWED_TOOLS) { "This companion only permits its five offline simulator tools." }
        val params = JSONObject().put("name", name).put("arguments", arguments)
        val result = rpc("tools/call", params, protocolHeader = true)
        return when {
            result.has("structuredContent") -> result.getJSONObject("structuredContent").toString(2)
            result.has("content") -> result.getJSONArray("content").toString(2)
            else -> result.toString(2)
        }
    }

    private fun requireInitialized() {
        if (!initialized) throw IllegalStateException("Connect to the local MCP bridge first.")
    }

    private fun notifyInitialized() {
        val connection = openConnection(protocolHeader = true)
        try {
            connection.requestMethod = "POST"
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            connection.setRequestProperty("Accept", "application/json, text/event-stream")
            val body = JSONObject()
                .put("jsonrpc", "2.0")
                .put("method", "notifications/initialized")
                .toString()
            connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            val status = connection.responseCode
            if (status !in 200..299) throw IllegalStateException("MCP initialization notification failed (HTTP $status).")
        } finally {
            connection.disconnect()
        }
    }

    private fun rpc(method: String, params: JSONObject, protocolHeader: Boolean): JSONObject {
        val id = requestId.getAndIncrement()
        val request = JSONObject()
            .put("jsonrpc", "2.0")
            .put("id", id)
            .put("method", method)
        if (params.length() > 0) request.put("params", params.optJSONObject("params") ?: params)
        val connection = openConnection(protocolHeader)
        try {
            connection.requestMethod = "POST"
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            connection.setRequestProperty("Accept", "application/json, text/event-stream")
            connection.outputStream.use { it.write(request.toString().toByteArray(Charsets.UTF_8)) }
            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val responseText = stream?.use { input ->
                val buffer = ByteArray(8192)
                val output = java.io.ByteArrayOutputStream()
                var total = 0
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    total += count
                    if (total > 5 * 1024 * 1024) throw IllegalStateException("MCP response exceeded the 5 MiB limit.")
                    output.write(buffer, 0, count)
                }
                output.toString(Charsets.UTF_8.name())
            }.orEmpty()
            if (status !in 200..299) throw IllegalStateException("MCP request failed (HTTP $status): ${responseText.take(800)}")
            if (responseText.isBlank()) throw IllegalStateException("MCP server returned an empty response.")
            val envelope = JSONObject(responseText)
            if (envelope.has("error")) throw IllegalStateException(envelope.getJSONObject("error").optString("message", "MCP request failed."))
            return envelope.optJSONObject("result") ?: throw IllegalStateException("MCP response did not contain a result.")
        } finally {
            connection.disconnect()
        }
    }

    private fun openConnection(protocolHeader: Boolean): HttpURLConnection {
        check(endpoint.host == "127.0.0.1" && endpoint.port == 8765) { "Only the fixed loopback bridge endpoint is allowed." }
        return (endpoint.openConnection() as HttpURLConnection).apply {
            connectTimeout = 2500
            readTimeout = 15000
            setRequestProperty("Authorization", "Bearer $token")
            if (protocolHeader) setRequestProperty("MCP-Protocol-Version", protocolVersion)
        }
    }

    companion object {
        private val ALLOWED_TOOLS = setOf(
            "validate_workflow",
            "audit_n8n_workflow",
            "convert_editor_workflow",
            "simulate_workflow",
            "get_execution_history",
        )
    }
}
