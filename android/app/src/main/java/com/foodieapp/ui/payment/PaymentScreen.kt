package com.foodieapp.ui.payment

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.foodieapp.ui.theme.*
import com.foodieapp.util.Resource

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PaymentScreen(
    orderId: Int,
    onPaymentSuccess: () -> Unit,
    onBack: () -> Unit,
    viewModel: PaymentViewModel = hiltViewModel()
) {
    val paymentInit by viewModel.paymentInit.collectAsState()
    val paymentConfirm by viewModel.paymentConfirm.collectAsState()

    LaunchedEffect(orderId) {
        viewModel.initiatePayment(orderId)
    }

    LaunchedEffect(paymentConfirm) {
        if (paymentConfirm is Resource.Success) {
            onPaymentSuccess()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Payment") },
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
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center
        ) {
            when (val state = paymentInit) {
                is Resource.Loading, null -> {
                    CircularProgressIndicator(color = Primary)
                    Spacer(modifier = Modifier.height(16.dp))
                    Text("Initializing payment...")
                }
                is Resource.Error -> {
                    Icon(
                        Icons.Default.ErrorOutline,
                        contentDescription = null,
                        modifier = Modifier.size(64.dp),
                        tint = Red
                    )
                    Spacer(modifier = Modifier.height(16.dp))
                    Text(state.message, color = Red, textAlign = TextAlign.Center)
                    Spacer(modifier = Modifier.height(24.dp))
                    Button(
                        onClick = { viewModel.initiatePayment(orderId) },
                        colors = ButtonDefaults.buttonColors(containerColor = Primary)
                    ) {
                        Text("Retry")
                    }
                }
                is Resource.Success -> {
                    val payment = state.data

                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(16.dp),
                        elevation = CardDefaults.cardElevation(defaultElevation = 8.dp)
                    ) {
                        Column(
                            modifier = Modifier.padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally
                        ) {
                            Icon(
                                Icons.Default.Payment,
                                contentDescription = null,
                                modifier = Modifier.size(48.dp),
                                tint = Primary
                            )

                            Spacer(modifier = Modifier.height(16.dp))

                            Text(
                                "Order #$orderId",
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold
                            )

                            Spacer(modifier = Modifier.height(8.dp))

                            Text(
                                "\u20B9${payment.amount}",
                                style = MaterialTheme.typography.headlineLarge,
                                color = Primary,
                                fontWeight = FontWeight.Bold
                            )

                            Spacer(modifier = Modifier.height(8.dp))

                            Text(
                                "Payment Method: ${payment.paymentMethod.uppercase()}",
                                style = MaterialTheme.typography.bodyMedium,
                                color = GrayMedium
                            )

                            if (payment.transactionId != null) {
                                Spacer(modifier = Modifier.height(4.dp))
                                Text(
                                    "Transaction: ${payment.transactionId}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = GrayMedium
                                )
                            }

                            Spacer(modifier = Modifier.height(24.dp))

                            when (val confirmState = paymentConfirm) {
                                is Resource.Loading -> {
                                    CircularProgressIndicator(color = Primary)
                                    Spacer(modifier = Modifier.height(8.dp))
                                    Text("Processing payment...")
                                }
                                is Resource.Error -> {
                                    Text(confirmState.message, color = Red)
                                    Spacer(modifier = Modifier.height(12.dp))
                                    Button(
                                        onClick = { viewModel.confirmPayment(payment.paymentId) },
                                        colors = ButtonDefaults.buttonColors(containerColor = Primary),
                                        modifier = Modifier.fillMaxWidth()
                                    ) {
                                        Text("Retry Payment")
                                    }
                                }
                                else -> {
                                    Button(
                                        onClick = { viewModel.confirmPayment(payment.paymentId) },
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .height(50.dp),
                                        colors = ButtonDefaults.buttonColors(containerColor = Green),
                                        shape = RoundedCornerShape(12.dp)
                                    ) {
                                        Icon(Icons.Default.CreditCard, contentDescription = null)
                                        Spacer(modifier = Modifier.width(8.dp))
                                        Text("Pay Now", fontWeight = FontWeight.Bold)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
