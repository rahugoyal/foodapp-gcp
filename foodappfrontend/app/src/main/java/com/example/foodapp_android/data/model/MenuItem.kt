package com.example.foodapp_android.data.model
data class Category(
    val category_id: String,
    val name: String,
    val description: String? = null,
    val image_url: String? = null
)

data class MenuItem(
    val item_id: String,
    val category_id: String,
    val name: String,
    val description: String?,
    val price: Double,
    val is_available: Boolean,
    val is_veg: Boolean,
    val prep_time: Int? = null,
    val image_url: String?
)

// ── ADD THESE ──────────────────────────────────────
data class CategoriesResponse(
    val source: String? = null,
    val categories: List<Category>
)

data class MenuItemsResponse(
    val source: String? = null,
    val category: String? = null,
    val count: Int? = null,
    val items: List<MenuItem>
)

data class SearchResponse(
    val query: String? = null,
    val count: Int? = null,
    val items: List<MenuItem>
)