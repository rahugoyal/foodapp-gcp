package com.example.foodapp_android.ui.screens.rewards

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RewardsScreen(
    onBack: () -> Unit,
    viewModel: RewardsViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    val progress = (state.lifetimePoints.toFloat() / state.nextTierTarget.coerceAtLeast(1)).coerceIn(0f, 1f)

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Rewards & Loyalty", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.Filled.ArrowBack, contentDescription = "Back") }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { padding ->
        if (state.loading) {
            Box(Modifier.fillMaxSize().padding(padding), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = CoralPrimary)
            }
            return@Scaffold
        }

        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            item {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(20.dp))
                        .background(Brush.linearGradient(listOf(CoralPrimary, AmberSecondary)))
                        .padding(20.dp)
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("Available Points", color = Color.White.copy(alpha = 0.9f), style = MaterialTheme.typography.titleMedium)
                            StatusPill("${state.tier} TIER", Color.White.copy(alpha = 0.25f), Color.White)
                        }
                        Text(
                            text = "${state.pointsBalance} pts",
                            style = MaterialTheme.typography.displayLarge,
                            color = Color.White
                        )
                        LinearProgressIndicator(
                            progress = { progress },
                            modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(99.dp)),
                            color = Color.White,
                            trackColor = Color.White.copy(alpha = 0.3f)
                        )
                        Text(
                            text = "${state.lifetimePoints} / ${state.nextTierTarget} lifetime pts • 10 pts per ₹100 ordered",
                            style = MaterialTheme.typography.labelSmall,
                            color = Color.White.copy(alpha = 0.9f)
                        )
                    }
                }
            }

            item {
                PrimaryActionButton(
                    text = "Redeem 50 pts → ₹50 Off Coupon",
                    onClick = { viewModel.redeem(50) },
                    enabled = state.pointsBalance >= 50,
                    loading = state.redeeming
                )
            }

            state.message?.let { msg ->
                item {
                    Surface(color = VegGreenContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                        Text(msg, color = VegGreen, modifier = Modifier.padding(12.dp))
                    }
                }
            }

            state.error?.let { err ->
                item {
                    Surface(color = NonVegRedContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                        Text(err, color = NonVegRed, modifier = Modifier.padding(12.dp))
                    }
                }
            }

            item { Text("Points History", style = MaterialTheme.typography.titleLarge) }

            items(state.transactions, key = { it.txId }) { tx ->
                FoodAppCard {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(14.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text(tx.reason, style = MaterialTheme.typography.titleMedium)
                            Text(tx.createdAt.take(16).replace("T", " "), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        val pos = tx.pointsDelta >= 0
                        StatusPill(
                            text = if (pos) "+${tx.pointsDelta}" else "${tx.pointsDelta}",
                            containerColor = if (pos) VegGreenContainer else NonVegRedContainer,
                            contentColor = if (pos) VegGreen else NonVegRed
                        )
                    }
                }
            }
        }
    }
}
