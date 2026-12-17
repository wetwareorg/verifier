import Std
import Verifier.Json
import Verifier.Sha256
import Verifier.Interface
import Verifier.Cache
import Verifier.Morphism
import Verifier.Membrane

namespace Verifier.Audit

open Verifier.Json

inductive Result where
  | refusal (code detail : String)
  | verdict (name : String) (fields : List (String × Value)) (detail : String)
  | bound (fields : List (String × Value))
  deriving Repr

def billable : Result → Bool
  | .verdict _ _ _ => true
  | _ => false

def resultVerdict : Result → Option String
  | .verdict name _ _ => some name
  | _ => none

theorem refusal_is_not_billable (code detail : String) :
    billable (.refusal code detail) = false := rfl

theorem billable_iff_verdict (result : Result) :
    billable result = (resultVerdict result).isSome := by
  cases result <;> rfl

def refusal (code detail : String) : Result := .refusal code detail
def str (value : String) : Value := .str value
def bool (value : Bool) : Value := .bool value
def int (value : Nat) : Value := .int value
def obj (fields : List (String × Value)) : Value := .obj fields
def arr (values : List Value) : Value := .arr values

def resultValue : Result → Value
  | .refusal code detail =>
      obj [
        ("status", str "refusal"),
        ("refusal_code", str code),
        ("billable", bool false),
        ("unmatched_delta_nodes", int 0),
        ("detail", str detail)
      ]
  | .verdict name fields detail =>
      obj ([
        ("status", str "verdict"),
        ("verdict", str name),
        ("billable", bool true)
      ] ++ fields ++ [("detail", str detail)])
  | .bound fields => obj (("status", str "bound") :: fields)

def hasKey (value : Value) (key : String) : Bool :=
  match value with
  | .obj fields => fields.any fun field => field.1 == key
  | _ => false

def getString (value : Value) (key : String) : Option String :=
  (get? value key).bind string?

def getArray (value : Value) (key : String) : Option (List Value) :=
  (get? value key).bind array?

def stringList? : Value → Option (List String)
  | .arr values => values.mapM string?
  | _ => none

def asStringArray (values : List String) : Value :=
  .arr (values.map .str)

def isHex64 (value : Value) : Bool :=
  match value with
  | .str text =>
      text.length == 64 && text.toList.all fun c =>
        ('0' ≤ c && c ≤ '9') || ('a' ≤ c && c ≤ 'f')
  | _ => false

def shaCanonical (value : Value) : String :=
  Verifier.Sha256.hash (ByteArray.mk (canonical value).toUTF8.data)

def sortedUnique (values : List String) : List String :=
  values.eraseDups.mergeSort (· ≤ ·)

def gateAction (request : Value) : Result := Id.run do
  let .obj _ := request | return refusal "bad_envelope" "request must be an object"
  if containsFloat request then
    return refusal "bad_envelope" "floating-point values are outside the JSON domain"
  if get? request "actuates_hardware" == some (.bool true) then
    return refusal "hardware_actuation_forbidden" "ACT returns specifications only"
  if hasKey request "deny" || hasKey request "deny_rules" then
    return refusal "forbidden_deny_rule" "allow-only lattice forbids non-monotone deny rules"
  let requested ← match (get? request "requested").bind stringList? with
    | some values => pure values
    | none => return refusal "bad_envelope" "field 'requested' must be list[str]"
  let granted ← match (get? request "granted").bind stringList? with
    | some values => pure values
    | none => return refusal "bad_envelope" "field 'granted' must be list[str]"
  let policy ← match (get? request "policy").bind stringList? with
    | some values => pure values
    | none => return refusal "bad_envelope" "field 'policy' must be list[str]"
  if (requested ++ granted ++ policy).any (fun cap => cap.startsWith "!" || cap.startsWith "deny:") then
    return refusal "forbidden_deny_rule" "negated capability forbidden"
  let effective := Verifier.Membrane.attenuate granted policy
  if !requested.all (fun cap => cap ∈ effective) then
    return refusal "grant_escalation" "requested capabilities outside attenuated grant"
  let bounds :=
    match get? request "bounds" with
    | none => some []
    | some value => array? value
  let some bounds := bounds | return refusal "bad_envelope" "bounds must be a list"
  match Interface.evaluateConstraints bounds with
  | .bad detail => return refusal "bad_envelope" detail
  | .unchecked detail => return refusal "unchecked_nonlinear" detail
  | .refuted detail =>
      return .verdict "refuted" [("unmatched_delta_nodes", int 1),
        ("effective_grants", asStringArray effective)] detail
  | .pass =>
      return .verdict "verified" [("unmatched_delta_nodes", int 1),
        ("effective_grants", asStringArray effective)] "pre-commit gate cleared"

