import Std

namespace Verifier.Sha256

abbrev Bytes := List UInt8
abbrev Words := Array UInt32

def initial : Words :=
  #[0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]

def constants : Array UInt32 :=
  #[0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
    0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
    0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]

def rotateRight (word : UInt32) (amount : Nat) : UInt32 :=
  (word >>> UInt32.ofNat amount) ||| (word <<< UInt32.ofNat (32 - amount))

def choose (x y z : UInt32) : UInt32 := (x &&& y) ^^^ (~~~x &&& z)
def majority (x y z : UInt32) : UInt32 := (x &&& y) ^^^ (x &&& z) ^^^ (y &&& z)
def big0 (x : UInt32) : UInt32 :=
  rotateRight x 2 ^^^ rotateRight x 13 ^^^ rotateRight x 22
def big1 (x : UInt32) : UInt32 :=
  rotateRight x 6 ^^^ rotateRight x 11 ^^^ rotateRight x 25
def small0 (x : UInt32) : UInt32 :=
  rotateRight x 7 ^^^ rotateRight x 18 ^^^ (x >>> 3)
def small1 (x : UInt32) : UInt32 :=
  rotateRight x 17 ^^^ rotateRight x 19 ^^^ (x >>> 10)

def wordAt (bytes : Bytes) (index : Nat) : UInt32 :=
  let byte (offset : Nat) := (bytes[index * 4 + offset]?.getD 0).toNat
  UInt32.ofNat (byte 0 * 16777216 + byte 1 * 65536 + byte 2 * 256 + byte 3)

def schedule (block : Bytes) : Words := Id.run do
  let mut words := Array.replicate 64 (0 : UInt32)
  for i in [:16] do
    words := words.set! i (wordAt block i)
  for i in [16:64] do
    words := words.set! i (small1 words[i - 2]! + words[i - 7]! +
      small0 words[i - 15]! + words[i - 16]!)
  return words

def compress (state : Words) (block : Bytes) : Words := Id.run do
  let words := schedule block
  let mut a := state[0]!
  let mut b := state[1]!
  let mut c := state[2]!
  let mut d := state[3]!
  let mut e := state[4]!
  let mut f := state[5]!
  let mut g := state[6]!
  let mut h := state[7]!
  for i in [:64] do
    let t1 := h + big1 e + choose e f g + constants[i]! + words[i]!
    let t2 := big0 a + majority a b c
    h := g
    g := f
    f := e
    e := d + t1
    d := c
    c := b
    b := a
    a := t1 + t2
  return #[state[0]! + a, state[1]! + b, state[2]! + c, state[3]! + d,
    state[4]! + e, state[5]! + f, state[6]! + g, state[7]! + h]

def be64 (value : Nat) : Bytes :=
  (List.range 8).map fun index =>
    UInt8.ofNat ((value / (256 ^ (7 - index))) % 256)

def pad (input : Bytes) : Bytes :=
  let withMarker := input ++ [0x80]
  let zeroCount := (56 + 64 - (withMarker.length % 64)) % 64
  withMarker ++ List.replicate zeroCount 0 ++ be64 (input.length * 8)

partial def blocks (input : Bytes) : List Bytes :=
  match input with
  | [] => []
  | _ => input.take 64 :: blocks (input.drop 64)

def hashBytes (input : Bytes) : Bytes :=
  let finalState := (blocks (pad input)).foldl (fun state block => compress state block) initial
  (List.range 8).flatMap fun i =>
    let word : UInt32 := finalState[i]!
    [word.toUInt8, (word >>> 8).toUInt8, (word >>> 16).toUInt8, (word >>> 24).toUInt8]
    |>.reverse

def hexDigit (n : Nat) : Char :=
  "0123456789abcdef".toList[n]!

def toHex (bytes : Bytes) : String :=
  String.ofList (bytes.flatMap fun byte =>
    let n := byte.toNat
    [hexDigit (n / 16), hexDigit (n % 16)])

def hash (input : ByteArray) : String :=
  toHex (hashBytes input.data.toList)

def selfTest : Bool :=
  hash (ByteArray.empty) ==
      "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    && hash ("abc".toUTF8) ==
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    && hash ("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq".toUTF8) ==
      "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"

end Verifier.Sha256
