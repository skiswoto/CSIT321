// Bio-V fixed: the same app as app/, with the planted weaknesses fixed.
// It keeps the same package name, so a report on it reads as a re-scan of
// Bio-V after the developer applied the recommended fixes.
plugins {
    id("com.android.application")
}

android {
    namespace = "com.fyp2608.biov"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.fyp2608.biov"
        minSdk = 28
        targetSdk = 35
        versionCode = 2
        versionName = "0.2-fixed"
    }
}

dependencies {
    implementation("androidx.appcompat:appcompat:1.8.0")
    implementation("androidx.biometric:biometric:1.1.0")
}
