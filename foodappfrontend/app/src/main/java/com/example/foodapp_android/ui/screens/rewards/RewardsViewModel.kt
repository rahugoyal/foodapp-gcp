package com.example.foodapp_android.ui.screens.rewards

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class RewardTx(val txId: String, val pointsDelta: Int, val reason: String, val createdAt: String)

data class RewardsUiState(
    val loading: Boolean = false,
    val redeeming: Boolean = false,
    val pointsBalance: Int = 0,
    val lifetimePoints: Int = 0,
    val tier: String = "BRONZE",
    val nextTierTarget: Int = 500,
    val transactions: List<RewardTx> = emptyList(),
    val message: String? = null,
    val error: String? = null
)

@HiltViewModel
class RewardsViewModel @Inject constructor(
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(RewardsUiState())
    val uiState: StateFlow<RewardsUiState> = _uiState.asStateFlow()

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    init { load() }

    fun load() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(loading = true, error = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/rewards")
                        .addHeader("Authorization", "Bearer $token")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) return@withContext Result.failure(Exception("Could not load rewards (${resp.code})."))
                        Result.success(JSONObject(body))
                    }
                } catch (_: Exception) {
                    Result.failure(Exception("Network error loading rewards."))
                }
            }
            result.fold(
                onSuccess = { json ->
                    val arr = json.optJSONArray("transactions") ?: JSONArray()
                    val txs = (0 until arr.length()).map { i ->
                        val o = arr.getJSONObject(i)
                        RewardTx(
                            txId = o.optString("tx_id"),
                            pointsDelta = o.optInt("points_delta", 0),
                            reason = o.optString("reason"),
                            createdAt = o.optString("created_at")
                        )
                    }
                    _uiState.value = _uiState.value.copy(
                        loading = false,
                        pointsBalance = json.optInt("points_balance", 0),
                        lifetimePoints = json.optInt("lifetime_points", 0),
                        tier = json.optString("tier", "BRONZE"),
                        nextTierTarget = json.optInt("next_tier_target", 500),
                        transactions = txs
                    )
                },
                onFailure = { e -> _uiState.value = _uiState.value.copy(loading = false, error = e.message) }
            )
        }
    }

    fun redeem(points: Int = 50) {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(redeeming = true, error = null, message = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val body = JSONObject().put("points", points).toString()
                        .toRequestBody("application/json".toMediaType())
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/rewards/redeem")
                        .addHeader("Authorization", "Bearer $token")
                        .post(body)
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val text = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            val detail = try { JSONObject(text).let { if (it.isNull("detail")) "" else it.optString("detail") } } catch (_: Exception) { "" }
                            return@withContext Result.failure(Exception(detail.ifBlank { "Redeem failed (${resp.code})." }))
                        }
                        Result.success(JSONObject(text).optString("message", "Coupon unlocked!"))
                    }
                } catch (_: Exception) {
                    Result.failure(Exception("Network error redeeming points."))
                }
            }
            result.fold(
                onSuccess = { msg ->
                    _uiState.value = _uiState.value.copy(redeeming = false, message = msg)
                    load()
                },
                onFailure = { e -> _uiState.value = _uiState.value.copy(redeeming = false, error = e.message) }
            )
        }
    }
}
