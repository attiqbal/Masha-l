// The Masha'l kiosk app: a locked-down WebView that opens only the school hub.
// Build: see tablet/README.md. Signing keys are never in git: a release build is signed only
// when tablet/android/keystore.properties (git-ignored) or MASHAL_KEYSTORE_* variables exist.
import java.util.Properties

plugins {
    id("com.android.application")
}

val keystore = Properties().apply {
    val f = rootProject.file("keystore.properties")
    if (f.exists()) f.inputStream().use { load(it) }
    System.getenv("MASHAL_KEYSTORE_FILE")?.let { setProperty("storeFile", it) }
    System.getenv("MASHAL_KEYSTORE_PASSWORD")?.let { setProperty("storePassword", it) }
    System.getenv("MASHAL_KEY_ALIAS")?.let { setProperty("keyAlias", it) }
    System.getenv("MASHAL_KEY_PASSWORD")?.let { setProperty("keyPassword", it) }
}

android {
    namespace = "org.mashal.tablet"
    compileSdk = 36

    defaultConfig {
        applicationId = "org.mashal.tablet"
        // Android 8.0: the oldest version on the cheap tablets we expect, and the first with
        // everything the app needs (PBKDF2-SHA256, render-process recovery, Safe Browsing off).
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
    }

    signingConfigs {
        if (keystore.getProperty("storeFile") != null) {
            create("release") {
                storeFile = file(keystore.getProperty("storeFile"))
                storePassword = keystore.getProperty("storePassword")
                keyAlias = keystore.getProperty("keyAlias")
                keyPassword = keystore.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    lint {
        // The hub is on the school Wi-Fi at a private address; plain HTTP is needed for set-up.
        disable += "InsecureBaseConfiguration"
    }
}

dependencies {
    implementation(project(":hubcore"))
}
