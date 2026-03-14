package com.foodieapp.data.api

import com.foodieapp.data.model.*
import retrofit2.Response
import retrofit2.http.*

interface FoodieApi {

    // ─── Auth ──────────────────────────────────────────────────
    @POST("/auth/register")
    suspend fun register(@Body request: RegisterRequest): Response<TokenResponse>

    @POST("/auth/login")
    suspend fun login(@Body request: LoginRequest): Response<TokenResponse>

    @GET("/auth/me")
    suspend fun getMe(): Response<UserResponse>

    // ─── Food ──────────────────────────────────────────────────
    @GET("/food/categories")
    suspend fun getCategories(): Response<List<Category>>

    @GET("/food/items")
    suspend fun getFoodItems(
        @Query("category_id") categoryId: Int? = null,
        @Query("search") search: String? = null,
        @Query("is_veg") isVeg: Boolean? = null
    ): Response<List<FoodItem>>

    @GET("/food/items/{itemId}")
    suspend fun getFoodItem(@Path("itemId") itemId: Int): Response<FoodItem>

    // ─── Cart ──────────────────────────────────────────────────
    @GET("/cart")
    suspend fun getCart(): Response<CartResponse>

    @POST("/cart/add")
    suspend fun addToCart(@Body request: CartItemRequest): Response<CartItemResponse>

    @PUT("/cart/{itemId}")
    suspend fun updateCartItem(
        @Path("itemId") itemId: Int,
        @Body request: CartItemRequest
    ): Response<CartItemResponse>

    @DELETE("/cart/{itemId}")
    suspend fun removeFromCart(@Path("itemId") itemId: Int): Response<Unit>

    @DELETE("/cart")
    suspend fun clearCart(): Response<Unit>

    // ─── Orders ────────────────────────────────────────────────
    @POST("/orders")
    suspend fun placeOrder(@Body request: PlaceOrderRequest): Response<OrderResponse>

    @GET("/orders")
    suspend fun getOrders(): Response<List<OrderResponse>>

    @GET("/orders/{orderId}")
    suspend fun getOrder(@Path("orderId") orderId: Int): Response<OrderResponse>

    // ─── Payments ──────────────────────────────────────────────
    @POST("/payments/initiate")
    suspend fun initiatePayment(@Body request: PaymentInitRequest): Response<PaymentInitResponse>

    @POST("/payments/confirm")
    suspend fun confirmPayment(@Body request: PaymentConfirmRequest): Response<PaymentResponse>

    @GET("/payments/order/{orderId}")
    suspend fun getPaymentByOrder(@Path("orderId") orderId: Int): Response<PaymentResponse>

    // ─── Delivery ──────────────────────────────────────────────
    @POST("/delivery/register")
    suspend fun registerAsDeliveryPartner(): Response<DeliveryPartnerResponse>

    @GET("/delivery/me")
    suspend fun getDeliveryProfile(): Response<DeliveryPartnerResponse>

    @PUT("/delivery/location")
    suspend fun updateDeliveryLocation(@Body location: DeliveryLocationUpdate): Response<DeliveryPartnerResponse>

    @PUT("/delivery/status/{status}")
    suspend fun updateDeliveryStatus(@Path("status") status: String): Response<Map<String, Any>>

    @GET("/delivery/tracking/{orderId}")
    suspend fun getDeliveryTracking(@Path("orderId") orderId: Int): Response<List<DeliveryTrackingRecord>>
}
