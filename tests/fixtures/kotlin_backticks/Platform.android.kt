package demo

fun fetch2(): () -> Int {
    return hold {
        2
    }
}

fun neverFetched(x: Int): Int {
    return x + 1
}

val fetched = hold {
    3
}
