package fixture

import io.github.anschnapp.mutflow.MutFlow
import kotlin.test.Test
import kotlin.test.assertFalse

class BeforeAbortTest {
    @Test fun nonempty() {
        assertFalse(MutFlow.underTest { HangTarget().empty(listOf(1)) })
    }
}
