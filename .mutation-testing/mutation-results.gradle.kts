import ch.trancee.mutation.ExecutionGap
import ch.trancee.mutation.EquivalentMutations
import ch.trancee.mutation.JUnitMutationReportReader
import ch.trancee.mutation.MutationResultsParser
import ch.trancee.mutation.MutationResultsSerializer
import ch.trancee.mutation.MutationResultsSummary
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Delete
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.TestDescriptor
import org.gradle.api.tasks.testing.TestOutputEvent
import org.gradle.api.tasks.testing.TestOutputListener

val includesProperty = providers.gradleProperty("mutationTest.includes").orNull
val mutationTestIncludes = includesProperty?.split(',')?.map(String::trim).orEmpty()
require(includesProperty == null || mutationTestIncludes.all { it.isNotEmpty() }) {
    "mutationTest.includes must contain nonempty comma-separated Gradle test patterns"
}

val mutationResults = tasks.register<MutationResultsTask>("mutationResults") {
    group = "verification"
    description = "Writes schema 3 mutation results and a readable summary from current JVM JUnit reports"
    equivalentsFile.from(rootProject.layout.projectDirectory.file(".mutation-testing/equivalents.json"))
    projectPath.set(project.path)
}
val prepareMutationResults = tasks.register<Delete>("prepareMutationResults") {
    delete(
        mutationResults.get().resultsFile,
        mutationResults.get().summaryFile,
        layout.buildDirectory.dir("test-results/mutation-output"),
    )
}
mutationResults.configure { dependsOn(prepareMutationResults) }
tasks.matching { it.name.startsWith("compile") }.configureEach {
    mustRunAfter(prepareMutationResults)
}

fun configureMutationTests(isKmp: Boolean) {
    val frameworkProperty = providers.gradleProperty("mutationTest.junitFramework")
    val selectedTests = tasks.withType<Test>().matching {
        if (isKmp) it.name.startsWith("mutflow") && it.name.endsWith("Test") else it.name == "test"
    }
    val recovery = tasks.register<RecoverAbortedMutationResults>("recoverAbortedMutationResults") {
        mustRunAfter(selectedTests)
        equivalentsFile.from(rootProject.layout.projectDirectory.file(".mutation-testing/equivalents.json"))
        projectPath.set(project.path)
        resultsFile.set(layout.buildDirectory.file("reports/mutation-results.json"))
        summaryFile.set(layout.buildDirectory.file("reports/mutation-results.md"))
    }
    selectedTests.configureEach {
        dependsOn(prepareMutationResults)
        reports.junitXml.required.set(true)
        testLogging.showStandardStreams = true
        mutationTestIncludes.forEach { filter.includeTestsMatching(it) }
        finalizedBy(recovery)
    }
    mutationResults.configure { mustRunAfter(recovery) }
    gradle.taskGraph.whenReady {
        val extraProperties = project.extensions.extraProperties
        val mutationTestFramework = frameworkProperty.orNull
            ?: if (extraProperties.has("mutationTest.junitFramework")) {
                extraProperties.get("mutationTest.junitFramework").toString()
            } else {
                "junit6"
            }
        require(mutationTestFramework in setOf("junit4", "junit6")) {
            "mutationTest.junitFramework must be 'junit4' or 'junit6'"
        }
        val collectingResults = hasTask(mutationResults.get())
        recovery.configure {
            enabled = collectingResults
            capturedOutputs.from(selectedTests.map {
                layout.buildDirectory.file("test-results/mutation-output/${it.name}.log")
            })
        }
        if (collectingResults) {
            mutationResults.get().junitReports.from(
                selectedTests.map { test -> providers.provider { test.reports.junitXml.outputLocation.get() } },
            )
        }
        selectedTests.forEach {
            if (mutationTestFramework == "junit6") it.useJUnitPlatform() else it.useJUnit()
            it.inputs.property("mutationResults.collectingFailures", collectingResults)
            val outputFile = layout.buildDirectory.file("test-results/mutation-output/${it.name}.log").get().asFile
            if (collectingResults) {
                // Allow XML collection, then restore the failure exit status after writing JSON.
                it.ignoreFailures = true
                it.doFirst(ResetMutationOutput(outputFile))
                it.addTestOutputListener(MutationOutputCapture(outputFile))
            }
        }
    }
    mutationResults.configure {
        dependsOn(selectedTests)
    }
}

