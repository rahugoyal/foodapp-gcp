// utils/Constants.kt
package com.example.foodapp_android.utils

object Constants {
    // Local dev on a real Android device (same Wi-Fi as your Mac)
    // If your Mac IP changes, run: ipconfig getifaddr en0
    const val BASE_URL =
        "http://192.168.1.15:8080/"

    const val WS_URL =
        "ws://192.168.1.15:8007/ws/"

    const val AGENT_URL =
        "http://192.168.1.15:8009/"

    const val ACCESS_TOKEN_KEY = "access_token"
    const val REFRESH_TOKEN_KEY = "refresh_token"
    const val USER_ID_KEY = "user_id"
}