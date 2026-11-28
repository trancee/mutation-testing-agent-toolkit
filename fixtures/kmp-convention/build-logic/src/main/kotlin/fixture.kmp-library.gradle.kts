plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("com.android.kotlin.multiplatform.library") apply false
    id("maven-publish")
}

group = "fixture"
version = "1.0.0"

val androidEnabled = providers.gradleProperty("fixture.android").getOrElse("true").toBoolean()
if (androidEnabled) {
    apply(plugin = "com.android.kotlin.multiplatform.library")
}

kotlin {
    jvmToolchain(21)
    jvm()
    iosSimulatorArm64()

    if (androidEnabled) {
        android {
            namespace = "fixture.core"
            compileSdk = 36
            minSdk = 26
            withHostTest {}
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
        }
    }
}

publishing {
    publications.withType<MavenPublication>().configureEach {
        pom {
            name.set("KMP convention fixture core")
            description.set("A convention-plugin fixture for mutation testing")
        }
    }
}
