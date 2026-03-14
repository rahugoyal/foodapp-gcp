package com.foodieapp.ui.cart

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.CartResponse
import com.foodieapp.data.model.OrderResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class CartViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _cart = MutableStateFlow<Resource<CartResponse>>(Resource.Loading)
    val cart: StateFlow<Resource<CartResponse>> = _cart

    private val _orderState = MutableStateFlow<Resource<OrderResponse>?>(null)
    val orderState: StateFlow<Resource<OrderResponse>?> = _orderState

    init {
        loadCart()
    }

    fun loadCart() {
        viewModelScope.launch {
            _cart.value = Resource.Loading
            _cart.value = repository.getCart()
        }
    }

    fun removeFromCart(itemId: Int) {
        viewModelScope.launch {
            repository.removeFromCart(itemId)
            loadCart()
        }
    }

    fun updateQuantity(itemId: Int, foodItemId: Int, quantity: Int) {
        viewModelScope.launch {
            if (quantity <= 0) {
                repository.removeFromCart(itemId)
            } else {
                repository.updateCartItem(itemId, foodItemId, quantity)
            }
            loadCart()
        }
    }

    fun placeOrder(address: String, paymentMethod: String) {
        viewModelScope.launch {
            _orderState.value = Resource.Loading
            _orderState.value = repository.placeOrder(address, paymentMethod)
        }
    }
}
