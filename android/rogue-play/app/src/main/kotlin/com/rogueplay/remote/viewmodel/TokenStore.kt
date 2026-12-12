package com.rogueplay.remote.viewmodel

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

interface TokenStore {
    fun loadHost(): String

    fun saveHost(host: String)

    fun loadToken(): String

    fun saveToken(token: String)

    fun clearToken()
}

class EncryptedTokenStore(
    context: Context,
) : TokenStore {
    private val prefs: SharedPreferences? =
        runCatching {
            val masterKey =
                MasterKey
                    .Builder(context)
                    .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
                    .build()
            EncryptedSharedPreferences.create(
                context,
                PREFS_FILE,
                masterKey,
                EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
                EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
            )
        }.getOrNull()

    private val memory = HashMap<String, String>()

    private fun read(key: String): String = prefs?.getString(key, "") ?: memory[key] ?: ""

    private fun write(
        key: String,
        value: String?,
    ) {
        val secure = prefs
        if (secure != null) {
            val editor = secure.edit()
            if (value == null) editor.remove(key) else editor.putString(key, value)
            editor.apply()
        } else if (value == null) {
            memory.remove(key)
        } else {
            memory[key] = value
        }
    }

    override fun loadHost(): String = read(KEY_HOST)

    override fun saveHost(host: String) {
        write(KEY_HOST, host)
    }

    override fun loadToken(): String = read(KEY_TOKEN)

    override fun saveToken(token: String) {
        write(KEY_TOKEN, token)
    }

    override fun clearToken() {
        write(KEY_TOKEN, null)
    }

    companion object {
        private const val PREFS_FILE = "rogue_play_remote_secure"
        private const val KEY_HOST = "server_host"
        private const val KEY_TOKEN = "control_bearer_token"
    }
}
