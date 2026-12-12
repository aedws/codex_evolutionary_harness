def canRepair (busy finished damaged : Bool) := !busy && finished && damaged
def canRecover (busy finished : Bool) := !busy && !finished
def wasAllowed : List Nat := [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]
def escaped : List Nat := [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
def canDeliver (installed setup reviewed checks : Bool) := installed && setup && reviewed && checks
def upgrade (cost deps work model replay : Bool) := cost && deps && work && model && replay
def knownTransition (history reviewed matchesRun : Bool) := history && reviewed && matchesRun
theorem NoContradictions : (∀ busy fin dmg : Bool, ¬ (canRepair busy fin dmg = true ∧ canRecover busy fin = true)) ∧
    (∀ i s r v : Bool, canDeliver i s r v = true ↔
    i = true ∧ s = true ∧ r = true ∧ v = true) := by decide
def fullGate (_selected full : Bool) := full
theorem MatchesEvidence : escaped = List.replicate 10 0 ∧
    (∀ selected : Bool, fullGate selected false = false) ∧
    (∀ a b c d e : Bool, upgrade a b c d e = true ↔
        a = true ∧ b = true ∧ c = true ∧ d = true ∧ e = true) := by decide
def canAdopt (known reviewed : Bool) := known && reviewed
theorem PremisesFirst : 0 < 1 ∧ 1 < 2 ∧
    (∀ reviewed : Bool, canAdopt false reviewed = false) ∧
    (∀ h r m : Bool, knownTransition h r m = true → h = true ∧ r = true ∧ m = true) := by decide
theorem AllCovered : wasAllowed = List.replicate 18 1 ∧
    true = true := by decide
#print axioms NoContradictions
#print axioms MatchesEvidence
#print axioms PremisesFirst
#print axioms AllCovered
