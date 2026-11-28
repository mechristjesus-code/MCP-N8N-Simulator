package org.mcn8n.companion

import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.ViewGroup
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger

class MainActivity : Activity() {
    private val executor = Executors.newSingleThreadExecutor()
    private val requestCounter = AtomicInteger(2000)
    private lateinit var statusText: TextView
    private lateinit var repoPathInput: EditText
    private lateinit var toolSpinner: Spinner
    private lateinit var argumentsInput: EditText
    private lateinit var resultText: TextView
    private lateinit var toolsAdapter: ArrayAdapter<String>
    private var mcpClient: LocalMcpClient? = null
    private val commandCompleteReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.getBooleanExtra(TermuxCommandResultReceiver.EXTRA_CLEAR_CLIENT, false)) {
                mcpClient = null
                toolsAdapter.clear()
                toolsAdapter.add("Pair and connect to discover tools")
                toolsAdapter.notifyDataSetChanged()
            }
            statusText.text = intent.getStringExtra(TermuxCommandResultReceiver.EXTRA_MESSAGE) ?: "Pairing result received."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildLayout()
        val filter = IntentFilter(TermuxCommandResultReceiver.ACTION_COMMAND_COMPLETE)
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(commandCompleteReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("DEPRECATION")
            registerReceiver(commandCompleteReceiver, filter)
        }
        statusText.text = if (TokenVault.read(this) != null) {
            "Paired token is stored securely. Start the Termux bridge, then connect."
        } else {
            "Termux required. Install the project, pair once, then start its loopback bridge."
        }
    }

    override fun onDestroy() {
        try { unregisterReceiver(commandCompleteReceiver) } catch (_: Exception) { }
        executor.shutdownNow()
        super.onDestroy()
    }

    private fun buildLayout() {
        val scroll = ScrollView(this)
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(20), dp(20), dp(24))
            setBackgroundColor(0xFFF4F7F6.toInt())
        }
        scroll.addView(content)
        setContentView(scroll)

        content.addView(label("MCP-N8N Companion", 26f, true))
        content.addView(label("Offline workflow tools over an authenticated Termux loopback bridge", 14f, false))
        content.addView(label("Termux stays the Python runtime. TermuxHub is discovery only. This app never enables live MCP workflow calls.", 14f, false))

        statusText = label("Checking local pairing…", 14f, true).apply {
            setPadding(0, dp(14), 0, dp(10))
            setTextColor(0xFF075B53.toInt())
        }
        content.addView(statusText)

        content.addView(label("Termux project folder", 15f, true))
        repoPathInput = EditText(this).apply {
            setSingleLine(true)
            setText("~/MCP-N8N-Simulator")
            hint = "~/MCP-N8N-Simulator"
        }
        content.addView(repoPathInput, matchWidth())

        content.addView(actionButton("Copy Termux setup command") {
            val command = "pkg install -y python git && git clone --branch feat/local-first-mvp --single-branch https://github.com/mechristjesus-code/MCP-N8N-Simulator.git ~/MCP-N8N-Simulator && cd ~/MCP-N8N-Simulator && bash install.sh --mcp"
            val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            clipboard.setPrimaryClip(ClipData.newPlainText("MCP-N8N-Simulator setup", command))
            toast("Setup command copied. Open Termux and paste it.")
            openTermux()
        })
        content.addView(actionButton("Create pairing token") {
            runTermuxCommand(listOf("scripts/run_mcp_bridge.sh", "--pair"), background = true, operation = TermuxCommandResultReceiver.OP_PAIR)
        })
        content.addView(actionButton("Rotate pairing token") {
            runTermuxCommand(listOf("scripts/run_mcp_bridge.sh", "--rotate-token"), background = true, operation = TermuxCommandResultReceiver.OP_ROTATE)
        })
        content.addView(actionButton("Start local MCP bridge") {
            runTermuxCommand(listOf("scripts/run_mcp_bridge.sh", "--serve"), background = true, needsResult = false)
            statusText.text = "Start requested in Termux. Connect after the bridge is running."
        })
        content.addView(actionButton("Stop local MCP bridge") {
            runTermuxCommand(listOf("scripts/run_mcp_bridge.sh", "--stop"), background = true, operation = TermuxCommandResultReceiver.OP_STOP)
            statusText.text = "Waiting for Termux to confirm the stop request…"
        })
        content.addView(actionButton("Revoke pairing token") {
            runTermuxCommand(listOf("scripts/run_mcp_bridge.sh", "--revoke-token"), background = true, operation = TermuxCommandResultReceiver.OP_REVOKE)
            statusText.text = "Waiting for Termux to confirm token revocation…"
        })
        content.addView(actionButton("Connect and discover MCP tools") { connect() })
        content.addView(actionButton("Open Termux permission settings") { openAppSettings() })
        content.addView(actionButton("Open Termux") { openTermux() })

        content.addView(label("Available local tools", 16f, true))
        toolSpinner = Spinner(this)
        toolsAdapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, mutableListOf("Connect to discover tools"))
        toolsAdapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        toolSpinner.adapter = toolsAdapter
        content.addView(toolSpinner, matchWidth())

        content.addView(label("Tool arguments (JSON object)", 15f, true))
        argumentsInput = EditText(this).apply {
            minLines = 8
            gravity = android.view.Gravity.TOP or android.view.Gravity.START
            setText(sampleArguments())
            hint = "JSON object validated by the selected tool"
            typeface = android.graphics.Typeface.MONOSPACE
        }
        content.addView(argumentsInput, matchWidth())
        content.addView(actionButton("Call selected tool") { callSelectedTool() })
        content.addView(label("Result", 15f, true))
        resultText = label("Tool output will appear here. Results remain on this device.", 13f, false).apply {
            typeface = android.graphics.Typeface.MONOSPACE
            setTextIsSelectable(true)
            setPadding(dp(12), dp(12), dp(12), dp(12))
            setBackgroundColor(0xFFFFFFFF.toInt())
        }
        content.addView(resultText, matchWidth())

        content.addView(label("Upstream projects", 16f, true))
        content.addView(actionButton("TermuxHub — discovery catalog") {
            openUrl("https://github.com/maazm7d/TermuxHub")
        })
        content.addView(actionButton("Official Termux project") {
            openUrl("https://github.com/termux/termux-app")
        })
        content.addView(actionButton("MCP-N8N-Simulator source") {
            openUrl("https://github.com/mechristjesus-code/MCP-N8N-Simulator")
        })
        content.addView(label("Security: the bridge binds to 127.0.0.1, requires a paired bearer token on every request, and exposes only offline/local simulator tools. No endpoint URL is user-configurable.", 12f, false))
    }

    private fun connect() {
        val token = TokenVault.read(this)
        if (token == null) {
            statusText.text = "Pair first. The token is stored encrypted using Android Keystore."
            return
        }
        statusText.text = "Connecting to 127.0.0.1:8765…"
        executor.execute {
            try {
                val client = LocalMcpClient(token)
                val names = client.connectAndListTools()
                mcpClient = client
                runOnUiThread {
                    toolsAdapter.clear()
                    toolsAdapter.addAll(names)
                    toolsAdapter.notifyDataSetChanged()
                    statusText.text = "Connected. ${names.size} local tools discovered."
                }
            } catch (error: Exception) {
                mcpClient = null
                runOnUiThread {
                    statusText.text = "Not connected: ${error.message ?: "bridge unavailable"}"
                }
            }
        }
    }

    private fun callSelectedTool() {
        val client = mcpClient
        if (client == null) {
            statusText.text = "Connect to the loopback MCP bridge first."
            return
        }
        val tool = toolSpinner.selectedItem?.toString().orEmpty()
        if (tool.isBlank() || tool.startsWith("Connect to")) {
            statusText.text = "Connect and discover tools first."
            return
        }
        val args = try {
            JSONObject(argumentsInput.text.toString())
        } catch (_: Exception) {
            statusText.text = "Arguments must be a valid JSON object."
            return
        }
        resultText.text = "Calling $tool…"
        executor.execute {
            try {
                val result = client.callTool(tool, args)
                runOnUiThread { resultText.text = result }
            } catch (error: Exception) {
                runOnUiThread { resultText.text = "Tool request failed: ${error.message}" }
            }
        }
    }

    private fun runTermuxCommand(args: List<String>, background: Boolean, operation: String? = null) {
        val workdir = repoPathInput.text.toString().trim()
        if (!isSafeTermuxPath(workdir)) {
            statusText.text = "Use a Termux home path such as ~/MCP-N8N-Simulator."
            return
        }
        val intent = Intent().apply {
            setClassName("com.termux", "com.termux.app.RunCommandService")
            action = "com.termux.RUN_COMMAND"
            putExtra("com.termux.RUN_COMMAND_PATH", "$PREFIX_PLACEHOLDER/bin/bash")
            putExtra("com.termux.RUN_COMMAND_ARGUMENTS", args.toTypedArray())
            putExtra("com.termux.RUN_COMMAND_WORKDIR", workdir)
            putExtra("com.termux.RUN_COMMAND_BACKGROUND", background)
            putExtra("com.termux.RUN_COMMAND_COMMAND_LABEL", "MCP-N8N-Simulator companion")
            putExtra("com.termux.RUN_COMMAND_COMMAND_DESCRIPTION", "Run the local offline MCP bridge helper")
        }
        if (operation != null) {
            val callbackIntent = Intent(this, TermuxCommandResultReceiver::class.java).apply {
                action = TermuxCommandResultReceiver.ACTION_COMMAND_RESULT
                putExtra(TermuxCommandResultReceiver.EXTRA_OPERATION, operation)
            }
            val mutabilityFlag = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
            val flags = PendingIntent.FLAG_ONE_SHOT or mutabilityFlag
            val callback = PendingIntent.getBroadcast(this, requestCounter.getAndIncrement(), callbackIntent, flags)
            intent.putExtra("com.termux.RUN_COMMAND_PENDING_INTENT", callback)
        }
        try {
            startService(intent)
            if (operation != null) {
                statusText.text = "Waiting for Termux to report the command result…"
            } else {
                statusText.text = "Command sent to Termux. If it is rejected, enable allow-external-apps and grant Run commands in Termux permission."
            }
        } catch (error: Exception) {
            statusText.text = "Could not start Termux command: ${error.message}. Open Termux permission settings and try again."
        }
    }

    private fun isSafeTermuxPath(path: String): Boolean {
        if (path.length !in 4..240 || path.contains("..") || path.contains('\n') || path.contains('\r')) return false
        val allowed = Regex("^[A-Za-z0-9_./~ -]+$")
        val isHomePath = path.startsWith("~/") || path.startsWith("/data/data/com.termux/files/home/")
        return isHomePath && allowed.matches(path)
    }

    private fun openTermux() {
        val launch = packageManager.getLaunchIntentForPackage("com.termux")
        if (launch == null) {
            statusText.text = "Install the official Termux app first, then reopen this companion."
        } else {
            startActivity(launch)
        }
    }

    private fun openAppSettings() {
        val settings = Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
            .setData(Uri.parse("package:$packageName"))
        startActivity(settings)
    }

    private fun openUrl(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: Exception) {
            toast("No browser is available to open this link.")
        }
    }

    private fun sampleArguments() = """{
  "workflow": {
    "schema_version": "1.0",
    "id": "companion-sample",
    "name": "Companion sample",
    "start": "start",
    "nodes": [
      {"id": "start", "type": "trigger", "params": {}},
      {"id": "finish", "type": "set", "params": {"values": {"ready": true}}}
    ],
    "connections": {"start": [{"to": "finish"}]}
  }
}"""

    private fun actionButton(text: String, action: () -> Unit) = Button(this).apply {
        this.text = text
        isAllCaps = false
        setOnClickListener { action() }
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
            bottomMargin = dp(6)
        }
    }

    private fun label(text: String, size: Float, bold: Boolean) = TextView(this).apply {
        this.text = text
        textSize = size
        setTextColor(0xFF172B2A.toInt())
        if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD)
        setPadding(0, dp(6), 0, dp(6))
    }

    private fun matchWidth() = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_LONG).show()

    companion object {
        private const val PREFIX_PLACEHOLDER = "$" + "PREFIX"
    }
}
