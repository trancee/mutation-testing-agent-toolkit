package ch.trancee.mutation

import java.util.regex.Pattern

/**
 * Pure parsing and computation functions for mutflow's MutationTestingSummary output.
 *
 * These functions have no Gradle dependency — they can be unit-tested directly.
 * The Gradle [MutationResultsTask] is a thin adapter that calls these.
 */
object MutationResultsParser {

    data class AbortEvidence(
        val mutation: MutationResult?,
        val gap: ExecutionGap,
        val discovered: Int?,
    )

    fun includeAbortedMutation(mutations: List<MutationResult>, abort: MutationResult?): List<MutationResult> {
        if (abort == null) return mutations
        val result = mutations.toMutableList()
        val matching = result.indexOfLast {
            it.sourceLocation == abort.sourceLocation && it.originalOperator == abort.originalOperator &&
                it.variantOperator == abort.variantOperator && it.result == abort.result
        }
        if (matching >= 0) result.removeAt(matching)
        result.add(abort)
        return result
    }

    /**
     * Restores killer names that MutFlow's fixed-width summary box cut off. A name that starts exactly
     * one of [testMethods] becomes that method; a name that starts none or several is kept.
     */
    fun resolveKillerNames(mutation: MutationResult, testMethods: Collection<String>): MutationResult {
        fun resolve(name: String): String =
            testMethods.singleOrNull { it.startsWith(name) } ?: name
        return mutation.copy(
            killedByTest = mutation.killedByTest?.let(::resolve),
            killedByTests = mutation.killedByTests.map(::resolve),
        )
    }

    /** Prefixes killer names with [testClass] and records it; a null class leaves [mutation] unchanged. */
    fun qualifyTestClass(mutation: MutationResult, testClass: String?): MutationResult =
        if (testClass == null) mutation else mutation.copy(
            testClass = testClass,
            killedByTest = mutation.killedByTest?.let { "$testClass::$it" },
            killedByTests = mutation.killedByTests.map { "$testClass::$it" },
        )

    fun parseAbort(stdout: String, testClass: String? = null): AbortEvidence? {
        val line = stdout.lines().firstOrNull { it.contains("[mutflow] ABORT: test '") } ?: return null
        return abortEvidence(
            stdout = stdout,
            anchor = stdout.indexOf(line),
            testClass = testClass,
            test = Regex("""ABORT: test '(.+?)' has not returned""").find(line)?.groupValues?.get(1),
            display = Regex("""with mutation (.+?) active\.""").find(line)?.groupValues?.get(1),
            reason = "MutFlow terminated the test JVM after a test ignored interruption",
        )
    }

    /**
     * Recognizes a session whose worker JVM ended during a mutation run without a captured ABORT line.
     * MutFlow prints the ABORT line and exits at once, so Gradle can lose that last output event; the
     * session then stops after its final `Activated mutation:` line, before the class summary that
     * every completed session prints. Only complete per-class logs may use this; JUnit XML output is
     * split per test and cannot prove that the summary is missing.
     */
    fun parseInterruptedRun(stdout: String, testClass: String? = null): AbortEvidence? {
        val activation = Regex("""\[mutflow] Activated mutation: (.+)""").findAll(stdout).lastOrNull() ?: return null
        if (stdout.indexOf("Total mutations discovered", activation.range.last) >= 0) return null
        return abortEvidence(
            stdout = stdout,
            anchor = activation.range.first,
            testClass = testClass,
            test = null,
            display = activation.groupValues[1].trim(),
            reason = "The test JVM exited during a mutation run before MutFlow's summary; its ABORT line, if any, was not captured",
        )
    }

    /** Marks a test failure that the Gradle output capture appends to the ordered MutFlow log. */
    const val FAILURE_MARKER = "[mutation-results] test failure: "

    private val runStart = Regex("""\[mutflow] Starting mutation run: (.+)""")
    private val survivalNotice = Regex("""\[mutflow] Mutation survived[^:]*: (.+)""")

