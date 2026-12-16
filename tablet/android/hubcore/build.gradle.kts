// The app's logic that needs no Android: hub adverts, the hub CA check, the URL lock and the
// operator PIN. Plain Java, so its tests run on any JDK (CI runs them on every pull request).
plugins {
    `java-library`
}

java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}

dependencies {
    testImplementation("junit:junit:4.13.2")
}

tasks.test {
    testLogging { events("failed"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
}
