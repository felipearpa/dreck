module Demo.Values

open System

let one () = 1
let hold (f: int -> int) = f
let pick (n: int) (f: int -> int) (g: int -> int) = [ f; g ]

let lineNever = hold (fun x -> x + 1)
let lineRan = hold (fun x -> x + 1)
let lineIfNever = hold (fun x -> if x > 5 then 1 else 2)
let lineIfRan = hold (fun x -> if x > 5 then 1 else 2)

let threeNever =
    hold (fun x ->
        let y = x + one ()
        y + 1)

let threeRan =
    hold (fun x ->
        let y = x + one ()
        y + 1)

let threeIfNever =
    hold (fun x ->
        let y = x + one ()
        if y > 5 then 1 else 2)

let threeIfRan =
    hold (fun x ->
        let y = x + one ()
        if y > 5 then 1 else 2)

let firstOfTwoRan =
    pick
        (one ())
        (fun x ->
            let y = x + 1
            y + 1)
        (fun x ->
            let y = x + one ()
            let z = y + 1
            z + 1)

let sameLineFirstRan = pick 1 (fun x -> x + 1) (fun x -> x + 2)

let nestedNever =
    hold (fun x ->
        let inner = hold (fun y -> y + one ())
        if x > 100 then inner x else x)

let nestedOuterRan =
    hold (fun x ->
        let inner = hold (fun y -> y + one ())
        if x > 100 then inner x else x)

let nestedThreeOuterRan =
    hold (fun x ->
        let inner =
            hold (fun y ->
                let z = y + one ()
                z + 1)

        List.length [ inner ])

let directNever = fun x -> x + 1
let directRan = fun x -> x + 1

let directArmsRan =
    function
    | 1 -> one ()
    | _ -> 2

let directNestedRan =
    fun x ->
        if x > 5 then
            hold (fun y -> y + 1) x
        else
            x

let ``odd name`` = fun x -> x + 1

let lastArmRan =
    hold (
        function
        | 1 -> one ()
        | 2 -> 3
        | _ -> 4)

let objectNever =
    { new IDisposable with
        member _.Dispose() =
            let n = one ()
            ignore n }

let objectFirstRan =
    { new IFormattable with
        member _.ToString(format, provider) =
            let text = format + "a"
            text
      interface IDisposable with
        member _.Dispose() =
            let n = one ()
            ignore n }

let seqAroundNever =
    seq {
        yield one ()

        if one () > 5 then
            yield! List.map (fun x -> x + 1) [ 1 ]
    }

let seqAroundRan =
    seq {
        yield one ()
        yield hold (fun x -> x + 1) 1
    }

let asyncLineNotRun = async { return hold (fun x -> x + 1) }
let asyncLineAroundNever = async { return hold (fun x -> x + 1) }

let asyncAroundNever =
    async {
        let! a = async { return one () }
        return hold (fun x -> x + a)
    }

let asyncAroundThreeNever =
    async {
        let! a = async { return one () }

        return
            hold (fun x ->
                let y = x + a
                y + 1)
    }

let asyncAroundThreeRan =
    async {
        let! a = async { return one () }

        return hold (fun x ->
            let y = x + a
            y + 1)
    }

let asyncLoopAroundNever =
    async {
        for i in 1 .. 2 do
            hold (fun x -> x + i) |> ignore
    }

let asyncBesideRan =
    hold (fun x ->
        let y = x + 1
        y + 1),
    async { return hold (fun x -> x + 1) }

let asyncInside =
    fun x ->
        async {
            let! a = async { return x }
            return a + 1
        }

let lazyAroundNever = lazy (hold (fun x -> x + 1))

let inlinedNever = Option.map (fun x -> x + 1) (if one () = 1 then None else Some 1)
let inlinedBesideRan =
    Option.map (fun f -> f) (Some 1) |> ignore

    hold (fun x ->
        let y = x + 1
        y + 1)

let inlinedInAsync = async { return Option.map (fun x -> x + 1) (if one () = 1 then None else Some 1) }
let quoted = <@ fun x -> x + 1 @>
let creationIfNever = pick (if one () = 1 then 1 else 2) (fun x -> if x > 5 then 1 else 2) id

let localRan =
    let step y = y + one ()

    hold (fun x ->
        let y = step x
        y + 1)

