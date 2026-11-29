plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.kotlin.multiplatform.library")
}

kotlin {
    android {
        namespace = "fixture.core"
        compileSdk = 36
        minSdk = 26
        withHostTest {}
    }
}
