// ui/screens/payment/PaymentScreen.kt
package com.example.foodapp_android.ui.screens.payment

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Error
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PaymentScreen(
    orderId: String,
    totalAmount: Double,
    onPaymentSuccess: (String) -> Unit,
    onNavigateBack: () -> Unit,
    viewModel: PaymentViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Payment", fontWeight = FontWeight.Bold) },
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
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            FoodAppCard {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(20.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Order Summary", style = MaterialTheme.typography.headlineMedium)
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("Order ID", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("#${orderId.takeLast(8).uppercase()}", fontWeight = FontWeight.SemiBold)
                    }
                    HorizontalDivider(color = MaterialTheme.colorScheme.outline)
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("Amount Payable", style = MaterialTheme.typography.titleLarge)
                        Text("₹$totalAmount", style = MaterialTheme.typography.headlineMedium, color = CoralPrimary)
                    }
                }
            }

            when (uiState.currentStep) {
                PaymentStep.SUCCESS -> {
                    Surface(
                        color = VegGreenContainer,
                        shape = RoundedCornerShape(16.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Icon(Icons.Filled.CheckCircle, contentDescription = null, tint = VegGreen, modifier = Modifier.size(64.dp))
                            Spacer(Modifier.height(10.dp))
                            Text("Order Confirmed!", style = MaterialTheme.typography.headlineMedium, color = VegGreen)
                            Spacer(Modifier.height(4.dp))
                            Text(
                                "Payment successful! Tap below to track your order live.",
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }

                PaymentStep.FAILED -> {
                    Surface(
                        color = NonVegRedContainer,
                        shape = RoundedCornerShape(16.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Icon(Icons.Filled.Error, contentDescription = null, tint = NonVegRed, modifier = Modifier.size(64.dp))
                            Spacer(Modifier.height(10.dp))
                            Text("Payment Failed", style = MaterialTheme.typography.headlineMedium, color = NonVegRed)
                            Spacer(Modifier.height(4.dp))
                            Text(uiState.errorMessage ?: "Something went wrong", color = NonVegRed)
                        }
                    }
                }

                else -> {}
            }

            Spacer(modifier = Modifier.weight(1f))

            when (uiState.currentStep) {
                PaymentStep.CONFIRM -> PrimaryActionButton(
                    text = "Confirm & Pay ₹$totalAmount",
                    onClick = { viewModel.processPayment(orderId, totalAmount) }
                )

                PaymentStep.PROCESSING -> PrimaryActionButton(
                    text = "Processing Payment...",
                    onClick = {},
                    loading = true
                )

                PaymentStep.FAILED -> Button(
                    onClick = { viewModel.retry() },
                    modifier = Modifier.fillMaxWidth().height(52.dp),
                    shape = RoundedCornerShape(12.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = NonVegRed, contentColor = Color.White)
                ) {
                    Text("Try Again", fontWeight = FontWeight.Bold)
                }

                PaymentStep.SUCCESS -> PrimaryActionButton(
                    text = "Track Order Live",
                    onClick = { onPaymentSuccess(orderId) }
                )

                else -> {}
            }
        }
    }
}
