package fixture

const val LIMIT = 10

class Core {
    fun classify(size: Int): String = if (size > LIMIT) "large" else "small"

    suspend fun delayAndRead(size: Int): String {
        kotlinx.coroutines.delay(1)
        return classify(size)
    }
}
