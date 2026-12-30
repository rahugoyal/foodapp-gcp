package com.example.foodapp_android.ui.screens.support

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class SupportMessage(
    val text: String,
    val isUser: Boolean,
    val status: String = "completed",
    val traceSteps: List<String> = emptyList()
)

data class SupportChatUiState(
    val messages: List<SupportMessage> = emptyList(),
    val threadId: String? = null,
    val isLoading: Boolean = false,
    val loadingStatus: String = "Starting...",
    val activitySteps: List<String> = emptyList(),
    val traceSteps: List<String> = emptyList(),
    val streamingReply: String = "",
    val awaitingApproval: Boolean = false
)

@HiltViewModel
class SupportChatViewModel @Inject constructor(
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(SupportChatUiState())
    val uiState: StateFlow<SupportChatUiState> = _uiState

    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS)
        .writeTimeout(15, TimeUnit.SECONDS)
        .build()

    private var approvalPollJob: Job? = null

    init {
        loadHistory()
    }

    private fun startApprovalPolling() {
        if (approvalPollJob?.isActive == true) return
        approvalPollJob = viewModelScope.launch {
            while (_uiState.value.awaitingApproval) {
                delay(3_000L)
                loadHistory()
            }
        }
    }

    override fun onCleared() {
        approvalPollJob?.cancel()
        super.onCleared()
    }

    fun loadHistory() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            try {
                val request = Request.Builder()
                    .url("${Constants.AGENT_URL}agent/chat/history")
                    .addHeader("Authorization", "Bearer $token")
                    .get()
                    .build()

                val (ok, body) = withContext(Dispatchers.IO) {
                    httpClient.newCall(request).execute().use { resp ->
                        Pair(resp.isSuccessful, resp.body?.string().orEmpty())
                    }
                }

                if (ok && body.isNotBlank()) {
                    val json = JSONObject(body)
                    val savedThreadId = if (json.isNull("thread_id")) {
                        ""
                    } else {
                        json.optString("thread_id", "")
                    }
                    val arr = json.optJSONArray("messages")
                    val loaded = mutableListOf<SupportMessage>()
                    if (arr != null) {
                        for (i in 0 until arr.length()) {
                            val obj = arr.getJSONObject(i)
                            loaded.add(
                                SupportMessage(
                                    text = obj.optString("text", ""),
                                    isUser = obj.optBoolean("is_user", false),
                                    status = obj.optString("status", "completed")
                                )
                            )
                        }
                    }
                    val stillWaiting = loaded.lastOrNull()?.status == "awaiting_approval"
                    _uiState.value = _uiState.value.copy(
                        messages = loaded,
                        threadId = savedThreadId.takeIf { it.isNotBlank() && it != "null" },
                        awaitingApproval = stillWaiting
                    )
                    if (stillWaiting) {
                        startApprovalPolling()
                    }
                }
            } catch (_: Exception) {
                // Keep empty chat UI if history fetch fails
            }
        }
    }

    fun sendMessage(rawMessage: String) {
        val message = rawMessage.trim()
        if (message.isEmpty()) return

        val token = tokenManager.getAccessToken()
        if (token.isNullOrBlank()) {
            _uiState.value = _uiState.value.copy(
                messages = _uiState.value.messages + SupportMessage(
                    text = "Please log in again to chat with Support.",
                    isUser = false,
                    status = "error"
                )
            )
            return
        }

        _uiState.value = _uiState.value.copy(
            messages = _uiState.value.messages + SupportMessage(message, isUser = true),
            isLoading = true,
            loadingStatus = "Starting...",
            activitySteps = emptyList(),
            traceSteps = emptyList(),
            streamingReply = ""
        )

        viewModelScope.launch {
            try {
                val payload = JSONObject().apply {
                    put("message", message)
                    _uiState.value.threadId?.let { put("thread_id", it) }
                }
                val request = Request.Builder()
                    .url("${Constants.AGENT_URL}agent/chat/stream")
                    .addHeader("Authorization", "Bearer $token")
                    .addHeader("Accept", "text/event-stream")
                    .post(payload.toString().toRequestBody("application/json".toMediaType()))
                    .build()

                var receivedTerminalEvent = false

                withContext(Dispatchers.IO) {
                    httpClient.newCall(request).execute().use { resp ->
                        if (!resp.isSuccessful) {
                            val errBody = resp.body?.string().orEmpty()
                            _uiState.value = _uiState.value.copy(
                                messages = _uiState.value.messages + SupportMessage(
                                    text = "Agent error: ${errBody.take(160)}",
                                    isUser = false,
                                    status = "error"
                                ),
                                isLoading = false,
                                activitySteps = emptyList()
                            )
                            receivedTerminalEvent = true
                            return@use
                        }

                        val source = resp.body?.source() ?: return@use
                        while (!source.exhausted()) {
                            val line = source.readUtf8Line() ?: break
                            if (!line.startsWith("data:")) continue
                            val rawJson = line.removePrefix("data:").trim()
                            if (rawJson.isEmpty()) continue

                            val json = JSONObject(rawJson)
                            when (json.optString("type")) {
                                "status" -> {
                                    val text = json.optString("text", "").trim()
                                    if (text.isNotEmpty()) {
                                        val current = _uiState.value
                                        val prev = current.loadingStatus
                                        val updatedSteps = if (
                                            prev.isNotBlank() &&
                                            prev != "Starting..." &&
                                            prev != text &&
                                            !current.activitySteps.contains(prev)
                                        ) {
                                            current.activitySteps + prev
                                        } else {
                                            current.activitySteps
                                        }
                                        _uiState.value = current.copy(
                                            loadingStatus = text,
                                            activitySteps = updatedSteps.takeLast(5)
                                        )
                                    }
                                }

                                "trace" -> {
                                    val text = json.optString("text", "").trim()
                                    if (text.isNotEmpty()) {
                                        val current = _uiState.value
                                        _uiState.value = current.copy(
                                            traceSteps = (current.traceSteps + text).takeLast(16)
                                        )
                                    }
                                }

                                "token_reset" -> {
                                    _uiState.value = _uiState.value.copy(streamingReply = "")
                                }

                                "token" -> {
                                    val tokenText = json.optString("text", "")
                                    if (tokenText.isNotEmpty()) {
                                        val current = _uiState.value
                                        _uiState.value = current.copy(
                                            streamingReply = current.streamingReply + tokenText,
                                            loadingStatus = "Writing your answer..."
                                        )
                                    }
                                }

                                "done" -> {
                                    val reply = json.optString("reply", "Done.")
                                    val status = json.optString("status", "completed")
                                    val threadId = if (json.isNull("thread_id")) {
                                        ""
                                    } else {
                                        json.optString("thread_id", "")
                                    }
                                    val current = _uiState.value
                                    _uiState.value = current.copy(
                                        threadId = threadId.takeIf { it.isNotBlank() && it != "null" }
                                            ?: current.threadId,
                                        awaitingApproval = status == "awaiting_approval",
                                        messages = current.messages + SupportMessage(
                                            text = reply,
                                            isUser = false,
                                            status = status,
                                            traceSteps = current.traceSteps
                                        ),
                                        isLoading = false,
                                        activitySteps = emptyList(),
                                        traceSteps = emptyList(),
                                        streamingReply = ""
                                    )
                                    if (status == "awaiting_approval") {
                                        startApprovalPolling()
                                    }
                                    receivedTerminalEvent = true
                                }

                                "error" -> {
                                    val errText = json.optString(
                                        "text",
                                        "AI service temporarily unavailable."
                                    )
                                    val current = _uiState.value
                                    _uiState.value = current.copy(
                                        messages = current.messages + SupportMessage(
                                            text = errText,
                                            isUser = false,
                                            status = "error",
                                            traceSteps = current.traceSteps
                                        ),
                                        isLoading = false,
                                        activitySteps = emptyList(),
                                        traceSteps = emptyList(),
                                        streamingReply = ""
                                    )
                                    receivedTerminalEvent = true
                                }
                            }
                        }
                    }
                }

                if (!receivedTerminalEvent && _uiState.value.isLoading) {
                    _uiState.value = _uiState.value.copy(
                        messages = _uiState.value.messages + SupportMessage(
                            text = "Connection closed before the AI finished replying. Please try again.",
                            isUser = false,
                            status = "error"
                        ),
                        isLoading = false,
                        activitySteps = emptyList()
                    )
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    messages = _uiState.value.messages + SupportMessage(
                        text = "Network error: ${e.message}",
                        isUser = false,
                        status = "error"
                    ),
                    isLoading = false,
                    activitySteps = emptyList()
                )
            }
        }
    }
}
