package demo.`in`.`the pkg`

import demo.hold

fun top(x: Int): Int {
    return x + 1
}

fun neverTop(x: Int): Int {
    return x + 1
}

class `Class Tick` {
    fun member(x: Int): Int {
        return x + 1
    }

    fun `area m²`(x: Int): () -> Int {
        return hold {
            x + 2
        }
    }

    val `size m²` = hold {
        4
    }

    companion object {
        fun shared(x: Int): Int {
            return x + 1
        }
    }

    object `Object Tick` {
        fun nested(x: Int): Int {
            return x + 1
        }

        val held = hold {
            4
        }
    }
}

enum class `Kind Tick` {
    `first one` {
        override fun weigh(x: Int): Int {
            return x + 1
        }
    };

    abstract fun weigh(x: Int): Int
}
