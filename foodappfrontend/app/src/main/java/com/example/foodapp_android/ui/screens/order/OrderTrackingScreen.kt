package com.example.foodapp_android.ui.screens.order

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel

@Composable
fun TrackingStep(
    label: String,
    isDone: Boolean,
    isActive: Boolean,
    isLast: Boolean
) {
    val color = when {
        isActive -> MaterialTheme.colorScheme.primary
        isDone   -> MaterialTheme.colorScheme.primary
        else     -> MaterialTheme.colorScheme.outlineVariant
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 32.dp),
        verticalAlignment = Alignment.Top
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(
                modifier = Modifier
                    .size(24.dp)
                    .clip(CircleShape)
                    .background(
                        if (isDone) color
                        else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.3f)
                    ),
                contentAlignment = Alignment.Center
            ) {
                if (isDone) {
                    Text("✓", color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
            }

            if (!isLast) {
                Box(
                    modifier = Modifier
                        .width(2.dp)
                        .height(32.dp)
                        .background(
                            if (isDone) color
                            else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.3f)
                        )
                )
            }
        }

        Spacer(modifier = Modifier.width(16.dp))

        Text(
            text = label,
            fontSize = 15.sp,
            fontWeight = if (isActive) FontWeight.Bold else FontWeight.Normal,
            color = if (isDone) MaterialTheme.colorScheme.onSurface
            else MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 2.dp)
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OrderTrackingScreen(
    orderId        : String,
    onNavigateBack : () -> Unit,
    onOpenSupport  : () -> Unit = {},
    viewModel      : OrderViewModel = hiltViewModel()
) {
    val uiState by viewModel.trackingUiState.collectAsState()

    LaunchedEffect(orderId) {
        viewModel.connectWebSocket(orderId)
    }

    DisposableEffect(orderId) {
        onDispose { viewModel.disconnectWebSocket() }
    }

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
                    Box(
                        modifier = Modifier
                            .padding(end = 16.dp)
                            .size(10.dp)
                            .clip(CircleShape)
                            .background(
                                if (uiState.isConnected) Color(0xFF4CAF50)
                                else Color(0xFFFF5722)
                            )
                    )
                }
            )
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = onOpenSupport,
                icon = { Icon(Icons.Filled.Chat, contentDescription = "Support Chat") },
                text = { Text("Support") }
            )
        }
    ) { paddingValues ->

        Box(modifier = Modifier.fillMaxSize()) {

            // ── Existing tracking content ─────────────────
            if (uiState.isLoading) {
                Box(
                    modifier          = Modifier
                        .fillMaxSize()
                        .padding(paddingValues),
                    contentAlignment  = Alignment.Center
                ) { CircularProgressIndicator() }
            } else {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues)
                        .padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Text(
                        text       = "Order #${orderId.takeLast(8).uppercase()}",
                        fontWeight = FontWeight.Bold,
                        fontSize   = 20.sp
                    )

                    Spacer(modifier = Modifier.height(8.dp))

                    if (uiState.totalAmount > 0.0) {
                        Text(
                            text       = "₹${uiState.totalAmount}",
                            fontSize   = 16.sp,
                            color      = MaterialTheme.colorScheme.primary,
                            fontWeight = FontWeight.Medium
                        )
                    }

                    Spacer(modifier = Modifier.height(32.dp))

                    val steps = listOf(
                        "PLACED"           to "Order Placed",
                        "CONFIRMED"        to "Confirmed",
                        "PREPARING"        to "Preparing",
                        "OUT_FOR_DELIVERY" to "On the Way",
                        "DELIVERED"        to "Delivered"
                    )

                    val currentIndex = steps
                        .indexOfFirst { it.first == uiState.status }
                        .let { if (it == -1) 0 else it }

                    steps.forEachIndexed { index, (_, label) ->
                        TrackingStep(
                            label    = label,
                            isDone   = index <= currentIndex,
                            isActive = index == currentIndex,
                            isLast   = index == steps.lastIndex
                        )
                    }

                    Spacer(modifier = Modifier.height(32.dp))

                    if (uiState.message.isNotBlank()) {
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape    = RoundedCornerShape(12.dp),
                            colors   = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.primaryContainer
                            )
                        ) {
                            Text(
                                text      = uiState.message,
                                modifier  = Modifier.padding(16.dp),
                                textAlign = TextAlign.Center,
                                fontSize  = 15.sp,
                                color     = MaterialTheme.colorScheme.onPrimaryContainer
                            )
                        }
                    }

                    if (uiState.updates.isNotEmpty()) {
                        Spacer(modifier = Modifier.height(16.dp))
                        Text(
                            text       = "Updates",
                            fontWeight = FontWeight.Bold,
                            fontSize   = 14.sp,
                            modifier   = Modifier.align(Alignment.Start)
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        uiState.updates.take(5).forEach { update ->
                            Text(
                                text     = "• $update",
                                fontSize = 13.sp,
                                color    = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 2.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    Text(
                        text     = if (uiState.isConnected) "🟢 Live tracking active"
                        else "🔴 Connecting...",
                        fontSize = 12.sp,
                        color    = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}