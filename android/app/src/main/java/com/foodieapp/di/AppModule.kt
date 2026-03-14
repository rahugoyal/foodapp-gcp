package com.foodieapp.di

import android.content.Context
import com.foodieapp.BuildConfig
import com.foodieapp.data.api.AuthInterceptor
import com.foodieapp.data.api.FoodieApi
import com.foodieapp.data.api.WebSocketManager
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.TokenManager
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AppModule {

    @Provides
    @Singleton
    fun provideTokenManager(@ApplicationContext context: Context): TokenManager {
        return TokenManager(context)
    }

    @Provides
    @Singleton
    fun provideOkHttpClient(tokenManager: TokenManager): OkHttpClient {
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BODY
        }
        return OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokenManager))
            .addInterceptor(logging)
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient): Retrofit {
        return Retrofit.Builder()
            .baseUrl(BuildConfig.BASE_URL + "/")
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
    }

    @Provides
    @Singleton
    fun provideFoodieApi(retrofit: Retrofit): FoodieApi {
        return retrofit.create(FoodieApi::class.java)
    }

    @Provides
    @Singleton
    fun provideWebSocketManager(client: OkHttpClient): WebSocketManager {
        return WebSocketManager(client)
    }

    @Provides
    @Singleton
    fun provideFoodieRepository(api: FoodieApi, tokenManager: TokenManager): FoodieRepository {
        return FoodieRepository(api, tokenManager)
    }
}