let besideAsync (work: Async<int>) (f: int -> int) =
    Async.StartImmediate(Async.Ignore work)
    f

let besideLazy (f: int -> int) (work: Lazy<int>) =
    work.Value |> ignore
    f

let asyncBeforeNever = besideAsync (async { return one () }) (fun x -> x + 1)
let lazyAfterNever = besideLazy (fun x -> x + 1) (lazy (one ()))
let seqBeforeNever = pick (Seq.length (seq { yield one () })) (fun x -> x + 1) id

let asyncBeforeThreeNever =
    besideAsync (async { return one () }) (fun x ->
        let y = x + 1
        y + 1)

let asyncBeforeThreeRan =
    besideAsync (async { return one () }) (fun x ->
        let y = x + 1
        y + 1)

let lazyClosingNever =
    besideLazy (fun x ->
        x + 1) (lazy (one ()))

let genericNever<'a> = List.map (fun (x: 'a) -> x, 1)
let genericRan<'a> = List.map (fun (x: 'a) -> x, 1)

let genericThreeNever<'a> =
    List.map (fun (x: 'a) ->
        let y = x
        y, 1)

[<CompiledName("Renamed")>]
let renamedRan = fun x -> x + 1

[<CompiledName("RenamedToo")>]
let renamedNever = fun x -> x + 1

let (+.) = fun a b -> a + b + 1
let (|Small|_|) = function x when x < 5 -> Some x | _ -> None
let typedRan = ((fun x -> x + 1): int -> int)
let castNever = (fun (x: int) -> x + 1) :> obj
let mutable changingNever = fun x -> x + 1
let mutable changingRan = fun x -> x + 1

let noteAfterRan =
    async {
        return
            hold (fun x ->
                let y = x + 1
                y + 1) // note
    }

let noteAfterArrowNever =
    besideAsync (async { return one () }) (fun x -> // note
        let y = x + 1
        y + 1)

let noteAfterArrowRan =
    besideAsync (async { return one () }) (fun x -> (* note *)
        let y = x + 1
        y + 1)

let noteBeforeRan =
    ( // note
        fun x ->
            let y = x + 1
            y + 1)

let noteLastNever =
    hold (fun x ->
        x + 1
        // note
    )

let noteLastRan =
    hold (fun x ->
        x + 1
        // note
    )

let get_direct = fun x -> x + 1
let set_direct = fun x -> x + 1
let get_heldNever = hold (fun x -> x + 1)

let yieldBeforeNever = pick (List.length [ yield! Seq.truncate 1 [ 1; 2 ] ]) (fun x -> x + 1) id
let yieldInArrayNever = pick (Array.length [| yield! Seq.truncate 1 [ 1; 2 ] |]) (fun x -> x + 1) id

let yieldBeforeThreeRan =
    pick (List.length [ yield! Seq.truncate 1 [ 1; 2 ] ]) (fun x ->
        let y = x + 1
        y + 1) id

let listRan = [ hold (fun x -> x + 1) ]

let listInAsyncRan =
    async {
        return
            [ fun x ->
                let y = x + 1
                y + 1 ]
    }

let arrayInAsyncRan =
    async {
        return
            [| fun x ->
                let y = x + 1
                y + 1 |]
    }

let recordInAsyncRan =
    async {
        return
            {| Go = fun x ->
                let y = x + 1
                y + 1 |}
    }

let functionInAsyncNever =
    async {
        let step x =
            let y = x + 1
            y + 1

        return fun x ->
            let z = step x
            z + 1
    }

let functionInAsyncRan =
    async {
        let step x =
            let y = x + 1
            y + 1

        return fun x ->
            let z = step x
            z + 1
    }

let yieldInsideNever = [ hold (fun x -> List.length [ yield! [ x ]; yield 2 ]) ]
let yieldInsideRan = [ hold (fun x -> List.length [ yield! [ x ]; yield 2 ]) ]

let yieldInFunctionNever =
    [ let step x = List.length [ yield! [ x ]; yield 2 ]
      hold (fun x -> step x) ]

let yieldInFunctionRan =
    [ let step x = List.length [ yield! [ x ]; yield 2 ]
      hold (fun x -> step x) ]

let yieldAroundNever = [ yield hold (fun x -> x + 1); yield! Seq.truncate 1 [ hold id ] ]
let ``get_odd name`` = fun x -> x + 1

type Box() =
    let fieldNever = hold (fun x -> x + 1)
    let fieldRan = hold (fun x -> x + 1)

    let fieldThreeNever =
        hold (fun x ->
            let y = x + one ()
            y + 1)

    let fieldDirectRan = fun x -> x + 1
    static let staticNever = hold (fun x -> x + 1)
    static let staticRan = hold (fun x -> x + 1)
    member _.Fields = [ fieldNever; fieldRan; fieldThreeNever ]
    member _.Direct = fieldDirectRan 1
    static member Statics = [ staticNever; staticRan ]

let besideNever =
    [ hold (fun x ->
          if x > 1 then 1
          else 2)
      hold (fun x ->
          let y = 10 / (x - 1)
          let z = y + 1
          z) ]

let besideThrew =
    [ hold (fun x ->
          if x > 1 then 1
          else 2)
      hold (fun x ->
          let y = 10 / (x - 1)
          let z = y + 1
          z) ]

let besideCaught =
    [ hold (fun x ->
          if x > 1 then 1
          else 2)
      hold (fun x ->
          try
              10 / x
          with _ ->
              printfn "none"
              0) ]

let besideRan =
    [ hold (fun x ->
          if x > 1 then 1
          else 2)
      hold (fun x ->
          let y = 10 / (x - 1)
          let z = y + 1
          z) ]

let keep (f: int -> unit) = f

let besideEmptyNever =
    [ keep (fun x ->
          if x > 1 then ()
          else ignore 2)
      keep (fun _ ->
          ()
      ) ]

let besideEmptyRan =
    [ keep (fun x ->
          if x > 1 then ()
          else ignore 2)
      keep (fun _ ->
          ()
      ) ]

let nestedIfRan =
    hold (fun x ->
        let inner =
            hold (fun y ->
                let z = y + 1
                z)
        if x > 1 then inner 1
        else 2)

let asyncOf (n: int) = async { return n }
let taskOf (n: int) = Threading.Tasks.Task.FromResult n
let wrap (f: int -> 'a) = f

let asyncStepsRan =
    wrap (fun n ->
        async {
            let! a = asyncOf n
            let! b = asyncOf a
            let! c = asyncOf b
            if c > 1 then
                return 1
            else
                return 2
        })

let asyncStepsFunction n =
    async {
        let! a = asyncOf n
        let! b = asyncOf a
        let! c = asyncOf b
        if c > 1 then
            return 1
        else
            return 2
    }

let taskStepsRan =
    wrap (fun n ->
        task {
            let! a = taskOf n
            let! b = taskOf a
            let! c = taskOf b
            if c > 1 then
                return 1
            else
                return 2
        })

let taskStepsFunction n =
    task {
        let! a = taskOf n
        let! b = taskOf a
        let! c = taskOf b
        if c > 1 then
            return 1
        else
            return 2
    }

type IStore =
    abstract Load: int -> int
    abstract Save: int -> int
    abstract Drop: int -> int

let storeLoadRan =
    { new IStore with
        member _.Load n = if n > 1 then 1 else 2

        member _.Save n =
            let next = n + 1
            next * 2

        member _.Drop n =
            let next = n + 1
            next * 3 }

let storeLoadNever =
    { new IStore with
        member _.Load n = if n > 1 then 1 else 2

        member _.Save n =
            let next = n + 1
            next * 2

        member _.Drop n =
            let next = n + 1
            next * 3 }

type ISteps =
    abstract Work: int -> Async<int>
    abstract Each: int list -> int list

let stepsWorkRan =
    { new ISteps with
        member _.Work n =
            async {
                let! a = asyncOf n
                let! b = asyncOf a

                if b > 1 then
                    return 1
                else
                    return 2
            }

        member _.Each items =
            items
            |> List.map (fun item ->
                let next = item + 1
                next * 2)
      interface IDisposable with
        member _.Dispose() =
            let n = one ()
            ignore n }

let storeInFunctionRan =
    wrap (fun n ->
        { new IStore with
            member _.Load m = if m > n then 1 else 2

            member _.Save m =
                let next = m + n
                next * 2

            member _.Drop m =
                let next = m + n
                next * 3 })
