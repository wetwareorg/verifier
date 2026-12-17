import Std
import Verifier.Json

namespace Verifier.Morphism

open Verifier.Json

def interfaceCompatible (dependencyDestination nodeSource : Value) : Bool :=
  canonical dependencyDestination == canonical nodeSource

def compositionCheck (edges : List (Value × Value)) : Bool :=
  edges.all fun (destination, source) => interfaceCompatible destination source

theorem passing_check_preserves_each_interface (edges : List (Value × Value))
    (passed : compositionCheck edges = true) :
    ∀ edge ∈ edges, canonical edge.1 = canonical edge.2 := by
  intro edge member
  simp only [compositionCheck, List.all_eq_true] at passed
  have edgePassed := passed edge member
  simp [interfaceCompatible] at edgePassed
  exact edgePassed

end Verifier.Morphism
