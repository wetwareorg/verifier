import Std
import Verifier.Json

namespace Verifier.Interface

open Verifier.Json

def asciiDigit (c : Char) : Bool := '0' ≤ c && c ≤ '9'

def validNumericString (value : String) : Bool :=
  let chars := value.toList
  let unsigned := if chars.head? == some '+' || chars.head? == some '-' then chars.drop 1 else chars
  let unsignedText := String.ofList unsigned
  let decimalParts := unsignedText.splitOn "."
  let fractionParts := unsignedText.splitOn "/"
  match decimalParts, fractionParts with
  | [whole, fraction], [_] =>
      !whole.isEmpty && !fraction.isEmpty && whole.all asciiDigit && fraction.all asciiDigit
  | [_], [numerator, denominator] =>
      !numerator.isEmpty && !denominator.isEmpty
        && numerator.all asciiDigit && denominator.all asciiDigit
  | [_], [_] => !unsigned.isEmpty && unsigned.all asciiDigit
  | _, _ => false

def parseNumericString (value : String) : Option Rat := do
  if !validNumericString value then none else do
    let chars := value.toList
    let negative := chars.head? == some '-'
    let unsigned := if chars.head? == some '+' || negative then chars.drop 1 else chars
    let unsignedText := String.ofList unsigned
    if unsignedText.contains '/' then
      let parts := unsignedText.splitOn "/"
      let [numeratorText, denominatorText] := parts | none
      let numerator ← (String.ofList ((if negative then ['-'] else []) ++ numeratorText.toList)).toInt?
      let denominator ← String.toNat? denominatorText
      if denominator == 0 then none else some (mkRat numerator denominator)
    else if unsignedText.contains '.' then
      let parts := unsignedText.splitOn "."
      let [wholeText, fractionText] := parts | none
      let whole ← (String.ofList ((if negative then ['-'] else []) ++ wholeText.toList)).toInt?
      let fraction ← String.toNat? fractionText
      let denominator := 10 ^ fractionText.length
      let sign : Int := if negative then -1 else 1
      some (mkRat (whole * (Int.ofNat denominator) + sign * (Int.ofNat fraction)) denominator)
    else
      let integer ← (String.ofList ((if negative then ['-'] else []) ++ unsigned)).toInt?
      some (Rat.ofInt integer)

def parseNumeric (value : Value) : Option Rat :=
  match value with
  | .int number => some (Rat.ofInt number)
  | .str text => parseNumericString text
  | _ => none

def intervalCheck (lo value hi : Rat) : Bool :=
  decide (lo ≤ value ∧ value ≤ hi)

theorem interval_check_true_iff (lo value hi : Rat) :
    intervalCheck lo value hi = true ↔ lo ≤ value ∧ value ≤ hi := by
  simp [intervalCheck]

def nonlinearCheck (certificate : Value) : Bool :=
  truthy certificate

theorem nonlinear_without_certificate_never_passes :
    nonlinearCheck .null = false := rfl

theorem nonlinear_without_truthy_certificate_never_passes (certificate : Value)
    (notTruthy : truthy certificate = false) :
    nonlinearCheck certificate = false := by
  simp [nonlinearCheck, notTruthy]

inductive Outcome where
  | pass
  | unchecked (detail : String)
  | refuted (detail : String)
  | bad (detail : String)
  deriving Repr, Inhabited

def fractionText (value : Rat) : String :=
  if value.den == 1 then toString value.num
  else s!"{value.num}/{value.den}"

def field (value : Value) (key : String) : Option Value := get? value key

def requireNumber (value : Value) (key : String) : Option Rat :=
  field value key >>= parseNumeric

def evaluateInterval (constraint : Value) (index : Nat) : Outcome :=
  match requireNumber constraint "value", requireNumber constraint "lo",
      requireNumber constraint "hi" with
  | some value, some lo, some hi =>
      if lo > hi then .bad s!"constraint[{index}] lo > hi"
      else if intervalCheck lo value hi then .pass
      else
        let name := (field constraint "name").bind string? |>.getD s!"constraint[{index}]"
        .refuted s!"{name}: {fractionText value} outside [{fractionText lo}, {fractionText hi}]"
  | _, _, _ => .bad s!"constraint[{index}] invalid interval"

def defaultOnlyWhenAbsent (value : Value) (key : String) : Option Rat :=
  match field value key with
  | none => some 0
  | some present => parseNumeric present

def evaluateStrictMargin (constraint : Value) (index : Nat) : Outcome :=
  match requireNumber constraint "lhs", requireNumber constraint "rhs",
      defaultOnlyWhenAbsent constraint "eps", defaultOnlyWhenAbsent constraint "min_margin" with
  | some lhs, some rhs, some eps, some minMargin =>
      let margin := (lhs - eps) - (rhs + eps)
      if margin ≤ minMargin then
        let name := (field constraint "name").bind string? |>.getD s!"constraint[{index}]"
        .refuted s!"{name}: worst-case margin {fractionText margin} <= {fractionText minMargin}"
      else .pass
  | _, _, _, _ => .bad s!"constraint[{index}] invalid strict_margin"

def evaluateConstraint (constraint : Value) (index : Nat) : Outcome :=
  match constraint with
  | .obj _ =>
      match (field constraint "kind").bind string? with
      | some "nonlinear" =>
          if nonlinearCheck (getD constraint "linear_certificate" .null) then .pass
          else .unchecked s!"constraint[{index}] nonlinear without linear certificate"
      | some "interval" => evaluateInterval constraint index
      | some "strict_margin" => evaluateStrictMargin constraint index
      | kind => .bad s!"constraint[{index}] unknown kind {kind}"
  | _ => .bad s!"constraint[{index}] not an object"

def evaluateConstraints (constraints : List Value) : Outcome :=
  let rec loop (remaining : List Value) (index : Nat) : Outcome :=
    match remaining with
    | [] => .pass
    | constraint :: rest =>
        match evaluateConstraint constraint index with
        | .pass => loop rest (index + 1)
        | other => other
  loop constraints 0

end Verifier.Interface
