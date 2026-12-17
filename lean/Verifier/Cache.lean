import Std
import Verifier.Json
import Verifier.Sha256

namespace Verifier.Cache

open Verifier.Json

def sortedStrings (values : List String) : List String :=
  values.mergeSort (· ≤ ·)

def lemmaCacheKey (pinnedLawSha toolchain : String) (node : Value)
    (depKeys : List String) : String :=
  let fields := [
    ("pinned_law_sha", .str pinnedLawSha),
    ("toolchain", .str toolchain),
    ("src_interface", getD node "src_interface" .null),
    ("dst_interface", getD node "dst_interface" .null),
    ("body", getD node "body" .null),
    ("dep_keys", .arr (sortedStrings depKeys |>.map .str))
  ]
  Verifier.Sha256.hash (ByteArray.mk (canonical (.obj fields)).toUTF8.data)

def validStringList (value : Value) : Bool :=
  match value with
  | .arr values => values.all fun item => match item with | .str _ => true | _ => false
  | _ => false

def hasRequiredEntryFields (entry : Value) : Bool :=
  (get? entry "src_interface").isSome
    && (get? entry "dst_interface").isSome
    && (get? entry "body").isSome

def optionalEntryTypesValid (entry : Value) : Bool :=
  let lawOk := match get? entry "pinned_law_sha" with
    | none => true
    | some (.str _) => true
    | some _ => false
  let toolchainOk := match get? entry "toolchain" with
    | none => true
    | some (.str _) => true
    | some _ => false
  let depsOk := match get? entry "dep_keys" with
    | none => true
    | some value => validStringList value
  lawOk && toolchainOk && depsOk

def cacheEntryAccepted (lookupKey : String) (entry : Value) : Bool :=
  if !hasRequiredEntryFields entry || !optionalEntryTypesValid entry then false
  else
    let law := (get? entry "pinned_law_sha").bind string? |>.getD ""
    let toolchain := (get? entry "toolchain").bind string? |>.getD ""
    let deps := match get? entry "dep_keys" with
      | none => []
      | some (.arr values) => values.filterMap string?
      | some _ => []
    lemmaCacheKey law toolchain entry deps == lookupKey
      && get? entry "verdict" == some (.str "verified")

theorem cache_substitution_soundness (lookupKey : String) (entry : Value)
    (accepted : cacheEntryAccepted lookupKey entry = true) :
    (lemmaCacheKey
        ((get? entry "pinned_law_sha").bind string? |>.getD "")
        ((get? entry "toolchain").bind string? |>.getD "")
        entry
        (match get? entry "dep_keys" with
          | none => []
          | some (.arr values) => values.filterMap string?
          | some _ => []) == lookupKey) = true
      ∧ (get? entry "verdict" == some (.str "verified")) = true := by
  unfold cacheEntryAccepted at accepted
  split at accepted
  · simp at accepted
  ·
    simp only [Bool.and_eq_true] at accepted
    exact accepted

def cacheHits (nodeKeys available : List String) : List String :=
  nodeKeys.filter fun key => key ∈ available

def uniqueFirst (values : List String) : List String :=
  values.eraseDups

def unmatchedDelta (nodeKeys available : List String) : List String :=
  uniqueFirst (nodeKeys.filter fun key => key ∉ available)

theorem eraseDups_nodup : ∀ values : List String, values.eraseDups.Nodup
  | [] => by simp
  | head :: rest => by
      rw [List.eraseDups_cons, List.nodup_cons]
      constructor
      · intro membership
        rw [List.mem_eraseDups] at membership
        simp at membership
      · apply eraseDups_nodup (rest.filter fun value => !(value == head))
  termination_by values => values.length
  decreasing_by
    calc
      (rest.filter fun value => !(value == head)).length ≤ rest.length :=
        List.length_filter_le _ _
      _ < (head :: rest).length := by simp

theorem unmatched_delta_nodup (nodeKeys available : List String) :
    (unmatchedDelta nodeKeys available).Nodup := by
  exact eraseDups_nodup _

theorem unmatched_delta_subset_keys (nodeKeys available : List String) :
    ∀ key ∈ unmatchedDelta nodeKeys available, key ∈ nodeKeys := by
  intro key member
  simp only [unmatchedDelta, uniqueFirst, List.mem_eraseDups] at member
  exact (List.mem_filter.mp member).1

theorem unmatched_delta_complete (nodeKeys available : List String) :
    ∀ key ∈ nodeKeys, key ∈ cacheHits nodeKeys available
      ∨ key ∈ unmatchedDelta nodeKeys available := by
  intro key member
  by_cases hit : key ∈ available
  · left
    simp [cacheHits, member, hit]
  · right
    simp [unmatchedDelta, uniqueFirst, member, hit]

end Verifier.Cache
