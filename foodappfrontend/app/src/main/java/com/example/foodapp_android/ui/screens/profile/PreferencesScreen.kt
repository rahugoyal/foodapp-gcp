package com.example.foodapp_android.ui.screens.profile

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.PrimaryActionButton
import com.example.foodapp_android.ui.theme.*

/**
 * Consented, editable, deletable long-term Food Preferences screen
 * backed by Phase 3's GET / PUT / DELETE /api/users/preferences API.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PreferencesScreen(
    onBack: () -> Unit,
    viewModel: PreferencesViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    val diets = listOf("veg" to "Veg", "non_veg" to "Non-Veg", "vegan" to "Vegan", "jain" to "Jain")
    val spices = listOf("mild" to "Mild", "medium" to "Medium", "spicy" to "Spicy")

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Food Preferences", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                    }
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

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            FoodAppCard {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Dietary Preference", style = MaterialTheme.typography.titleLarge)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        diets.forEach { (key, label) ->
                            FilterChip(
                                selected = state.dietaryType == key,
                                onClick = { viewModel.updateDietary(key) },
                                label = { Text(label) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = CoralContainer,
                                    selectedLabelColor = CoralPrimary
                                )
                            )
                        }
                    }
                }
            }

            FoodAppCard {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Spice Level", style = MaterialTheme.typography.titleLarge)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        spices.forEach { (key, label) ->
                            FilterChip(
                                selected = state.spiceLevel == key,
                                onClick = { viewModel.updateSpice(key) },
                                label = { Text(label) },
                                colors = FilterChipDefaults.filterChipColors(
                                    selectedContainerColor = AmberContainer,
                                    selectedLabelColor = OnAmberContainer
                                )
                            )
                        }
                    }
                }
            }

            FoodAppCard {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("Taste & Budget", style = MaterialTheme.typography.titleLarge)
                    OutlinedTextField(
                        value = state.favoriteCuisines,
                        onValueChange = viewModel::updateCuisines,
                        label = { Text("Favorite cuisines (comma-separated)") },
                        placeholder = { Text("biryani, south indian, pizza") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )
                    OutlinedTextField(
                        value = state.allergens,
                        onValueChange = viewModel::updateAllergens,
                        label = { Text("Allergens to avoid") },
                        placeholder = { Text("peanuts, dairy, shellfish") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )
                    OutlinedTextField(
                        value = state.budgetInr,
                        onValueChange = viewModel::updateBudget,
                        label = { Text("Typical meal budget (₹)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp)
                    )
                }
            }

            state.message?.let {
                Surface(color = VegGreenContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                    Text(it, color = VegGreen, modifier = Modifier.padding(12.dp))
                }
            }
            state.error?.let {
                Surface(color = NonVegRedContainer, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                    Text(it, color = NonVegRed, modifier = Modifier.padding(12.dp))
                }
            }

            PrimaryActionButton(
                text = "Save Preferences",
                onClick = viewModel::save,
                loading = state.saving
            )

            TextButton(
                onClick = viewModel::clearPreferences,
                enabled = !state.saving,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("Delete My Saved Preferences", color = NonVegRed)
            }
        }
    }
}
