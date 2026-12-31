// Included build for the typed MutationResults classes.
// Installed into <project>/.mutation-testing/mutation-results-src/ and included from the
// root settings; mutation-results.gradle.kts puts its jar on the script classpath.
// Setup verifies the target's compiler matches this compiler-coupled baseline.
plugins {
    kotlin("jvm") version "2.5.0"
    kotlin("plugin.serialization") version "2.5.0"
}

group = "ch.trancee.mutation"

repositories {
    mavenCentral()
}

kotlin {
    sourceSets {
        named("main") { kotlin.setSrcDirs(listOf("main/kotlin")) }
        named("test") { kotlin.setSrcDirs(listOf("test/kotlin")) }
    }
}

sourceSets.configureEach {
    java.setSrcDirs(emptyList<Any>())
    resources.setSrcDirs(emptyList<Any>())
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    testImplementation("org.junit.jupiter:junit-jupiter-api:6.1.3")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine:6.1.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:6.1.3")
}

tasks.test {
    useJUnitPlatform()
}
