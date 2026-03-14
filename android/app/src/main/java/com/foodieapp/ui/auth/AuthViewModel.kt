package com.foodieapp.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.foodieapp.data.model.TokenResponse
import com.foodieapp.data.repository.FoodieRepository
import com.foodieapp.util.Resource
import com.foodieapp.util.TokenManager
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class AuthViewModel @Inject constructor(
    private val repository: FoodieRepository,
    private val tokenManager: TokenManager
) : ViewModel() {

    val isLoggedIn = tokenManager.getToken().map { it != null }
    val userRole = tokenManager.getUserRole()

    private val _loginState = MutableStateFlow<Resource<TokenResponse>?>(null)
    val loginState: StateFlow<Resource<TokenResponse>?> = _loginState

    private val _registerState = MutableStateFlow<Resource<TokenResponse>?>(null)
    val registerState: StateFlow<Resource<TokenResponse>?> = _registerState

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _loginState.value = Resource.Loading
            _loginState.value = repository.login(email, password)
        }
    }

    fun register(name: String, email: String, password: String, phone: String, role: String = "customer") {
        viewModelScope.launch {
            _registerState.value = Resource.Loading
            _registerState.value = repository.register(name, email, password, phone, role)
        }
    }

    fun logout() {
        viewModelScope.launch {
            repository.logout()
        }
    }
}
