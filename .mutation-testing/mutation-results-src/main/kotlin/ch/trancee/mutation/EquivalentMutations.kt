package ch.trancee.mutation

import java.time.LocalDate
import java.time.format.DateTimeParseException
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
data class EquivalentMutation(
    val mutation: String,
    val reason: String,
    val reviewedBy: String,
    val date: String,
    val module: String? = null,
)

/**
 * Outcome of applying reviewed entries to one module's results. [unmatched] lists entries whose
 * source file was not observed by the run; they are neither classified nor gaps.
 */
data class EquivalentClassification(
    val mutations: List<MutationResult>,
    val gaps: List<ExecutionGap>,
    val unmatched: List<String>,
)

object EquivalentMutations {
    private val displayNamePattern = Regex("""^\(([^)]+)\) \S.* → \S.*$""")
    private val gradlePathPattern = Regex("""^:(?:[^:\s]+(?::[^:\s]+)*)?$""")

    fun parse(input: String): List<EquivalentMutation> =
        Json.decodeFromString<List<EquivalentMutation>>(input).also(::validate)

    /**
     * Applies the entries scoped to [module] (unscoped entries always apply). An entry classifies
     * every matching result when all of them survived. A killed or timed-out match is a
     * `STALE_EQUIVALENT` gap. An entry with no match is a gap (for example after a line shift) only
     * when its source file was observed and no class that observed the file is in
     * [incompleteTestClasses], i.e. each of them evaluated all of its discovered mutations.
     * Otherwise the run could not have evaluated the entry and it is listed as unmatched.
     */
    fun classify(
        mutations: List<MutationResult>,
        entries: List<EquivalentMutation>,
        module: String? = null,
        incompleteTestClasses: Set<String?> = emptySet(),
    ): EquivalentClassification {
        validate(entries)
        val classified = mutations.toMutableList()
        val gaps = mutableListOf<ExecutionGap>()
        val unmatched = mutableListOf<String>()
        val classesByFile = mutations.groupBy({ sourceFile(it.sourceLocation) }, { it.testClass })
        entries.filter { it.module == null || it.module == module }.forEach { entry ->
            val matches = mutations.indices.filter { displayName(mutations[it]) == entry.mutation }
            val entryFile = sourceFile(displayNamePattern.matchEntire(entry.mutation)!!.groupValues[1])
            val observers = classesByFile[entryFile].orEmpty()
            val detail = when {
                matches.isEmpty() && (observers.isEmpty() || observers.any { it in incompleteTestClasses }) -> {
                    unmatched += entry.mutation
                    null
                }
                matches.isEmpty() ->
                    "was not observed although every class that evaluated $entryFile ran exhaustively; " +
                        "the reviewed line may have moved"
                matches.any { mutations[it].result != MutationResultType.Survived } ->
                    "is not a surviving mutation in every matching result"
                else -> {
                    matches.forEach { classified[it] = mutations[it].copy(classification = "equivalent") }
                    null
                }
            }
            if (detail != null) {
                gaps += ExecutionGap(
                    type = "STALE_EQUIVALENT",
                    reason = "Reviewed equivalent ${entry.mutation} $detail",
                    mutation = entry.mutation,
                )
            }
        }
        return EquivalentClassification(classified, gaps, unmatched)
    }

    private fun displayName(mutation: MutationResult): String =
        "(${mutation.sourceLocation}) ${mutation.originalOperator} → ${mutation.variantOperator}"

    private fun sourceFile(location: String): String =
        location.replace(Regex(""":\d+$"""), "")

    private fun validate(entries: List<EquivalentMutation>) {
        entries.groupBy { it.mutation }.values.forEach { group ->
            val modules = group.map { it.module }
            require(group.size == 1 || (null !in modules && modules.distinct().size == modules.size)) {
                "Equivalent mutation entries must be unique per module"
            }
        }
        entries.forEach { entry ->
            require(listOf(entry.mutation, entry.reason, entry.reviewedBy, entry.date).all { it.isNotBlank() }) {
                "Equivalent mutation entries require nonblank mutation, reason, reviewedBy, and date"
            }
            require(displayNamePattern.matches(entry.mutation)) {
                "Equivalent mutation must be a MutFlow display name such as (File.kt:8) > → >=: ${entry.mutation}"
            }
            require(entry.module == null || gradlePathPattern.matches(entry.module)) {
                "Equivalent mutation module must be a Gradle project path such as :core: ${entry.module}"
            }
            try {
                LocalDate.parse(entry.date)
            } catch (error: DateTimeParseException) {
                throw IllegalArgumentException("Equivalent mutation date must be an ISO date: ${entry.date}", error)
            }
        }
    }
}
