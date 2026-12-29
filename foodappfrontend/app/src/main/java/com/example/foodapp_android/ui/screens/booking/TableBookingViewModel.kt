package com.example.foodapp_android.ui.screens.booking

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
import java.time.LocalDate
import java.util.concurrent.TimeUnit
import javax.inject.Inject

data class TableSlot(val timeSlot: String, val available: Boolean)

data class BookingRecord(
    val bookingId: String,
    val restaurantName: String,
    val bookingDate: String,
    val timeSlot: String,
    val partySize: Int,
    val status: String
)

data class TableBookingUiState(
    val loading: Boolean = false,
    val booking: Boolean = false,
    val restaurantId: String = "RST-001",
    val bookingDate: String = LocalDate.now().toString(),
    val selectedSlot: String = "19:30",
    val partySize: Int = 2,
    val guestName: String = "",
    val slots: List<TableSlot> = emptyList(),
    val myBookings: List<BookingRecord> = emptyList(),
    val message: String? = null,
    val error: String? = null
)

@HiltViewModel
class TableBookingViewModel @Inject constructor(
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(TableBookingUiState())
    val uiState: StateFlow<TableBookingUiState> = _uiState.asStateFlow()

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    fun initRestaurant(restaurantId: String) {
        _uiState.value = _uiState.value.copy(restaurantId = restaurantId)
        loadSlots()
        loadMyBookings()
    }

    fun selectDate(date: String) {
        _uiState.value = _uiState.value.copy(bookingDate = date)
        loadSlots()
    }
    fun selectSlot(slot: String) { _uiState.value = _uiState.value.copy(selectedSlot = slot) }
    fun updatePartySize(delta: Int) {
        val next = (_uiState.value.partySize + delta).coerceIn(1, 12)
        _uiState.value = _uiState.value.copy(partySize = next)
    }
    fun updateGuestName(name: String) { _uiState.value = _uiState.value.copy(guestName = name) }

    fun loadSlots() {
        val s = _uiState.value
        viewModelScope.launch {
            _uiState.value = s.copy(loading = true, error = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/menu/bookings/slots?restaurant_id=${s.restaurantId}&date=${s.bookingDate}")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val body = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) return@withContext Result.failure(Exception("Could not load slots (${resp.code})."))
                        val arr = JSONObject(body).optJSONArray("slots") ?: JSONArray()
                        val list = (0 until arr.length()).map { i ->
                            val o = arr.getJSONObject(i)
                            TableSlot(o.optString("time_slot"), o.optBoolean("available", false))
                        }
                        Result.success(list)
                    }
                } catch (_: Exception) {
                    Result.failure(Exception("Network error loading slots."))
                }
            }
            result.fold(
                onSuccess = { list -> _uiState.value = _uiState.value.copy(loading = false, slots = list) },
                onFailure = { e -> _uiState.value = _uiState.value.copy(loading = false, error = e.message) }
            )
        }
    }

    fun loadMyBookings() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            val list = withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/menu/bookings/me")
                        .addHeader("Authorization", "Bearer $token")
                        .get()
                        .build()
                    client.newCall(req).execute().use { resp ->
                        if (!resp.isSuccessful) return@withContext emptyList()
                        val arr = JSONObject(resp.body?.string().orEmpty()).optJSONArray("bookings") ?: JSONArray()
                        (0 until arr.length()).map { i ->
                            val o = arr.getJSONObject(i)
                            BookingRecord(
                                bookingId = o.optString("booking_id"),
                                restaurantName = o.optString("restaurant_name"),
                                bookingDate = o.optString("booking_date"),
                                timeSlot = o.optString("time_slot"),
                                partySize = o.optInt("party_size", 2),
                                status = o.optString("status")
                            )
                        }
                    }
                } catch (_: Exception) {
                    emptyList()
                }
            }
            _uiState.value = _uiState.value.copy(myBookings = list)
        }
    }

    fun bookTable() {
        val token = tokenManager.getAccessToken() ?: return
        val s = _uiState.value
        viewModelScope.launch {
            _uiState.value = s.copy(booking = true, error = null, message = null)
            val result = withContext(Dispatchers.IO) {
                try {
                    val body = JSONObject()
                        .put("restaurant_id", s.restaurantId)
                        .put("booking_date", s.bookingDate)
                        .put("time_slot", s.selectedSlot)
                        .put("party_size", s.partySize)
                        .put("guest_name", s.guestName.ifBlank { "Guest" })
                        .toString()
                        .toRequestBody("application/json".toMediaType())
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/menu/bookings")
                        .addHeader("Authorization", "Bearer $token")
                        .post(body)
                        .build()
                    client.newCall(req).execute().use { resp ->
                        val text = resp.body?.string().orEmpty()
                        if (!resp.isSuccessful) {
                            val detail = try { JSONObject(text).optString("detail") } catch (_: Exception) { "" }
                            return@withContext Result.failure(Exception(detail.ifBlank { "Booking failed (${resp.code})." }))
                        }
                        Result.success(JSONObject(text).optString("message", "Table booked!"))
                    }
                } catch (_: Exception) {
                    Result.failure(Exception("Network error while booking."))
                }
            }
            result.fold(
                onSuccess = { msg ->
                    _uiState.value = _uiState.value.copy(booking = false, message = msg)
                    loadSlots()
                    loadMyBookings()
                },
                onFailure = { e -> _uiState.value = _uiState.value.copy(booking = false, error = e.message) }
            )
        }
    }

    fun cancelBooking(bookingId: String) {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            withContext(Dispatchers.IO) {
                try {
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/menu/bookings/$bookingId")
                        .addHeader("Authorization", "Bearer $token")
                        .delete()
                        .build()
                    client.newCall(req).execute().close()
                } catch (_: Exception) { }
            }
            loadSlots()
            loadMyBookings()
        }
    }
}
