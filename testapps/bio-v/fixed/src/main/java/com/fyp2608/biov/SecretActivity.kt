package com.fyp2608.biov

import android.os.Bundle
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity

// Fix for VS07 (PRD 12.4): the screen behind the prompt is no longer
// exported, so only the app itself can open it.
class SecretActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(TextView(this).apply { text = "Secret screen" })
    }
}
