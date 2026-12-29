// utils/TokenManager.kt
package com.example.foodapp_android.utils

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import javax.inject.Singleton
import androidx.core.content.edit

@Singleton
class TokenManager @Inject constructor(
    @ApplicationContext private val context: Context
) {
    private val masterKey = MasterKey.Builder(context)
        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
        .build()

    private val sharedPreferences = EncryptedSharedPreferences.create(
        context,
        "foodapp_prefs",
        masterKey,
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    // Save tokens after login
    fun saveTokens(accessToken: String, refreshToken: String) {
        sharedPreferences.edit {
            putString(Constants.ACCESS_TOKEN_KEY, accessToken)
                .putString(Constants.REFRESH_TOKEN_KEY, refreshToken)
        }
    }

    // Get access token for API calls
    fun getAccessToken(): String? {
        return sharedPreferences.getString(Constants.ACCESS_TOKEN_KEY, null)
    }

    // Get refresh token
    fun getRefreshToken(): String? {
        return sharedPreferences.getString(Constants.REFRESH_TOKEN_KEY, null)
    }

    // Save user id
    fun saveUserId(userId: String) {
        sharedPreferences.edit()
            .putString(Constants.USER_ID_KEY, userId)
            .apply()
    }

    // Get user id
    fun getUserId(): String? {
        return sharedPreferences.getString(Constants.USER_ID_KEY, null)
    }

    // Check if user is logged in
    fun isLoggedIn(): Boolean {
        return getAccessToken() != null
    }

    // Clear everything on logout
    fun clearTokens() {
        sharedPreferences.edit().clear().apply()
    }
}