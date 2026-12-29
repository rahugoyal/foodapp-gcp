package com.example.foodapp_android.ui.screens.profile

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
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class PreferencesUiState(
    val loading: Boolean = false,
    val saving: Boolean = false,
    val dietaryType: String = "veg",
    val allergens: String = "",
    val favoriteCuisines: String = "",
    val spiceLevel: String = "medium",
    val budgetInr: String = "300",
    val message: String? = null,
    val error: String? = null
)

@HiltViewModel
class PreferencesViewModel @Inject constructor(
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(PreferencesUiState())
    val uiState: StateFlow<PreferencesUiState> = _uiState.asStateFlow()

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    init {
        load()
    }

    fun updateDietary(value: String) { _uiState.value = _uiState.value.copy(dietaryType = value) }
    fun updateSpice(value: String) { _uiState.value = _uiState.value.copy(spiceLevel = value) }
    fun updateAllergens(value: String) { _uiState.value = _uiState.value.copy(allergens = value) }
    fun updateCuisines(value: String) { _uiState.value = _uiState.value.copy(favoriteCuisines = value) }
    fun updateBudget(value: String) { _uiState.value = _uiState.value.copy(budgetInr = value.filter { it.isDigit() }) }

    fun load() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(loading = true, error = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/preferences")
                        .addHeader("Authorization", "Bearer $token")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) return@withContext Result.failure(Exception("HTTP ${resp.code}"))
                        Result.success(JSONObject(body))
                    }
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            result.fold(
                onSuccess = { json ->
                    _uiState.value = _uiState.value.copy(
                        loading = false,
                        dietaryType = json.optCleanString("dietary_type").ifBlank { "veg" },
                        allergens = json.optCleanString("allergens"),
                        favoriteCuisines = json.optCleanString("favorite_cuisines"),
                        spiceLevel = json.optCleanString("spice_level").ifBlank { "medium" },
                        budgetInr = json.optCleanString("budget_inr").ifBlank { "300" }
                    )
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(loading = false, error = e.message)
                }
            )
        }
    }

    private fun JSONObject.optCleanString(key: String): String =
        if (isNull(key)) "" else optString(key, "").let { if (it == "null") "" else it.trim() }

    fun save() {
        val token = tokenManager.getAccessToken() ?: return
        val s = _uiState.value
        viewModelScope.launch {
            _uiState.value = s.copy(saving = true, error = null, message = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val payload = JSONObject()
                        .put("dietary_type", s.dietaryType)
                        .put("allergens", s.allergens.trim())
                        .put("favorite_cuisines", s.favoriteCuisines.trim())
                        .put("spice_level", s.spiceLevel)
                        .put("budget_inr", s.budgetInr.trim())
                        .put("consent_given", true)
                        .toString()
                        .toRequestBody("application/json".toMediaType())
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/preferences")
                        .addHeader("Authorization", "Bearer $token")
                        .put(payload)
                        .build()
                    client.newCall(req).execute().use { resp ->
                        if (!resp.isSuccessful) Result.failure(Exception("HTTP ${resp.code}"))
                        else Result.success(Unit)
                    }
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            result.fold(
                onSuccess = {
                    _uiState.value = _uiState.value.copy(saving = false, message = "Preferences saved!")
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(saving = false, error = e.message)
                }
            )
        }
    }

    fun clearPreferences() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(saving = true, error = null, message = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/preferences")
                        .addHeader("Authorization", "Bearer $token")
                        .delete()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        if (!resp.isSuccessful) Result.failure(Exception("HTTP ${resp.code}"))
                        else Result.success(Unit)
                    }
                } catch (e: Exception) {
                    Result.failure(e)
                }
            }
            result.fold(
                onSuccess = {
                    _uiState.value = PreferencesUiState(message = "Preferences deleted.")
                },
                onFailure = { e ->
                    _uiState.value = _uiState.value.copy(saving = false, error = e.message)
                }
            )
        }
    }
}
