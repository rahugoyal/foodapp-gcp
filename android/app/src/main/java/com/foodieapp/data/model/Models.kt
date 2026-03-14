package com.foodieapp.data.model

import com.google.gson.annotations.SerializedName

// ─── Auth Models ───────────────────────────────────────────────
data class RegisterRequest(
    val name: String,
    val email: String,
    val password: String,
    val phone: String,
    val role: String = "customer"
)

data class LoginRequest(
    val email: String,
    val password: String
)

data class TokenResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("token_type") val tokenType: String,
    @SerializedName("user_id") val userId: Int,
    val role: String,
    val name: String
)

data class UserResponse(
    val id: Int,
    val name: String,
    val email: String,
    val phone: String,
    val role: String,
    @SerializedName("created_at") val createdAt: String
)

// ─── Food Models ───────────────────────────────────────────────
data class Category(
    val id: Int,
    val name: String,
    val description: String?,
    @SerializedName("image_url") val imageUrl: String?
)

data class FoodItem(
    val id: Int,
    val name: String,
    val description: String?,
    val price: Double,
    @SerializedName("image_url") val imageUrl: String?,
    @SerializedName("category_id") val categoryId: Int,
    @SerializedName("category_name") val categoryName: String?,
    @SerializedName("is_available") val isAvailable: Boolean = true,
    @SerializedName("is_veg") val isVeg: Boolean = false,
    val rating: Double = 0.0
)

// ─── Cart Models ───────────────────────────────────────────────
data class CartItemRequest(
    @SerializedName("food_item_id") val foodItemId: Int,
    val quantity: Int
)

data class CartItemResponse(
    val id: Int,
    @SerializedName("food_item_id") val foodItemId: Int,
    @SerializedName("food_item_name") val foodItemName: String,
    @SerializedName("food_item_price") val foodItemPrice: Double,
    @SerializedName("food_item_image_url") val foodItemImageUrl: String?,
    val quantity: Int,
    val subtotal: Double
)

data class CartResponse(
    val items: List<CartItemResponse>,
    val total: Double
)

// ─── Order Models ──────────────────────────────────────────────
data class PlaceOrderRequest(
    @SerializedName("delivery_address") val deliveryAddress: String,
    @SerializedName("delivery_lat") val deliveryLat: Double? = null,
    @SerializedName("delivery_lng") val deliveryLng: Double? = null,
    @SerializedName("payment_method") val paymentMethod: String = "card"
)

data class OrderItemResponse(
    @SerializedName("food_item_id") val foodItemId: Int,
    @SerializedName("food_item_name") val foodItemName: String,
    val quantity: Int,
    val price: Double,
    val subtotal: Double
)

data class OrderResponse(
    val id: Int,
    @SerializedName("user_id") val userId: Int,
    val status: String,
    @SerializedName("total_amount") val totalAmount: Double,
    @SerializedName("delivery_address") val deliveryAddress: String,
    @SerializedName("delivery_lat") val deliveryLat: Double?,
    @SerializedName("delivery_lng") val deliveryLng: Double?,
    @SerializedName("payment_method") val paymentMethod: String,
    @SerializedName("payment_status") val paymentStatus: String,
    val items: List<OrderItemResponse> = emptyList(),
    @SerializedName("delivery_partner_id") val deliveryPartnerId: Int?,
    @SerializedName("delivery_partner_name") val deliveryPartnerName: String?,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String
)

// ─── Payment Models ────────────────────────────────────────────
data class PaymentInitRequest(
    @SerializedName("order_id") val orderId: Int,
    @SerializedName("payment_method") val paymentMethod: String = "card"
)

data class PaymentInitResponse(
    @SerializedName("payment_id") val paymentId: Int,
    @SerializedName("order_id") val orderId: Int,
    val amount: Double,
    @SerializedName("payment_method") val paymentMethod: String,
    val status: String,
    @SerializedName("transaction_id") val transactionId: String?,
    @SerializedName("gateway_url") val gatewayUrl: String?
)

data class PaymentConfirmRequest(
    @SerializedName("payment_id") val paymentId: Int,
    @SerializedName("transaction_id") val transactionId: String
)

data class PaymentResponse(
    val id: Int,
    @SerializedName("order_id") val orderId: Int,
    val amount: Double,
    @SerializedName("payment_method") val paymentMethod: String,
    val status: String,
    @SerializedName("transaction_id") val transactionId: String?,
    @SerializedName("created_at") val createdAt: String
)

// ─── Delivery Models ───────────────────────────────────────────
data class DeliveryPartnerResponse(
    val id: Int,
    @SerializedName("user_id") val userId: Int,
    val name: String,
    val phone: String,
    val status: String,
    @SerializedName("current_lat") val currentLat: Double?,
    @SerializedName("current_lng") val currentLng: Double?,
    val rating: Double = 0.0,
    @SerializedName("total_deliveries") val totalDeliveries: Int = 0
)

data class DeliveryLocationUpdate(
    val lat: Double,
    val lng: Double
)

data class DeliveryTrackingRecord(
    val status: String,
    val lat: Double?,
    val lng: Double?,
    val timestamp: String
)

// ─── WebSocket Models ──────────────────────────────────────────
data class WSMessage(
    val event: String,
    val data: Map<String, Any>? = null,
    @SerializedName("order_id") val orderId: Int? = null,
    val message: String? = null
)
