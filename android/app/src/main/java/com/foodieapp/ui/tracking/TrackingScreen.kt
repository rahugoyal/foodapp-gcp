package com.foodieapp.ui.tracking

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.foodieapp.ui.orders.StatusChip
import com.foodieapp.ui.theme.*
import com.foodieapp.util.Resource

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TrackingScreen(
    orderId: Int,
    onBack: () -> Unit,
    viewModel: TrackingViewModel = hiltViewModel()
) {
    LaunchedEffect(orderId) {
        viewModel.startTracking(orderId)
    }

    DisposableEffect(Unit) {
        onDispose { viewModel.stopTracking() }
    }

    val order by viewModel.order.collectAsState()
    val tracking by viewModel.tracking.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Track Order #$orderId") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp)
        ) {
            when (val state = order) {
                is Resource.Loading, null -> {
                    Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = Primary)
                    }
                }
                is Resource.Error -> {
                    Text(state.message, color = Red)
                }
                is Resource.Success -> {
                    val orderData = state.data

                    // Current Status
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        elevation = CardDefaults.cardElevation(defaultElevation = 4.dp)
                    ) {
                        Column(
                            modifier = Modifier.padding(20.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Icon(
                                when (orderData.status) {
                                    "pending" -> Icons.Default.HourglassTop
                                    "confirmed" -> Icons.Default.CheckCircle
                                    "preparing" -> Icons.Default.Restaurant
                                    "ready" -> Icons.Default.DoneAll
                                    "picked_up", "on_the_way" -> Icons.Default.DeliveryDining
                                    "delivered" -> Icons.Default.Verified
                                    else -> Icons.Default.Info
                                },
                                contentDescription = null,
                                modifier = Modifier.size(48.dp),
                                tint = Primary
                            )
                            Spacer(modifier = Modifier.height(12.dp))
                            StatusChip(status = orderData.status)
                            Spacer(modifier = Modifier.height(8.dp))
                            Text(
                                getStatusMessage(orderData.status),
                                style = MaterialTheme.typography.bodyMedium,
                                color = GrayMedium
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(20.dp))

                    // Order Progress Steps
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp)
                    ) {
                        Column(modifier = Modifier.padding(20.dp)) {
                            Text(
                                "Order Progress",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold
                            )
                            Spacer(modifier = Modifier.height(16.dp))

                            val steps = listOf(
                                "pending" to "Order Placed",
                                "confirmed" to "Order Confirmed",
                                "preparing" to "Preparing Food",
                                "ready" to "Food Ready",
                                "picked_up" to "Picked Up",
                                "on_the_way" to "On The Way",
                                "delivered" to "Delivered"
                            )
                            val currentIndex = steps.indexOfFirst { it.first == orderData.status }

                            steps.forEachIndexed { index, (_, label) ->
                                val isCompleted = index <= currentIndex
                                val isCurrent = index == currentIndex

                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    modifier = Modifier.padding(vertical = 4.dp)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .size(24.dp)
                                            .clip(CircleShape)
                                            .background(
                                                when {
                                                    isCurrent -> Primary
                                                    isCompleted -> Green
                                                    else -> GrayLight
                                                }
                                            ),
                                        contentAlignment = Alignment.Center
                                    ) {
                                        if (isCompleted) {
                                            Icon(
                                                Icons.Default.Check,
                                                contentDescription = null,
                                                modifier = Modifier.size(14.dp),
                                                tint = OnPrimary
                                            )
                                        }
                                    }
                                    Spacer(modifier = Modifier.width(12.dp))
                                    Text(
                                        text = label,
                                        style = MaterialTheme.typography.bodyMedium,
                                        fontWeight = if (isCurrent) FontWeight.Bold else FontWeight.Normal,
                                        color = if (isCompleted) OnBackground else GrayMedium
                                    )
                                }

                                if (index < steps.size - 1) {
                                    Box(
                                        modifier = Modifier
                                            .padding(start = 11.dp)
                                            .width(2.dp)
                                            .height(20.dp)
                                            .background(if (index < currentIndex) Green else GrayLight)
                                    )
                                }
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(20.dp))

                    // Delivery Partner Info
                    if (orderData.deliveryPartnerName != null) {
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(16.dp)
                        ) {
                            Row(
                                modifier = Modifier.padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Icon(
                                    Icons.Default.DeliveryDining,
                                    contentDescription = null,
                                    modifier = Modifier.size(40.dp),
                                    tint = Primary
                                )
                                Spacer(modifier = Modifier.width(12.dp))
                                Column {
                                    Text(
                                        "Delivery Partner",
                                        style = MaterialTheme.typography.labelMedium,
                                        color = GrayMedium
                                    )
                                    Text(
                                        orderData.deliveryPartnerName,
                                        style = MaterialTheme.typography.titleMedium,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

private fun getStatusMessage(status: String): String {
    return when (status) {
        "pending" -> "Your order is being processed..."
        "confirmed" -> "Restaurant has confirmed your order!"
        "preparing" -> "Your food is being prepared with love!"
        "ready" -> "Your food is ready for pickup!"
        "picked_up" -> "Delivery partner has picked up your food!"
        "on_the_way" -> "Your food is on its way to you!"
        "delivered" -> "Your food has been delivered. Enjoy!"
        "cancelled" -> "This order has been cancelled."
        else -> "Updating status..."
    }
}
