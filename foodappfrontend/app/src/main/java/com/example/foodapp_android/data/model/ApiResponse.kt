package com.example.foodapp_android.data.model

// Generic wrapper for API responses
data class ApiResponse<T>(
    val success: Boolean,
    val message: String? = null,
    val data: T? = null
)

// For error handling
data class ErrorResponse(
    val detail: String
)