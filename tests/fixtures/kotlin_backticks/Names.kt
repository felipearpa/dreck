package demo

fun `at the top`(x: Int): Int {
    if (x > 1) {
        return 1
    }
    return 2
}

fun `never at the top`(x: Int): Int {
    return x + 1
}

fun hold(run: () -> Int): () -> Int = run

@JvmInline
value class Id(val raw: Int)

class Box {
    fun `with a space`(x: Int): Int {
        if (x > 1) {
            return 1
        }
        return 2
    }

    fun `in`(x: Int): Int {
        return x + 1
    }

    fun `is`(x: Int): Int {
        return x + 1
    }

    fun `two ways`(x: Int): Int {
        return x + 1
    }

    fun `two ways`(x: String): Int {
        return x.length
    }

    fun `holds a lambda`(xs: List<Int>): List<Int> {
        val each = { x: Int ->
            x + 1
        }
        return xs.map(each)
    }

    fun `lambda never run`(): () -> Int {
        return {
            `at the top`(1) + `at the top`(2)
        }
    }

    fun `has a default`(x: Int = 1): Int {
        return x + 1
    }

    fun `takes an id`(id: Id): Int {
        return id.raw
    }

    fun `holds a fun`(x: Int): Int {
        fun `inner one`(y: Int): Int {
            return y + 1
        }
        return `inner one`(x)
    }

    fun `one name`(x: Int): Int {
        return x + 1
    }

    fun one_name(x: Int): Int {
        return x + 1
    }

    fun `never called`(x: Int): Int {
        return x + 1
    }

    val `held ran` = hold {
        `at the top`(1)
    }
    val `held never ran` = hold {
        `at the top`(1)
    }
    val `lazy ran` by lazy {
        `at the top`(1)
    }
    val `shares a name` = hold {
        `at the top`(1)
    }

    fun `shares a name`(): () -> Int {
        return hold {
            `at the top`(1)
        }
    }
}
