package com.foodieapp.ui.delivery

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.DeliveryPartnerResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class DeliveryViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _profile = MutableStateFlow<Resource<DeliveryPartnerResponse>?>(null)
    val profile: StateFlow<Resource<DeliveryPartnerResponse>?> = _profile

    private val _statusUpdate = MutableStateFlow<Resource<Map<String, Any>>?>(null)
    val statusUpdate: StateFlow<Resource<Map<String, Any>>?> = _statusUpdate

    init {
        loadProfile()
    }

    fun loadProfile() {
        viewModelScope.launch {
            _profile.value = Resource.Loading
            val result = repository.getDeliveryProfile()
            if (result is Resource.Error) {
                // Try to register first
                val registerResult = repository.registerAsDeliveryPartner()
                _profile.value = registerResult
            } else {
                _profile.value = result
            }
        }
    }

    fun updateStatus(status: String) {
        viewModelScope.launch {
            _statusUpdate.value = Resource.Loading
            _statusUpdate.value = repository.updateDeliveryStatus(status)
            loadProfile()
        }
    }

    fun updateLocation(lat: Double, lng: Double) {
        viewModelScope.launch {
            repository.updateDeliveryLocation(lat, lng)
            loadProfile()
        }
    }
}
