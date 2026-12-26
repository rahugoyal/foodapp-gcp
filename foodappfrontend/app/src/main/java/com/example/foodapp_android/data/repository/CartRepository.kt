package com.example.foodapp_android.data.repository

import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.AddToCartRequest
import com.example.foodapp_android.data.model.Cart
import com.example.foodapp_android.data.model.MenuItem
import com.example.foodapp_android.data.model.RemoveCartRequest
import com.example.foodapp_android.data.model.UpdateCartRequest
import com.example.foodapp_android.utils.TokenManager
import javax.inject.Inject

class CartRepository @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) {
    private fun getAuthHeader() = "Bearer ${tokenManager.getAccessToken()}"
    private fun getUserId() = tokenManager.getUserId() ?: ""

    suspend fun getCart(): Result<Cart> {
        return try {
            val response = apiService.getCart(getAuthHeader(), getUserId())
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Failed to get cart: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun addToCart(item: MenuItem, quantity: Int): Result<Cart> {
        return try {
            val response = apiService.addToCart(
                getAuthHeader(),
                AddToCartRequest(
                    user_id = getUserId(),
                    item_id = item.item_id,
                    name = item.name,
                    price = item.price,
                    quantity = quantity,
                    is_veg = item.is_veg
                )
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Failed to add to cart: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun updateCartItem(itemId: String, quantity: Int): Result<Cart> {
        return try {
            val response = apiService.updateCartItem(
                getAuthHeader(),
                UpdateCartRequest(
                    user_id = getUserId(),
                    item_id = itemId,
                    quantity = quantity
                )
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Failed to update cart: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun removeFromCart(itemId: String): Result<Cart> {
        return try {
            val response = apiService.removeFromCart(
                getAuthHeader(),
                RemoveCartRequest(
                    user_id = getUserId(),
                    item_id = itemId
                )
            )
            if (response.isSuccessful) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception("Failed to remove item: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun clearCart(): Result<Boolean> {
        return try {
            val response = apiService.clearCart(getAuthHeader(), getUserId())
            if (response.isSuccessful) {
                Result.success(true)
            } else {
                Result.failure(Exception("Failed to clear cart: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
}