// utils/Constants.kt
package com.example.foodapp_android.utils

object Constants {
    // Live Google Cloud Run HTTPS URLs (asia-south1, project foodapp-519117)
    // No `adb reverse` needed anymore!
    const val BASE_URL =
        "https://nginx-gateway-68376766758.asia-south1.run.app/"

    const val WS_URL =
        "wss://websocket-service-68376766758.asia-south1.run.app/ws/"

    const val AGENT_URL =
        "https://foodapp-support-agent-68376766758.asia-south1.run.app/"

    const val ACCESS_TOKEN_KEY = "access_token"
    const val REFRESH_TOKEN_KEY = "refresh_token"
    const val USER_ID_KEY = "user_id"
}