package ch.trancee.mutation

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class EquivalentMutationsTest {
    private val survivor = MutationResult("Decision.kt:8", ">", ">=", MutationResultType.Survived)
    private val killed = MutationResult("Decision.kt:9", "==", "!=", MutationResultType.Killed)
    private val entry = EquivalentMutation("(Decision.kt:8) > → >=", "unreachable boundary", "reviewer", "2026-11-29")

    @Test
    fun `reviewed survivor remains visible but is excluded from score and Wilson denominator`() {
        val result = MutationResultsParser.assembleResults(
            listOf(survivor, killed), emptyList(), equivalents = listOf(entry),
        )

        assertEquals(1, result.survived)
        assertEquals(2, result.mutationsEvaluated)
        assertEquals(1, result.equivalentCount)
        assertEquals(1.0, result.mutationScore)
        assertEquals("equivalent", result.mutations.first().classification)
        assertEquals(MutationResultsParser.calculateMetrics(listOf(killed)).confidenceIntervalLow, result.confidenceIntervalLow)
        val json = Json.parseToJsonElement(MutationResultsSerializer.toJson(result)).jsonObject
        assertEquals(3, json["schemaVersion"]!!.jsonPrimitive.content.toInt())
        assertEquals("equivalent", json["mutations"]!!.jsonArray.first().jsonObject["classification"]!!.jsonPrimitive.content)
        assertFalse(json["mutations"]!!.jsonArray.last().jsonObject.containsKey("classification"))
    }

    @Test
    fun `entry classifies every surviving result observed by several test classes`() {
        val mutations = listOf(survivor.copy(testClass = "a.WeakTest"), survivor.copy(testClass = "a.OtherTest"), killed)

        val result = MutationResultsParser.assembleResults(mutations, emptyList(), equivalents = listOf(entry))

        assertEquals(2, result.equivalentCount)
        assertEquals(0, result.gaps)
        assertTrue(result.mutations.take(2).all { it.classification == "equivalent" })
        assertEquals(1.0, result.mutationScore)
    }

    @Test
    fun `entry killed or timed out by any test class is stale`() {
        for (outcome in listOf(MutationResultType.Killed, MutationResultType.TimedOut)) {
            val mutations = listOf(survivor.copy(testClass = "a.WeakTest"), survivor.copy(testClass = "a.StrongTest", result = outcome))

            val result = MutationResultsParser.assembleResults(mutations, emptyList(), equivalents = listOf(entry))

            assertEquals(0, result.equivalentCount)
            assertNull(result.mutationScore)
            assertEquals("STALE_EQUIVALENT", result.executionGaps.single().type)
            assertTrue(result.mutations.all { it.classification == null })
        }
    }

    @Test
    fun `entry for an unobserved source file is listed as unmatched without a gap`() {
        val result = MutationResultsParser.assembleResults(
            listOf(killed.copy(sourceLocation = "Other.kt:9")), emptyList(), equivalents = listOf(entry),
        )

        assertEquals(0, result.gaps)
        assertEquals(1.0, result.mutationScore)
        assertEquals(listOf(entry.mutation), result.unmatchedEquivalents)
        val json = Json.parseToJsonElement(MutationResultsSerializer.toJson(result)).jsonObject
        assertEquals(entry.mutation, json["unmatchedEquivalents"]!!.jsonArray.single().jsonPrimitive.content)
    }

    @Test
    fun `entry absent from an exhaustively evaluated source file is stale because its line may have moved`() {
        val result = MutationResultsParser.assembleResults(
            listOf(survivor.copy(sourceLocation = "Decision.kt:12", testClass = "a.FullTest")), emptyList(),
            discoveredMutations = 1, equivalents = listOf(entry),
        )

        assertEquals("STALE_EQUIVALENT", result.executionGaps.single().type)
        assertTrue(result.executionGaps.single().reason!!.contains("may have moved"))
        assertNull(result.mutationScore)
        assertTrue(result.unmatchedEquivalents.isEmpty())
    }

    @Test
    fun `budget-limited run that left the entry untested lists it as unmatched`() {
        val result = MutationResultsParser.assembleResults(
            listOf(killed.copy(testClass = "a.BudgetTest")), emptyList(),
            discoveredMutations = 4, equivalents = listOf(entry),
        )

        assertEquals(0, result.gaps)
        assertEquals(1.0, result.mutationScore)
        assertEquals(listOf(entry.mutation), result.unmatchedEquivalents)
    }

    @Test
    fun `entry absence is a gap only when every class observing its file ran exhaustively`() {
        val full = killed.copy(testClass = "a.FullTest")
        val budgeted = killed.copy(sourceLocation = "Decision.kt:3", testClass = "a.BudgetTest")
        val elsewhere = budgeted.copy(sourceLocation = "Other.kt:3")

        val shared = MutationResultsParser.assembleResults(
            listOf(full, budgeted), emptyList(), discoveredMutations = 5,
            equivalents = listOf(entry), incompleteTestClasses = setOf("a.BudgetTest"),
        )
        val separate = MutationResultsParser.assembleResults(
            listOf(full, elsewhere), emptyList(), discoveredMutations = 5,
            equivalents = listOf(entry), incompleteTestClasses = setOf("a.BudgetTest"),
        )

        assertEquals(0, shared.gaps)
        assertEquals(listOf(entry.mutation), shared.unmatchedEquivalents)
        assertEquals("STALE_EQUIVALENT", separate.executionGaps.single().type)
        assertTrue(separate.unmatchedEquivalents.isEmpty())
    }

    @Test
    fun `module scoped entries apply only to their Gradle project`() {
        val scoped = entry.copy(module = ":core")
        val otherModule = entry.copy(mutation = "(Decision.kt:99) > → >=", module = ":other")
        val mutations = listOf(survivor, killed)

        val core = MutationResultsParser.assembleResults(
            mutations, emptyList(), equivalents = listOf(scoped, otherModule), module = ":core",
        )
        val app = MutationResultsParser.assembleResults(
            mutations, emptyList(), equivalents = listOf(scoped, otherModule), module = ":app",
        )

        assertEquals(1, core.equivalentCount)
        assertEquals(0, core.gaps)
        assertEquals(0, app.equivalentCount)
        assertEquals(0, app.gaps)
        assertTrue(app.unmatchedEquivalents.isEmpty())
    }

    @Test
    fun `recovered aborted run applies entries to the partial results`() {
        val output = """
            [mutflow] Starting baseline run
            [mutflow] Discovered mutation point: (Decision.kt:8) with 2 variants
            ✗ (Decision.kt:8) > → >=
                SURVIVED - no test caught this mutation!
            [mutflow] ABORT: test 'hangs()' has not returned after 1000ms with mutation (Decision.kt:8) > → < active.
        """.trimIndent()
        val abort = MutationResultsParser.parseAbort(output, "a.HangTest")!!
        val mutations = MutationResultsParser.includeAbortedMutation(
            MutationResultsParser.parseMutflowSummary(output), abort.mutation,
        )
        val timedOutEntry = entry.copy(mutation = "(Decision.kt:8) > → <")

        val result = MutationResultsParser.assembleResults(
            mutations, emptyList(), gaps = listOf(abort.gap), discoveredMutations = 2,
            equivalents = listOf(entry, timedOutEntry),
        )

        assertEquals(1, result.equivalentCount)
        assertEquals(listOf("ABORTED", "STALE_EQUIVALENT"), result.executionGaps.map { it.type })
        assertNull(result.mutationScore)
    }

    @Test
    fun `all equivalent survivors leave the score unavailable`() {
        val result = MutationResultsParser.assembleResults(listOf(survivor), emptyList(), equivalents = listOf(entry))
        assertEquals(1, result.equivalentCount)
        assertNull(result.mutationScore)
        assertNull(result.confidenceIntervalLow)
        assertEquals(0, result.gaps)
    }

    @Test
    fun `only surviving mutations can reduce the score denominator`() {
        assertThrows(IllegalArgumentException::class.java) {
            MutationResultsParser.calculateMetrics(listOf(killed.copy(classification = "equivalent")))
        }
        val survivors = List(10) { index ->
            survivor.copy(sourceLocation = "Decision.kt:$index", classification = if (index == 0) "equivalent" else null)
        }
        assertEquals(ConfidenceLevel.Low, MutationResultsParser.calculateMetrics(survivors).confidence)
    }

    @Test
    fun `review records require metadata and reject duplicates`() {
        val valid = """[{"mutation":"(Decision.kt:8) > → >=","reason":"boundary","reviewedBy":"owner","date":"2026-11-29"}]"""
        assertEquals(1, EquivalentMutations.parse(valid).size)
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.replace("boundary", " "))
        }
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.replace("2026-11-29", "2026-02-30"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.replace("\"boundary\"", "null"))
        }
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.dropLast(1) + "," + valid.drop(1))
        }
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.replace("(Decision.kt:8) > → >=", "Decision.kt:8 > -> >="))
        }
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(valid.replace("\"date\"", "\"module\":\"core\",\"date\""))
        }
        val core = valid.replace("\"date\"", "\"module\":\":core\",\"date\"")
        val app = valid.replace("\"date\"", "\"module\":\":app\",\"date\"")
        assertEquals(listOf(":core", ":app"), EquivalentMutations.parse(core.dropLast(1) + "," + app.drop(1)).map { it.module })
        assertThrows(IllegalArgumentException::class.java) {
            EquivalentMutations.parse(core.dropLast(1) + "," + valid.drop(1))
        }
    }
}
