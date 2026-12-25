prefix operator √
postfix operator ^^
infix operator <+>: AdditionPrecedence
infix operator <->: AdditionPrecedence

struct Money: Comparable {
    let cents: Int

    static func == (a: Money, b: Money) -> Bool {
        a.cents == b.cents
    }

    static func < (a: Money, b: Money) -> Bool {
        if a.cents < 0 {
            return true
        }
        return a.cents < b.cents
    }

    static func + (a: Money, b: Money) -> Money {
        Money(cents: a.cents + b.cents)
    }

    static func - (a: Money, b: Money) -> Money {
        if a.cents < b.cents {
            return Money(cents: 0)
        }
        return Money(cents: a.cents - b.cents)
    }

    static prefix func ! (a: Money) -> Bool {
        a.cents == 0
    }

    func twice() -> Money {
        self + self
    }
}

extension Money {
    static func += (a: inout Money, b: Money) {
        a = a + b
    }

    static func <+> <T: Collection>(a: Money, b: T) -> Money where T.Element == Money {
        b.reduce(a) { sum, each in
            each.cents > 0 ? sum + each : sum
        }
    }

    static func ??(a: Money, b: Int) -> Int { a.cents > b ? a.cents : b }

    static postfix func ^^ (a: Money) -> Money {
        a + a
    }
}

prefix func √ (a: Money) -> Money {
    Money(cents: a.cents / 2)
}

func <-> (a: Money, b: Money) -> Int {
    a.cents - b.cents
}

func ==<T>(a: [T], b: Int) -> Bool {
    a.count == b
}

protocol Adding {
    static func + (a: Self, b: Self) -> Self
    static prefix func - (a: Self) -> Self
}

func beside() -> Int {
    1
}
