import Std
import Catalog.Membrane

namespace Verifier.Membrane

def SetEq {α : Type} (left right : List α) : Prop :=
  ∀ value, value ∈ left ↔ value ∈ right

def Subset {α : Type} (left right : List α) : Prop :=
  ∀ value, value ∈ left → value ∈ right

def sortedDedup (values : List String) : List String :=
  values.eraseDups.mergeSort (· ≤ ·)

def grantJoin (left right : List String) : List String :=
  sortedDedup (left ++ right)

def attenuate (capabilities policy : List String) : List String :=
  sortedDedup (capabilities.filter fun item => item ∈ policy)

theorem grantJoin_refines_catalog (left right : List String) :
    SetEq (grantJoin left right) (Catalog.Membrane.grantJoin left right) := by
  intro value
  simp [SetEq, grantJoin, sortedDedup, Catalog.Membrane.grantJoin]

theorem attenuate_refines_catalog (capabilities policy : List String) :
    SetEq (attenuate capabilities policy) (Catalog.Membrane.meet capabilities policy) := by
  intro value
  simp [SetEq, attenuate, sortedDedup, Catalog.Membrane.meet]

theorem attenuate_no_escalation (capabilities policy : List String) :
    Subset (attenuate capabilities policy) capabilities := by
  intro value membership
  simp [attenuate, sortedDedup, List.mem_filter] at membership
  exact membership.1

theorem distributivity (a b c : List String) :
    SetEq (attenuate (grantJoin a b) c)
      (grantJoin (attenuate a c) (attenuate b c)) := by
  intro value
  simp [SetEq, grantJoin, attenuate, sortedDedup, List.mem_filter, List.mem_append]
  constructor
  · intro membership
    rcases membership with ⟨leftOrRight, inPolicy⟩
    cases leftOrRight with
    | inl inLeft => exact Or.inl ⟨inLeft, inPolicy⟩
    | inr inRight => exact Or.inr ⟨inRight, inPolicy⟩
  · intro membership
    cases membership with
    | inl left => exact ⟨Or.inl left.1, left.2⟩
    | inr right => exact ⟨Or.inr right.1, right.2⟩

end Verifier.Membrane
