package com.example.foodapp_android.data.repository

import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.AuthResponse
import com.example.foodapp_android.data.model.LoginRequest
import com.example.foodapp_android.data.model.RegisterRequest
import com.example.foodapp_android.data.model.RegisterResponse
import com.example.foodapp_android.utils.TokenManager
import javax.inject.Inject

class AuthRepository @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) {
    suspend fun login(email: String, password: String): Result<AuthResponse> {
        return try {
            val response = apiService.login(LoginRequest(email, password))
            if (response.isSuccessful) {
                val authResponse = response.body()!!
                // Save tokens automatically after login
                tokenManager.saveTokens(
                    accessToken = authResponse.access_token,
                    refreshToken = authResponse.refresh_token ?: ""
                )
                tokenManager.saveUserId(authResponse.user.user_id)
                Result.success(authResponse)
            } else {
                Result.failure(Exception("Login failed: ${response.code()}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    suspend fun register(
        name: String,
        email: String,
        password: String,
        phone: String
    ): Result<RegisterResponse> {
        return try {
            val response = apiService.register(
                RegisterRequest(name, email, password, phone)
            )
            if (response.isSuccessful && response.body()?.success == true) {
                Result.success(response.body()!!)
            } else {
                Result.failure(Exception(response.body()?.message ?: "Registration failed"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }

    fun logout() {
        tokenManager.clearTokens()
    }

    fun isLoggedIn(): Boolean {
        return tokenManager.isLoggedIn()
    }
}