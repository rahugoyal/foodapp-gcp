package com.example.foodapp_android.data.model

data class PlaceOrderRequest(
    val user_id: String,
    val delivery_address: String = "Default Address"
)

data class OrderResponse(
    val message: String,
    val order_id: String,
    val items: List<Any>,
    val total_amount: Double,
    val status: String
)

data class Order(
    val order_id: String,
    val total_amount: Double = 0.0,
    val status: String = "",
    val created_at: String = "",
    // these only come from GET /orders/{order_id}, not from user orders list
    val user_id: String? = null,
    val items: List<Any>? = null,
    val delivery_address: String? = null
)

data class UserOrdersResponse(
    val user_id: String,
    val total: Int,
    val orders: List<Order>
)

data class UpdateOrderStatusRequest(
    val order_id: String,
    val status: String
)
