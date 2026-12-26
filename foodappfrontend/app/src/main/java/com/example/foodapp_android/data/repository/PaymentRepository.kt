package com.example.foodapp_android.data.repository

import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.CreatePaymentOrderRequest
import com.example.foodapp_android.data.model.CreatePaymentOrderResponse
import com.example.foodapp_android.data.model.ProcessPaymentRequest
import com.example.foodapp_android.data.model.ProcessPaymentResponse
import com.example.foodapp_android.utils.TokenManager
import javax.inject.Inject

class PaymentRepository @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) {
    private fun getAuthHeader() = "Bearer ${tokenManager.getAccessToken()}"
    private fun getUserId() = tokenManager.getUserId() ?: ""

    suspend fun createPaymentOrder(
        orderId: String,
        amount: Double
    ): Result<CreatePaymentOrderResponse> {
        return try {
            val response = apiService.createPaymentOrder(
                getAuthHeader(),
                CreatePaymentOrderRequest(
                    order_id = orderId,
                    user_id = getUserId(),
                    amount = amount
                )
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Payment creation failed: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun processPayment(
        paymentId: String,
        cardNumber: String,
        expiry: String,
        cvv: String
    ): Result<ProcessPaymentResponse> {
        return try {
            val response = apiService.processPayment(
                getAuthHeader(),
                ProcessPaymentRequest(paymentId, cardNumber, expiry, cvv)
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Payment failed: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}