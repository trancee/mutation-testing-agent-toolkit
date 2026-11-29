plugins {
    id("org.jetbrains.kotlin.multiplatform")
    id("maven-publish")
}

group = "fixture"
version = "1.0.0"

val libs = extensions.getByType<VersionCatalogsExtension>().named("libs")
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
            implementation(libs.findLibrary("kotlinx-coroutines-core").get())
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
            implementation(libs.findLibrary("kotlinx-coroutines-test").get())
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
