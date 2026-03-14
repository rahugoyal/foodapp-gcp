package com.foodieapp.ui.tracking

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.DeliveryTrackingRecord
import com.foodieapp.data.model.OrderResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class TrackingViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _order = MutableStateFlow<Resource<OrderResponse>?>(null)
    val order: StateFlow<Resource<OrderResponse>?> = _order

    private val _tracking = MutableStateFlow<Resource<List<DeliveryTrackingRecord>>?>(null)
    val tracking: StateFlow<Resource<List<DeliveryTrackingRecord>>?> = _tracking

    private var isPolling = false

    fun startTracking(orderId: Int) {
        loadOrder(orderId)
        loadTracking(orderId)
        startPolling(orderId)
    }

    private fun loadOrder(orderId: Int) {
        viewModelScope.launch {
            _order.value = Resource.Loading
            _order.value = repository.getOrder(orderId)
        }
    }

    private fun loadTracking(orderId: Int) {
        viewModelScope.launch {
            _tracking.value = repository.getDeliveryTracking(orderId)
        }
    }

    private fun startPolling(orderId: Int) {
        if (isPolling) return
        isPolling = true
        viewModelScope.launch {
            while (isPolling) {
                delay(5000)
                val orderResult = repository.getOrder(orderId)
                _order.value = orderResult
                _tracking.value = repository.getDeliveryTracking(orderId)

                if (orderResult is Resource.Success) {
                    val status = orderResult.data.status
                    if (status == "delivered" || status == "cancelled") {
                        isPolling = false
                    }
                }
            }
        }
    }

    fun stopTracking() {
        isPolling = false
    }

    override fun onCleared() {
        super.onCleared()
        stopTracking()
    }
}
