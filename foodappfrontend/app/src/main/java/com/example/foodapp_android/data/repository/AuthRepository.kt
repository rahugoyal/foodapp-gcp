package com.example.foodapp_android.data.repository

import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.AuthResponse
import com.example.foodapp_android.data.model.LoginRequest
import com.example.foodapp_android.data.model.RegisterRequest
import com.example.foodapp_android.data.model.RegisterResponse
import com.example.foodapp_android.utils.TokenManager
import org.json.JSONObject
import java.io.IOException
import javax.inject.Inject

class AuthRepository @Inject constructor(
    private val apiService: ApiService,
    private val tokenManager: TokenManager
) {
    suspend fun login(email: String, password: String): Result<AuthResponse> {
        return try {
            val response = apiService.login(LoginRequest(email.trim(), password))
            if (response.isSuccessful && response.body() != null) {
                val authResponse = response.body()!!
                tokenManager.saveTokens(
                    accessToken = authResponse.access_token,
                    refreshToken = authResponse.refresh_token ?: ""
                )
                tokenManager.saveUserId(authResponse.user.user_id)
                Result.success(authResponse)
            } else {
                val message = when (response.code()) {
                    401 -> "Wrong credentials. Login failed (401) — please check your email and password."
                    403 -> "Your account is not allowed to sign in (403)."
                    429 -> "Too many login attempts. Please wait a minute and try again."
                    in 500..599 -> "Server is temporarily unavailable. Please try again shortly."
                    else -> parseErrorDetail(response.errorBody()?.string())
                        ?: "Login failed (${response.code()}). Please try again."
                }
                Result.failure(Exception(message))
            }
        } catch (_: IOException) {
            Result.failure(Exception("No internet connection or server unreachable. Please try again."))
        } catch (e: Exception) {
            Result.failure(Exception(e.message ?: "Unexpected error during login."))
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
                RegisterRequest(name.trim(), email.trim(), password, phone.trim())
            )
            if (response.isSuccessful && response.body()?.success == true) {
                Result.success(response.body()!!)
            } else {
                val detail = parseErrorDetail(response.errorBody()?.string())
                val message = when (response.code()) {
                    400 -> detail ?: "Invalid registration details. Please check email, phone, and password."
                    409 -> detail ?: "Account already exists with this email or phone."
                    429 -> "Too many requests. Please wait a minute and try again."
                    in 500..599 -> "Server is temporarily unavailable. Please try again shortly."
                    else -> detail ?: response.body()?.message ?: "Registration failed (${response.code()})."
                }
                Result.failure(Exception(message))
            }
        } catch (_: IOException) {
            Result.failure(Exception("No internet connection or server unreachable. Please try again."))
        } catch (e: Exception) {
            Result.failure(Exception(e.message ?: "Unexpected error during registration."))
        }
    }

    private fun parseErrorDetail(raw: String?): String? {
        if (raw.isNullOrBlank()) return null
        return try {
            val json = JSONObject(raw)
            if (json.isNull("detail")) null else json.optString("detail").ifBlank { null }
        } catch (_: Exception) {
            null
        }
    }

    fun logout() {
        tokenManager.clearTokens()
    }

    fun isLoggedIn(): Boolean {
        return tokenManager.isLoggedIn()
    }
}
