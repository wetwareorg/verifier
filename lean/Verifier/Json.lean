import Std

namespace Verifier.Json

inductive Value where
  | int (value : Int)
  | float
  | str (value : String)
  | bool (value : Bool)
  | null
  | arr (values : List Value)
  | obj (values : List (String × Value))
  deriving Repr, BEq, Inhabited

def whitespace (c : Char) : Bool :=
  c == ' ' || c == '\n' || c == '\r' || c == '\t'

def trimLeft (cs : List Char) : List Char :=
  cs.dropWhile whitespace

def hexValue (c : Char) : Option Nat :=
  if '0' ≤ c && c ≤ '9' then some (c.toNat - '0'.toNat)
  else if 'a' ≤ c && c ≤ 'f' then some (c.toNat - 'a'.toNat + 10)
  else if 'A' ≤ c && c ≤ 'F' then some (c.toNat - 'A'.toNat + 10)
  else none

def readHex4 (cs : List Char) : Option (Nat × List Char) := do
  let a :: b :: c :: d :: rest := cs | none
  let a ← hexValue a
  let b ← hexValue b
  let c ← hexValue c
  let d ← hexValue d
  pure (a * 4096 + b * 256 + c * 16 + d, rest)

mutual
  partial def parseStringChars (cs : List Char) (acc : List Char := []) :
      Except String (String × List Char) := do
    match cs with
    | [] => throw "unterminated string"
    | '"' :: rest => pure (String.ofList acc.reverse, rest)
    | '\\' :: rest =>
        match rest with
        | '"' :: tail => parseStringChars tail ('"' :: acc)
        | '\\' :: tail => parseStringChars tail ('\\' :: acc)
        | '/' :: tail => parseStringChars tail ('/' :: acc)
        | 'b' :: tail => parseStringChars tail (Char.ofNat 8 :: acc)
        | 'f' :: tail => parseStringChars tail (Char.ofNat 12 :: acc)
        | 'n' :: tail => parseStringChars tail ('\n' :: acc)
        | 'r' :: tail => parseStringChars tail ('\r' :: acc)
        | 't' :: tail => parseStringChars tail ('\t' :: acc)
        | 'u' :: tail =>
            match readHex4 tail with
            | none => throw "invalid unicode escape"
            | some (code, after) =>
                if code ≥ 0xD800 && code ≤ 0xDBFF then
                  match after with
                  | '\\' :: 'u' :: more =>
                      match readHex4 more with
                      | some (low, tail') =>
                          if low ≥ 0xDC00 && low ≤ 0xDFFF then
                            let scalar := 0x10000 + (code - 0xD800) * 1024 + (low - 0xDC00)
                            parseStringChars tail' (Char.ofNat scalar :: acc)
                          else throw "invalid unicode surrogate"
                      | none => throw "invalid unicode surrogate"
                  | _ => throw "invalid unicode surrogate"
                else if code ≥ 0xDC00 && code ≤ 0xDFFF then
                  throw "invalid unicode surrogate"
                else
                  parseStringChars after (Char.ofNat code :: acc)
        | _ => throw "invalid string escape"
    | c :: rest =>
        if c.toNat < 32 then throw "unescaped control character"
        else parseStringChars rest (c :: acc)

  partial def parseArray (cs : List Char) : Except String (Value × List Char) := do
    let rest := trimLeft cs
    match rest with
    | ']' :: tail => pure (.arr [], tail)
    | _ =>
        let (first, tail) ← parseValue rest
        parseArrayTail tail [first]

  partial def parseArrayTail (cs : List Char) (values : List Value) :
      Except String (Value × List Char) := do
    match trimLeft cs with
    | ',' :: tail =>
        let (value, rest) ← parseValue (trimLeft tail)
        parseArrayTail rest (value :: values)
    | ']' :: tail => pure (.arr values.reverse, tail)
    | _ => throw "expected comma or closing bracket"

  partial def replaceObject (values : List (String × Value)) (key : String)
      (value : Value) : List (String × Value) :=
    match values with
    | [] => [(key, value)]
    | (current, item) :: rest =>
        if current == key then (current, value) :: rest
        else (current, item) :: replaceObject rest key value

  partial def parseObject (cs : List Char) : Except String (Value × List Char) := do
    let rest := trimLeft cs
    match rest with
    | '}' :: tail => pure (.obj [], tail)
    | '"' :: tail =>
        let (key, afterKey) ← parseStringChars tail
        match trimLeft afterKey with
        | ':' :: afterColon =>
            let (value, afterValue) ← parseValue (trimLeft afterColon)
            parseObjectTail afterValue [(key, value)]
        | _ => throw "expected colon"
    | _ => throw "expected object key"

  partial def parseObjectTail (cs : List Char) (values : List (String × Value)) :
      Except String (Value × List Char) := do
    match trimLeft cs with
    | ',' :: tail =>
        match trimLeft tail with
        | '"' :: afterQuote =>
            let (key, afterKey) ← parseStringChars afterQuote
            match trimLeft afterKey with
            | ':' :: afterColon =>
                let (value, afterValue) ← parseValue (trimLeft afterColon)
                parseObjectTail afterValue (replaceObject values key value)
            | _ => throw "expected colon"
        | _ => throw "expected object key"
    | '}' :: tail => pure (.obj values.reverse, tail)
    | _ => throw "expected comma or closing brace"

  partial def parseLiteral (cs : List Char) (literal : String) (value : Value) :
      Except String (Value × List Char) :=
    if literal.toList.isPrefixOf cs then .ok (value, cs.drop literal.length)
    else .error s!"expected {literal}"

  partial def digit (c : Char) : Bool := '0' ≤ c && c ≤ '9'

  partial def takeNumber (cs : List Char) (acc : List Char := []) : List Char × List Char :=
    match cs with
    | c :: rest =>
        if whitespace c || c == ',' || c == ']' || c == '}' then
          (acc.reverse, cs)
        else takeNumber rest (c :: acc)
    | [] => (acc.reverse, [])

  partial def validDigits (cs : List Char) : Bool := !cs.isEmpty && cs.all digit

  partial def validNumber (cs : List Char) : Bool :=
    let rest := if cs.head? == some '-' then cs.drop 1 else cs
    match rest with
    | '0' :: tail =>
        if tail.isEmpty then true
        else validNumberSuffix tail
    | first :: tail =>
        if digit first && first != '0' then
          let (whole, afterWhole) := (first :: tail).span digit
          validNumberSuffix afterWhole
        else false
    | [] => false

  partial def validNumberSuffix (cs : List Char) : Bool :=
    match cs with
    | [] => true
    | '.' :: tail =>
        let (fraction, afterFraction) := tail.span digit
        !fraction.isEmpty && validExponentOrEnd afterFraction
    | 'e' :: tail => validExponent tail
    | 'E' :: tail => validExponent tail
    | _ => false

  partial def validExponentOrEnd (cs : List Char) : Bool :=
    if cs.isEmpty then true
    else match cs with
      | 'e' :: tail => validExponent tail
      | 'E' :: tail => validExponent tail
      | _ => false

  partial def validExponent (cs : List Char) : Bool :=
    let rest := if cs.head? == some '+' || cs.head? == some '-' then cs.drop 1 else cs
    validDigits rest

  partial def parseNumber (cs : List Char) : Except String (Value × List Char) := do
    let (token, rest) := takeNumber cs
    if token.isEmpty || !validNumber token then throw "invalid number"
    if token.any (fun c => c == '.' || c == 'e' || c == 'E') then
      pure (.float, rest)
    else
      match (String.ofList token).toInt? with
      | some value => pure (.int value, rest)
      | none => throw "invalid integer"

  partial def parseValue (cs : List Char) : Except String (Value × List Char) := do
    match trimLeft cs with
    | [] => throw "expected value"
    | '"' :: rest =>
        let (value, tail) ← parseStringChars rest
        pure (.str value, tail)
    | '[' :: rest => parseArray rest
    | '{' :: rest => parseObject rest
    | 't' :: _ => parseLiteral (trimLeft cs) "true" (.bool true)
    | 'f' :: _ => parseLiteral (trimLeft cs) "false" (.bool false)
    | 'n' :: _ => parseLiteral (trimLeft cs) "null" .null
    | 'N' :: rest => parseLiteral ('N' :: rest) "NaN" .float
    | 'I' :: rest => parseLiteral ('I' :: rest) "Infinity" .float
    | '-' :: 'I' :: rest => parseLiteral ('-' :: 'I' :: rest) "-Infinity" .float
    | c :: rest =>
        if c == '-' || digit c then parseNumber (c :: rest)
        else throw "unexpected token"
end

def parse (text : String) : Except String Value := do
  let (value, rest) ← parseValue text.toList
  if (trimLeft rest).isEmpty then pure value else throw "trailing data"

def hexDigits : Array Char := #['0', '1', '2', '3', '4', '5', '6', '7',
  '8', '9', 'a', 'b', 'c', 'd', 'e', 'f']

