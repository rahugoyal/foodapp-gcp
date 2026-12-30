package com.example.foodapp_android.ui.screens.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.*
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.data.model.Order
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

/**
 * In-app Support Admin HITL Approvals Queue (Coral Feast Material 3 design).
 * Secured by verified `support_admin` JWT via Phase 1 RBAC.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminDashboardScreen(
    onBack: () -> Unit,
    viewModel: AdminViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    var selectedTab by remember { mutableStateOf(0) } // 0 = Live Orders, 1 = Approvals

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Admin Approvals", fontWeight = FontWeight.Bold)
                        Spacer(Modifier.width(8.dp))
                        StatusPill(
                            text = "support_admin",
                            containerColor = CoralContainer,
                            contentColor = CoralPrimary
                        )
                    }
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.refreshAll() }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.surface
                )
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp)
        ) {
            Spacer(Modifier.height(12.dp))

            // Compact metric pills row
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                StatusPill(
                    text = "Orders: ${state.orders.size}",
                    containerColor = CoralContainer,
                    contentColor = CoralPrimary
                )
                StatusPill(
                    text = "Approvals: ${state.approvals.size}",
                    containerColor = AmberContainer,
                    contentColor = OnAmberContainer
                )
            }

            Spacer(Modifier.height(10.dp))

            TabRow(
                selectedTabIndex = selectedTab,
                containerColor = MaterialTheme.colorScheme.surface
            ) {
                Tab(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    text = { Text("Live Orders (${state.orders.size})") }
                )
                Tab(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    text = { Text("Approvals (${state.approvals.size})") }
                )
            }

            Spacer(Modifier.height(12.dp))

            state.error?.let { err ->
                Surface(
                    color = NonVegRedContainer,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = err,
                        color = NonVegRed,
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(12.dp)
                    )
                }
                Spacer(Modifier.height(10.dp))
            }

            state.statusMessage?.let { msg ->
                Surface(
                    color = InfoBlueContainer,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = msg,
                        color = InfoBlue,
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(12.dp)
                    )
                }
                Spacer(Modifier.height(10.dp))
            }

            PullToRefreshBox(
                isRefreshing = state.loading,
                onRefresh = { viewModel.refreshAll() },
                modifier = Modifier.fillMaxSize()
            ) {
                if (selectedTab == 0) {
                    if (state.orders.isEmpty()) {
                        Box(
                            Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
                            contentAlignment = Alignment.Center
                        ) {
                            Text("No customer orders yet.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    } else {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                            contentPadding = PaddingValues(bottom = 24.dp)
                        ) {
                            items(state.orders, key = { it.order_id }) { order ->
                                AdminOrderCard(
                                    order = order,
                                    busy = state.updatingOrderId == order.order_id,
                                    onAdvance = { next -> viewModel.updateOrderStatus(order.order_id, next) }
                                )
                            }
                        }
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        contentPadding = PaddingValues(bottom = 24.dp)
                    ) {
                        items(state.approvals, key = { it.approvalId }) { item ->
                            ApprovalCard(
                                item = item,
                                busy = state.decidingId == item.approvalId,
                                onApprove = { viewModel.decide(item.approvalId, "approve") },
                                onReject = { viewModel.decide(item.approvalId, "reject") }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun AdminOrderCard(
    order: Order,
    busy: Boolean,
    onAdvance: (String) -> Unit
) {
    val nextAction = when (order.status.uppercase()) {
        "PLACED" -> "CONFIRMED" to "Confirm Order"
        "CONFIRMED" -> "PREPARING" to "Start Preparing"
        "PREPARING" -> "OUT_FOR_DELIVERY" to "Out for Delivery"
        "OUT_FOR_DELIVERY" -> "DELIVERED" to "Mark Delivered"
        else -> null
    }
    FoodAppCard {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(order.order_id, fontWeight = FontWeight.Bold, fontFamily = FontFamily.Monospace)
                StatusPill(
                    text = order.status,
                    containerColor = if (order.status == "DELIVERED") VegGreenContainer else CoralContainer,
                    contentColor = if (order.status == "DELIVERED") VegGreen else CoralPrimary
                )
            }
            Text("Total: ₹${"%.2f".format(order.total_amount)}", style = MaterialTheme.typography.bodyMedium)
            if (!order.delivery_address.isNullOrBlank()) {
                Text(
                    "Address: ${order.delivery_address}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            if (nextAction != null) {
                Spacer(Modifier.height(4.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = { onAdvance(nextAction.first) },
                        enabled = !busy,
                        colors = ButtonDefaults.buttonColors(containerColor = CoralPrimary)
                    ) {
                        Text(if (busy) "Updating..." else nextAction.second, color = Color.White)
                    }
                    if (order.status.uppercase() in setOf("PLACED", "CONFIRMED", "PREPARING")) {
                        OutlinedButton(
                            onClick = { onAdvance("CANCELLED") },
                            enabled = !busy,
                            border = BorderStroke(1.dp, NonVegRed)
                        ) {
                            Text("Cancel", color = NonVegRed)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ApprovalCard(
    item: PendingApproval,
    busy: Boolean,
    onApprove: () -> Unit,
    onReject: () -> Unit
) {
    FoodAppCard {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = item.approvalId,
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface
                )
                StatusPill(
                    text = "PENDING",
                    containerColor = AmberContainer,
                    contentColor = OnAmberContainer
                )
            }
            Spacer(Modifier.height(6.dp))
            Text(
                text = "User: ${item.userId.take(12)} • ${item.createdAt.take(19)}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Spacer(Modifier.height(8.dp))
            Surface(
                color = MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = item.summary,
                    style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace),
                    modifier = Modifier.padding(10.dp)
                )
            }
            Spacer(Modifier.height(12.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                OutlinedButton(
                    onClick = onReject,
                    enabled = !busy,
                    modifier = Modifier
                        .weight(1f)
                        .height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, NonVegRed),
                    colors = ButtonDefaults.outlinedButtonColors(contentColor = NonVegRed)
                ) {
                    Text("Reject", fontWeight = FontWeight.Bold)
                }
                Button(
                    onClick = onApprove,
                    enabled = !busy,
                    modifier = Modifier
                        .weight(1f)
                        .height(44.dp),
                    shape = RoundedCornerShape(10.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = VegGreen,
                        contentColor = Color.White
                    )
                ) {
                    Text(if (busy) "..." else "Approve", fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}
