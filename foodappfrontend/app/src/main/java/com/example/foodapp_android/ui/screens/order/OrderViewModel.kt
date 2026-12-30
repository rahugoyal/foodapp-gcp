package com.example.foodapp_android.ui.screens.order

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.data.model.TableBookingItem
import com.example.foodapp_android.data.repository.OrderRepository
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import javax.inject.Inject

data class OrderUiState(
    val isLoading: Boolean = false,
    val orders: List<Order> = emptyList(),
    val bookings: List<TableBookingItem> = emptyList(),
    val errorMessage: String? = null
)

data class TrackingUiState(
    val orderId      : String = "",
    val status       : String = "",
    val totalAmount  : Double = 0.0,
    val message      : String = "",
    val updates      : List<String> = emptyList(),
    val isConnected  : Boolean = false,
    val isLoading    : Boolean = false,
    val errorMessage : String? = null
)

@HiltViewModel
class OrderViewModel @Inject constructor(
    private val orderRepository: OrderRepository,
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _orderUiState = MutableStateFlow(OrderUiState())
    val orderUiState: StateFlow<OrderUiState> = _orderUiState

    private val _trackingUiState = MutableStateFlow(TrackingUiState())
    val trackingUiState: StateFlow<TrackingUiState> = _trackingUiState

    private var webSocket: WebSocket? = null
    private val okHttpClient = OkHttpClient()

    init {
        loadOrders()
        loadBookings()
    }

    fun loadBookings() {
        val token = tokenManager.getAccessToken() ?: return
        viewModelScope.launch {
            try {
                val resp = apiService.getMyBookings("Bearer $token")
                if (resp.isSuccessful) {
                    _orderUiState.value = _orderUiState.value.copy(
                        bookings = resp.body()?.bookings ?: emptyList()
                    )
                }
            } catch (_: Exception) {
                // Keep orders visible even if bookings fetch fails
            }
        }
    }

    fun loadOrders() {
        viewModelScope.launch {
            _orderUiState.value = _orderUiState.value.copy(isLoading = true)
            val result = orderRepository.getUserOrders()
            _orderUiState.value = if (result.isSuccess) {
                _orderUiState.value.copy(
                    isLoading = false,
                    orders = result.getOrNull() ?: emptyList()
                )
            } else {
                _orderUiState.value.copy(
                    isLoading = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun connectWebSocket(orderId: String) {
        val userId = tokenManager.getUserId() ?: return

        // Reset tracking state
        _trackingUiState.value = TrackingUiState(
            orderId = orderId,
            isLoading = true
        )

        // Fetch current order status first
        viewModelScope.launch {
            val result = orderRepository.getOrder(orderId)
            val order = result.getOrNull()
            if (result.isSuccess && order != null) {
                _trackingUiState.value = _trackingUiState.value.copy(
                    status = order.status,
                    totalAmount = order.total_amount,
                    isLoading = false
                )
            } else {
                _trackingUiState.value = _trackingUiState.value.copy(isLoading = false)
            }
        }

        // Connect WebSocket
        val request = Request.Builder()
            .url("${Constants.WS_URL}$userId")
            .build()

        webSocket = okHttpClient.newWebSocket(
            request,
            object : WebSocketListener() {

                override fun onOpen(webSocket: WebSocket, response: okhttp3.Response) {
                    _trackingUiState.value = _trackingUiState.value.copy(
                        isConnected = true,
                        message = "Connected! Waiting for updates..."
                    )
                }

                override fun onMessage(webSocket: WebSocket, text: String) {
                    try {
                        val json = JSONObject(text)
                        val type    = json.optString("type")
                        val status  = json.optString("status")
                        val message = json.optString("message")
                        val wsOrderId = json.optString("order_id")

                        // Accept updates for this order or general connection messages
                        if (type == "connected" || wsOrderId == orderId || wsOrderId.isBlank()) {
                            val currentUpdates = _trackingUiState.value.updates.toMutableList()
                            if (message.isNotBlank() && type != "pong") {
                                currentUpdates.add(0, message)
                            }

                            _trackingUiState.value = _trackingUiState.value.copy(
                                status  = if (status.isNotBlank()) status else _trackingUiState.value.status,
                                message = if (message.isNotBlank()) message else _trackingUiState.value.message,
                                updates = currentUpdates,
                                isConnected = true
                            )
                        }
                    } catch (e: Exception) {
                        // ignore parse errors
                    }
                }

                override fun onFailure(
                    webSocket: WebSocket,
                    t: Throwable,
                    response: okhttp3.Response?
                ) {
                    _trackingUiState.value = _trackingUiState.value.copy(
                        isConnected = false,
                        message = "Connection lost. Retrying..."
                    )
                }

                override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                    _trackingUiState.value = _trackingUiState.value.copy(
                        isConnected = false
                    )
                }
            }
        )
    }

    fun disconnectWebSocket() {
        webSocket?.close(1000, "User left tracking screen")
        webSocket = null
    }

    override fun onCleared() {
        super.onCleared()
        disconnectWebSocket()
    }
}