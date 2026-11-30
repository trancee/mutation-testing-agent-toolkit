package fixture

class HangTarget {
    // Declared first so MutFlow's stable selection runs these variants before the hanging one.
    fun ready(pending: Int): Boolean = pending > 0

    fun empty(queue: List<Int>): Boolean = queue.isEmpty()
}
