package com.example.foodapp_android.ui.screens.delivery

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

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
    val statusFlow = listOf("PLACED", "CONFIRMED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
    val currentIndex = statusFlow.indexOf(order?.status ?: "PLACED")
    val nextStatus = if (currentIndex < statusFlow.lastIndex) statusFlow[currentIndex + 1] else null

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
                title = { Text("Delivery Detail", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            FoodAppCard {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(20.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "Order #${orderId.takeLast(8).uppercase()}",
                        style = MaterialTheme.typography.headlineMedium
                    )
                    StatusPill(
                        text = (order?.status ?: "UNKNOWN").replace("_", " "),
                        containerColor = CoralContainer,
                        contentColor = CoralPrimary
                    )
                    Text(
                        text = "₹${order?.total_amount ?: 0.0}",
                        style = MaterialTheme.typography.titleLarge,
                        color = CoralPrimary
                    )
                }
            }

            FoodAppCard {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text("Progress Steps", style = MaterialTheme.typography.titleLarge)

                    statusFlow.forEachIndexed { index, status ->
                        val isCurrent = status == order?.status
                        val isPast = index < currentIndex
                        val isNext = index == currentIndex + 1

                        if (isNext) {
                            PrimaryActionButton(
                                text = "Mark as ${status.replace("_", " ")}",
                                onClick = { viewModel.updateOrderStatus(orderId, status) },
                                loading = uiState.isLoading
                            )
                        } else {
                            Surface(
                                color = when {
                                    isCurrent -> CoralContainer
                                    isPast -> VegGreenContainer
                                    else -> MaterialTheme.colorScheme.surfaceVariant
                                },
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text(
                                    text = when {
                                        isPast -> "✓ ${status.replace("_", " ")}"
                                        isCurrent -> "● ${status.replace("_", " ")} (current)"
                                        else -> status.replace("_", " ")
                                    },
                                    color = when {
                                        isCurrent -> CoralPrimary
                                        isPast -> VegGreen
                                        else -> MaterialTheme.colorScheme.onSurfaceVariant
                                    },
                                    style = MaterialTheme.typography.titleMedium,
                                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp)
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
