package com.example.foodapp_android.ui.screens.order

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Chat
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

@Composable
fun TrackingStep(
    label: String,
    isDone: Boolean,
    isActive: Boolean,
    isLast: Boolean
) {
    val dotColor = if (isDone) CoralPrimary else MaterialTheme.colorScheme.outline

    Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(
                modifier = Modifier
                    .size(24.dp)
                    .clip(CircleShape)
                    .background(if (isDone) dotColor else dotColor.copy(alpha = 0.25f)),
                contentAlignment = Alignment.Center
            ) {
                if (isDone) {
                    Text("✓", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }
            if (!isLast) {
                Box(
                    modifier = Modifier
                        .width(2.5.dp)
                        .height(30.dp)
                        .background(if (isDone) dotColor else dotColor.copy(alpha = 0.25f))
                )
            }
        }
        Spacer(modifier = Modifier.width(14.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = if (isActive) FontWeight.Bold else FontWeight.Normal,
            color = if (isDone) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 2.dp)
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OrderTrackingScreen(
    orderId: String,
    onNavigateBack: () -> Unit,
    onOpenSupport: () -> Unit = {},
    viewModel: OrderViewModel = hiltViewModel()
) {
    val uiState by viewModel.trackingUiState.collectAsState()

    LaunchedEffect(orderId) { viewModel.connectWebSocket(orderId) }
    DisposableEffect(orderId) { onDispose { viewModel.disconnectWebSocket() } }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Track Order", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onNavigateBack) {
                        Icon(Icons.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    StatusPill(
                        text = if (uiState.isConnected) "● LIVE" else "Connecting",
                        containerColor = if (uiState.isConnected) VegGreenContainer else AmberContainer,
                        contentColor = if (uiState.isConnected) VegGreen else OnAmberContainer,
                        modifier = Modifier.padding(end = 12.dp)
                    )
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = onOpenSupport,
                containerColor = CoralPrimary,
                contentColor = Color.White,
                icon = { Icon(Icons.Filled.Chat, contentDescription = "AI Support") },
                text = { Text("AI Help", fontWeight = FontWeight.Bold) }
            )
        }
    ) { paddingValues ->
        if (uiState.isLoading) {
            Box(Modifier.fillMaxSize().padding(paddingValues), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = CoralPrimary)
            }
            return@Scaffold
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            FoodAppCard {
                Column(Modifier.padding(16.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "Order #${orderId.takeLast(8).uppercase()}",
                            style = MaterialTheme.typography.headlineMedium
                        )
                        if (uiState.totalAmount > 0.0) {
                            Text(
                                text = "₹${uiState.totalAmount}",
                                style = MaterialTheme.typography.titleLarge,
                                color = CoralPrimary
                            )
                        }
                    }
                    if (uiState.message.isNotBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Surface(color = CoralContainer, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                            Text(
                                text = uiState.message,
                                color = OnCoralContainer,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier.padding(12.dp)
                            )
                        }
                    }
                }
            }

            FoodAppCard {
                Column(Modifier.padding(20.dp)) {
                    val steps = listOf(
                        "PLACED" to "Order Placed",
                        "CONFIRMED" to "Confirmed",
                        "PREPARING" to "Preparing",
                        "OUT_FOR_DELIVERY" to "On the Way",
                        "DELIVERED" to "Delivered"
                    )
                    val currentIndex = steps.indexOfFirst { it.first == uiState.status }.let { if (it == -1) 0 else it }
                    steps.forEachIndexed { index, (_, label) ->
                        TrackingStep(
                            label = label,
                            isDone = index <= currentIndex,
                            isActive = index == currentIndex,
                            isLast = index == steps.lastIndex
                        )
                    }
                }
            }

            if (uiState.updates.isNotEmpty()) {
                FoodAppCard {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("Live Updates", style = MaterialTheme.typography.titleLarge)
                        uiState.updates.take(5).forEach { update ->
                            Text("• $update", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}
