package com.foodieapp.ui.orders

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.OrderResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class OrdersViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _orders = MutableStateFlow<Resource<List<OrderResponse>>>(Resource.Loading)
    val orders: StateFlow<Resource<List<OrderResponse>>> = _orders

    private val _orderDetail = MutableStateFlow<Resource<OrderResponse>?>(null)
    val orderDetail: StateFlow<Resource<OrderResponse>?> = _orderDetail

    init {
        loadOrders()
    }

    fun loadOrders() {
        viewModelScope.launch {
            _orders.value = Resource.Loading
            _orders.value = repository.getOrders()
        }
    }

    fun loadOrderDetail(orderId: Int) {
        viewModelScope.launch {
            _orderDetail.value = Resource.Loading
            _orderDetail.value = repository.getOrder(orderId)
        }
    }
}
