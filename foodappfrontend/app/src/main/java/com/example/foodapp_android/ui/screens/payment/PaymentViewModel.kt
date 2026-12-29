// ui/screens/payment/PaymentViewModel.kt
package com.example.foodapp_android.ui.screens.payment

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.repository.PaymentRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class PaymentUiState(
    val isLoading: Boolean = false,
    val paymentId: String? = null,
    val paymentSuccess: Boolean = false,
    val paymentFailed: Boolean = false,
    val errorMessage: String? = null,
    val currentStep: PaymentStep = PaymentStep.CONFIRM
)

enum class PaymentStep {
    CONFIRM,      // Show order summary, confirm button
    PROCESSING,   // Creating + verifying payment
    SUCCESS,      // Payment done!
    FAILED        // Payment failed
}

@HiltViewModel
class PaymentViewModel @Inject constructor(
    private val paymentRepository: PaymentRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(PaymentUiState())
    val uiState: StateFlow<PaymentUiState> = _uiState

    fun processPayment(orderId: String, amount: Double) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isLoading = true,
                currentStep = PaymentStep.PROCESSING
            )

            // Step 1: Create payment order
            val createResult = paymentRepository.createPaymentOrder(orderId, amount)

            if (createResult.isFailure) {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    currentStep = PaymentStep.FAILED,
                    errorMessage = createResult.exceptionOrNull()?.message
                )
                return@launch
            }

            val paymentId = createResult.getOrNull()?.payment_id ?: ""

            // Step 2: Process payment with mock card
            val processResult = paymentRepository.processPayment(
                paymentId = paymentId,
                cardNumber = "4111111111111111",  // guaranteed success card
                expiry = "12/26",
                cvv = "123"
            )

            _uiState.value = if (processResult.isSuccess) {
                _uiState.value.copy(
                    isLoading = false,
                    paymentId = paymentId,
                    paymentSuccess = true,
                    currentStep = PaymentStep.SUCCESS
                )
            } else {
                _uiState.value.copy(
                    isLoading = false,
                    currentStep = PaymentStep.FAILED,
                    errorMessage = processResult.exceptionOrNull()?.message
                )
            }
        }
    }

    fun retry() {
        _uiState.value = PaymentUiState()
    }
}