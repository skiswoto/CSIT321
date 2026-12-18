package com.fyp2608.biov

import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import androidx.appcompat.app.AppCompatActivity
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat

// Unchanged from app/: the prompt opens from a button and unlocks a Keystore
// key that requires a fresh biometric. The key code now lives in Keys.kt.
class CryptoPromptActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val unlockButton = Button(this).apply {
            text = "Unlock with fingerprint"
            setOnClickListener { showPrompt() }
        }
        setContentView(LinearLayout(this).apply { addView(unlockButton) })
    }

    private fun showPrompt() {
        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                // The unlocked cipher is what proves the user authenticated.
                val cipher = result.cryptoObject?.cipher ?: return
                cipher.doFinal("ok".toByteArray())
            }
        }
        val prompt = BiometricPrompt(this, ContextCompat.getMainExecutor(this), callback)
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Unlock with a key")
            .setNegativeButtonText("Cancel")
            .build()

        prompt.authenticate(info, BiometricPrompt.CryptoObject(Keys.unlockCipher(KEY_NAME)))
    }

    private companion object {
        const val KEY_NAME = "bio_v_key"
    }
}
