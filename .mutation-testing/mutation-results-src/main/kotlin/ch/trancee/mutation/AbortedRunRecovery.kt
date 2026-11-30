package ch.trancee.mutation

/** Partial outcomes recovered from captured test output after MutFlow terminated a worker JVM. */
data class RecoveredRun(
    val mutations: List<MutationResult>,
    val gaps: List<ExecutionGap>,
    val discoveredMutations: Int,
    val incompleteTestClasses: Set<String?> = emptySet(),
) {
    fun toResults(
        equivalents: List<EquivalentMutation> = emptyList(),
        module: String? = null,
        generatedAt: Long = System.currentTimeMillis(),
    ): MutationResults = MutationResultsParser.assembleResults(
        mutations = mutations,
        testMethods = emptyList(),
        generatedAt = generatedAt,
        gaps = gaps,
        discoveredMutations = discoveredMutations,
        equivalents = equivalents,
        module = module,
        incompleteTestClasses = incompleteTestClasses,
    )
}

object AbortedRunRecovery {
    private val linePattern = Regex("""^\[([^]]*)] (.*)$""")

    /**
     * Rebuilds results from captured test-task logs, one string per log. Each line is prefixed with
     * its test class as `[class] text` (an empty class leaves identities unqualified). Lines are grouped
     * into one session per log and class; discovery counts are summed across sessions, and a class
     * whose session left discovered mutations untested is recorded as incomplete.
     * MutFlow logs baseline and activation lines outside any test class, so a log without a captured
     * ABORT line is also checked as a whole: when its last session stops after a mutation activation
     * without a summary, the JVM exited mid-run and MutFlow's ABORT line was lost with it.
     * Returns null when no session reports an abort, because the JUnit XML path then owns the report.
     */
    fun recover(capturedLogs: List<String>): RecoveredRun? {
        val mutations = mutableListOf<MutationResult>()
        val gaps = mutableListOf<ExecutionGap>()
        val incomplete = mutableSetOf<String?>()
        var discovered = 0
        capturedLogs.forEach { log ->
            val lines = log.lineSequence().mapNotNull { linePattern.matchEntire(it)?.groupValues }.toList()
            val sessions = linkedMapOf<String, StringBuilder>()
            lines.forEach { (_, testClass, text) -> sessions.getOrPut(testClass) { StringBuilder() }.appendLine(text) }
            var logAborted = false
            sessions.forEach { (name, captured) ->
                val output = captured.toString()
                val testClass = name.takeIf { it.isNotEmpty() }
                val abort = MutationResultsParser.parseAbort(output, testClass)
                val parsed = MutationResultsParser.includeAbortedMutation(
                    MutationResultsParser.parseMutflowSummary(output), abort?.mutation,
                ).map { MutationResultsParser.qualifyTestClass(it, testClass) }
                mutations += parsed
                abort?.let { gaps += it.gap; logAborted = true }
                val sessionDiscovered = maxOf(
                    abort?.discovered ?: MutationResultsParser.discoveredCount(output) ?: parsed.size,
                    parsed.size,
                )
                if (sessionDiscovered > parsed.size) incomplete += testClass
                discovered += sessionDiscovered
            }
            if (!logAborted) {
                val lastStart = lines.indexOfLast { it[2].contains("[mutflow] Starting baseline run") }
                val tail = if (lastStart >= 0) lines.subList(lastStart, lines.size) else lines
                val testClass = tail.map { it[1] }.filter { it.isNotEmpty() }.distinct().singleOrNull()
                val output = tail.joinToString("") { it[2] + "\n" }
                MutationResultsParser.parseInterruptedRun(output, testClass)?.let { abort ->
                    gaps += abort.gap
                    abort.mutation?.let { mutations += it }
                    val sessionDiscovered = maxOf(abort.discovered ?: 1, 1)
                    if (sessionDiscovered > 1) incomplete += testClass
                    discovered += sessionDiscovered
                }
            }
        }
        return if (gaps.isEmpty()) null else RecoveredRun(mutations, gaps, discovered, incomplete)
    }
}
