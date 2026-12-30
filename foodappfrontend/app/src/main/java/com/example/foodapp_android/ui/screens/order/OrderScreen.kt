// ui/screens/order/OrderScreen.kt
package com.example.foodapp_android.ui.screens.order

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.data.model.TableBookingItem
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OrderScreen(
    onNavigateBack: () -> Unit,
    onTrackOrder: (String) -> Unit,
    viewModel: OrderViewModel = hiltViewModel()
) {
    val uiState by viewModel.orderUiState.collectAsState()
    var selectedTab by remember { mutableStateOf(0) } // 0 = Orders, 1 = Table Bookings

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My Orders & Bookings", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { paddingValues ->
        Column(modifier = Modifier.fillMaxSize().padding(paddingValues)) {
            TabRow(
                selectedTabIndex = selectedTab,
                containerColor = MaterialTheme.colorScheme.surface
            ) {
                Tab(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    text = { Text("Orders (${uiState.orders.size})") }
                )
                Tab(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    text = { Text("Table Bookings (${uiState.bookings.size})") }
                )
            }

            PullToRefreshBox(
                isRefreshing = uiState.isLoading,
                onRefresh = {
                    viewModel.loadOrders()
                    viewModel.loadBookings()
                },
                modifier = Modifier.fillMaxSize()
            ) {
                when {
                    selectedTab == 0 && uiState.orders.isEmpty() -> {
                        Box(
                            Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
                            contentAlignment = Alignment.Center
                        ) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(text = "📦", fontSize = 64.sp)
                                Spacer(modifier = Modifier.height(14.dp))
                                Text("No orders yet", style = MaterialTheme.typography.headlineMedium)
                                Spacer(modifier = Modifier.height(6.dp))
                                Text("Your placed orders will show up here", color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }

                    selectedTab == 0 -> {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            items(uiState.orders) { order ->
                                OrderCard(
                                    order = order,
                                    onTrackOrder = { onTrackOrder(order.order_id) }
                                )
                            }
                        }
                    }

                    uiState.bookings.isEmpty() -> {
                        Box(
                            Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
                            contentAlignment = Alignment.Center
                        ) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text(text = "🍽️", fontSize = 64.sp)
                                Spacer(modifier = Modifier.height(14.dp))
                                Text("No table bookings yet", style = MaterialTheme.typography.headlineMedium)
                                Spacer(modifier = Modifier.height(6.dp))
                                Text("Your restaurant reservations will show up here", color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }

                    else -> {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            items(uiState.bookings, key = { it.booking_id }) { booking ->
                                TableBookingHistoryCard(booking = booking)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TableBookingHistoryCard(booking: TableBookingItem) {
    FoodAppCard {
        Column(modifier = Modifier.fillMaxWidth().padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = booking.restaurant_name.ifBlank { booking.restaurant_id },
                    style = MaterialTheme.typography.titleLarge
                )
                OrderStatusChip(status = booking.status)
            }
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = "${booking.booking_date} • ${booking.time_slot} • ${booking.party_size} guest(s)",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = "Booking #${booking.booking_id}",
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.labelMedium
            )
        }
    }
}

@Composable
fun OrderCard(
    order: Order,
    onTrackOrder: () -> Unit
) {
    FoodAppCard {
        Column(modifier = Modifier.fillMaxWidth().padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Order #${order.order_id.takeLast(8).uppercase()}",
                    style = MaterialTheme.typography.titleLarge
                )
                OrderStatusChip(status = order.status)
            }

            Spacer(modifier = Modifier.height(8.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = if (!order.items.isNullOrEmpty()) "${order.items.size} item(s)" else "Tap Track for live updates",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium
                )
                Text(
                    text = "₹${order.total_amount}",
                    style = MaterialTheme.typography.titleLarge,
                    color = CoralPrimary
                )
            }

            if (order.status != "DELIVERED" && order.status != "CANCELLED") {
                Spacer(modifier = Modifier.height(12.dp))
                PrimaryActionButton(
                    text = "Track Order Live",
                    onClick = onTrackOrder
                )
            }
        }
    }
}

@Composable
fun OrderStatusChip(status: String) {
    val (bg, fg) = when (status) {
        "PLACED", "PENDING" -> AmberContainer to OnAmberContainer
        "CONFIRMED", "PREPARING", "OUT_FOR_DELIVERY" -> CoralContainer to CoralPrimary
        "DELIVERED" -> VegGreenContainer to VegGreen
        "CANCELLED" -> NonVegRedContainer to NonVegRed
        else -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
    }
    StatusPill(text = status.replace("_", " "), containerColor = bg, contentColor = fg)
}