    /**
     * Rebuilds the mutation runs that finished before a session was aborted, from that session's
     * ordered output. MutFlow reports per-mutation outcomes only in the class summary, which an
     * aborted session never prints, but each run starts with a `Starting mutation run:` line, and the
     * captured failures of a run show whether it survived (`MUTANT SURVIVED`, or MutFlow's lenient and
     * accumulate notices) or timed out. A run that ended without either was killed: MutFlow swallows
     * the failing test, so killers are unknown. The last run is omitted because it is the aborted one.
     */
    fun parseCompletedRuns(session: String): List<MutationResult> {
        val runs = mutableListOf<Pair<String, MutationResultType>>()
        var current: String? = null
        var outcome = MutationResultType.Killed
        session.lineSequence().forEach { line ->
            val start = runStart.find(line)
            if (start != null) {
                current?.let { runs += it to outcome }
                current = start.groupValues[1].trim()
                outcome = MutationResultType.Killed
                return@forEach
            }
            val active = current ?: return@forEach
            val failure = line.substringAfter(FAILURE_MARKER, "").takeIf { it.isNotEmpty() }
            val survived = survivalNotice.find(line)?.groupValues?.get(1)?.trim()
                ?: failure?.substringAfter("MUTANT SURVIVED: ", "")?.trim()
            when {
                survived == active -> outcome = MutationResultType.Survived
                failure != null && outcome == MutationResultType.Killed && isTimeout(failure) ->
                    outcome = MutationResultType.TimedOut
            }
        }
        return runs.mapNotNull { (display, result) ->
            parseDisplay(display)?.let { (location, original, variant) ->
                MutationResult(location, original, variant, result)
            }
        }
    }

    private fun isTimeout(failure: String): Boolean =
        failure.startsWith("io.github.anschnapp.mutflow.MutationTimedOutException") ||
            failure.contains("exceeded its wall-clock budget") || failure.contains("Mutation timed out.")

    private fun parseDisplay(display: String): Triple<String, String, String>? =
        Regex("""^\(([^)]+)\)\s+(.+?)\s*(?:→|->)\s*(.+)$""").matchEntire(display)?.let {
            Triple(it.groupValues[1], it.groupValues[2].trim(), it.groupValues[3].trim())
        }

    private fun abortEvidence(
        stdout: String,
        anchor: Int,
        testClass: String?,
        test: String?,
        display: String?,
        reason: String,
    ): AbortEvidence {
        val sessionStart = stdout.lastIndexOf("[mutflow] Starting baseline run", anchor)
        val previous = if (sessionStart >= 0) stdout.substring(0, sessionStart) else ""
        val session = if (sessionStart >= 0) stdout.substring(sessionStart) else stdout
        val mutation = display?.let(::parseDisplay)?.let { (location, original, variant) ->
            MutationResult(
                sourceLocation = location,
                originalOperator = original,
                variantOperator = variant,
                result = MutationResultType.TimedOut,
                testClass = testClass,
                abortedRun = true,
            )
        }
        val summaryRemaining = summaryCounts(session, "Remaining untested").takeIf { it.isNotEmpty() }?.sum()
        val discoveries = Regex("""Discovered mutation point: .* with (\d+) variants""")
            .findAll(session).map { it.groupValues[1].toInt() }.toList()
        val activatedCount = Regex("""\[mutflow] Activated mutation:""").findAll(session).count()
        val activated = activatedCount.takeIf { it > 0 } ?: if (mutation != null) 1 else null
        val sessionDiscovered = discoveredCount(session) ?: discoveries.takeIf { it.isNotEmpty() }?.sum()
        val discovered = sessionDiscovered?.plus(discoveredCount(previous) ?: 0)
        val remaining = summaryRemaining ?: if (sessionDiscovered != null && activated != null) {
            (sessionDiscovered - activated).coerceAtLeast(0)
        } else {
            null
        }
        return AbortEvidence(
            mutation = mutation,
            gap = ExecutionGap(
                type = "ABORTED",
                reason = reason,
                testClass = testClass,
                affectedSourceLocation = mutation?.sourceLocation,
                test = test,
                mutation = display,
                remainingUntested = remaining,
            ),
            discovered = discovered,
        )
    }

