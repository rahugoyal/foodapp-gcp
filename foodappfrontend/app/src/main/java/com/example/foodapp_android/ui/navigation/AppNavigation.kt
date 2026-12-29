// ui/navigation/AppNavigation.kt
package com.example.foodapp_android.ui.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.foodapp_android.ui.screens.admin.AdminDashboardScreen
import com.example.foodapp_android.ui.screens.auth.LoginScreen
import com.example.foodapp_android.ui.screens.auth.RegisterScreen
import com.example.foodapp_android.ui.screens.cart.CartScreen
import com.example.foodapp_android.ui.screens.delivery.DeliveryDashboardScreen
import com.example.foodapp_android.ui.screens.delivery.DeliveryOrderDetailScreen
import com.example.foodapp_android.ui.screens.menu.MenuScreen
import com.example.foodapp_android.ui.screens.order.OrderScreen
import com.example.foodapp_android.ui.screens.order.OrderTrackingScreen
import com.example.foodapp_android.ui.screens.payment.PaymentScreen
import com.example.foodapp_android.ui.screens.profile.PreferencesScreen
import com.example.foodapp_android.ui.screens.profile.ProfileScreen
import com.example.foodapp_android.ui.screens.booking.TableBookingScreen
import com.example.foodapp_android.ui.screens.restaurant.RestaurantsScreen
import com.example.foodapp_android.ui.screens.rewards.RewardsScreen
import com.example.foodapp_android.ui.screens.support.SupportChatScreen

object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val MENU = "menu"
    const val CART = "cart"
    const val ORDER = "order"
    const val ORDER_TRACKING = "order_tracking/{orderId}"
    const val PAYMENT = "payment/{orderId}/{totalAmount}"
    const val PROFILE = "profile"

    const val DELIVERY_DASHBOARD = "delivery_dashboard"
    const val DELIVERY_ORDER     = "delivery_order"
    const val SUPPORT            = "support"
    const val ADMIN              = "admin"
    const val PREFERENCES        = "preferences"
    const val RESTAURANTS        = "restaurants"
    const val REWARDS            = "rewards"
    const val BOOKING            = "booking/{restaurantId}"
    fun booking(restaurantId: String) = "booking/$restaurantId"

    fun orderTracking(orderId: String) = "order_tracking/$orderId"
    fun payment(orderId: String, totalAmount: Double) = "payment/$orderId/$totalAmount"
}

