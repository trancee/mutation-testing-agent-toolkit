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
     * Returns null when no session reports an abort, because the JUnit XML path then owns the report.
     */
    fun recover(capturedLogs: List<String>): RecoveredRun? {
        val sessions = linkedMapOf<Pair<Int, String>, StringBuilder>()
        capturedLogs.forEachIndexed { index, log ->
            log.lineSequence().forEach { line ->
                val match = linePattern.matchEntire(line) ?: return@forEach
                sessions.getOrPut(index to match.groupValues[1]) { StringBuilder() }
                    .appendLine(match.groupValues[2])
            }
        }
        val mutations = mutableListOf<MutationResult>()
        val gaps = mutableListOf<ExecutionGap>()
        val incomplete = mutableSetOf<String?>()
        var discovered = 0
        sessions.forEach { (identity, captured) ->
            val output = captured.toString()
            val testClass = identity.second.takeIf { it.isNotEmpty() }
            val abort = MutationResultsParser.parseAbort(output, testClass)
            val parsed = MutationResultsParser.includeAbortedMutation(
                MutationResultsParser.parseMutflowSummary(output), abort?.mutation,
            ).map { MutationResultsParser.qualifyTestClass(it, testClass) }
            mutations += parsed
            abort?.let { gaps += it.gap }
            val sessionDiscovered = maxOf(
                abort?.discovered ?: MutationResultsParser.discoveredCount(output) ?: parsed.size,
                parsed.size,
            )
            if (sessionDiscovered > parsed.size) incomplete += testClass
            discovered += sessionDiscovered
        }
        return if (gaps.isEmpty()) null else RecoveredRun(mutations, gaps, discovered, incomplete)
    }
}