    /**
     * Parses mutflow's MutationTestingSummary from captured JUnit XML `<system-out>`.
     *
     * mutflow output format (with multi-killer support):
     * ```
     * ✓ (Calculator.kt:7) > → >=
     *     killed by: isPositive returns false for zero()
     *     killed by: testAnotherMethod()
     * ✗ (Calculator.kt:8) >= → >
     *     SURVIVED - no test caught this mutation!
     * ⏱ (Calculator.kt:12) + → *
     *     TIMED OUT - likely causes an infinite loop
     * ```
     *
     * Multiple "killed by:" lines per mutation are captured (all recorded killers for each mutation).
     */
    fun parseMutflowSummary(stdout: String): List<MutationResult> {
        val mutations = mutableListOf<MutationResult>()

        val mutationPattern = Pattern.compile(
            """([✓✗⏱])\s*\(([^)]+)\)\s+(.+?)\s*(?:→|->)\s*(.+)"""
        )
        val killedByPattern = Pattern.compile("""(?:killed by:?\s*(.+))""")

        val lines = stdout.lines().filter { it.isNotBlank() }
        var i = 0
        while (i < lines.size) {
            val line = lines[i].replace(Regex("[\\u2500-\\u257F]"), "").trim()
            val matcher = mutationPattern.matcher(line)
            if (matcher.matches()) {
                val statusIcon = matcher.group(1)
                val sourceLocation = matcher.group(2)
                val originalOp = matcher.group(3).trim()
                val variantOp = matcher.group(4).trim()

                val result = when (statusIcon) {
                    "✓" -> MutationResultType.Killed
                    "✗" -> MutationResultType.Survived
                    "⏱" -> MutationResultType.TimedOut
                    else -> continue // skip unrecognized status icons
                }

                val killedByTests = mutableListOf<String>()
                val killedByTest: String? = if (result == MutationResultType.Killed) {
                    // Collect ALL "killed by:" lines that follow (full killer set)
                    var j = i + 1
                    while (j < lines.size) {
                        val nextLine = lines[j].replace(Regex("[\\u2500-\\u257F]"), "").trim()
                        val killedMatcher = killedByPattern.matcher(nextLine)
                        if (killedMatcher.matches()) {
                            killedByTests.add(killedMatcher.group(1).trim())
                            j++ // consume the killed-by line
                        } else {
                            break // stop at first non-killed-by line
                        }
                    }
                    i = j - 1 // advance past all consumed killed-by lines
                    killedByTests.firstOrNull()
                } else {
                    null
                }

                mutations.add(MutationResult(
                    sourceLocation = sourceLocation,
                    originalOperator = originalOp,
                    variantOperator = variantOp,
                    result = result,
                    killedByTest = killedByTest,
                    killedByTests = killedByTests,
                ))
            }
            i++
        }
        return mutations
    }

    /**
     * Calculates mutation score, quality band, confidence level, confidence interval,
     * and totals from parsed mutation results, accounting for execution gaps.
     *
     * Score = killed / (evaluated - reviewed equivalents). Infrastructure gaps never subtract evaluated
     * mutations; any gap makes the aggregate score and interval unavailable.
     *
     * Confidence interval uses the Wilson score interval (appropriate for proportions,
     * especially near 0 or 1 where the normal approximation degrades).
     */
    fun calculateMetrics(
        mutations: List<MutationResult>,
        gaps: Int = 0,
    ): MutationStats {
        val total = mutations.size
        val killed = mutations.count { it.result == MutationResultType.Killed }
        val survived = mutations.count { it.result == MutationResultType.Survived }
        val timedOut = mutations.count { it.result == MutationResultType.TimedOut }
        require(mutations.all {
            it.classification == null ||
                (it.classification == "equivalent" && it.result == MutationResultType.Survived)
        }) { "Only surviving mutations can be classified as equivalent" }
        val eligible = total - mutations.count { it.classification == "equivalent" }
        require(gaps >= 0) { "Execution gap count must be nonnegative" }
        val evaluated = total
        val score: Double? = if (eligible > 0 && gaps == 0) killed.toDouble() / eligible else null

        val band = score?.let { s ->
            when {
                s > 0.8 -> QualityBand.Excellent
                s > 0.6 -> QualityBand.Good
                s > 0.3 -> QualityBand.Fair
                else -> QualityBand.Poor
            }
        } ?: QualityBand.Poor

        val (ciLow, ciHigh) = if (eligible > 0 && score != null) {
            wilsonInterval(killed, eligible)
        } else {
            null to null
        }

        val confidence = when {
            eligible < 10 -> ConfidenceLevel.Low
            eligible <= 50 -> ConfidenceLevel.Medium
            else -> ConfidenceLevel.High
        }

        return MutationStats(
            score = score,
            band = band,
            confidence = confidence,
            total = total,
            killed = killed,
            survived = survived,
            timedOut = timedOut,
            gaps = gaps,
            mutationsEvaluated = evaluated,
            confidenceIntervalLow = ciLow,
            confidenceIntervalHigh = ciHigh,
        )
    }

