package com.example.foodapp_android.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val DarkColorScheme = darkColorScheme(
    primary = CoralPrimary,
    onPrimary = Color.White,
    primaryContainer = Color(0xFF4A1B0A),
    onPrimaryContainer = Color(0xFFFFDBD0),
    secondary = AmberSecondary,
    onSecondary = Color(0xFF2E1E00),
    secondaryContainer = Color(0xFF473200),
    onSecondaryContainer = Color(0xFFFFE4A8),
    background = DarkBackground,
    onBackground = DarkTextPrimary,
    surface = DarkSurface,
    onSurface = DarkTextPrimary,
    surfaceVariant = DarkSurfaceVariant,
    onSurfaceVariant = DarkTextSecondary,
    outline = DarkOutline,
    error = NonVegRed,
    onError = Color.White,
)

private val LightColorScheme = lightColorScheme(
    primary = CoralPrimary,
    onPrimary = Color.White,
    primaryContainer = CoralContainer,
    onPrimaryContainer = OnCoralContainer,
    secondary = AmberSecondary,
    onSecondary = Color(0xFF2E1E00),
    secondaryContainer = AmberContainer,
    onSecondaryContainer = OnAmberContainer,
    background = LightBackground,
    onBackground = LightTextPrimary,
    surface = LightSurface,
    onSurface = LightTextPrimary,
    surfaceVariant = LightSurfaceVariant,
    onSurfaceVariant = LightTextSecondary,
    outline = LightOutline,
    error = NonVegRed,
    onError = Color.White,
)

/**
 * Uses the brand Coral Feast palette consistently across all Android versions
 * (dynamicColor disabled by default so the food-app identity stays crisp).
 */
@Composable
fun FoodappandroidTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val colorScheme = if (darkTheme) DarkColorScheme else LightColorScheme

    MaterialTheme(
        colorScheme = colorScheme,
        typography = Typography,
        content = content
    )
}
