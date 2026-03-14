package com.foodieapp.ui.payment

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.PaymentInitResponse
import com.foodieapp.data.model.PaymentResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import java.util.UUID
import javax.inject.Inject

@HiltViewModel
class PaymentViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _paymentInit = MutableStateFlow<Resource<PaymentInitResponse>?>(null)
    val paymentInit: StateFlow<Resource<PaymentInitResponse>?> = _paymentInit

    private val _paymentConfirm = MutableStateFlow<Resource<PaymentResponse>?>(null)
    val paymentConfirm: StateFlow<Resource<PaymentResponse>?> = _paymentConfirm

    fun initiatePayment(orderId: Int, paymentMethod: String = "card") {
        viewModelScope.launch {
            _paymentInit.value = Resource.Loading
            _paymentInit.value = repository.initiatePayment(orderId, paymentMethod)
        }
    }

    fun confirmPayment(paymentId: Int) {
        viewModelScope.launch {
            _paymentConfirm.value = Resource.Loading
            val transactionId = "TXN-${UUID.randomUUID().toString().take(12).uppercase()}"
            _paymentConfirm.value = repository.confirmPayment(paymentId, transactionId)
        }
    }
}