plugins.withId("org.jetbrains.kotlin.multiplatform") { configureMutationTests(true) }
plugins.withId("org.jetbrains.kotlin.jvm") { configureMutationTests(false) }

class ResetMutationOutput(private val file: java.io.File) : org.gradle.api.Action<org.gradle.api.Task>, java.io.Serializable {
    override fun execute(task: org.gradle.api.Task) {
        file.parentFile.mkdirs()
        file.writeText("")
    }
}

class MutationOutputCapture(private val file: java.io.File) : TestOutputListener, java.io.Serializable {
    override fun onOutput(descriptor: TestDescriptor, event: TestOutputEvent) {
        synchronized(this) {
            val prefix = "[${descriptor.className.orEmpty()}] "
            val lines = event.message.split('\n')
            val completeLines = if (lines.last().isEmpty()) lines.dropLast(1) else lines
            file.appendText(completeLines.joinToString("") { "$prefix$it\n" })
        }
    }
}

open class RecoverAbortedMutationResults : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NONE)
    val capturedOutputs: ConfigurableFileCollection = project.objects.fileCollection()

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    val equivalentsFile: ConfigurableFileCollection = project.objects.fileCollection()

    @get:Input
    val projectPath: Property<String> = project.objects.property(String::class.java)

    @get:Internal
    val resultsFile: RegularFileProperty = project.objects.fileProperty()

    @get:Internal
    val summaryFile: RegularFileProperty = project.objects.fileProperty()

    @TaskAction
    fun recover() {
        val sessions = mutableMapOf<Pair<String, String>, StringBuilder>()
        val linePattern = Regex("""^\[([^]]*)] (.*)$""")
        capturedOutputs.files.filter { it.isFile }.forEach { file ->
            file.forEachLine { line ->
                val match = linePattern.matchEntire(line) ?: return@forEachLine
                sessions.getOrPut(file.absolutePath to match.groupValues[1]) { StringBuilder() }
                    .appendLine(match.groupValues[2])
            }
        }
        val mutations = mutableListOf<ch.trancee.mutation.MutationResult>()
        val gaps = mutableListOf<ExecutionGap>()
        val incomplete = mutableSetOf<String?>()
        var discovered = 0
        sessions.forEach { (identity, captured) ->
            val output = captured.toString()
            val testClass = identity.second.takeIf { it.isNotEmpty() }
            val abort = MutationResultsParser.parseAbort(output, testClass)
            val parsed = MutationResultsParser.includeAbortedMutation(
                MutationResultsParser.parseMutflowSummary(output), abort?.mutation,
            ).map { mutation ->
                if (testClass == null) mutation else mutation.copy(
                    testClass = testClass,
                    killedByTest = mutation.killedByTest?.let { "$testClass::$it" },
                    killedByTests = mutation.killedByTests.map { "$testClass::$it" },
                )
            }
            mutations += parsed
            abort?.let { gaps += it.gap }
            val sessionDiscovered = maxOf(abort?.discovered ?: MutationResultsParser.discoveredCount(output) ?: parsed.size, parsed.size)
            if (sessionDiscovered > parsed.size) incomplete += testClass
            discovered += sessionDiscovered
        }
        if (gaps.isEmpty()) return
        val result = MutationResultsParser.assembleResults(
            mutations = mutations,
            testMethods = emptyList(),
            gaps = gaps,
            discoveredMutations = discovered,
            equivalents = EquivalentFileReader.read(equivalentsFile.singleFile),
            module = projectPath.get(),
            incompleteTestClasses = incomplete,
        )
        val summary = MutationResultsSummary.render(result, true)
        resultsFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(MutationResultsSerializer.toJson(result))
        }
        summaryFile.get().asFile.writeText("$summary\n")
        logger.lifecycle(summary)
        GithubMutationSummary.append(summary, summaryFile.get().asFile, logger)
    }
}