    /**
     * Wilson score 95% confidence interval for a binomial proportion.
     * Returns (low, high) bounds. Used for mutation score confidence intervals.
     */
    private fun wilsonInterval(successes: Int, trials: Int): Pair<Double?, Double?> {
        if (trials <= 0) return null to null
        val z = 1.96
        val n = trials.toDouble()
        val phat = successes.toDouble() / n
        val denom = 1 + z * z / n
        val center = (phat + z * z / (2 * n)) / denom
        val margin = z * kotlin.math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
        return Pair(
            maxOf(0.0, center - margin),
            minOf(1.0, center + margin),
        )
    }

    /**
     * Builds the per-test-per-mutation killer matrix: test name → list of
     * mutation source locations it killed.
     */
    fun buildTestKillerMatrix(mutations: List<MutationResult>): Map<String, List<String>> {
        val testKillerMatrix = mutableMapOf<String, MutableList<String>>()
        mutations.forEach { m ->
            m.killedByTests.forEach { testName ->
                testKillerMatrix.getOrPut(testName) { mutableListOf() }.add(m.sourceLocation)
            }
        }
        return testKillerMatrix
    }

    /**
     * Detects redundant test groups: tests that share an identical failure
     * signature (same set of mutations they killed), indicating consolidation
     * opportunities. Groups exceeding [threshold] are returned.
     *
     * Uses composite mutation keys (sourceLocation:originalOp->variantOp) for
     * precision — same approach as the testKillerMatrix but with per-mutation
     * granularity for accurate signature matching.
     */
    fun detectRedundantTestGroups(
        mutations: List<MutationResult>,
        threshold: Int = 5,
    ): List<RedundantGroup> {
        val testSignatures = mutableMapOf<String, MutableSet<String>>()

        mutations.forEach { mutation ->
            if (mutation.result == MutationResultType.Killed) {
                val mutationKey = "${mutation.sourceLocation}:${mutation.originalOperator}->${mutation.variantOperator}"
                mutation.killedByTests.forEach { testName ->
                    testSignatures.getOrPut(testName) { mutableSetOf() }.add(mutationKey)
                }
            }
        }

        val groups = mutableMapOf<Set<String>, MutableList<String>>()
        testSignatures.forEach { (testName, signature) ->
            if (signature.isNotEmpty()) {
                groups.getOrPut(signature.toSet()) { mutableListOf() }.add(testName)
            }
        }

        return groups.filter { it.value.size > threshold }
            .map { (signature, tests) ->
                RedundantGroup(
                    tests = tests.sorted(),
                    count = tests.size,
                    failureSignature = tests.first().let { testSignatures[it] }.orEmpty().sorted(),
                )
            }
            .sortedByDescending { it.count }
    }

