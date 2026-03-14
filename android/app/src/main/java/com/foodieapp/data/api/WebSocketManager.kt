package com.foodieapp.data.api

import android.util.Log
import com.foodieapp.BuildConfig
import com.google.gson.Gson
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.receiveAsFlow
import okhttp3.*

class WebSocketManager(private val client: OkHttpClient) {

    private var webSocket: WebSocket? = null
    private val messageChannel = Channel<String>(Channel.BUFFERED)
    private val gson = Gson()

    val messages: Flow<String> = messageChannel.receiveAsFlow()

    fun connect(userId: Int) {
        val url = "${BuildConfig.WS_URL}/ws/user/$userId"
        val request = Request.Builder().url(url).build()

        webSocket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                Log.d("WebSocket", "Connected to $url")
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                Log.d("WebSocket", "Message: $text")
                messageChannel.trySend(text)
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                Log.d("WebSocket", "Closing: $code $reason")
                webSocket.close(1000, null)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.e("WebSocket", "Error: ${t.message}")
            }
        })
    }

    fun subscribeToOrder(orderId: Int) {
        val msg = gson.toJson(mapOf("event" to "subscribe_order", "order_id" to orderId))
        webSocket?.send(msg)
    }

    fun sendPing() {
        val msg = gson.toJson(mapOf("event" to "ping"))
        webSocket?.send(msg)
    }

    fun disconnect() {
        webSocket?.close(1000, "User disconnected")
        webSocket = null
    }
}
