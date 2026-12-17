import Verifier.Audit
import Verifier.Sha256

open Verifier.Json
open Verifier.Audit

def getNamed (value : Value) (key : String) : Option Value := Verifier.Json.get? value key

def resultRecord (vector : Value) : Value :=
  let mode := (getNamed vector "mode").bind string? |>.getD ""
  let request := getNamed vector "request" |>.getD .null
  let cache := match getNamed vector "cache" with
    | some .null => none
    | some value => some value
    | none => none
  let result := auditMode mode request cache
  .obj [
    ("name", .str ((getNamed vector "name").bind string? |>.getD "")),
    ("result", withoutDetail (resultValue result))
  ]

def compareExpect (vector : Value) : Option String := do
  let name ← (getNamed vector "name").bind string?
  let expected ← getNamed vector "expect"
  let expectedFields ← object? expected
  let actual := resultRecord vector
  let actualFields ← object? (getD actual "result" .null)
  let mismatch := expectedFields.find? fun (key, value) =>
    match actualFields.find? fun actualField => actualField.1 == key with
    | none => true
    | some (_, actualValue) => canonical actualValue != canonical value
  match mismatch with
  | some (key, _) => some s!"{name}: mismatched {key}"
  | none => none

def auditVectors (vectors : List Value) : List (String × Option String) :=
  vectors.map fun vector =>
    ((getNamed vector "name").bind string? |>.getD "", compareExpect vector)

def main (args : List String) : IO UInt32 := do
  let emit := args.head? == some "--emit"
  let path := if emit then args[1]?.getD "../vectors/cache-1/vectors.json"
    else args.headD "../vectors/cache-1/vectors.json"
  if !Verifier.Sha256.selfTest then
    IO.eprintln "FAIL sha256 FIPS self-test"
    return 1
  let text ← IO.FS.readFile path
  match Verifier.Json.parse text with
  | .error message =>
      IO.eprintln s!"FAIL {path}: invalid JSON: {message}"
      return 1
  | .ok (.arr vectors) =>
      if emit then
        let output := .arr (vectors.map resultRecord)
        IO.println (Verifier.Json.canonical output)
        return 0
      let outcomes := auditVectors vectors
      let mut failed := false
      for (name, result) in outcomes do
        match result with
        | none => IO.println s!"ok {name}"
        | some reason =>
            failed := true
            IO.eprintln s!"FAIL {name}: {reason}"
      if failed then return 1 else return 0
  | .ok _ =>
      IO.eprintln s!"FAIL {path}: vector file must be an array"
      return 1
