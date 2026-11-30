package fixture

import io.github.anschnapp.mutflow.MutFlow
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.yield
import kotlin.test.Test

class HangTest {
    @Test fun loop() {
        MutFlow.underTest {
            runTest {
                val target = HangTarget()
                // Runs before the hang, so their outcomes must survive the abort.
                check(target.ready(1))
                val queue = listOf(1)
                while (target.empty(queue)) yield()
            }
        }
    }
}
