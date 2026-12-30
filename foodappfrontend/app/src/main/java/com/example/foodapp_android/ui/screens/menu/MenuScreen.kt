package com.example.foodapp_android.ui.screens.menu

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.filled.Storefront
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import coil.compose.AsyncImage
import com.example.foodapp_android.data.model.MenuItem
import com.example.foodapp_android.ui.components.DietaryIndicator
import com.example.foodapp_android.ui.components.FoodAppCard
import com.example.foodapp_android.ui.components.StatusPill
import com.example.foodapp_android.ui.theme.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MenuScreen(
    onNavigateToCart: () -> Unit,
    onNavigateToProfile: () -> Unit,
    onNavigateToRestaurants: () -> Unit = {},
    viewModel: MenuViewModel = hiltViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    val snackbarHostState = remember { SnackbarHostState() }
    var searchQuery by remember { mutableStateOf("") }
    var vegOnly by remember { mutableStateOf(false) }
    var sortOption by remember { mutableStateOf("default") }

    // Refresh cart count whenever user returns to Menu (e.g. after placing an order)
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                viewModel.loadCartCount()
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    // Clear only errors via snackbar — floating cart bar already confirms item adds!
    LaunchedEffect(uiState.errorMessage) {
        uiState.errorMessage?.let {
            snackbarHostState.showSnackbar(it)
            viewModel.clearMessages()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            text = "FoodApp",
                            style = MaterialTheme.typography.headlineMedium,
                            color = CoralPrimary
                        )
                        Text(
                            text = "Fresh dishes delivered fast",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                actions = {
                    IconButton(onClick = onNavigateToRestaurants) {
                        Icon(Icons.Filled.Storefront, contentDescription = "Restaurants", tint = CoralPrimary)
                    }
                    IconButton(onClick = onNavigateToProfile) {
                        Icon(Icons.Filled.Person, contentDescription = "Profile")
                    }
                    BadgedBox(
                        badge = {
                            if (uiState.cartItemCount > 0) {
                                Badge(containerColor = CoralPrimary, contentColor = Color.White) {
                                    Text(uiState.cartItemCount.toString())
                                }
                            }
                        }
                    ) {
                        IconButton(onClick = onNavigateToCart) {
                            Icon(Icons.Filled.ShoppingCart, contentDescription = "Cart")
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            if (uiState.cartItemCount > 0) {
                Surface(
                    color = CoralPrimary,
                    shape = RoundedCornerShape(14.dp),
                    shadowElevation = 6.dp,
                    modifier = Modifier
                        .fillMaxWidth()
                        .navigationBarsPadding()
                        .padding(horizontal = 16.dp, vertical = 10.dp)
                        .clickable { onNavigateToCart() }
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            text = "${uiState.cartItemCount} item(s) in cart",
                            color = Color.White,
                            fontWeight = FontWeight.Bold
                        )
                        Text(
                            text = "View Cart →",
                            color = Color.White,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }
            }
        }
    ) { paddingValues ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues)
        ) {
            // Search bar
            OutlinedTextField(
                value = searchQuery,
                onValueChange = {
                    searchQuery = it
                    viewModel.searchItems(it)
                },
                placeholder = { Text("Search biryani, pizza, dosa...") },
                leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null, tint = CoralPrimary) },
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                singleLine = true,
                shape = RoundedCornerShape(14.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surface
                )
            )

            // Category chips
            if (uiState.categories.isNotEmpty()) {
                LazyRow(
                    modifier = Modifier.padding(vertical = 4.dp),
                    contentPadding = PaddingValues(horizontal = 16.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(uiState.categories) { category ->
                        val selected = uiState.selectedCategory?.category_id == category.category_id
                        FilterChip(
                            selected = selected,
                            onClick = { viewModel.selectCategory(category) },
                            label = { Text(category.name) },
                            colors = FilterChipDefaults.filterChipColors(
                                selectedContainerColor = CoralContainer,
                                selectedLabelColor = CoralPrimary
                            )
                        )
                    }
                }
            }

            // Native Filter & Sort bar (client-side, instant, zero API calls)
            LazyRow(
                modifier = Modifier.padding(bottom = 4.dp),
                contentPadding = PaddingValues(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                item {
                    FilterChip(
                        selected = vegOnly,
                        onClick = { vegOnly = !vegOnly },
                        label = { Text("Veg Only") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = VegGreenContainer,
                            selectedLabelColor = VegGreen
                        )
                    )
                }
                item {
                    FilterChip(
                        selected = sortOption == "price_asc",
                        onClick = { sortOption = if (sortOption == "price_asc") "default" else "price_asc" },
                        label = { Text("Price: Low → High") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = AmberContainer,
                            selectedLabelColor = OnAmberContainer
                        )
                    )
                }
                item {
                    FilterChip(
                        selected = sortOption == "price_desc",
                        onClick = { sortOption = if (sortOption == "price_desc") "default" else "price_desc" },
                        label = { Text("Price: High → Low") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = AmberContainer,
                            selectedLabelColor = OnAmberContainer
                        )
                    )
                }
                item {
                    FilterChip(
                        selected = sortOption == "fastest",
                        onClick = { sortOption = if (sortOption == "fastest") "default" else "fastest" },
                        label = { Text("Fastest") },
                        colors = FilterChipDefaults.filterChipColors(
                            selectedContainerColor = InfoBlueContainer,
                            selectedLabelColor = InfoBlue
                        )
                    )
                }
            }

            val displayedItems = remember(uiState.menuItems, vegOnly, sortOption) {
                val filtered = if (vegOnly) uiState.menuItems.filter { it.is_veg } else uiState.menuItems
                when (sortOption) {
                    "price_asc" -> filtered.sortedBy { it.price }
                    "price_desc" -> filtered.sortedByDescending { it.price }
                    "fastest" -> filtered.sortedBy { it.prep_time ?: Int.MAX_VALUE }
                    else -> filtered
                }
            }

            when {
                uiState.isLoading -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = CoralPrimary)
                    }
                }

                displayedItems.isEmpty() -> {
                    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("🍽️", fontSize = 48.sp)
                            Spacer(Modifier.height(8.dp))
                            Text("No dishes found", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }

                else -> {
                    LazyColumn(
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        item {
                            // Promo hero banner
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(16.dp))
                                    .background(Brush.horizontalGradient(listOf(CoralPrimary, CoralPrimaryDark)))
                                    .padding(16.dp)
                            ) {
                                Column {
                                    StatusPill(
                                        text = "LIMITED OFFER",
                                        containerColor = AmberSecondary,
                                        contentColor = Color(0xFF2E1E00)
                                    )
                                    Spacer(Modifier.height(8.dp))
                                    Text(
                                        text = "50% OFF your first order",
                                        style = MaterialTheme.typography.headlineMedium,
                                        color = Color.White
                                    )
                                    Text(
                                        text = "Hot meals & instant AI support at checkout",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = Color.White.copy(alpha = 0.9f)
                                    )
                                }
                            }
                        }

                        items(displayedItems) { item ->
                            MenuItemCard(
                                item = item,
                                onAddToCart = { viewModel.addToCart(item) }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun MenuItemCard(
    item: MenuItem,
    onAddToCart: () -> Unit
) {
    FoodAppCard {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            AsyncImage(
                model = item.image_url ?: "https://via.placeholder.com/100",
                contentDescription = item.name,
                modifier = Modifier
                    .size(88.dp)
                    .clip(RoundedCornerShape(12.dp)),
                contentScale = ContentScale.Crop
            )

            Spacer(modifier = Modifier.width(12.dp))

            Column(modifier = Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    DietaryIndicator(isVeg = item.is_veg)
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                        text = item.name,
                        style = MaterialTheme.typography.titleLarge,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = item.description ?: "",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.height(6.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = "₹${item.price}",
                        style = MaterialTheme.typography.titleLarge,
                        color = CoralPrimary
                    )
                    item.prep_time?.let {
                        Spacer(modifier = Modifier.width(8.dp))
                        StatusPill(
                            text = "⏱ ${it}m",
                            containerColor = MaterialTheme.colorScheme.surfaceVariant,
                            contentColor = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.width(8.dp))

            OutlinedButton(
                onClick = onAddToCart,
                enabled = item.is_available,
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, if (item.is_available) CoralPrimary else MaterialTheme.colorScheme.outline),
                colors = ButtonDefaults.outlinedButtonColors(contentColor = CoralPrimary),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp)
            ) {
                Text(
                    text = if (item.is_available) "+ ADD" else "N/A",
                    fontWeight = FontWeight.Bold
                )
            }
        }
    }
}