open class MutationResultsTask : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    val junitReports: ConfigurableFileCollection = project.objects.fileCollection()

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    val equivalentsFile: ConfigurableFileCollection = project.objects.fileCollection()

    @get:Input
    val projectPath: Property<String> = project.objects.property(String::class.java)

    @get:OutputFile
    val resultsFile: RegularFileProperty = project.objects.fileProperty()
        .convention(project.layout.buildDirectory.file("reports/mutation-results.json"))

    @get:OutputFile
    val summaryFile: RegularFileProperty = project.objects.fileProperty()
        .convention(project.layout.buildDirectory.file("reports/mutation-results.md"))

    @TaskAction
    fun generateResults() {
        if (junitReports.files.isEmpty()) {
            throw GradleException("No supported JVM mutation test task found; enable mutflow and configure a JVM target")
        }
        val xmlFiles = junitReports.files.flatMap { directory ->
            directory.walkTopDown().filter {
                it.isFile && it.name.startsWith("TEST-") && it.extension == "xml"
            }.toList()
        }.sortedBy { it.absolutePath }
        val reports = xmlFiles.map(JUnitMutationReportReader::read)
        val gaps = reports.flatMap { it.gaps }.toMutableList()
        if (xmlFiles.isEmpty()) {
            gaps += ExecutionGap("NO_OUTPUT", "No current JUnit XML reports were produced")
        }
        val results = MutationResultsParser.assembleResults(
            mutations = reports.flatMap { it.mutations },
            testMethods = reports.flatMap { it.testMethods }.distinct().sorted(),
            gaps = gaps,
            discoveredMutations = reports.sumOf { it.discoveredMutations },
            equivalents = EquivalentFileReader.read(equivalentsFile.singleFile),
            module = projectPath.get(),
            incompleteTestClasses = reports.flatMap { it.incompleteTestClasses }.toSet(),
        )
        val runFailed = reports.any { it.hasTestFailures } || results.gaps > 0
        val summary = MutationResultsSummary.render(results, runFailed)
        resultsFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(MutationResultsSerializer.toJson(results))
        }
        summaryFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText("$summary\n")
        }
        logger.lifecycle(summary)
        logger.lifecycle("Readable report written to: ${summaryFile.get().asFile}")
        logger.lifecycle("JSON report written to: ${resultsFile.get().asFile}")
        GithubMutationSummary.append(summary, summaryFile.get().asFile, logger)
        if (runFailed) {
            throw GradleException(
                "Mutation run failed or was incomplete; inspect mutation-results.md, mutation-results.json, and JUnit XML",
            )
        }
    }

}

object EquivalentFileReader {
    fun read(file: java.io.File): List<ch.trancee.mutation.EquivalentMutation> {
        val path = file.toPath()
        if (java.nio.file.Files.isSymbolicLink(path.parent) || java.nio.file.Files.isSymbolicLink(path)) {
            throw GradleException("Refusing symlinked equivalents file or parent: $file")
        }
        if (!java.nio.file.Files.exists(path, java.nio.file.LinkOption.NOFOLLOW_LINKS)) return emptyList()
        if (!java.nio.file.Files.isRegularFile(path, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
            throw GradleException("Equivalents path is not a regular file: $file")
        }
        return try {
            EquivalentMutations.parse(file.readText())
        } catch (error: IllegalArgumentException) {
            throw GradleException("Invalid equivalents file $file: ${error.message}", error)
        }
    }
}

object GithubMutationSummary {
    fun append(summary: String, summaryFile: java.io.File, logger: org.gradle.api.logging.Logger) {
        if (System.getenv("GITHUB_ACTIONS") != "true") return

        val summaryPath = System.getenv("GITHUB_STEP_SUMMARY")
        if (summaryPath.isNullOrBlank()) {
            logger.warn("GITHUB_STEP_SUMMARY is unavailable; the readable mutation report is at $summaryFile")
            return
        }

        val githubSummaryFile = java.io.File(summaryPath)
        if (!githubSummaryFile.isAbsolute || !githubSummaryFile.isFile) {
            logger.warn(
                "GITHUB_STEP_SUMMARY must be an existing absolute file; " +
                    "the readable mutation report is at $summaryFile",
            )
            return
        }

        try {
            val separator = if (githubSummaryFile.length() == 0L) "" else "\n"
            githubSummaryFile.appendText("$separator$summary\n\n")
            logger.lifecycle("Mutation results added to the GitHub Actions job summary")
        } catch (failure: java.io.IOException) {
            logger.warn(
                "Could not update the GitHub Actions job summary; " +
                    "the readable mutation report is at $summaryFile",
                failure,
            )
        }
    }
}
