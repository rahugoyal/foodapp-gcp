package com.example.foodapp_android.ui.screens.support

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import javax.inject.Inject

data class SupportMessage(
    val text: String,
    val isUser: Boolean,
    val status: String = "completed"
)

data class SupportChatUiState(
    val messages: List<SupportMessage> = emptyList(),
    val threadId: String? = null,
    val isLoading: Boolean = false,
    val awaitingApproval: Boolean = false
)

@HiltViewModel
class SupportChatViewModel @Inject constructor(
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(SupportChatUiState())
    val uiState: StateFlow<SupportChatUiState> = _uiState

    private val httpClient = OkHttpClient()

    init {
        loadHistory()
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
                    val savedThreadId = json.optString("thread_id", "")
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
                    _uiState.value = _uiState.value.copy(
                        messages = loaded,
                        threadId = savedThreadId.ifBlank { null }
                    )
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
            isLoading = true
        )

        viewModelScope.launch {
            try {
                val payload = JSONObject().apply {
                    put("message", message)
                    _uiState.value.threadId?.let { put("thread_id", it) }
                }
                val request = Request.Builder()
                    .url("${Constants.AGENT_URL}agent/chat")
                    .addHeader("Authorization", "Bearer $token")
                    .post(payload.toString().toRequestBody("application/json".toMediaType()))
                    .build()

                val (ok, body) = withContext(Dispatchers.IO) {
                    httpClient.newCall(request).execute().use { resp ->
                        Pair(resp.isSuccessful, resp.body?.string().orEmpty())
                    }
                }

                if (ok) {
                    val json = JSONObject(body)
                    val reply = json.optString("reply", "Done.")
                    val status = json.optString("status", "completed")
                    val threadId = json.optString("thread_id", "")
                    _uiState.value = _uiState.value.copy(
                        threadId = threadId.ifBlank { _uiState.value.threadId },
                        awaitingApproval = status == "awaiting_approval",
                        messages = _uiState.value.messages + SupportMessage(reply, isUser = false, status = status),
                        isLoading = false
                    )
                } else {
                    _uiState.value = _uiState.value.copy(
                        messages = _uiState.value.messages + SupportMessage(
                            text = "Agent error: ${body.take(160)}",
                            isUser = false,
                            status = "error"
                        ),
                        isLoading = false
                    )
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    messages = _uiState.value.messages + SupportMessage(
                        text = "Network error: ${e.message}",
                        isUser = false,
                        status = "error"
                    ),
                    isLoading = false
                )
            }
        }
    }

    fun decideApproval(decision: String) {
        val threadId = _uiState.value.threadId ?: return
        val token = tokenManager.getAccessToken() ?: return

        _uiState.value = _uiState.value.copy(isLoading = true, awaitingApproval = false)

        viewModelScope.launch {
            try {
                val payload = JSONObject().apply {
                    put("thread_id", threadId)
                    put("decision", decision)
                }
                val request = Request.Builder()
                    .url("${Constants.AGENT_URL}agent/chat/approve")
                    .addHeader("Authorization", "Bearer $token")
                    .post(payload.toString().toRequestBody("application/json".toMediaType()))
                    .build()

                val (ok, body) = withContext(Dispatchers.IO) {
                    httpClient.newCall(request).execute().use { resp ->
                        Pair(resp.isSuccessful, resp.body?.string().orEmpty())
                    }
                }

                val reply = if (ok) {
                    JSONObject(body).optString("reply", "Done.")
                } else {
                    "Approval error: ${body.take(160)}"
                }

                _uiState.value = _uiState.value.copy(
                    messages = _uiState.value.messages + SupportMessage(
                        text = reply,
                        isUser = false,
                        status = if (ok) "completed" else "error"
                    ),
                    isLoading = false
                )
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    messages = _uiState.value.messages + SupportMessage(
                        text = "Network error: ${e.message}",
                        isUser = false,
                        status = "error"
                    ),
                    isLoading = false
                )
            }
        }
    }
}
