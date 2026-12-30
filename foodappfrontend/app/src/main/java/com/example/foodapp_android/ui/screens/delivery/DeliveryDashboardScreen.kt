package com.example.foodapp_android.ui.screens.delivery

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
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
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.screens.order.OrderStatusChip
import com.example.foodapp_android.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DeliveryDashboardScreen(
    onNavigateToOrderDetail: (String) -> Unit,
    onLogout: () -> Unit,
    viewModel: DeliveryViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }

    LaunchedEffect(uiState.successMessage) {
        uiState.successMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
        }
    }

    LaunchedEffect(uiState.errorMessage) {
        uiState.errorMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Delivery Hub", style = MaterialTheme.typography.headlineMedium)
                            Spacer(Modifier.width(8.dp))
                            StatusPill("● ONLINE", VegGreenContainer, VegGreen)
                        }
                        Text(
                            "Manage active deliveries",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.loadAllOrders() }) {
                        Icon(Icons.Filled.Refresh, contentDescription = "Refresh")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { paddingValues ->
        val activeCount = uiState.orders.count { it.status != "DELIVERED" && it.status != "CANCELLED" }
        val completedCount = uiState.orders.count { it.status == "DELIVERED" }

        PullToRefreshBox(
            isRefreshing = uiState.isLoading,
            onRefresh = { viewModel.loadAllOrders() },
            modifier = Modifier.fillMaxSize().padding(paddingValues)
        ) {
            when {
                uiState.orders.isEmpty() -> {
                    Box(
                        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(if (uiState.errorMessage != null) "⚠️" else "🛵", fontSize = 56.sp)
                            Spacer(Modifier.height(12.dp))
                            Text(
                                text = uiState.errorMessage ?: "No orders assigned yet",
                                style = MaterialTheme.typography.titleMedium,
                                color = if (uiState.errorMessage != null) NonVegRed else MaterialTheme.colorScheme.onSurfaceVariant
                            )
                            if (uiState.errorMessage != null) {
                                Spacer(Modifier.height(12.dp))
                                PrimaryActionButton(
                                    text = "Retry",
                                    onClick = { viewModel.loadAllOrders() }
                                )
                            }
                        }
                    }
                }

                else -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        item {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                StatusPill("Active: $activeCount", CoralContainer, CoralPrimary)
                                StatusPill("Delivered: $completedCount", VegGreenContainer, VegGreen)
                            }
                        }

                        items(uiState.orders) { order ->
                            DeliveryOrderCard(
                                order = order,
                                onUpdateStatus = { onNavigateToOrderDetail(order.order_id) }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DeliveryOrderCard(
    order: Order,
    onUpdateStatus: () -> Unit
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

            Spacer(Modifier.height(8.dp))

            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("Order Value: ₹${order.total_amount}", fontWeight = FontWeight.Bold, color = CoralPrimary)
                order.created_at?.let {
                    Text(it.take(16).replace("T", " "), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }

            Spacer(Modifier.height(12.dp))

            if (order.status != "DELIVERED" && order.status != "CANCELLED") {
                PrimaryActionButton(
                    text = "Update Delivery Status →",
                    onClick = onUpdateStatus
                )
            } else {
                StatusPill(
                    text = if (order.status == "DELIVERED") "✓ Completed" else "Cancelled",
                    containerColor = if (order.status == "DELIVERED") VegGreenContainer else NonVegRedContainer,
                    contentColor = if (order.status == "DELIVERED") VegGreen else NonVegRed
                )
            }
        }
    }
}
