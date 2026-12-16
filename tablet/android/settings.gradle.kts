// Masha'l tablet app. See tablet/README.md.
//
// ./gradlew :app:assembleDebug       the kiosk app (needs the Android SDK)
// ./gradlew -PcoreOnly=true test     only the shared logic and its tests (any JDK 17+)
pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
        gradlePluginPortal()
    }
    plugins {
        id("com.android.application") version "9.5.3"
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        mavenCentral()
    }
}

rootProject.name = "mashal-tablet"
include(":hubcore")
if (providers.gradleProperty("coreOnly").orNull != "true") {
    include(":app")
}
