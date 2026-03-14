package com.foodieapp.ui.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.Category
import com.foodieapp.data.model.FoodItem
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class HomeViewModel @Inject constructor(
    private val repository: FoodieRepository
) : ViewModel() {

    private val _categories = MutableStateFlow<Resource<List<Category>>>(Resource.Loading)
    val categories: StateFlow<Resource<List<Category>>> = _categories

    private val _popularItems = MutableStateFlow<Resource<List<FoodItem>>>(Resource.Loading)
    val popularItems: StateFlow<Resource<List<FoodItem>>> = _popularItems

    private val _foodItems = MutableStateFlow<Resource<List<FoodItem>>>(Resource.Loading)
    val foodItems: StateFlow<Resource<List<FoodItem>>> = _foodItems

    private val _addToCartState = MutableStateFlow<Resource<Unit>?>(null)
    val addToCartState: StateFlow<Resource<Unit>?> = _addToCartState

    init {
        loadCategories()
        loadPopularItems()
    }

    fun loadCategories() {
        viewModelScope.launch {
            _categories.value = Resource.Loading
            _categories.value = repository.getCategories()
        }
    }

    private fun loadPopularItems() {
        viewModelScope.launch {
            _popularItems.value = Resource.Loading
            _popularItems.value = repository.getFoodItems()
        }
    }

    fun loadFoodItems(categoryId: Int? = null, search: String? = null, isVeg: Boolean? = null) {
        viewModelScope.launch {
            _foodItems.value = Resource.Loading
            _foodItems.value = repository.getFoodItems(categoryId, search, isVeg)
        }
    }

    fun addToCart(foodItemId: Int) {
        viewModelScope.launch {
            _addToCartState.value = Resource.Loading
            val result = repository.addToCart(foodItemId, 1)
            _addToCartState.value = when (result) {
                is Resource.Success -> Resource.Success(Unit)
                is Resource.Error -> Resource.Error(result.message)
                is Resource.Loading -> Resource.Loading
            }
        }
    }
}
