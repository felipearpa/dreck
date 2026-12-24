import Foundation

func hold(_ make: @escaping () -> Int) -> () -> Int { make }
func check(_ on: @autoclosure () -> Bool, _ make: @escaping () -> Int) -> () -> Int { _ = on(); return make }
func pick(_ first: Int, _ a: @escaping () -> Int, _ b: @escaping () -> Int) -> [() -> Int] { [a, b] }
func one() -> Int { 1 }
func yes() -> Bool { CommandLine.arguments.count > 0 }

@propertyWrapper struct Kept { var wrappedValue: () -> Int }

class Box {
    let lineRan = hold { one() }
    let lineNever = hold { one() }
    let blockRan = hold {
        one()
    }
    let blockNever = hold {
        one()
    }
    let halfRan = hold {
        if yes() {
            return 1
        }
        return 2
    }
    lazy var lazyRan: Int = { one() }()
    lazy var lazyNever = hold { one() }
    static let shared = hold { one() }
    @Kept var kept = { one() }
    let autoclosure = check(yes() && yes(), { one() })
    let oneOfTwo = pick(
        one(),
        { one() },
        {
            one()
        }
    )
    let sameLine = pick(1, { one() }, { one() })
    var observed = hold { one() } {
        didSet {
            _ = one()
        }
    }
    static var watched: () -> Int = { one() } {
        didSet {
            _ = one()
        }
    }
    let predicate = #Predicate<Int> { $0 > 1 }
    let filter = hold {
        let over = #Predicate<Int> { $0 > 1 }
        return (try? over.evaluate(2)) == true ? 1 : 0
    }
    let first = 1, second = hold { one() },
        third = hold { one() }
    #if os(Linux)
    let elsewhere = hold { one() }
    #endif
    var computed: Int {
        one()
    }
}
