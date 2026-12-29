package com.example.foodapp_android.ui.screens.booking

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Remove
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
fun TableBookingScreen(
    restaurantId: String,
    onBack: () -> Unit,
    viewModel: TableBookingViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    LaunchedEffect(restaurantId) { viewModel.initRestaurant(restaurantId) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Book a Table", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.Filled.ArrowBack, contentDescription = "Back") }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            FoodAppCard {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    val today = remember { java.time.LocalDate.now() }
                    val dates = remember(today) {
                        listOf(
                            today.toString() to "Today",
                            today.plusDays(1).toString() to "Tomorrow",
                            today.plusDays(2).toString() to today.plusDays(2).dayOfWeek.name.take(3).lowercase().replaceFirstChar { it.uppercase() },
                            today.plusDays(3).toString() to today.plusDays(3).dayOfWeek.name.take(3).lowercase().replaceFirstChar { it.uppercase() }
                        )
                    }

                    Text("Reserve Your Slot • ${state.bookingDate}", style = MaterialTheme.typography.titleLarge)

                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(dates) { (iso, label) ->
                            FilterChip(
                                selected = state.bookingDate == iso,
                                onClick = { viewModel.selectDate(iso) },
                                label = { Text(label) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = CoralContainer,
                                    selectedLabelColor = CoralPrimary
                                )
                            )
                        }
                    }

                    OutlinedTextField(
                        value = state.guestName,
                        onValueChange = viewModel::updateGuestName,
                        label = { Text("Guest Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("Party Size", style = MaterialTheme.typography.titleMedium)
                        Surface(color = CoralContainer, shape = RoundedCornerShape(10.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                IconButton(onClick = { viewModel.updatePartySize(-1) }) {
                                    Icon(Icons.Filled.Remove, contentDescription = "Decrease", tint = CoralPrimary)
                                }
                                Text("${state.partySize} Guests", fontWeight = FontWeight.Bold, color = CoralPrimary)
                                IconButton(onClick = { viewModel.updatePartySize(1) }) {
                                    Icon(Icons.Filled.Add, contentDescription = "Increase", tint = CoralPrimary)
                                }
                            }
                        }
                    }

                    Text("Time Slot", style = MaterialTheme.typography.titleMedium)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(state.slots) { slot ->
                            FilterChip(
                                selected = state.selectedSlot == slot.timeSlot,
                                enabled = slot.available,
                                onClick = { viewModel.selectSlot(slot.timeSlot) },
                                label = { Text(if (slot.available) slot.timeSlot else "${slot.timeSlot} (Full)") },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = CoralContainer,
                                    selectedLabelColor = CoralPrimary
                                )
                            )
                        }
                    }

                    state.message?.let {
                        Surface(color = VegGreenContainer, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                            Text(it, color = VegGreen, modifier = Modifier.padding(12.dp))
                        }
                    }
                    state.error?.let {
                        Surface(color = NonVegRedContainer, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                            Text(it, color = NonVegRed, modifier = Modifier.padding(12.dp))
                        }
                    }

                    PrimaryActionButton(
                        text = "Confirm Reservation",
                        onClick = viewModel::bookTable,
                        loading = state.booking
                    )
                }
            }

            if (state.myBookings.isNotEmpty()) {
                Text("My Bookings", style = MaterialTheme.typography.titleLarge)
                state.myBookings.forEach { b ->
                    FoodAppCard {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(14.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(Modifier.weight(1f)) {
                                Text(b.restaurantName, style = MaterialTheme.typography.titleMedium)
                                Text("${b.bookingDate} • ${b.timeSlot} • ${b.partySize} guests", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Spacer(Modifier.height(4.dp))
                                StatusPill(
                                    text = b.status,
                                    containerColor = if (b.status == "CONFIRMED") VegGreenContainer else NonVegRedContainer,
                                    contentColor = if (b.status == "CONFIRMED") VegGreen else NonVegRed
                                )
                            }
                            if (b.status == "CONFIRMED") {
                                TextButton(onClick = { viewModel.cancelBooking(b.bookingId) }) {
                                    Text("Cancel", color = NonVegRed)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
