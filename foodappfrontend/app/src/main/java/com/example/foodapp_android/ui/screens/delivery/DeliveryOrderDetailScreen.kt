package com.example.foodapp_android.ui.screens.delivery

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DeliveryOrderDetailScreen(
    orderId: String,
    onNavigateBack: () -> Unit,
    viewModel: DeliveryViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }

    val order = uiState.orders.find { it.order_id == orderId }

    // Status progression
    val statusFlow = listOf(
        "PLACED",
        "CONFIRMED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    )

    val currentIndex = statusFlow.indexOf(order?.status ?: "PLACED")
    val nextStatus = if (currentIndex < statusFlow.lastIndex)
        statusFlow[currentIndex + 1] else null

    LaunchedEffect(uiState.successMessage) {
        uiState.successMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
            if (nextStatus == "DELIVERED") onNavigateBack()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Order Detail", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { paddingValues ->

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {

            Text(
                text = "Order #${orderId.takeLast(8).uppercase()}",
                fontWeight = FontWeight.Bold,
                fontSize = 22.sp
            )

            // Current status card
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer
                )
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text("Current Status", fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = order?.status ?: "UNKNOWN",
                        fontWeight = FontWeight.Bold,
                        fontSize = 20.sp,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
            }

            Text(
                text = "₹${order?.total_amount ?: 0.0}",
                fontWeight = FontWeight.Bold,
                fontSize = 18.sp,
                color = MaterialTheme.colorScheme.primary
            )

            Divider()

            // All status update buttons
            Text(
                text = "Update Status",
                fontWeight = FontWeight.Bold,
                fontSize = 16.sp,
                modifier = Modifier.align(Alignment.Start)
            )

            statusFlow.forEachIndexed { index, status ->
                val isCurrent = status == order?.status
                val isPast = index < currentIndex
                val isNext = index == currentIndex + 1

                OutlinedButton(
                    onClick = {
                        if (!isPast && !isCurrent) {
                            viewModel.updateOrderStatus(orderId, status)
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = isNext && !uiState.isLoading,
                    colors = ButtonDefaults.outlinedButtonColors(
                        containerColor = when {
                            isCurrent -> MaterialTheme.colorScheme.primaryContainer
                            isPast    -> MaterialTheme.colorScheme.surfaceVariant
                            else      -> MaterialTheme.colorScheme.surface
                        }
                    )
                ) {
                    Text(
                        text = when {
                            isPast    -> "✅ $status"
                            isCurrent -> "▶ $status (current)"
                            isNext    -> "→ Mark as $status"
                            else      -> "⬜ $status"
                        },
                        fontWeight = if (isNext) FontWeight.Bold else FontWeight.Normal
                    )
                }
            }

            if (uiState.isLoading) {
                CircularProgressIndicator(modifier = Modifier.size(32.dp))
            }
        }
    }
}