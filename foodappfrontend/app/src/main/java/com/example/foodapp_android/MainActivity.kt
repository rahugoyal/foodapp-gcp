// MainActivity.kt
package com.example.foodapp_android

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import com.example.foodapp_android.notifications.FoodAppMessagingService
import com.example.foodapp_android.ui.navigation.AppNavigation
import com.example.foodapp_android.ui.navigation.Routes
import com.example.foodapp_android.ui.theme.FoodappandroidTheme
import com.example.foodapp_android.utils.TokenManager
import com.google.firebase.messaging.FirebaseMessaging
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var tokenManager: TokenManager

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { /* handled by OS */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        requestNotificationPermissionAndSyncFcm()
        setContent {
            FoodappandroidTheme {
                // Check if user already logged in
                // If yes → go to menu directly
                // If no → go to login
                val startDestination = if (tokenManager.isLoggedIn()) {
                    Routes.MENU
                } else {
                    Routes.LOGIN
                }

                AppNavigation(startDestination = startDestination)
            }
        }
    }

    private fun requestNotificationPermissionAndSyncFcm() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
        FirebaseMessaging.getInstance().token.addOnSuccessListener { fcmToken ->
            if (!fcmToken.isNullOrBlank()) {
                FoodAppMessagingService.uploadTokenIfLoggedIn(applicationContext, fcmToken)
            }
        }
    }
}