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

data class TableBookingItem(
    val booking_id: String,
    val restaurant_id: String = "",
    val restaurant_name: String = "",
    val guest_name: String = "",
    val booking_date: String = "",
    val time_slot: String = "",
    val party_size: Int = 2,
    val status: String = "CONFIRMED"
)

data class MyBookingsResponse(
    val count: Int = 0,
    val bookings: List<TableBookingItem> = emptyList()
)
