// ui/screens/auth/AuthViewModel.kt
package com.example.foodapp_android.ui.screens.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.foodapp_android.data.repository.AuthRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

data class AuthUiState(
    val isLoading: Boolean = false,
    val isSuccess: Boolean = false,
    val errorMessage: String? = null
)

@HiltViewModel
class AuthViewModel @Inject constructor(
    private val authRepository: AuthRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _uiState.value = AuthUiState(isLoading = true)
            val result = authRepository.login(email, password)
            _uiState.value = if (result.isSuccess) {
                AuthUiState(isSuccess = true)
            } else {
                AuthUiState(errorMessage = result.exceptionOrNull()?.message ?: "Login failed")
            }
        }
    }

    fun register(name: String, email: String, password: String, phone: String) {
        viewModelScope.launch {
            _uiState.value = AuthUiState(isLoading = true)

            // Step 1: Register
            val registerResult = authRepository.register(name, email, password, phone)

            if (registerResult.isFailure) {
                _uiState.value = AuthUiState(
                    errorMessage = registerResult.exceptionOrNull()?.message ?: "Registration failed"
                )
                return@launch
            }

            // Step 2: Auto login after register
            val loginResult = authRepository.login(email, password)
            _uiState.value = if (loginResult.isSuccess) {
                AuthUiState(isSuccess = true)
            } else {
                AuthUiState(
                    errorMessage = "Registered! Please login manually."
                )
            }
        }
    }

    fun clearError() {
        _uiState.value = _uiState.value.copy(errorMessage = null)
    }
}