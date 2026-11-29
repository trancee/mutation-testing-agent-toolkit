package fixture

import io.github.anschnapp.mutflow.MutationTarget

@MutationTarget
class Decision {
    fun allowed(port: Int): Boolean = port > 0
}
