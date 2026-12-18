package com.fyp2608.biov

import android.content.Intent
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import androidx.appcompat.app.AppCompatActivity
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat

// Fix for VS04 (PRD 12.4): the prompt is bound to a Keystore key through a
// CryptoObject (clears SB-02) and allows only strong biometrics (SB-04).
// Success no longer stores a flag; the secret screen opens only after the
// unlocked cipher has been used.
class LaunchPromptActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val secureButton = Button(this).apply {
            text = "Open the CryptoObject screen"
            setOnClickListener {
                startActivity(Intent(this@LaunchPromptActivity, CryptoPromptActivity::class.java))
            }
        }
        setContentView(LinearLayout(this).apply { addView(secureButton) })

        showPrompt()
    }

    private fun showPrompt() {
        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                // Without the unlocked cipher there is no access.
                val cipher = result.cryptoObject?.cipher ?: return
                cipher.doFinal("ok".toByteArray())
                startActivity(Intent(this@LaunchPromptActivity, SecretActivity::class.java))
            }
        }
        val prompt = BiometricPrompt(this, ContextCompat.getMainExecutor(this), callback)
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Unlock Bio-V")
            .setAllowedAuthenticators(BIOMETRIC_STRONG)
            .setNegativeButtonText("Cancel")
            .build()

        prompt.authenticate(info, BiometricPrompt.CryptoObject(Keys.unlockCipher(KEY_NAME)))
    }

    private companion object {
        const val KEY_NAME = "bio_v_launch_key"
    }
}