    /**
     * Detects execution gaps from mutflow's output at the parser level.
     *
     * Two gap types are detectable from stdout + parsed mutations:
     * - [ExecutionGap] with type "NO_OUTPUT" — stdout is empty or no mutations parsed
     * - "PARTIAL_RUN" — actual upstream tested counters disagree with parsed details
     *
     * Build-level gaps (COMPILATION_FAILURE, IR_TRANSFORMATION_ERROR, BACKSTOP_TIMEOUT)
     * are detected by the Gradle task / test-executor and passed in via [buildLevelGaps].
     */
    fun detectGaps(
        stdout: String,
        mutations: List<MutationResult>,
        buildLevelGaps: List<ExecutionGap> = emptyList(),
    ): List<ExecutionGap> {
        val gaps = buildLevelGaps.toMutableList()

        val testedCounts = summaryCounts(stdout, "Tested this run")
        if (stdout.isBlank()) {
            if (gaps.isEmpty()) {
                gaps.add(ExecutionGap(
                    type = "NO_OUTPUT",
                    reason = "No mutflow output captured — test class may have failed to produce JUnit XML",
                ))
            }
        } else if (mutations.isEmpty() && (testedCounts.isEmpty() || testedCounts.any { it != 0 })) {
            gaps.add(ExecutionGap(
                type = "NO_OUTPUT",
                reason = "Stdout was non-empty but no mutation results could be parsed",
            ))
        }

        val reportedCount = testedCounts.sum()
        if (testedCounts.isNotEmpty() && mutations.size != reportedCount) {
            gaps.add(ExecutionGap(
                type = "PARTIAL_RUN",
                reason = "Parsed ${mutations.size} mutations but mutflow reported $reportedCount tested this run",
            ))
        }

        val discoveredCounts = summaryCounts(stdout, "Total mutations discovered")
        val remainingCounts = summaryCounts(stdout, "Remaining untested")
        if (listOf(discoveredCounts, testedCounts, remainingCounts).any { it.isNotEmpty() } &&
            (discoveredCounts.size != testedCounts.size || remainingCounts.size != testedCounts.size ||
                testedCounts.indices.any { index ->
                    discoveredCounts[index].toLong() !=
                        testedCounts[index].toLong() + remainingCounts[index].toLong()
                })) {
            gaps.add(ExecutionGap(
                type = "PARTIAL_RUN",
                reason = "Mutflow discovered, tested, and remaining counters are missing or inconsistent",
            ))
        }

        return gaps
    }

    fun discoveredCount(stdout: String): Int? =
        summaryCounts(stdout, "Total mutations discovered").takeIf { it.isNotEmpty() }?.sum()

    private fun summaryCounts(stdout: String, label: String): List<Int> =
        Regex("${Regex.escape(label)}:\\s*(\\d+)").findAll(stdout)
            .map { it.groupValues[1].toInt() }.toList()

    /**
     * Assembles a complete [MutationResults] from parsed mutations, test method
     * names, execution gaps, redundant groups, and the generated-at timestamp.
     *
     * If [redundantGroups] is null, redundant groups are computed from the mutations.
     * [module] is the Gradle project path that selects module-scoped [equivalents].
     * [incompleteTestClasses] are classes that left discovered mutations untested; when null, every
     * class is treated as incomplete if [discoveredMutations] exceeds the evaluated count.
     */
    fun assembleResults(
        mutations: List<MutationResult>,
        testMethods: List<String>,
        generatedAt: Long = System.currentTimeMillis(),
        gaps: List<ExecutionGap> = emptyList(),
        redundantGroups: List<RedundantGroup>? = null,
        discoveredMutations: Int = mutations.size,
        equivalents: List<EquivalentMutation> = emptyList(),
        module: String? = null,
        incompleteTestClasses: Set<String?>? = null,
    ): MutationResults {
        require(discoveredMutations >= mutations.size) { "Discovered count is smaller than evaluated count" }
        val incomplete = incompleteTestClasses
            ?: if (discoveredMutations > mutations.size) mutations.map { it.testClass }.toSet() else emptySet()
        val review = EquivalentMutations.classify(mutations, equivalents, module, incomplete)
        val classified = review.mutations
        val allGaps = gaps + review.gaps
        val stats = calculateMetrics(classified, allGaps.size)
        val testKillerMatrix = buildTestKillerMatrix(classified)
        val rg = redundantGroups ?: detectRedundantTestGroups(classified)

        return MutationResults(
            generatedAt = generatedAt,
            mutationScore = stats.score,
            qualityBand = stats.band,
            confidence = stats.confidence,
            totalMutations = discoveredMutations,
            killed = stats.killed,
            survived = stats.survived,
            timedOut = stats.timedOut,
            gaps = stats.gaps,
            mutationsEvaluated = stats.mutationsEvaluated,
            confidenceIntervalLow = stats.confidenceIntervalLow,
            confidenceIntervalHigh = stats.confidenceIntervalHigh,
            testMethods = testMethods,
            testKillerMatrix = testKillerMatrix,
            mutations = classified,
            executionGaps = allGaps,
            redundantGroups = rg,
            untestedMutations = discoveredMutations - mutations.size,
            equivalentCount = classified.count { it.classification == "equivalent" },
            unmatchedEquivalents = review.unmatched,
        )
    }
}
