package fixture

import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class CoreTest {
    @Test
    fun boundary() {
        assertEquals("small", Core().classify(LIMIT))
        assertEquals("large", Core().classify(LIMIT + 1))
    }

    @Test
    fun suspendFunction() = runTest {
        assertEquals("large", Core().delayAndRead(LIMIT + 1))
    }
}
