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
    fun `stale ambiguous and non-surviving matches produce gaps rather than hiding outcomes`() {
        for (mutations in listOf(emptyList(), listOf(survivor, survivor), listOf(survivor.copy(result = MutationResultType.Killed)))) {
            val result = MutationResultsParser.assembleResults(mutations, emptyList(), equivalents = listOf(entry))
            assertEquals(0, result.equivalentCount)
            assertNull(result.mutationScore)
            assertEquals("STALE_EQUIVALENT", result.executionGaps.single().type)
            assertTrue(result.mutations.all { it.classification == null })
        }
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
    }
}
