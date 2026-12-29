package com.example.foodapp_android.ui.screens.restaurant

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.utils.Constants
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class RestaurantItem(
    val restaurantId: String,
    val name: String,
    val cuisine: String,
    val description: String,
    val rating: Double,
    val deliveryTime: Int,
    val isVegOnly: Boolean,
    val address: String,
    val imageUrl: String
)

data class RestaurantsUiState(
    val loading: Boolean = false,
    val restaurants: List<RestaurantItem> = emptyList(),
    val error: String? = null
)

@HiltViewModel
class RestaurantsViewModel @Inject constructor() : ViewModel() {

    private val _uiState = MutableStateFlow(RestaurantsUiState())
    val uiState: StateFlow<RestaurantsUiState> = _uiState.asStateFlow()

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    init {
        loadRestaurants()
    }

    fun loadRestaurants(query: String = "", vegOnly: Boolean = false, minRating: Double = 0.0) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(loading = true, error = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val params = mutableListOf<String>()
                    if (query.isNotBlank()) params.add("q=${java.net.URLEncoder.encode(query.trim(), "UTF-8")}")
                    if (vegOnly) params.add("veg_only=true")
                    if (minRating > 0) params.add("min_rating=$minRating")
                    val qs = if (params.isEmpty()) "" else "?${params.joinToString("&")}"
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/menu/restaurants$qs")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            return@withContext Result.failure(Exception("Could not load restaurants (${resp.code})."))
                        }
                        Result.success(parseRestaurants(body))
                    }
                } catch (e: Exception) {
                    Result.failure(Exception("Network error — please check your connection."))
                }
            }
            result.fold(
                onSuccess = { list -> _uiState.value = RestaurantsUiState(loading = false, restaurants = list) },
                onFailure = { e -> _uiState.value = RestaurantsUiState(loading = false, error = e.message) }
            )
        }
    }

    private fun parseRestaurants(raw: String): List<RestaurantItem> {
        val arr: JSONArray = JSONObject(raw).optJSONArray("restaurants") ?: JSONArray()
        return (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            RestaurantItem(
                restaurantId = o.optString("restaurant_id"),
                name = o.optString("name"),
                cuisine = o.optString("cuisine"),
                description = if (o.isNull("description")) "" else o.optString("description"),
                rating = o.optDouble("rating", 4.0),
                deliveryTime = o.optInt("delivery_time", 30),
                isVegOnly = o.optBoolean("is_veg_only", false),
                address = if (o.isNull("address")) "" else o.optString("address"),
                imageUrl = if (o.isNull("image_url")) "" else o.optString("image_url")
            )
        }
    }
}
