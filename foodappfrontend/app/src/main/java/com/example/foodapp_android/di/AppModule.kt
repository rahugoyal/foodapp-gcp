// di/AppModule.kt
package com.example.foodapp_android.di

import android.content.Context
import com.example.foodapp_android.data.api.ApiClient
import com.example.foodapp_android.data.api.ApiService
import com.example.foodapp_android.data.repository.AuthRepository
import com.example.foodapp_android.data.repository.CartRepository
import com.example.foodapp_android.data.repository.MenuRepository
import com.example.foodapp_android.data.repository.OrderRepository
import com.example.foodapp_android.data.repository.PaymentRepository
import com.example.foodapp_android.utils.TokenManager
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AppModule {

    @Provides
    @Singleton
    fun provideTokenManager(
        @ApplicationContext context: Context
    ): TokenManager {
        return TokenManager(context)
    }

    @Provides
    @Singleton
    fun provideOkHttpClient(
        tokenManager: TokenManager
    ): OkHttpClient {
        return ApiClient.provideOkHttpClient(tokenManager)
    }

    @Provides
    @Singleton
    fun provideRetrofit(
        okHttpClient: OkHttpClient
    ): Retrofit {
        return ApiClient.provideRetrofit(okHttpClient)
    }

    @Provides
    @Singleton
    fun provideApiService(
        retrofit: Retrofit
    ): ApiService {
        return ApiClient.provideApiService(retrofit)
    }

    @Provides
    @Singleton
    fun provideAuthRepository(
        apiService: ApiService,
        tokenManager: TokenManager
    ): AuthRepository {
        return AuthRepository(apiService, tokenManager)
    }

    @Provides
    @Singleton
    fun provideMenuRepository(
        apiService: ApiService
    ): MenuRepository {
        return MenuRepository(apiService)
    }

    @Provides
    @Singleton
    fun provideCartRepository(
        apiService: ApiService,
        tokenManager: TokenManager
    ): CartRepository {
        return CartRepository(apiService, tokenManager)
    }

    @Provides
    @Singleton
    fun provideOrderRepository(
        apiService: ApiService,
        tokenManager: TokenManager
    ): OrderRepository {
        return OrderRepository(apiService, tokenManager)
    }

    @Provides
    @Singleton
    fun providePaymentRepository(
        apiService: ApiService,
        tokenManager: TokenManager
    ): PaymentRepository {
        return PaymentRepository(apiService, tokenManager)
    }
}