def computeArtifactRoot (views : List Value) : String :=
  let normalized := views.map fun view =>
    obj [
      ("name", getD view "name" .null),
      ("content_digest", str (shaCanonical (getD view "payload" .null)))
    ]
  let sorted := normalized.mergeSort fun left right =>
    (getString left "name").getD "" ≤ (getString right "name").getD ""
  shaCanonical (obj [("views", arr sorted)])

def validDeps (node : Value) : Option (List String) :=
  match get? node "deps" with
  | none => some []
  | some value => stringList? value

def nodeId (node : Value) : Option String := getString node "id"

def nodeWithId (nodes : List Value) (id : String) : Option Value :=
  nodes.find? fun node => nodeId node == some id

def parseNodes (nodes : List Value) : Option (List (String × Value)) := do
  let pairs ← nodes.mapM fun node => do
    let id ← nodeId node
    pure (id, node)
  if (pairs.map Prod.fst).eraseDups.length != pairs.length then none else some pairs

def buildEdges (nodes : List (String × Value)) :
    Option (List (String × List String)) := do
  nodes.mapM fun (id, node) => do
    let deps ← validDeps node
    if deps.all (fun dep => (nodes.map Prod.fst).contains dep) then
      pure (id, deps)
    else none

def topoSort (nodes : List Value) : Except String (List Value) := do
  let pairs ← match parseNodes nodes with
    | some pairs => pure pairs
    | none => throw "bad_envelope"
  let edges ← match buildEdges pairs with
    | some edges => pure edges
    | none => throw "bad_envelope"
  let ids := pairs.map Prod.fst
  let mut indegrees := ids.map fun id =>
    (id, ((edges.find? fun edge => edge.1 == id).getD (id, [])).2.length)
  let children := ids.map fun id =>
    (id, (edges.flatMap fun (child, deps) =>
      (deps.filter fun dependency => dependency == id).map fun _ => child).mergeSort (· ≤ ·))
  let mut ready := sortedUnique (indegrees.filterMap fun (id, count) =>
    if count == 0 then some id else none)
  let mut output : List Value := []
  while !ready.isEmpty do
    let current := ready.head!
    ready := ready.drop 1
    output := output ++ [(nodeWithId nodes current).getD .null]
    let nexts := (children.find? fun item => item.1 == current).getD (current, [])
    for next in nexts.2 do
      indegrees := indegrees.map fun (id, count) =>
        if id == next then (id, count - 1) else (id, count)
      if ((indegrees.find? fun item => item.1 == next).getD (next, 1)).2 == 0 then
        ready := sortedUnique (ready ++ [next])
  if output.length != nodes.length then throw "cycle_in_dag"
  pure output

def makeReceipt (root law verdict : String) (deltaKeys : List String) : Value :=
  let keys := deltaKeys.mergeSort (· ≤ ·)
  let payload := obj [
    ("artifact_root", str root),
    ("pinned_law_sha", str law),
    ("verdict", str verdict),
    ("unmatched_delta_keys", asStringArray keys)
  ]
  obj [
    ("artifact_root", str root),
    ("pinned_law_sha", str law),
    ("verdict", str verdict),
    ("unmatched_delta_keys", asStringArray keys),
    ("receipt_digest", str (shaCanonical payload))
  ]

def bindingDigest (held law receipt : String) : String :=
  shaCanonical (obj [
    ("held_artifact_digest", str held),
    ("pinned_law_sha", str law),
    ("receipt_digest", str receipt)
  ])

