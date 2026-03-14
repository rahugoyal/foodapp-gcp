package com.foodieapp.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.foodieapp.ui.auth.AuthViewModel
import com.foodieapp.ui.auth.LoginScreen
import com.foodieapp.ui.auth.RegisterScreen
import com.foodieapp.ui.cart.CartScreen
import com.foodieapp.ui.delivery.DeliveryDashboardScreen
import com.foodieapp.ui.home.HomeScreen
import com.foodieapp.ui.home.FoodListScreen
import com.foodieapp.ui.orders.OrderDetailScreen
import com.foodieapp.ui.orders.OrdersScreen
import com.foodieapp.ui.payment.PaymentScreen
import com.foodieapp.ui.tracking.TrackingScreen

object Routes {
    const val LOGIN = "login"
    const val REGISTER = "register"
    const val HOME = "home"
    const val FOOD_LIST = "food_list/{categoryId}/{categoryName}"
    const val CART = "cart"
    const val ORDERS = "orders"
    const val ORDER_DETAIL = "order_detail/{orderId}"
    const val PAYMENT = "payment/{orderId}"
    const val TRACKING = "tracking/{orderId}"
    const val DELIVERY_DASHBOARD = "delivery_dashboard"

    fun foodList(categoryId: Int, categoryName: String) = "food_list/$categoryId/$categoryName"
    fun orderDetail(orderId: Int) = "order_detail/$orderId"
    fun payment(orderId: Int) = "payment/$orderId"
    fun tracking(orderId: Int) = "tracking/$orderId"
}

@Composable
fun FoodieNavHost() {
    val navController = rememberNavController()
    val authViewModel: AuthViewModel = hiltViewModel()
    val isLoggedIn by authViewModel.isLoggedIn.collectAsState(initial = false)
    val userRole by authViewModel.userRole.collectAsState(initial = null)

    val startDestination = if (isLoggedIn) {
        if (userRole == "delivery_partner") Routes.DELIVERY_DASHBOARD else Routes.HOME
    } else {
        Routes.LOGIN
    }

    NavHost(navController = navController, startDestination = startDestination) {
        composable(Routes.LOGIN) {
            LoginScreen(
                onLoginSuccess = { role ->
                    if (role == "delivery_partner") {
                        navController.navigate(Routes.DELIVERY_DASHBOARD) {
                            popUpTo(Routes.LOGIN) { inclusive = true }
                        }
                    } else {
                        navController.navigate(Routes.HOME) {
                            popUpTo(Routes.LOGIN) { inclusive = true }
                        }
                    }
                },
                onNavigateToRegister = {
                    navController.navigate(Routes.REGISTER)
                }
            )
        }

        composable(Routes.REGISTER) {
            RegisterScreen(
                onRegisterSuccess = { role ->
                    if (role == "delivery_partner") {
                        navController.navigate(Routes.DELIVERY_DASHBOARD) {
                            popUpTo(Routes.REGISTER) { inclusive = true }
                        }
                    } else {
                        navController.navigate(Routes.HOME) {
                            popUpTo(Routes.REGISTER) { inclusive = true }
                        }
                    }
                },
                onNavigateToLogin = {
                    navController.popBackStack()
                }
            )
        }

        composable(Routes.HOME) {
            HomeScreen(
                onCategoryClick = { id, name ->
                    navController.navigate(Routes.foodList(id, name))
                },
                onCartClick = { navController.navigate(Routes.CART) },
                onOrdersClick = { navController.navigate(Routes.ORDERS) },
                onLogout = {
                    authViewModel.logout()
                    navController.navigate(Routes.LOGIN) {
                        popUpTo(0) { inclusive = true }
                    }
                }
            )
        }

        composable(
            Routes.FOOD_LIST,
            arguments = listOf(
                navArgument("categoryId") { type = NavType.IntType },
                navArgument("categoryName") { type = NavType.StringType }
            )
        ) { backStackEntry ->
            val categoryId = backStackEntry.arguments?.getInt("categoryId") ?: 0
            val categoryName = backStackEntry.arguments?.getString("categoryName") ?: ""
            FoodListScreen(
                categoryId = categoryId,
                categoryName = categoryName,
                onBack = { navController.popBackStack() },
                onCartClick = { navController.navigate(Routes.CART) }
            )
        }

        composable(Routes.CART) {
            CartScreen(
                onBack = { navController.popBackStack() },
                onOrderPlaced = { orderId ->
                    navController.navigate(Routes.payment(orderId)) {
                        popUpTo(Routes.CART) { inclusive = true }
                    }
                }
            )
        }

        composable(Routes.ORDERS) {
            OrdersScreen(
                onBack = { navController.popBackStack() },
                onOrderClick = { orderId ->
                    navController.navigate(Routes.orderDetail(orderId))
                }
            )
        }

        composable(
            Routes.ORDER_DETAIL,
            arguments = listOf(navArgument("orderId") { type = NavType.IntType })
        ) { backStackEntry ->
            val orderId = backStackEntry.arguments?.getInt("orderId") ?: 0
            OrderDetailScreen(
                orderId = orderId,
                onBack = { navController.popBackStack() },
                onTrackOrder = { navController.navigate(Routes.tracking(orderId)) }
            )
        }

        composable(
            Routes.PAYMENT,
            arguments = listOf(navArgument("orderId") { type = NavType.IntType })
        ) { backStackEntry ->
            val orderId = backStackEntry.arguments?.getInt("orderId") ?: 0
            PaymentScreen(
                orderId = orderId,
                onPaymentSuccess = {
                    navController.navigate(Routes.tracking(orderId)) {
                        popUpTo(Routes.HOME)
                    }
                },
                onBack = { navController.popBackStack() }
            )
        }

        composable(
            Routes.TRACKING,
            arguments = listOf(navArgument("orderId") { type = NavType.IntType })
        ) { backStackEntry ->
            val orderId = backStackEntry.arguments?.getInt("orderId") ?: 0
            TrackingScreen(
                orderId = orderId,
                onBack = { navController.popBackStack() }
            )
        }

        composable(Routes.DELIVERY_DASHBOARD) {
            DeliveryDashboardScreen(
                onLogout = {
                    authViewModel.logout()
                    navController.navigate(Routes.LOGIN) {
                        popUpTo(0) { inclusive = true }
                    }
                }
            )
        }
    }
}
