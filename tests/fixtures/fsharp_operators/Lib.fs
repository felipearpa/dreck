module Lib

let (+.) a b =
    if a > b then
        a
    else
        b

let (-.) a b =
    if a > b then
        a
    else
        b

let (|Even|Odd|) n =
    if n % 2 = 0 then
        Even
    else
        Odd

type Money =
    { Cents: int }

    static member (+) (a: Money, b: Money) =
        if a.Cents > 0 then
            { Cents = a.Cents + b.Cents }
        else
            b

    static member (-) (a: Money, b: Money) =
        if a.Cents > 0 then
            { Cents = a.Cents - b.Cents }
        else
            b

    static member (~-) (a: Money) = { Cents = -a.Cents }

    static member ( * ) (a: Money, times: int) =
        { Cents = a.Cents * times }

    member a.Double() =
        a + a

type Gate(limit: int) = // a class
    let within x =
        x < limit

    member _.Open(x) =
        if within x then
            1
        else
            2

    member _.Shut(x) =
        x + 1

type Coin = // a record
    { Worth: int }

    member coin.Twice() =
        coin.Worth * 2

    static member (+) (a: Coin, b: Coin) =
        { Worth = a.Worth + b.Worth }

type Shape = // a union
    | Dot
    | Line of int

    member shape.Size() =
        match shape with
        | Dot -> 0
        | Line length -> length

[<Struct>]
type Point = (* a struct *) // of two
    { X: int
      Y: int }

    member point.Sum() =
        point.X + point.Y

and Pair(a: int) = // an `and` type
    member _.Sum(b) =
        a + b

    member _.Never(b) =
        a - b

let after x =
    x + 1
