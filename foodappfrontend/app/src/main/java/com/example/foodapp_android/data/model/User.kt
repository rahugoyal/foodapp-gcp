// data/model/User.kt
package com.example.foodapp_android.data.model

data class User(
    val user_id: String,
    val name: String,
    val email: String,
    val phone: String,
    val address: String?,
    val is_active: Boolean,
    val created_at: String
)

data class LoginRequest(
    val email: String,
    val password: String
)

data class RegisterRequest(
    val name: String,
    val email: String,
    val password: String,
    val phone: String
)

// Login returns token + user
data class AuthResponse(
    val access_token: String,
    val refresh_token: String? = null,
    val token_type: String,
    val user: User
)

// Register returns just message
data class RegisterResponse(
    val success: Boolean,
    val message: String
)