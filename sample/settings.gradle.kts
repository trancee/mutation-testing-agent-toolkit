pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
    }
}

rootProject.name = "mutation-testing-example"

includeBuild("../.mutation-testing/mutation-results-src")
