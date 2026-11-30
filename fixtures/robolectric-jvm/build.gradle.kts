import org.gradle.api.artifacts.transform.InputArtifact
import org.gradle.api.artifacts.transform.TransformAction
import org.gradle.api.artifacts.transform.TransformOutputs
import org.gradle.api.artifacts.transform.TransformParameters
import org.gradle.api.artifacts.component.ModuleComponentIdentifier
import org.gradle.api.artifacts.type.ArtifactTypeDefinition.ARTIFACT_TYPE_ATTRIBUTE
import org.gradle.api.file.FileSystemLocation
import org.gradle.api.provider.Provider
import java.util.zip.ZipFile

plugins {
    kotlin("jvm") version "2.4.21"
}

repositories {
    google()
    mavenCentral()
}

kotlin { jvmToolchain(26) }

// Robolectric downloads its instrumented SDK jar at test time, outside Gradle's cache. Resolving it here
// lets CI cache it and avoids Maven Central rate limits; the -i suffix must match Robolectric's version.
val robolectricSdk = configurations.create("robolectricSdk") { isTransitive = false }

dependencies {
    robolectricSdk("org.robolectric:android-all-instrumented:13-robolectric-9030017-i7")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.18.1")
    testImplementation("org.robolectric:android-all:13-robolectric-9030017")
    registerTransform(AarClasses::class) {
        from.attribute(ARTIFACT_TYPE_ATTRIBUTE, "aar")
        to.attribute(ARTIFACT_TYPE_ATTRIBUTE, "jar")
    }
}

abstract class AarClasses : TransformAction<TransformParameters.None> {
    @get:InputArtifact
    abstract val input: Provider<FileSystemLocation>

    override fun transform(outputs: TransformOutputs) {
        ZipFile(input.get().asFile).use { archive ->
            val jar = archive.getEntry("classes.jar") ?: error("AAR has no classes.jar: ${input.get().asFile}")
            archive.getInputStream(jar).use { source ->
                outputs.file("${input.get().asFile.nameWithoutExtension}.jar").outputStream().use(source::copyTo)
            }
        }
    }
}

val robolectricSdkDir = tasks.register<Sync>("robolectricSdkDir") {
    from(robolectricSdk)
    into(layout.buildDirectory.dir("robolectric-sdk"))
}

tasks.withType<Test>().configureEach {
    inputs.files(robolectricSdkDir).withPropertyName("robolectricSdk")
    classpath += configurations.named("testRuntimeClasspath").get().incoming.artifactView {
        componentFilter { it is ModuleComponentIdentifier }
        attributes.attribute(ARTIFACT_TYPE_ATTRIBUTE, "jar")
    }.files
    systemProperty("robolectric.offline", "true")
    systemProperty("robolectric.dependency.dir", layout.buildDirectory.dir("robolectric-sdk").get().asFile.absolutePath)
    jvmArgs(
        "--add-opens=java.base/java.lang=ALL-UNNAMED",
        "--add-opens=java.base/java.util=ALL-UNNAMED",
        "--add-opens=java.base/java.io=ALL-UNNAMED",
        "--add-opens=java.base/java.net=ALL-UNNAMED",
        "--add-opens=java.base/java.security=ALL-UNNAMED",
        "--add-opens=java.base/java.text=ALL-UNNAMED",
        "--add-opens=java.base/jdk.internal.access=ALL-UNNAMED",
        "--add-opens=java.desktop/java.awt.font=ALL-UNNAMED",
        "--add-opens=jdk.compiler/com.sun.tools.javac.api=ALL-UNNAMED",
    )
}
