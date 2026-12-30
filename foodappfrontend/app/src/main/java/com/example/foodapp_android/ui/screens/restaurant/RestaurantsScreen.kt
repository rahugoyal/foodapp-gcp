package com.example.foodapp_android.ui.screens.restaurant

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import coil.compose.AsyncImage
import com.example.foodapp_android.ui.components.DietaryIndicator
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

/**
 * Coral Feast Restaurant Discovery screen backed by GET /api/menu/restaurants.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RestaurantsScreen(
    onBack: () -> Unit,
    onSelectRestaurant: (String) -> Unit = {},
    viewModel: RestaurantsViewModel = hiltViewModel()
) {
    val state by viewModel.uiState.collectAsState()
    var query by remember { mutableStateOf("") }
    var vegOnly by remember { mutableStateOf(false) }
    var topRatedOnly by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Restaurants", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            OutlinedTextField(
                value = query,
                onValueChange = {
                    query = it
                    viewModel.loadRestaurants(it, vegOnly, if (topRatedOnly) 4.5 else 0.0)
                },
                placeholder = { Text("Search restaurants or cuisines...") },
                leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null, tint = CoralPrimary) },
                singleLine = true,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surface
                )
            )

            LazyRow(
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                item {
                    FilterChip(
                        selected = vegOnly,
                        onClick = {
                            vegOnly = !vegOnly
                            viewModel.loadRestaurants(query, vegOnly, if (topRatedOnly) 4.5 else 0.0)
                        },
                        label = { Text("Pure Veg") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = VegGreenContainer,
                            selectedLabelColor = VegGreen
                        )
                    )
                }
                item {
                    FilterChip(
                        selected = topRatedOnly,
                        onClick = {
                            topRatedOnly = !topRatedOnly
                            viewModel.loadRestaurants(query, vegOnly, if (topRatedOnly) 4.5 else 0.0)
                        },
                        label = { Text("Rating 4.5+") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = AmberContainer,
                            selectedLabelColor = OnAmberContainer
                        )
                    )
                }
            }

            when {
                state.loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = CoralPrimary)
                }

                state.error != null -> Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                    Text(state.error.orEmpty(), color = NonVegRed)
                }

                state.restaurants.isEmpty() -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Text("No restaurants match your filters", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }

                else -> LazyColumn(
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    items(state.restaurants, key = { it.restaurantId }) { r ->
                        RestaurantCard(r = r, onClick = { onSelectRestaurant(r.restaurantId) })
                    }
                }
            }
        }
    }
}

@Composable
private fun RestaurantCard(r: RestaurantItem, onClick: () -> Unit) {
    FoodAppCard(modifier = Modifier.clickable { onClick() }) {
        Column(Modifier.fillMaxWidth().padding(12.dp)) {
            if (r.imageUrl.isNotBlank()) {
                AsyncImage(
                    model = r.imageUrl,
                    contentDescription = r.name,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(140.dp)
                        .clip(RoundedCornerShape(12.dp)),
                    contentScale = ContentScale.Crop
                )
                Spacer(Modifier.height(10.dp))
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                    DietaryIndicator(isVeg = r.isVegOnly)
                    Spacer(Modifier.width(6.dp))
                    Text(r.name, style = MaterialTheme.typography.titleLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                StatusPill("★ ${r.rating}", VegGreenContainer, VegGreen)
            }

            Spacer(Modifier.height(4.dp))
            Text(r.cuisine, style = MaterialTheme.typography.labelMedium, color = CoralPrimary)
            if (r.description.isNotBlank()) {
                Spacer(Modifier.height(2.dp))
                Text(r.description, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2)
            }
            Spacer(Modifier.height(8.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    StatusPill("⏱ ${r.deliveryTime} min", MaterialTheme.colorScheme.surfaceVariant, MaterialTheme.colorScheme.onSurfaceVariant)
                    if (r.address.isNotBlank()) {
                        StatusPill(r.address.substringBefore(","), CoralContainer, CoralPrimary)
                    }
                }
                Text(
                    text = "Book Table →",
                    style = MaterialTheme.typography.labelLarge,
                    color = CoralPrimary
                )
            }
        }
    }
}
