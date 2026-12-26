// MainActivity.kt
package com.example.foodapp_android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.example.foodapp_android.ui.navigation.AppNavigation
import com.example.foodapp_android.ui.navigation.Routes
import com.example.foodapp_android.ui.theme.FoodappandroidTheme
import com.example.foodapp_android.utils.TokenManager
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject
    lateinit var tokenManager: TokenManager

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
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
}