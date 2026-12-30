// ui/screens/cart/CartViewModel.kt
package com.example.foodapp_android.ui.screens.cart

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.model.Cart
import com.example.foodapp_android.data.repository.CartRepository
import com.example.foodapp_android.data.repository.OrderRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class CartUiState(
    val isLoading: Boolean = false,
    val cart: Cart? = null,
    val errorMessage: String? = null,
    val isPlacingOrder: Boolean = false,
    val orderId: String? = null,
    val totalAmount: Double = 0.0
)

@HiltViewModel
class CartViewModel @Inject constructor(
    private val cartRepository: CartRepository,
    private val orderRepository: OrderRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(CartUiState())
    val uiState: StateFlow<CartUiState> = _uiState

    init {
        loadCart()
    }

    fun loadCart() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            val result = cartRepository.getCart()
            _uiState.value = if (result.isSuccess) {
                val cart = result.getOrNull()
                _uiState.value.copy(
                    isLoading = false,
                    cart = cart,
                    totalAmount = cart?.totalAmount ?: 0.0  // ← use helper!
                )
            } else {
                _uiState.value.copy(
                    isLoading = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun updateQuantity(itemId: String, quantity: Int) {
        viewModelScope.launch {
            if (quantity <= 0) {
                removeItem(itemId)
                return@launch
            }
            val result = cartRepository.updateCartItem(itemId, quantity)
            if (result.isSuccess) {
                val cart = result.getOrNull()
                _uiState.value = _uiState.value.copy(
                    cart = cart,
                    totalAmount = cart?.totalAmount ?: 0.0
                )
            }
        }
    }

    fun removeItem(itemId: String) {
        viewModelScope.launch {
            val result = cartRepository.removeFromCart(itemId)
            if (result.isSuccess) {
                val cart = result.getOrNull()
                _uiState.value = _uiState.value.copy(
                    cart = cart,
                    totalAmount = cart?.totalAmount ?: 0.0
                )
            }
        }
    }

    fun placeOrder() {
        viewModelScope.launch {
            val cart = _uiState.value.cart ?: return@launch
            if (cart.itemsList.isEmpty()) return@launch

            _uiState.value = _uiState.value.copy(isPlacingOrder = true)

            // Order service gets cart from Redis directly!
            // Just send user_id and delivery_address
            val result = orderRepository.placeOrder("Default Address")

            val order = result.getOrNull()
            if (result.isSuccess && order != null) {
                _uiState.value = _uiState.value.copy(
                    isPlacingOrder = false,
                    cart = null,
                    orderId = order.order_id,
                    totalAmount = order.total_amount
                )
            } else {
                _uiState.value = _uiState.value.copy(
                    isPlacingOrder = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(errorMessage = null)
    }
}