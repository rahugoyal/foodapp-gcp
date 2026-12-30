package com.example.foodapp_android.ui.screens.delivery

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.data.model.UpdateOrderStatusRequest
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class DeliveryUiState(
    val isLoading: Boolean = false,
    val orders: List<Order> = emptyList(),
    val selectedOrder: Order? = null,
    val updateSuccess: Boolean = false,
    val errorMessage: String? = null,
    val successMessage: String? = null
)

@HiltViewModel
class DeliveryViewModel @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) : ViewModel() {

    private val _uiState = MutableStateFlow(DeliveryUiState())
    val uiState: StateFlow<DeliveryUiState> = _uiState

    private fun getAuthHeader() = "Bearer ${tokenManager.getAccessToken()}"
    private fun getUserId() = tokenManager.getUserId() ?: ""

    init {
        loadAllOrders()
    }

    fun loadAllOrders() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            try {
                val response = apiService.getAllOrders(getAuthHeader())
                if (response.isSuccessful) {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        orders = response.body()?.orders ?: emptyList()
                    )
                } else {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        errorMessage = formatHttpError(response.code(), "load orders")
                    )
                }
            } catch (_: java.io.IOException) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = "Network error — check your internet connection and try again."
                )
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = e.message ?: "Failed to load orders."
                )
            }
        }
    }

    fun updateOrderStatus(orderId: String, newStatus: String) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            try {
                val response = apiService.updateOrderStatus(
                    token = getAuthHeader(),
                    request = UpdateOrderStatusRequest(
                        order_id = orderId,
                        status = newStatus
                    )
                )
                if (response.isSuccessful) {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        successMessage = "Status updated to $newStatus!",
                        // update local list too
                        orders = _uiState.value.orders.map {
                            if (it.order_id == orderId) it.copy(status = newStatus) else it
                        }
                    )
                } else {
                    _uiState.value = _uiState.value.copy(
                        isLoading = false,
                        errorMessage = formatHttpError(response.code(), "update order status")
                    )
                }
            } catch (_: java.io.IOException) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = "Network error — check your internet connection and try again."
                )
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = e.message ?: "Failed to update status."
                )
            }
        }
    }

    private fun formatHttpError(code: Int, action: String): String = when (code) {
        401 -> "Session expired (401). Please log out and sign in again."
        403 -> "Access denied (403). Your account needs the 'delivery_partner' or 'support_admin' role to $action."
        404 -> "Order not found (404)."
        429 -> "Too many requests (429). Please wait a moment and retry."
        in 500..599 -> "Delivery service unavailable ($code). Please try again shortly."
        else -> "Failed to $action (HTTP $code)."
    }

    fun clearMessages() {
        _uiState.value = _uiState.value.copy(
            errorMessage = null,
            successMessage = null
        )
    }
}