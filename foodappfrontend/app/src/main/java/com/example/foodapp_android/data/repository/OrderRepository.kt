package com.example.foodapp_android.data.repository

import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.data.model.OrderResponse
import com.example.foodapp_android.data.model.PlaceOrderRequest
import com.example.foodapp_android.utils.TokenManager
import javax.inject.Inject

class OrderRepository @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) {
    private fun getUserId() = tokenManager.getUserId() ?: ""

    suspend fun placeOrder(
        deliveryAddress: String = "Default Address"
    ): Result<OrderResponse> {
        return try {
            val response = apiService.placeOrder(
                PlaceOrderRequest(
                    user_id = getUserId(),
                    delivery_address = deliveryAddress
                )
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Failed to place order: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getOrder(orderId: String): Result<Order> {
        return try {
            val response = apiService.getOrder(orderId)
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Order not found: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun getUserOrders(): Result<List<Order>> {
        return try {
            val response = apiService.getUserOrders(getUserId())
            if (response.isSuccessful) {
                Result.success(response.body()?.orders ?: emptyList())
            } else {
                Result.failure(Exception("Failed to get orders: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}