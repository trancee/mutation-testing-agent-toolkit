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
)

object EquivalentMutations {
    fun parse(input: String): List<EquivalentMutation> =
        Json.decodeFromString<List<EquivalentMutation>>(input).also(::validate)

    fun classify(
        mutations: List<MutationResult>,
        entries: List<EquivalentMutation>,
    ): Pair<List<MutationResult>, List<ExecutionGap>> {
        validate(entries)
        val classified = mutations.toMutableList()
        val gaps = mutableListOf<ExecutionGap>()
        entries.forEach { entry ->
            val matches = mutations.indices.filter { displayName(mutations[it]) == entry.mutation }
            if (matches.size != 1 || mutations[matches.single()].result != MutationResultType.Survived) {
                val detail = when {
                    matches.isEmpty() -> "was not observed in the selected results"
                    matches.size > 1 -> "is ambiguous in the selected results"
                    else -> "is not a surviving mutation"
                }
                gaps += ExecutionGap(
                    type = "STALE_EQUIVALENT",
                    reason = "Reviewed equivalent ${entry.mutation} $detail",
                    mutation = entry.mutation,
                )
            } else {
                val index = matches.single()
                classified[index] = mutations[index].copy(classification = "equivalent")
            }
        }
        return classified to gaps
    }

    private fun displayName(mutation: MutationResult): String =
        "(${mutation.sourceLocation}) ${mutation.originalOperator} → ${mutation.variantOperator}"

    private fun validate(entries: List<EquivalentMutation>) {
        require(entries.map { it.mutation }.distinct().size == entries.size) {
            "Equivalent mutation entries must be unique"
        }
        entries.forEach { entry ->
            require(listOf(entry.mutation, entry.reason, entry.reviewedBy, entry.date).all { it.isNotBlank() }) {
                "Equivalent mutation entries require nonblank mutation, reason, reviewedBy, and date"
            }
            try {
                LocalDate.parse(entry.date)
            } catch (error: DateTimeParseException) {
                throw IllegalArgumentException("Equivalent mutation date must be an ISO date: ${entry.date}", error)
            }
        }
    }
}
