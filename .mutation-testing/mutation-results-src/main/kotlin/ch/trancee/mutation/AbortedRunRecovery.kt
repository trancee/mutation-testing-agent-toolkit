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
     * An aborted session never prints its summary, so the runs it finished before the abort are
     * rebuilt from the ordered output since its baseline (see [MutationResultsParser.parseCompletedRuns]),
     * provided that output belongs to one test class.
     * Returns null when no session reports an abort, because the JUnit XML path then owns the report.
     */
    fun recover(capturedLogs: List<String>): RecoveredRun? {
        val mutations = mutableListOf<MutationResult>()
        val gaps = mutableListOf<ExecutionGap>()
        val incomplete = mutableSetOf<String?>()
        var discovered = 0
        capturedLogs.forEach { log ->
            val lines = log.lineSequence().mapNotNull { linePattern.matchEntire(it)?.groupValues }.toList()
            val lastStart = lines.indexOfLast { it[2].contains("[mutflow] Starting baseline run") }
            val tail = if (lastStart >= 0) lines.subList(lastStart, lines.size) else lines
            val tailClass = tail.map { it[1] }.filter { it.isNotEmpty() }.distinct().singleOrNull()
            val tailOutput = tail.joinToString("") { it[2] + "\n" }
            val sessions = linkedMapOf<String, StringBuilder>()
            lines.forEach { (_, testClass, text) -> sessions.getOrPut(testClass) { StringBuilder() }.appendLine(text) }
            var logAborted = false
            sessions.forEach { (name, captured) ->
                val output = captured.toString()
                val testClass = name.takeIf { it.isNotEmpty() }
                // The last session of a log also owns the class-less run lines that follow its baseline.
                val ownsTail = testClass != null && testClass == tailClass
                val abort = MutationResultsParser.parseAbort(output, testClass)?.let {
                    if (ownsTail) MutationResultsParser.parseAbort(tailOutput, testClass) ?: it else it
                }
                val summary = MutationResultsParser.parseMutflowSummary(output)
                val completed = if (abort != null && ownsTail && summary.isEmpty()) {
                    MutationResultsParser.parseCompletedRuns(tailOutput)
                } else {
                    emptyList()
                }
                val parsed = MutationResultsParser.includeAbortedMutation(summary + completed, abort?.mutation)
                    .map { MutationResultsParser.qualifyTestClass(it, testClass) }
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
                MutationResultsParser.parseInterruptedRun(tailOutput, tailClass)?.let { abort ->
                    gaps += abort.gap
                    val completed = if (tailClass == null) emptyList() else {
                        MutationResultsParser.parseCompletedRuns(tailOutput)
                    }
                    val parsed = (completed + listOfNotNull(abort.mutation))
                        .map { MutationResultsParser.qualifyTestClass(it, tailClass) }
                    mutations += parsed
                    val evaluated = maxOf(parsed.size, 1)
                    val sessionDiscovered = maxOf(abort.discovered ?: evaluated, evaluated)
                    if (sessionDiscovered > evaluated) incomplete += tailClass
                    discovered += sessionDiscovered
                }
            }
        }
        return if (gaps.isEmpty()) null else RecoveredRun(mutations, gaps, discovered, incomplete)
    }
}
