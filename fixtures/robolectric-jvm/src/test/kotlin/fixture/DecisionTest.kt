package fixture

import android.net.Uri
import ch.trancee.mutation.robolectric.MutFlowRobolectricTestRunner
import io.github.anschnapp.mutflow.junit4.MutFlowTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.FixMethodOrder
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.MethodSorters
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33], manifest = Config.NONE)
class RegularDecisionTest {
    @Test fun allowedPort() {
        assertTrue(Decision().allowed(Uri.parse("https://example.test:8080").port))
    }
}

// Name order makes allowedPort run first, so a mutant it kills stops the run before setupObservations.
@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true)
@Config(sdk = [33], manifest = Config.NONE)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
class MutationDecisionTest {
    private var httpAllowed = false
    private var zeroAllowed = true

    @Before fun observeDecisions() {
        httpAllowed = Decision().allowed(Uri.parse("https://example.test:8080").port)
        zeroAllowed = Decision().allowed(Uri.parse("https://example.test:0").port)
    }

    @Test fun allowedPort() {
        println("[fixture] ran MutationDecisionTest::allowedPort")
        assertTrue(Decision().allowed(Uri.parse("https://example.test:8080").port))
    }

    // Uses only setup observations, so any mutant it kills was executed in @Before.
    @Test fun setupObservations() {
        println("[fixture] ran MutationDecisionTest::setupObservations")
        assertTrue(httpAllowed)
        assertFalse(zeroAllowed)
    }
}

@RunWith(MutFlowRobolectricTestRunner::class)
@Config(sdk = [33], manifest = Config.NONE)
class MissingSettingsTest {
    @Test fun requiresExplicitWrapping() = Unit
}

@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true)
@Config(sdk = [32, 33], manifest = Config.NONE)
class MultipleSdkTest {
    @Test fun oneVariantPerMethod() = Unit
}

@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true, testBudgetFactor = 1, testBudgetSlackMs = 200, testBudgetGraceMs = 1000)
@Config(sdk = [33], manifest = Config.NONE)
class BudgetDecisionTest {
    @Test fun mutationBudgetInterruptsSandboxThread() {
        if (Decision().allowed(Uri.parse("https://example.test:0").port)) {
            Thread.sleep(1000)
        }
    }
}

// The spin ignores interruption; the deadline turns a missing MutFlow abort into a failure instead of a hang.
@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true, testBudgetFactor = 1, testBudgetSlackMs = 200, testBudgetGraceMs = 1000)
@Config(sdk = [33], manifest = Config.NONE)
class AbortDecisionTest {
    @Test fun busySpinIgnoresInterrupt() {
        val deadline = System.nanoTime() + 30_000_000_000L
        while (Decision().allowed(Uri.parse("https://example.test:0").port)) {
            check(System.nanoTime() < deadline) { "MutFlow did not abort the non-interruptible spin within 30 s" }
        }
    }
}
