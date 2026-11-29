plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("maven-publish")
}

group = "fixture"
version = "1.0.0"

val androidEnabled = providers.gradleProperty("fixture.android").getOrElse("true").toBoolean()
val hangFixture = providers.gradleProperty("fixture.hang").getOrElse("false").toBoolean()
if (androidEnabled) {
    apply(plugin = "fixture.android-library")
}

kotlin {
    jvmToolchain(21)
    jvm()
    iosSimulatorArm64()

    sourceSets {
        commonMain.dependencies {
            implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
        }
        if (hangFixture) {
            named("commonMain") { kotlin.srcDir("src/hangFixture/main") }
            named("jvmTest") { kotlin.srcDir("src/hangFixture/test") }
        }
    }
}

if (hangFixture) {
    tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach {
        systemProperty("junit.jupiter.testclass.order.default", "org.junit.jupiter.api.ClassOrderer\$ClassName")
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
