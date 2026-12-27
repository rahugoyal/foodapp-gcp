// utils/Constants.kt
package com.example.foodapp_android.utils

object Constants {
    // Fixed localhost URLs via `adb reverse` (USB) — never breaks when Wi-Fi IP changes!
    // Automatically forwarded by ./start_all.sh
    const val BASE_URL =
        "http://127.0.0.1:8081/"

    const val WS_URL =
        "ws://127.0.0.1:8007/ws/"

    const val AGENT_URL =
        "http://127.0.0.1:8009/"

    const val ACCESS_TOKEN_KEY = "access_token"
    const val REFRESH_TOKEN_KEY = "refresh_token"
    const val USER_ID_KEY = "user_id"
}