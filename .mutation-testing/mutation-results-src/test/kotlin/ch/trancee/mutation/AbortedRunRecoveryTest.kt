package ch.trancee.mutation

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class AbortedRunRecoveryTest {
    private fun log(testClass: String, vararg lines: String): String =
        lines.joinToString("") { "[$testClass] $it\n" }

    private val killedSession = arrayOf(
        "[mutflow] Starting baseline run",
        "[mutflow] Discovered mutation point: (Queue.kt:3) with 1 variants",
        "✓ (Queue.kt:3) > → >=",
        "    killed by: nonempty()",
        "Total mutations discovered: 1",
    )

    private fun abortSession(test: String) = arrayOf(
        "[mutflow] Starting baseline run",
        "[mutflow] Discovered mutation point: (Queue.kt:8) with 2 variants",
        "[mutflow] Activated mutation: (Queue.kt:8) isEmpty() → !isEmpty()",
        "[mutflow] ABORT: test '$test' has not returned after interruption with mutation (Queue.kt:8) isEmpty() → !isEmpty() active.",
    )

    @Test
    fun `groups sessions per class and qualifies their identities`() {
        val captured = log("a.BeforeTest", *killedSession) + log("a.HangTest", *abortSession("loop()"))

        val recovered = AbortedRunRecovery.recover(listOf(captured))!!

        assertEquals(listOf("a.BeforeTest", "a.HangTest"), recovered.mutations.map { it.testClass })
        assertEquals(listOf("a.BeforeTest::nonempty()"), recovered.mutations.first().killedByTests)
        assertEquals("a.BeforeTest::nonempty()", recovered.mutations.first().killedByTest)
        assertEquals(true, recovered.mutations.last().abortedRun)
        assertEquals(MutationResultType.TimedOut, recovered.mutations.last().result)
        assertEquals("a.HangTest", recovered.gaps.single().testClass)
        assertEquals(1, recovered.gaps.single().remainingUntested)
        assertEquals(3, recovered.discoveredMutations)
        assertEquals(setOf("a.HangTest"), recovered.incompleteTestClasses)
    }

    @Test
    fun `keeps sessions of several test-task logs apart and sums their discoveries`() {
        val jvm = log("a.HangTest", *abortSession("loop()"))
        val other = log("a.HangTest", *killedSession)

        val recovered = AbortedRunRecovery.recover(listOf(jvm, other))!!

        assertEquals(listOf(MutationResultType.TimedOut, MutationResultType.Killed), recovered.mutations.map { it.result })
        assertEquals(1, recovered.gaps.size)
        assertEquals(3, recovered.discoveredMutations)
    }

    @Test
    fun `output without a class name stays unqualified`() {
        val recovered = AbortedRunRecovery.recover(listOf(log("", *killedSession) + log("", *abortSession("loop()"))))!!

        assertTrue(recovered.mutations.all { it.testClass == null })
        assertEquals(listOf("nonempty()"), recovered.mutations.first().killedByTests)
        assertNull(recovered.gaps.single().testClass)
    }

    @Test
    fun `test names containing apostrophes are kept whole`() {
        val recovered = AbortedRunRecovery.recover(listOf(log("a.HangTest", *abortSession("doesn't hang()"))))!!

        assertEquals("doesn't hang()", recovered.gaps.single().test)
        assertEquals("(Queue.kt:8) isEmpty() → !isEmpty()", recovered.gaps.single().mutation)
    }

    /** MutFlow logs baseline and activation lines outside any test class, as Gradle captures them. */
    private fun mutflowLog(testClass: String, vararg lines: String): String = lines.joinToString("") {
        val owner = if (it.contains("Starting baseline run") || it.contains("Activated mutation:")) "" else testClass
        "[$owner] $it\n"
    }

    @Test
    fun `a session that stops mid-mutation is recovered when the ABORT line was lost`() {
        val lostAbort = abortSession("loop()").dropLast(1).toTypedArray()

        val recovered = AbortedRunRecovery.recover(
            listOf(mutflowLog("a.BeforeTest", *killedSession) + mutflowLog("a.HangTest", *lostAbort)),
        )!!

        val gap = recovered.gaps.single()
        assertEquals("ABORTED", gap.type)
        assertEquals("a.HangTest", gap.testClass)
        assertNull(gap.test)
        assertEquals("(Queue.kt:8) isEmpty() → !isEmpty()", gap.mutation)
        assertTrue(gap.reason!!.contains("not captured"), gap.reason)
        assertEquals(1, gap.remainingUntested)
        assertEquals(MutationResultType.TimedOut, recovered.mutations.last().result)
        assertEquals(3, recovered.discoveredMutations)
        assertEquals(setOf("a.HangTest"), recovered.incompleteTestClasses)
    }

    @Test
    fun `a captured ABORT with class-less activation lines yields one gap`() {
        val captured = mutflowLog("a.BeforeTest", *killedSession) + mutflowLog("a.HangTest", *abortSession("loop()"))

        val recovered = AbortedRunRecovery.recover(listOf(captured))!!

        assertEquals("loop()", recovered.gaps.single().test)
        assertEquals(2, recovered.mutations.size)
    }

    @Test
    fun `a session that activated mutations and printed its summary is not treated as interrupted`() {
        val completed = mutflowLog(
            "a.QueueTest",
            "[mutflow] Starting baseline run",
            "[mutflow] Discovered mutation point: (Queue.kt:3) with 1 variants",
            "[mutflow] Activated mutation: (Queue.kt:3) > → >=",
            "✓ (Queue.kt:3) > → >=",
            "    killed by: nonempty()",
            "Total mutations discovered: 1",
        )

        assertNull(AbortedRunRecovery.recover(listOf(completed)))
    }

    @Test
    fun `logs without an abort or prefix are not recovered`() {
        assertNull(AbortedRunRecovery.recover(listOf(log("a.BeforeTest", *killedSession), "unprefixed line\n", "")))
        assertNull(AbortedRunRecovery.recover(listOf(abortSession("loop()").joinToString("\n"))))
    }

    @Test
    fun `recovered results apply module scoped equivalents and stay unscored`() {
        val recovered = AbortedRunRecovery.recover(listOf(log("a.HangTest", *abortSession("loop()"))))!!
        val review = EquivalentMutation("(Queue.kt:8) isEmpty() → !isEmpty()", "reviewed", "owner", "2026-11-29", ":core")

        val core = recovered.toResults(listOf(review), module = ":core", generatedAt = 1L)
        val app = recovered.toResults(listOf(review), module = ":app", generatedAt = 1L)

        assertEquals(listOf("ABORTED", "STALE_EQUIVALENT"), core.executionGaps.map { it.type })
        assertEquals(listOf("ABORTED"), app.executionGaps.map { it.type })
        assertNull(app.mutationScore)
        assertEquals(2, app.totalMutations)
        assertEquals(1, app.untestedMutations)
    }
}
