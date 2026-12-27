plugins {
    id("com.android.application")
    kotlin("android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.compose")
}

android {
    namespace = "com.vpngen.android"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.vpngen.android"
        minSdk = 24
        targetSdk = 34
        versionCode = 3
        versionName = "3.0.0"
        // À remplacer par l'adresse publique du serveur
        // Même origine API que le site (VITE_API_BASE_URL), sans /api/v1 ni slash final.
        buildConfigField("String", "API_BASE_URL", "\"https://vpn-files-generator-backend.vercel.app\"")
    }
    buildFeatures { buildConfig = true; compose = true }
    buildTypes { release { isMinifyEnabled = false } }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation(project(":shared"))
    implementation("androidx.activity:activity-compose:1.9.2")
}
