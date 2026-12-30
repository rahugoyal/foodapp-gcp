package com.example.foodapp_android.ui.screens.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.data.model.UpdateOrderStatusRequest
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class PendingApproval(
    val approvalId: String,
    val threadId: String,
    val userId: String,
    val createdAt: String,
    val summary: String,
    val rawActions: String
)

data class AdminUiState(
    val loading: Boolean = false,
    val decidingId: String? = null,
    val updatingOrderId: String? = null,
    val approvals: List<PendingApproval> = emptyList(),
    val orders: List<Order> = emptyList(),
    val statusMessage: String? = null,
    val error: String? = null
)

@HiltViewModel
class AdminViewModel @Inject constructor(
    private val tokenManager: TokenManager,
    private val apiService: ApiService
) : ViewModel() {

    private val _uiState = MutableStateFlow(AdminUiState())
    val uiState: StateFlow<AdminUiState> = _uiState.asStateFlow()

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .build()

    init {
        refreshAll()
    }

    fun refreshAll() {
        loadPendingApprovals()
        loadAllOrders()
    }

    fun loadAllOrders() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            try {
                val resp = apiService.getAllOrders("Bearer $token")
                if (resp.isSuccessful) {
                    _uiState.value = _uiState.value.copy(
                        orders = resp.body()?.orders ?: emptyList()
                    )
                } else {
                    _uiState.value = _uiState.value.copy(
                        error = parseError(resp.errorBody()?.string().orEmpty(), resp.code())
                    )
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(error = e.message ?: "Failed to load orders.")
            }
        }
    }

    fun updateOrderStatus(orderId: String, newStatus: String) {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(updatingOrderId = orderId, error = null, statusMessage = null)
            try {
                val resp = apiService.updateOrderStatus(
                    token = "Bearer $token",
                    request = UpdateOrderStatusRequest(order_id = orderId, status = newStatus)
                )
                if (resp.isSuccessful) {
                    _uiState.value = _uiState.value.copy(
                        updatingOrderId = null,
                        statusMessage = "$orderId → $newStatus",
                        orders = _uiState.value.orders.map {
                            if (it.order_id == orderId) it.copy(status = newStatus) else it
                        }
                    )
                } else {
                    _uiState.value = _uiState.value.copy(
                        updatingOrderId = null,
                        error = parseError(resp.errorBody()?.string().orEmpty(), resp.code())
                    )
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    updatingOrderId = null,
                    error = e.message ?: "Failed to update order."
                )
            }
        }
    }

    fun loadPendingApprovals() {
        val token = tokenManager.getAccessToken()
        if (token.isNullOrBlank()) {
            _uiState.value = _uiState.value.copy(error = "Please sign in as support_admin.")
            return
        }
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(loading = true, error = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.AGENT_URL}agent/approvals")
                        .addHeader("Authorization", "Bearer $token")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            return@withContext Result.failure(
                                Exception(parseError(body, resp.code))
                            )
                        }
                        Result.success(parseApprovals(body))
                    }
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            result.fold(
                onSuccess = { list ->
                    _uiState.value = _uiState.value.copy(
                        loading = false,
                        approvals = list,
                        statusMessage = if (list.isEmpty()) "All caught up — no pending requests." else null
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(loading = false, error = e.message)
                }
            )
        }
    }

    fun decide(approvalId: String, decision: String) {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(decidingId = approvalId, error = null, statusMessage = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.AGENT_URL}agent/approvals/$approvalId/decide?decision=$decision")
                        .addHeader("Authorization", "Bearer $token")
                        .post("{}".toRequestBody())
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            return@withContext Result.failure(Exception(parseError(body, resp.code)))
                        }
                        val json = JSONObject(body)
                        Result.success(json.optString("status", decision.uppercase()))
                    }
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            result.fold(
                onSuccess = { newStatus ->
                    _uiState.value = _uiState.value.copy(
                        decidingId = null,
                        statusMessage = "$approvalId → $newStatus"
                    )
                    loadPendingApprovals()
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(decidingId = null, error = e.message)
                }
            )
        }
    }

    private fun parseApprovals(raw: String): List<PendingApproval> {
        val root = JSONObject(raw)
        val arr: JSONArray = root.optJSONArray("approvals") ?: JSONArray()
        return (0 until arr.length()).map { i ->
            val obj = arr.getJSONObject(i)
            val actions = obj.optJSONArray("pending_actions") ?: JSONArray()
            val first = actions.optJSONObject(0)
            val actionName = first?.optString("name", "support_action") ?: "support_action"
            val args = first?.optJSONObject("args")?.toString() ?: ""
            PendingApproval(
                approvalId = obj.optString("approval_id"),
                threadId = obj.optString("thread_id"),
                userId = obj.optString("user_id"),
                createdAt = obj.optString("created_at"),
                summary = "$actionName ${args.take(120)}",
                rawActions = actions.toString(2)
            )
        }
    }

    private fun parseError(body: String, code: Int): String {
        val detail = try {
            val json = JSONObject(body)
            if (json.isNull("detail")) null else json.optString("detail").ifBlank { null }
        } catch (_: Exception) {
            null
        }
        return when (code) {
            401 -> "Session expired (401). Please log out and sign in again."
            403 -> detail ?: "Access denied (403). This account needs the 'support_admin' role."
            404 -> detail ?: "Approval request not found (404)."
            409 -> detail ?: "Customer session expired. Ask the customer to retry in chat."
            429 -> "Too many requests (429). Please wait a moment and retry."
            in 500..599 -> "Admin service temporarily unavailable ($code)."
            else -> detail ?: "Request failed ($code)."
        }
    }
}