def verifyArtifact (request : Value) (cache : Option Value) : Result := Id.run do
  let .obj _ := request | return refusal "bad_envelope" "request must be an object"
  if containsFloat request || cache.any containsFloat then
    return refusal "bad_envelope" "floating-point values are outside the JSON domain"
  if cache.any (fun value => (object? value).isNone) then
    return refusal "bad_envelope" "cache must be an object"
  if get? request "origin_is_self_probe" == some (.bool true) then
    return refusal "self_verdict" "verifier may not judge its own probe runs"
  if get? request "actuates_hardware" == some (.bool true) then
    return refusal "hardware_actuation_forbidden" "ACT returns specifications only"
  let lawValue := getD request "pinned_law_sha" .null
  if !isHex64 lawValue then
    return refusal "unpinned_law" "pinned_law_sha must be 64-hex sha256"
  let law := (string? lawValue).getD ""
  let toolchainValue := getD request "toolchain" (str "leanprover/lean4:v4.35.0")
  let some toolchain := string? toolchainValue
    | return refusal "bad_envelope" "toolchain must be non-empty string"
  if toolchain.isEmpty then return refusal "bad_envelope" "toolchain must be non-empty string"
  let some views := getArray request "views"
    | return refusal "bad_envelope" "views must be a non-empty list"
  if views.isEmpty then return refusal "bad_envelope" "views must be a non-empty list"
  let rootValue := getD request "artifact_root" .null
  if !isHex64 rootValue then return refusal "bad_digest" "artifact_root must be 64-hex sha256"
  let root := (string? rootValue).getD ""
  let mut names : List String := []
  for view in views do
    let some name := getString view "name"
      | return refusal "bad_envelope" "each view requires name and payload"
    if !hasKey view "payload" then
      return refusal "bad_envelope" "each view requires name and payload"
    if name ∈ names then return refusal "bad_envelope" s!"duplicate view name {name}"
    names := names ++ [name]
    if get? view "declared_root" != some rootValue then
      return refusal "view_drift" s!"view {name} declared_root differs from artifact_root"
    if hasKey view "content_digest" &&
        get? view "content_digest" != some (str (shaCanonical (getD view "payload" .null))) then
      return refusal "bad_digest" s!"view {name} content_digest mismatch"
  if computeArtifactRoot views != root then
    return refusal "view_drift" "recomputed multi-view root does not match artifact_root"
  let dag :=
    match get? request "dag" with
    | none => some []
    | some value => array? value
  let some dag := dag | return refusal "bad_envelope" "dag must be a list"
  let ordered ← match topoSort dag with
    | .ok nodes => pure nodes
    | .error code => return refusal code "invalid or cyclic DAG"
  let cacheStore := cache.getD (obj [])
  let mut nodeKeys : List (String × String) := []
  for node in ordered do
    let some id := nodeId node | return refusal "bad_envelope" "node id must be a string"
    for required in ["src_interface", "dst_interface", "body"] do
      if !hasKey node required then
        return refusal "bad_envelope" s!"node {id} missing {required}"
    let deps := (validDeps node).getD []
    for dependencyId in deps do
      let dependency := (nodeWithId ordered dependencyId).getD .null
      if !Morphism.interfaceCompatible
          (getD dependency "dst_interface" .null)
          (getD node "src_interface" .null) then
        return refusal "interface_mismatch" s!"node {id} source interface does not match dependency"
    let depKeys := deps.map fun dep =>
      (nodeKeys.find? fun pair => pair.1 == dep).map Prod.snd |>.getD ""
    let key := Cache.lemmaCacheKey law toolchain node depKeys
    nodeKeys := nodeKeys ++ [(id, key)]
    match get? cacheStore key with
    | some entry =>
        if (object? entry).isNone then return refusal "tampered_cache" s!"cache entry {key} malformed"
        if !Cache.cacheEntryAccepted key entry then
          return refusal "tampered_cache" s!"cache entry {key} failed integrity audit"
    | none => pure ()
  let keys := nodeKeys.map Prod.snd
  let available := keys.filter fun key => (get? cacheStore key).isSome
  let hits := (Cache.cacheHits keys available).length
  let deltaKeys := Cache.unmatchedDelta keys available
  let delta := deltaKeys.filterMap fun key =>
    match nodeKeys.find? fun pair => pair.2 == key with
    | none => none
    | some (id, _) => (nodeWithId ordered id).map fun node => (key, node)
  for (key, node) in delta do
    let constraints :=
      match get? node "constraints" with
      | none => some []
      | some value => array? value
    let some constraints := constraints
      | return refusal "bad_envelope" "node constraints must be a list"
    match Interface.evaluateConstraints constraints with
    | .bad detail => return refusal "bad_envelope" detail
    | .unchecked detail => return refusal "unchecked_nonlinear" detail
    | .refuted detail =>
        let receipt := makeReceipt root law "refuted" deltaKeys
        let receiptDigest := (getString receipt "receipt_digest").getD ""
        return .verdict "refuted" [
          ("cache_hits", int hits),
          ("unmatched_delta_nodes", int deltaKeys.length),
          ("receipt", receipt),
          ("binding_digest", str (bindingDigest root law receiptDigest)),
          ("counterexample_node", getD node "id" .null)
        ] detail
    | .pass => pure ()
  let receipt := makeReceipt root law "verified" deltaKeys
  let receiptDigest := (getString receipt "receipt_digest").getD ""
  return .verdict "verified" [
    ("cache_hits", int hits),
    ("unmatched_delta_nodes", int deltaKeys.length),
    ("receipt", receipt),
    ("binding_digest", str (bindingDigest root law receiptDigest))
  ] "all unmatched delta nodes verified under pinned laws"

