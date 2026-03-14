package com.foodieapp.data.repository

import com.foodieapp.data.api.FoodieApi
import com.foodieapp.data.model.*
import com.foodieapp.util.Resource
import com.foodieapp.util.TokenManager
import javax.inject.Inject

class FoodieRepository @Inject constructor(
    private val api: FoodieApi,
    private val tokenManager: TokenManager
) {

    // ─── Auth ──────────────────────────────────────────────────
    suspend fun register(name: String, email: String, password: String, phone: String, role: String = "customer"): Resource<TokenResponse> {
        return try {
            val response = api.register(RegisterRequest(name, email, password, phone, role))
            if (response.isSuccessful) {
                val body = response.body()!!
                tokenManager.saveAuthData(body.accessToken, body.userId, body.name, body.role)
                Resource.Success(body)
            } else {
                Resource.Error(response.errorBody()?.string() ?: "Registration failed")
            }
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun login(email: String, password: String): Resource<TokenResponse> {
        return try {
            val response = api.login(LoginRequest(email, password))
            if (response.isSuccessful) {
                val body = response.body()!!
                tokenManager.saveAuthData(body.accessToken, body.userId, body.name, body.role)
                Resource.Success(body)
            } else {
                Resource.Error(response.errorBody()?.string() ?: "Login failed")
            }
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun logout() {
        tokenManager.clearAuthData()
    }

    // ─── Food ──────────────────────────────────────────────────
    suspend fun getCategories(): Resource<List<Category>> {
        return try {
            val response = api.getCategories()
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load categories")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun getFoodItems(categoryId: Int? = null, search: String? = null, isVeg: Boolean? = null): Resource<List<FoodItem>> {
        return try {
            val response = api.getFoodItems(categoryId, search, isVeg)
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load food items")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    // ─── Cart ──────────────────────────────────────────────────
    suspend fun getCart(): Resource<CartResponse> {
        return try {
            val response = api.getCart()
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load cart")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun addToCart(foodItemId: Int, quantity: Int): Resource<CartItemResponse> {
        return try {
            val response = api.addToCart(CartItemRequest(foodItemId, quantity))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to add to cart")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun updateCartItem(itemId: Int, foodItemId: Int, quantity: Int): Resource<CartItemResponse> {
        return try {
            val response = api.updateCartItem(itemId, CartItemRequest(foodItemId, quantity))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to update cart")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun removeFromCart(itemId: Int): Resource<Unit> {
        return try {
            val response = api.removeFromCart(itemId)
            if (response.isSuccessful) Resource.Success(Unit)
            else Resource.Error("Failed to remove from cart")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    // ─── Orders ────────────────────────────────────────────────
    suspend fun placeOrder(address: String, paymentMethod: String, lat: Double? = null, lng: Double? = null): Resource<OrderResponse> {
        return try {
            val response = api.placeOrder(PlaceOrderRequest(address, lat, lng, paymentMethod))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to place order")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun getOrders(): Resource<List<OrderResponse>> {
        return try {
            val response = api.getOrders()
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load orders")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun getOrder(orderId: Int): Resource<OrderResponse> {
        return try {
            val response = api.getOrder(orderId)
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load order")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    // ─── Payment ───────────────────────────────────────────────
    suspend fun initiatePayment(orderId: Int, paymentMethod: String): Resource<PaymentInitResponse> {
        return try {
            val response = api.initiatePayment(PaymentInitRequest(orderId, paymentMethod))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to initiate payment")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun confirmPayment(paymentId: Int, transactionId: String): Resource<PaymentResponse> {
        return try {
            val response = api.confirmPayment(PaymentConfirmRequest(paymentId, transactionId))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to confirm payment")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    // ─── Delivery ──────────────────────────────────────────────
    suspend fun registerAsDeliveryPartner(): Resource<DeliveryPartnerResponse> {
        return try {
            val response = api.registerAsDeliveryPartner()
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to register as delivery partner")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun getDeliveryProfile(): Resource<DeliveryPartnerResponse> {
        return try {
            val response = api.getDeliveryProfile()
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load delivery profile")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun updateDeliveryLocation(lat: Double, lng: Double): Resource<DeliveryPartnerResponse> {
        return try {
            val response = api.updateDeliveryLocation(DeliveryLocationUpdate(lat, lng))
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to update location")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun updateDeliveryStatus(status: String): Resource<Map<String, Any>> {
        return try {
            val response = api.updateDeliveryStatus(status)
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to update status")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }

    suspend fun getDeliveryTracking(orderId: Int): Resource<List<DeliveryTrackingRecord>> {
        return try {
            val response = api.getDeliveryTracking(orderId)
            if (response.isSuccessful) Resource.Success(response.body()!!)
            else Resource.Error("Failed to load tracking")
        } catch (e: Exception) {
            Resource.Error(e.message ?: "Network error")
        }
    }
}
