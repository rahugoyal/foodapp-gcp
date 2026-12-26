// data/model/Cart.kt
package com.example.foodapp_android.data.model

data class CartItem(
    val item_id: String,
    val name: String,
    val price: Double,
    val quantity: Int,
    val is_veg: Boolean = true
)

data class CartData(
    val items: Map<String, CartItem> = emptyMap(),  // ← Map not List!
    val total: Double = 0.0,                         // ← total not total_amount!
    val item_count: Int = 0
)

data class Cart(
    val user_id: String,
    val cart: CartData,
    val expires_in: String? = null
) {
    // Helper to get items as list
    val itemsList: List<CartItem>
        get() = cart.items.values.toList()

    // Helper to get total
    val totalAmount: Double
        get() = cart.total
}

data class AddToCartRequest(
    val user_id: String,
    val item_id: String,
    val name: String,
    val price: Double,
    val quantity: Int = 1,
    val is_veg: Boolean = true
)

data class UpdateCartRequest(
    val user_id: String,
    val item_id: String,
    val quantity: Int
)

data class RemoveCartRequest(
    val user_id: String,
    val item_id: String
)