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
        val owner = if (listOf("Starting baseline run", "Activated mutation:", "Starting mutation run:").any(it::contains)) {
            ""
        } else {
            testClass
        }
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

    private val failure = MutationResultsParser.FAILURE_MARKER

    /** Three finished runs (killed, survived, timed out) before the run that hangs. */
    private val runsBeforeHang = arrayOf(
        "[mutflow] Starting baseline run",
        "[mutflow] Discovered mutation point: (Queue.kt:3) > with 1 variants",
        "[mutflow] Discovered mutation point: (Queue.kt:5) + with 1 variants",
        "[mutflow] Discovered mutation point: (Queue.kt:6) < with 1 variants",
        "[mutflow] Discovered mutation point: (Queue.kt:8) isEmpty() with 1 variants",
        "[mutflow] Discovered mutation point: (Queue.kt:9) == with 1 variants",
        "[mutflow] Activated mutation: (Queue.kt:3) > → >=",
        "[mutflow] Starting mutation run: (Queue.kt:3) > → >=",
        "[mutflow] Activated mutation: (Queue.kt:5) + → -",
        "[mutflow] Starting mutation run: (Queue.kt:5) + → -",
        "${failure}io.github.anschnapp.mutflow.MutantSurvivedException: MUTANT SURVIVED: (Queue.kt:5) + → -",
        "[mutflow] Activated mutation: (Queue.kt:6) < → <=",
        "[mutflow] Starting mutation run: (Queue.kt:6) < → <=",
        "${failure}io.github.anschnapp.mutflow.MutationTimedOutException: Test 'slow()' exceeded its wall-clock budget of 50 ms",
        "[mutflow] Activated mutation: (Queue.kt:8) isEmpty() → !isEmpty()",
        "[mutflow] Starting mutation run: (Queue.kt:8) isEmpty() → !isEmpty()",
    )

    @Test
    fun `runs an aborted class finished before the abort are recovered from its ordered output`() {
        val captured = mutflowLog("a.BeforeTest", *killedSession) + mutflowLog(
            "a.HangTest", *runsBeforeHang,
            "[mutflow] ABORT: test 'loop()' has not returned 10000 ms after being interrupted with mutation (Queue.kt:8) isEmpty() → !isEmpty() active.",
        )

        val recovered = AbortedRunRecovery.recover(listOf(captured))!!

        val hang = recovered.mutations.filter { it.testClass == "a.HangTest" }
        assertEquals(
            listOf(
                "(Queue.kt:3) > → >=" to MutationResultType.Killed,
                "(Queue.kt:5) + → -" to MutationResultType.Survived,
                "(Queue.kt:6) < → <=" to MutationResultType.TimedOut,
                "(Queue.kt:8) isEmpty() → !isEmpty()" to MutationResultType.TimedOut,
            ),
            hang.map { "(${it.sourceLocation}) ${it.originalOperator} → ${it.variantOperator}" to it.result },
        )
        assertEquals(listOf(null, null, null, true), hang.map { it.abortedRun })
        assertTrue(hang.all { it.killedByTests.isEmpty() && it.killedByTest == null })
        assertEquals(1, recovered.gaps.single().remainingUntested)
        assertEquals(6, recovered.discoveredMutations)
        assertEquals(setOf("a.HangTest"), recovered.incompleteTestClasses)
    }

    @Test
    fun `runs finished before a lost ABORT line are recovered too`() {
        val recovered = AbortedRunRecovery.recover(listOf(mutflowLog("a.HangTest", *runsBeforeHang)))!!

        assertTrue(recovered.gaps.single().reason!!.contains("not captured"))
        assertEquals(
            listOf(MutationResultType.Killed, MutationResultType.Survived, MutationResultType.TimedOut, MutationResultType.TimedOut),
            recovered.mutations.map { it.result },
        )
        assertTrue(recovered.mutations.all { it.testClass == "a.HangTest" })
        assertEquals(5, recovered.discoveredMutations)
        assertEquals(setOf("a.HangTest"), recovered.incompleteTestClasses)
    }

    @Test
    fun `lenient survival notices mark a run as survived`() {
        val runs = MutationResultsParser.parseCompletedRuns(
            listOf(
                "[mutflow] Starting mutation run: (Queue.kt:3) > → >=",
                "[mutflow] Mutation survived (lenient): (Queue.kt:3) > → >=",
                "[mutflow] Starting mutation run: (Queue.kt:5) + → -",
                "[mutflow] Mutation survived in this class (accumulate): (Queue.kt:5) + → -",
                "${failure}org.opentest4j.AssertionFailedError: expected: <1> but was: <2>",
                "[mutflow] Starting mutation run: (Queue.kt:8) isEmpty() → !isEmpty()",
            ).joinToString("\n"),
        )

        assertEquals(listOf(MutationResultType.Survived, MutationResultType.Survived), runs.map { it.result })
    }

    @Test
    fun `completed runs are not inferred when the output after the last baseline mixes test classes`() {
        val mixed = mutflowLog("a.HangTest", *runsBeforeHang) + "[a.OtherTest] unrelated line\n"

        val recovered = AbortedRunRecovery.recover(listOf(mixed))!!

        assertNull(recovered.gaps.single().testClass)
        assertEquals(listOf(true), recovered.mutations.map { it.abortedRun })
    }
}
