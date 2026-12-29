package com.example.foodapp_android.data.repository


import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.model.Category
import com.example.foodapp_android.data.model.MenuItem
import javax.inject.Inject

class MenuRepository @Inject constructor(
    private val apiService: ApiService
) {
    suspend fun getCategories(): Result<List<Category>> {
        return try {
            val response = apiService.getCategories()
            if (response.isSuccessful)
                Result.success(response.body()?.categories ?: emptyList())
            else
                Result.failure(Exception("Failed: ${response.code()}"))
        } catch (e: Exception) { Result.failure(e) }
    }

    suspend fun getMenuItems(categoryId: String): Result<List<MenuItem>> {
        return try {
            val response = apiService.getMenuItems(categoryId)
            if (response.isSuccessful)
                Result.success(response.body()?.items ?: emptyList())
            else
                Result.failure(Exception("Failed: ${response.code()}"))
        } catch (e: Exception) { Result.failure(e) }
    }

    suspend fun searchMenuItems(query: String): Result<List<MenuItem>> {
        return try {
            val response = apiService.searchMenuItems(query)
            if (response.isSuccessful)
                Result.success(response.body()?.items ?: emptyList())
            else
                Result.failure(Exception("Failed: ${response.code()}"))
        } catch (e: Exception) { Result.failure(e) }
    }
}