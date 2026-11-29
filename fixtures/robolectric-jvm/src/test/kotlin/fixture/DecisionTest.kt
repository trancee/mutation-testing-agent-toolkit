package fixture

import android.net.Uri
import ch.trancee.mutation.robolectric.MutFlowRobolectricTestRunner
import io.github.anschnapp.mutflow.junit4.MutFlowTest
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33], manifest = Config.NONE)
class RegularDecisionTest {
    @Test fun allowedPort() {
        assertTrue(Decision().allowed(Uri.parse("https://example.test:8080").port))
    }
}

@RunWith(MutFlowRobolectricTestRunner::class)
@MutFlowTest(wrapTestMethods = true)
@Config(sdk = [33], manifest = Config.NONE)
class MutationDecisionTest {
    @Test fun allowedPort() {
        assertTrue(Decision().allowed(Uri.parse("https://example.test:8080").port))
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
