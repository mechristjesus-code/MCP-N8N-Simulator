package org.mcn8n.companion

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class TermuxCommandResultReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != ACTION_COMMAND_RESULT) return
        val bundle = intent.getBundleExtra(RESULT_BUNDLE)
        val exitCode = bundle?.getInt(EXIT_CODE, -1) ?: -1
        val internalError = bundle?.getInt(TERMUX_ERROR, -1) ?: -1
        val stdout = bundle?.getString(STDOUT).orEmpty().trim()
        val operation = intent.getStringExtra(EXTRA_OPERATION).orEmpty()
        val commandSucceeded = exitCode == 0 && internalError == -1
        val clearClient = operation == OP_REVOKE && commandSucceeded &&
            (stdout == "token revoked" || stdout == "no active token")

        val message = when (operation) {
            OP_PAIR, OP_ROTATE -> {
                if (!commandSucceeded) {
                    "Termux ${operationLabel(operation)} failed. The previously stored token was left unchanged. Check Termux permissions and MCP setup."
                } else {
                    try {
                        TokenVault.save(context, stdout)
                        if (operation == OP_ROTATE) "Termux confirmed rotation. The new token is stored securely on this device."
                        else "Termux confirmed pairing. The token is stored securely on this device."
                    } catch (error: Exception) {
                        "${operationLabel(operation).replaceFirstChar { it.uppercase() }} failed: ${error.message ?: "invalid token output"}. The prior token was left unchanged."
                    }
                }
            }
            OP_REVOKE -> when {
                !commandSucceeded -> "Termux did not confirm revocation. The token remains stored in this app."
                stdout == "token revoked" -> {
                    TokenVault.clear(context)
                    "Termux confirmed token revocation; the local token was cleared."
                }
                stdout == "no active token" -> {
                    TokenVault.clear(context)
                    "Termux reports no active token; the local token was cleared."
                }
                else -> "Unexpected Termux revoke response. The local token was retained."
            }
            OP_STOP -> when {
                !commandSucceeded -> "Termux did not confirm the bridge stop request."
                stdout == "bridge stop requested" -> "Termux confirmed the bridge stop signal."
                stdout == "bridge is not running" -> "Termux reports the bridge is not running."
                else -> "Unexpected Termux stop response."
            }
            else -> "Termux returned a result for an unknown companion command."
        }

        context.sendBroadcast(
            Intent(ACTION_COMMAND_COMPLETE)
                .setPackage(context.packageName)
                .putExtra(EXTRA_MESSAGE, message)
                .putExtra(EXTRA_CLEAR_CLIENT, clearClient),
        )
    }

    private fun operationLabel(operation: String) = if (operation == OP_ROTATE) "token rotation" else "pairing"

    companion object {
        const val ACTION_COMMAND_RESULT = "org.mcn8n.companion.COMMAND_RESULT"
        const val ACTION_COMMAND_COMPLETE = "org.mcn8n.companion.COMMAND_COMPLETE"
        const val EXTRA_MESSAGE = "message"
        const val EXTRA_OPERATION = "operation"
        const val EXTRA_CLEAR_CLIENT = "clear_client"

        const val OP_PAIR = "pair"
        const val OP_ROTATE = "rotate"
        const val OP_REVOKE = "revoke"
        const val OP_STOP = "stop"

        private const val RESULT_BUNDLE = "result"
        private const val STDOUT = "stdout"
        private const val EXIT_CODE = "exitCode"
        private const val TERMUX_ERROR = "err"
    }
}