def escapeChar (c : Char) : String :=
  if c == '"' then "\\\""
  else if c == '\\' then "\\\\"
  else if c == '\n' then "\\n"
  else if c == '\r' then "\\r"
  else if c == '\t' then "\\t"
  else if c.toNat == 8 then "\\b"
  else if c.toNat == 12 then "\\f"
  else if c.toNat < 32 then
    let code := c.toNat
    let hi := hexDigits[code / 16]!
    let lo := hexDigits[code % 16]!
    s!"\\u00{hi}{lo}"
  else String.singleton c

def quote (value : String) : String :=
  "\"" ++ String.join (value.toList.map escapeChar) ++ "\""

partial def canonical (value : Value) : String :=
  match value with
  | .int n => toString n
  | .float => "null"
  | .str s => quote s
  | .bool true => "true"
  | .bool false => "false"
  | .null => "null"
  | .arr values => "[" ++ String.intercalate "," (values.map canonical) ++ "]"
  | .obj fields =>
      let sorted := fields.mergeSort (fun left right => left.1 ≤ right.1)
      "{" ++ String.intercalate "," (sorted.map fun (key, item) =>
        quote key ++ ":" ++ canonical item) ++ "}"

partial def containsFloat : Value → Bool
  | .float => true
  | .arr values => values.any containsFloat
  | .obj values => values.any fun (_, value) => containsFloat value
  | _ => false

def get? (value : Value) (key : String) : Option Value :=
  match value with
  | .obj fields => (fields.find? fun field => field.1 == key).map Prod.snd
  | _ => none

def getD (value : Value) (key : String) (fallback : Value) : Value :=
  (get? value key).getD fallback

def string? : Value → Option String
  | .str value => some value
  | _ => none

def array? : Value → Option (List Value)
  | .arr values => some values
  | _ => none

def object? : Value → Option (List (String × Value))
  | .obj values => some values
  | _ => none

def truthy : Value → Bool
  | .null => false
  | .bool value => value
  | .int value => value != 0
  | .float => true
  | .str value => !value.isEmpty
  | .arr values => !values.isEmpty
  | .obj values => !values.isEmpty

end Verifier.Json
