package com.example.foodapp_android.data.model

data class CreatePaymentOrderRequest(
    val order_id: String,
    val user_id: String,
    val amount: Double
)

data class CreatePaymentOrderResponse(
    val payment_id: String,
    val order_id: String,
    val mock_order_id: String,
    val amount: Double,
    val status: String,
    val message: String
)

data class ProcessPaymentRequest(
    val payment_id: String,
    val card_number: String,
    val expiry: String,
    val cvv: String
)

data class ProcessPaymentResponse(
    val payment_id: String,
    val order_id: String,
    val transaction_id: String,
    val amount: Double,
    val card_last4: String,
    val status: String,
    val message: String
)