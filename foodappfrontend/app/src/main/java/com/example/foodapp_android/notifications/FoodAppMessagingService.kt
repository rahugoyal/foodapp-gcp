package com.example.foodapp_android.notifications

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import com.example.foodapp_android.MainActivity
import com.example.foodapp_android.R
import com.example.foodapp_android.utils.Constants
import com.example.foodapp_android.utils.TokenManager
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

/**
 * Receives real-time Firebase Cloud Messaging (FCM) pushes for order, payment,
 * and delivery status changes — even when the app is closed or screen is locked.
 */
class FoodAppMessagingService : FirebaseMessagingService() {

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        Log.d(TAG, "FCM token refreshed (len=${token.length})")
        uploadTokenIfLoggedIn(applicationContext, token)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val title = message.notification?.title ?: message.data["title"] ?: "Order Update"
        val body = message.notification?.body ?: message.data["body"] ?: "Your order status changed."
        val orderId = message.data["order_id"] ?: ""
        showNotification(title, body, orderId)
    }

    private fun showNotification(title: String, body: String, orderId: String) {
        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Order & Delivery Updates",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Real-time notifications for order placement, cooking, delivery, and refunds."
            }
            manager.createNotificationChannel(channel)
        }

        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
            if (orderId.isNotBlank()) putExtra("order_id", orderId)
        }
        val pendingIntent = PendingIntent.getActivity(
            this,
            orderId.hashCode(),
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(body)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .build()

        manager.notify((System.currentTimeMillis() and 0xFFFFFF).toInt(), notification)
    }

    companion object {
        private const val TAG = "FoodAppFCM"
        const val CHANNEL_ID = "order_updates"

        fun uploadTokenIfLoggedIn(context: Context, fcmToken: String) {
            val accessToken = TokenManager(context).getAccessToken() ?: return
            Thread {
                try {
                    val body = JSONObject().put("fcm_token", fcmToken).toString()
                        .toRequestBody("application/json".toMediaType())
                    val req = Request.Builder()
                        .url("${Constants.BASE_URL}api/users/fcm-token")
                        .addHeader("Authorization", "Bearer $accessToken")
                        .put(body)
                        .build()
                    OkHttpClient().newCall(req).execute().use { resp ->
                        Log.d(TAG, "FCM token sync HTTP ${resp.code}")
                    }
                } catch (e: Exception) {
                    Log.w(TAG, "FCM token sync failed: ${e.message}")
                }
            }.start()
        }
    }
}
