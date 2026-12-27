package com.vpngen.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.vpngen.shared.AndroidContext
import com.vpngen.ui.App

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AndroidContext.app = applicationContext
        AndroidContext.baseUrl = BuildConfig.API_BASE_URL
        setContent { App() }
    }
}
