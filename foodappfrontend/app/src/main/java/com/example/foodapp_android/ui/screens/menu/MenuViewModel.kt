package com.example.foodapp_android.ui.screens.menu

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.model.Category
import com.example.foodapp_android.data.model.MenuItem
import com.example.foodapp_android.data.repository.CartRepository
import com.example.foodapp_android.data.repository.MenuRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class MenuUiState(
    val isLoading: Boolean = false,
    val categories: List<Category> = emptyList(),
    val menuItems: List<MenuItem> = emptyList(),
    val selectedCategory: Category? = null,
    val errorMessage: String? = null,
    val cartItemCount: Int = 0,
    val successMessage: String? = null,
    val searchQuery: String = ""
)

@HiltViewModel
class MenuViewModel @Inject constructor(
    private val menuRepository: MenuRepository,
    private val cartRepository: CartRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(MenuUiState())
    val uiState: StateFlow<MenuUiState> = _uiState

    init {
        loadCategories()
        loadCartCount()
    }

    fun loadCategories() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            val result = menuRepository.getCategories()
            if (result.isSuccess) {
                val categories = result.getOrNull() ?: emptyList()
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    categories = categories
                )
                // Load first category items by default
                if (categories.isNotEmpty()) {
                    selectCategory(categories.first())
                }
            } else {
                _uiState.value = _uiState.value.copy(
                    isLoading = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun selectCategory(category: Category) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isLoading = true,
                selectedCategory = category
            )
            val result = menuRepository.getMenuItems(category.category_id)
            _uiState.value = if (result.isSuccess) {
                _uiState.value.copy(
                    isLoading = false,
                    menuItems = result.getOrNull() ?: emptyList()
                )
            } else {
                _uiState.value.copy(
                    isLoading = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun searchItems(query: String) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(
                isLoading = true,
                searchQuery = query
            )
            if (query.isBlank()) {
                // Reset to selected category
                _uiState.value.selectedCategory?.let { selectCategory(it) }
                return@launch
            }
            val result = menuRepository.searchMenuItems(query)
            _uiState.value = if (result.isSuccess) {
                _uiState.value.copy(
                    isLoading = false,
                    menuItems = result.getOrNull() ?: emptyList()
                )
            } else {
                _uiState.value.copy(
                    isLoading = false,
                    errorMessage = result.exceptionOrNull()?.message
                )
            }
        }
    }

    fun addToCart(item: MenuItem) {
        viewModelScope.launch {
            val result = cartRepository.addToCart(item, 1)
            if (result.isSuccess) {
                _uiState.value = _uiState.value.copy(
                    successMessage = "${item.name} added to cart!",
                    cartItemCount = _uiState.value.cartItemCount + 1
                )
            } else {
                _uiState.value = _uiState.value.copy(
                    errorMessage = "Failed to add to cart"
                )
            }
        }
    }

    private fun loadCartCount() {
        viewModelScope.launch {
            val result = cartRepository.getCart()
            if (result.isSuccess) {
                val count = result.getOrNull()?.cart?.item_count ?: 0  // ← use item_count!
                _uiState.value = _uiState.value.copy(cartItemCount = count)
            }
        }
    }

    fun clearMessages() {
        _uiState.value = _uiState.value.copy(
            errorMessage = null,
            successMessage = null
        )
    }
}