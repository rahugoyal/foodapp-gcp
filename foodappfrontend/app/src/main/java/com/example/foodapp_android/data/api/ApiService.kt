// data/api/ApiService.kt
package com.example.foodapp_android.data.api
import com.example.foodapp_android.data.model.*
import retrofit2.Response
import retrofit2.http.*

interface ApiService {

    // ─── AUTH ───────────────────────────────────────
    @POST("api/auth/login")
    suspend fun login(
        @Body request: LoginRequest
    ): Response<AuthResponse>

    @POST("api/auth/register")
    suspend fun register(
        @Body request: RegisterRequest
    ): Response<RegisterResponse>  // ← changed!

    // ─── MENU ───────────────────────────────────────
    @GET("api/menu/categories")
    suspend fun getCategories(): Response<CategoriesResponse>  // was Response<List<Category>>

    @GET("api/menu/items/{category_id}")
    suspend fun getMenuItems(
        @Path("category_id") categoryId: String
    ): Response<MenuItemsResponse>  // was Response<List<MenuItem>>

    @GET("api/menu/search")
    suspend fun searchMenuItems(
        @Query("q") query: String
    ): Response<SearchResponse>  // was Response<List<MenuItem>>


    @GET("api/menu/item/{item_id}")
    suspend fun getMenuItem(
        @Path("item_id") itemId: String
    ): Response<MenuItem>


    // ─── CART ───────────────────────────────────────
    @GET("api/cart/{user_id}")
    suspend fun getCart(
        @Header("Authorization") token: String,
        @Path("user_id") userId: String
    ): Response<Cart>

    @POST("api/cart/add")
    suspend fun addToCart(
        @Header("Authorization") token: String,
        @Body request: AddToCartRequest
    ): Response<Cart>

    @PUT("api/cart/update")
    suspend fun updateCartItem(
        @Header("Authorization") token: String,
        @Body request: UpdateCartRequest
    ): Response<Cart>

    @DELETE("api/cart/remove")
    suspend fun removeFromCart(
        @Header("Authorization") token: String,
        @Body request: RemoveCartRequest
    ): Response<Cart>

    @DELETE("api/cart/{user_id}/clear")
    suspend fun clearCart(
        @Header("Authorization") token: String,
        @Path("user_id") userId: String
    ): Response<Any>

    // ─── ORDERS ─────────────────────────────────────
    @POST("api/orders/place")
    suspend fun placeOrder(
        @Body request: PlaceOrderRequest
    ): Response<OrderResponse>

    @GET("api/orders/all")
    suspend fun getAllOrders(
        @Header("Authorization") token: String
    ): Response<UserOrdersResponse>

    @GET("api/orders/{order_id}")
    suspend fun getOrder(
        @Path("order_id") orderId: String
    ): Response<Order>

    @GET("api/orders/user/{user_id}")
    suspend fun getUserOrders(
        @Path("user_id") userId: String
    ): Response<UserOrdersResponse>

    // ─── PAYMENTS ────────────────────────────────────
    @POST("api/payments/create-order")
    suspend fun createPaymentOrder(
        @Header("Authorization") token: String,
        @Body request: CreatePaymentOrderRequest
    ): Response<CreatePaymentOrderResponse>

    @POST("api/payments/process")
    suspend fun processPayment(
        @Header("Authorization") token: String,
        @Body request: ProcessPaymentRequest
    ): Response<ProcessPaymentResponse>

    // ─── USER ───────────────────────────────────────
    @GET("api/users/profile")
    suspend fun getProfile(
        @Header("Authorization") token: String
    ): Response<User>

    @PUT("api/orders/status")
    suspend fun updateOrderStatus(
        @Header("Authorization") token: String,
        @Body request: UpdateOrderStatusRequest
    ): Response<Any>

    // ─── TABLE BOOKINGS ─────────────────────────────
    @GET("api/menu/bookings/me")
    suspend fun getMyBookings(
        @Header("Authorization") token: String
    ): Response<MyBookingsResponse>
}