def confirmBinding (request : Value) : Result := Id.run do
  let .obj _ := request | return refusal "bad_envelope" "request must be an object"
  if containsFloat request then
    return refusal "bad_envelope" "floating-point values are outside the JSON domain"
  let held := getD request "held_artifact_digest" .null
  let law := getD request "pinned_law_sha" .null
  let receipt := getD request "verdict_receipt" .null
  if !isHex64 held || !isHex64 law || (object? receipt).isNone then
    return refusal "bad_digest" "held_artifact_digest, pinned_law_sha, and verdict_receipt required"
  for required in ["artifact_root", "pinned_law_sha", "verdict", "unmatched_delta_keys", "receipt_digest"] do
    if !hasKey receipt required then return refusal "bad_envelope" s!"receipt missing {required}"
  let some deltaKeys := (get? receipt "unmatched_delta_keys").bind stringList?
    | return refusal "bad_envelope" "receipt unmatched_delta_keys must be list[str]"
  let payload := obj [
    ("artifact_root", getD receipt "artifact_root" .null),
    ("pinned_law_sha", getD receipt "pinned_law_sha" .null),
    ("verdict", getD receipt "verdict" .null),
    ("unmatched_delta_keys", asStringArray (deltaKeys.mergeSort (· ≤ ·)))
  ]
  let expectedReceipt := shaCanonical payload
  if get? receipt "receipt_digest" != some (str expectedReceipt) then
    return refusal "bad_digest" "receipt_digest mismatch"
  if get? receipt "artifact_root" != some held ||
      get? receipt "pinned_law_sha" != some law then
    return refusal "bad_digest" "verdict receipt does not bind held artifact and pinned law"
  let binding := bindingDigest ((string? held).getD "") ((string? law).getD "") expectedReceipt
  let expectedBinding := get? request "expected_binding_digest"
  if expectedBinding.isSome && expectedBinding != some .null && expectedBinding != some (str binding) then
    return refusal "bad_digest" "expected_binding_digest mismatch"
  return .bound [
    ("bound", bool true),
    ("verdict", getD receipt "verdict" .null),
    ("binding_digest", str binding)
  ]

def auditMode (mode : String) (request : Value) (cache : Option Value := none) : Result :=
  match mode with
  | "gate_action" => gateAction request
  | "verify_artifact" => verifyArtifact request cache
  | "confirm_binding" => confirmBinding request
  | _ => refusal "bad_envelope" s!"unknown mode: {mode}"

def withoutDetail (result : Value) : Value :=
  match result with
  | .obj fields => .obj (fields.filter fun field => field.1 != "detail")
  | _ => result

end Verifier.Audit