@Composable
fun AppNavigation(
    navController: NavHostController = rememberNavController(),
    startDestination: String
) {
    NavHost(
        navController = navController,
        startDestination = startDestination
    ) {
        // Auth screens
        composable(Routes.LOGIN) {
            LoginScreen(
                onLoginSuccess = {
                    navController.navigate(Routes.MENU) {
                        popUpTo(Routes.LOGIN) { inclusive = true }
                    }
                },
                onNavigateToRegister = {
                    navController.navigate(Routes.REGISTER)
                }
            )
        }

        composable(Routes.REGISTER) {
            RegisterScreen(
                onRegisterSuccess = {
                    navController.navigate(Routes.MENU) {
                        popUpTo(Routes.LOGIN) { inclusive = true }
                    }
                },
                onNavigateToLogin = {
                    navController.popBackStack()
                }
            )
        }

        // Main screens
        composable(Routes.MENU) {
            MenuScreen(
                onNavigateToCart = {
                    navController.navigate(Routes.CART)
                },
                onNavigateToProfile = {
                    navController.navigate(Routes.PROFILE)
                },
                onNavigateToRestaurants = {
                    navController.navigate(Routes.RESTAURANTS)
                }
            )
        }

        composable(Routes.RESTAURANTS) {
            RestaurantsScreen(
                onBack = { navController.popBackStack() },
                onSelectRestaurant = { restaurantId ->
                    navController.navigate(Routes.booking(restaurantId))
                }
            )
        }

        composable(Routes.BOOKING) { backStackEntry ->
            val restaurantId = backStackEntry.arguments?.getString("restaurantId") ?: "RST-001"
            TableBookingScreen(
                restaurantId = restaurantId,
                onBack = { navController.popBackStack() }
            )
        }

        composable(Routes.CART) {
            CartScreen(
                onNavigateBack = {
                    navController.popBackStack()
                },
                onNavigateToPayment = { orderId, totalAmount ->
                    navController.navigate(Routes.payment(orderId, totalAmount)) {
                        popUpTo(Routes.CART) { inclusive = true }
                    }
                }
            )
        }

        composable(Routes.PAYMENT) { backStackEntry ->
            val orderId = backStackEntry.arguments?.getString("orderId") ?: ""
            val totalAmount = backStackEntry.arguments?.getString("totalAmount")?.toDouble() ?: 0.0
            PaymentScreen(
                orderId = orderId,
                totalAmount = totalAmount,
                onPaymentSuccess = { id ->
                    navController.navigate(Routes.orderTracking(id)) {
                        popUpTo(Routes.MENU) { inclusive = false }
                    }
                },
                onNavigateBack = {
                    navController.popBackStack()
                }
            )
        }

        composable(Routes.ORDER) {
            OrderScreen(
                onNavigateBack = {
                    navController.popBackStack()
                },
                onTrackOrder = { orderId ->
                    navController.navigate(Routes.orderTracking(orderId))
                }
            )
        }

        composable(Routes.ORDER_TRACKING) { backStackEntry ->
            val orderId = backStackEntry.arguments?.getString("orderId") ?: ""
            OrderTrackingScreen(
                orderId = orderId,
                onNavigateBack = {
                    navController.popBackStack()
                },
                onOpenSupport = {
                    navController.navigate(Routes.SUPPORT)
                }
            )
        }

        composable(Routes.PROFILE) {
            ProfileScreen(
                onNavigateBack = {
                    navController.popBackStack()
                },
                onLogout = {
                    navController.navigate(Routes.LOGIN) {
                        popUpTo(0) { inclusive = true }
                    }
                },
                onNavigateToOrders = {
                    navController.navigate(Routes.ORDER)
                },
                onNavigateToDelivery = {
                    navController.navigate(Routes.DELIVERY_DASHBOARD)
                },
                onNavigateToSupport = {
                    navController.navigate(Routes.SUPPORT)
                },
                onNavigateToAdmin = {
                    navController.navigate(Routes.ADMIN)
                },
                onNavigateToPreferences = {
                    navController.navigate(Routes.PREFERENCES)
                },
                onNavigateToRewards = {
                    navController.navigate(Routes.REWARDS)
                }
            )
        }

        composable(Routes.REWARDS) {
            RewardsScreen(
                onBack = { navController.popBackStack() }
            )
        }

        composable(Routes.PREFERENCES) {
            PreferencesScreen(
                onBack = { navController.popBackStack() }
            )
        }

        composable(Routes.ADMIN) {
            AdminDashboardScreen(
                onBack = { navController.popBackStack() }
            )
        }

        composable(Routes.SUPPORT) {
            SupportChatScreen(
                onNavigateBack = { navController.popBackStack() }
            )
        }

        composable("order_tracking/{orderId}") { backStackEntry ->
            val orderId = backStackEntry.arguments?.getString("orderId") ?: ""
            OrderTrackingScreen(
                orderId = orderId,
                onNavigateBack = { navController.popBackStack() },
                onOpenSupport = { navController.navigate(Routes.SUPPORT) }
            )
        }

        composable("delivery_dashboard") {
            DeliveryDashboardScreen(
                onNavigateToOrderDetail = { orderId ->
                    navController.navigate("delivery_order/$orderId")
                },
                onLogout = {
                    navController.navigate("login") {
                        popUpTo(0) { inclusive = true }
                    }
                }
            )
        }

        composable("delivery_order/{orderId}") { backStackEntry ->
            val orderId = backStackEntry.arguments?.getString("orderId") ?: ""
            DeliveryOrderDetailScreen(
                orderId = orderId,
                onNavigateBack = { navController.popBackStack() }
            )
        }
    }
}