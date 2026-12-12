/- Finite, closed-world checks for a single wiki snapshot. Indices are assigned
   by the exporter. The only inserted terms are decimal numerals and lists. -/
set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

structure Rule where
  subject : Nat
  answer : Nat
  needs : List Nat

structure Statement where
  label : Nat
  subject : Nat
  answer : Nat
  cites : List Nat

def agrees (rules : List Rule) (s : Statement) : Bool :=
  rules.any (fun r => r.subject == s.subject && r.answer == s.answer)

def consistent (xs : List Statement) : Bool :=
  xs.all fun a => xs.all fun b => a.subject != b.subject || a.answer == b.answer

def justified (rules : List Rule) (past : List Statement) (s : Statement) : Bool :=
  !past.any (fun p => p.label == s.label) &&
  rules.any (fun r => r.subject == s.subject &&
    s.cites.length == r.needs.length &&
    s.cites.all (fun c => past.any (fun p => p.label == c && r.needs.contains p.subject)) &&
    r.needs.all (fun k => past.any (fun p => p.subject == k && s.cites.contains p.label)))

def follows (rules : List Rule) (past : List Statement) : List Statement → Bool
  | [] => true
  | s :: rest => justified rules past s && follows rules (s :: past) rest

def covered (rules : List Rule) (xs : List Statement) : Bool :=
  !rules.isEmpty && rules.all (fun r => xs.any (fun s => s.subject == r.subject))

-- The tested finite instance follows. No solver, sorry, axioms or native evaluation.

-- snapshot 8bcadc56aa1c72900a3bf98277a7b5e0754165c31080518a4f5d4981d6ab6b12
def facts : List Rule := [
  ⟨1, 2, []⟩,
  ⟨3, 2, []⟩,
  ⟨4, 2, [1,3]⟩,
  ⟨5, 2, [1,3]⟩,
  ⟨6, 2, [1,3]⟩,
  ⟨7, 2, [1,3]⟩,
  ⟨8, 2, [1,3]⟩,
  ⟨9, 2, [1]⟩,
  ⟨10, 2, [3]⟩,
  ⟨11, 2, [1,3]⟩,
  ⟨12, 2, [1,3]⟩,
  ⟨13, 2, [1]⟩,
  ⟨2, 2, [1,3]⟩,
  ⟨14, 15, [2]⟩,
  ⟨16, 17, [2]⟩,
  ⟨18, 19, [2]⟩,
  ⟨20, 21, [2]⟩,
  ⟨22, 23, [2]⟩,
  ⟨24, 1000014, [3]⟩,
  ⟨25, 1000008, [3]⟩,
  ⟨26, 1000011, [3]⟩,
  ⟨27, (1000000 + 14 + 8), [24,25]⟩,
  ⟨28, 29, [2]⟩,
  ⟨30, 1000006, [2]⟩,
  ⟨31, 32, [2]⟩,
  ⟨33, 34, [2]⟩,
  ⟨35, 1000006, [2]⟩,
  ⟨36, 1000039, [2]⟩,
  ⟨37, 38, [2]⟩,
  ⟨39, 1000004, [2]⟩,
  ⟨40, 1000015, [2]⟩,
  ⟨41, 1000194, [2]⟩,
  ⟨42, 1000003, [2]⟩,
  ⟨43, 1000004, [42]⟩,
  ⟨44, 1000005, [43]⟩,
  ⟨45, (1000000 + 108 + 11), [2]⟩,
  ⟨46, 38, [2]⟩,
  ⟨47, 48, [2]⟩,
  ⟨49, 48, [47]⟩,
  ⟨50, 48, [49]⟩,
  ⟨51, 48, [50]⟩,
  ⟨52, 48, [51]⟩,
  ⟨53, 48, [52]⟩,
  ⟨54, 48, [53]⟩,
  ⟨55, 48, [54]⟩,
  ⟨56, 48, [55]⟩
]
def page : List Statement := [
  ⟨1, 1, 2, []⟩,
  ⟨3, 3, 2, []⟩,
  ⟨4, 4, 2, [1,3]⟩,
  ⟨5, 5, 2, [1,3]⟩,
  ⟨6, 6, 2, [1,3]⟩,
  ⟨7, 7, 2, [1,3]⟩,
  ⟨8, 8, 2, [1,3]⟩,
  ⟨9, 9, 2, [1]⟩,
  ⟨10, 10, 2, [3]⟩,
  ⟨11, 11, 2, [1,3]⟩,
  ⟨12, 12, 2, [1,3]⟩,
  ⟨13, 13, 2, [1]⟩,
  ⟨2, 2, 2, [1,3]⟩,
  ⟨14, 14, 15, [2]⟩,
  ⟨16, 16, 17, [2]⟩,
  ⟨18, 18, 19, [2]⟩,
  ⟨20, 20, 21, [2]⟩,
  ⟨22, 22, 23, [2]⟩,
  ⟨24, 24, 1000014, [3]⟩,
  ⟨25, 25, 1000008, [3]⟩,
  ⟨27, 27, 1000022, [24,25]⟩,
  ⟨26, 26, 1000011, [3]⟩,
  ⟨28, 28, 29, [2]⟩,
  ⟨30, 30, 1000006, [2]⟩,
  ⟨31, 31, 32, [2]⟩,
  ⟨33, 33, 34, [2]⟩,
  ⟨35, 35, 1000006, [2]⟩,
  ⟨36, 36, 1000039, [2]⟩,
  ⟨37, 37, 38, [2]⟩,
  ⟨39, 39, 1000004, [2]⟩,
  ⟨40, 40, 1000015, [2]⟩,
  ⟨41, 41, 1000194, [2]⟩,
  ⟨42, 42, 1000003, [2]⟩,
  ⟨43, 43, 1000004, [42]⟩,
  ⟨44, 44, 1000005, [43]⟩,
  ⟨45, 45, 1000119, [2]⟩,
  ⟨46, 46, 38, [2]⟩,
  ⟨57, 14, 15, [2]⟩,
  ⟨58, 16, 17, [2]⟩,
  ⟨59, 18, 19, [2]⟩,
  ⟨60, 20, 21, [2]⟩,
  ⟨61, 22, 23, [2]⟩,
  ⟨47, 47, 48, [2]⟩,
  ⟨49, 49, 48, [47]⟩,
  ⟨50, 50, 48, [49]⟩,
  ⟨51, 51, 48, [50]⟩,
  ⟨52, 52, 48, [51]⟩,
  ⟨53, 53, 48, [52]⟩,
  ⟨54, 54, 48, [53]⟩,
  ⟨55, 55, 48, [54]⟩,
  ⟨56, 56, 48, [55]⟩
]
theorem NoContradictions : consistent page = true := by decide
#print axioms NoContradictions
theorem MatchesEvidence : page.all (agrees facts) = true := by decide
#print axioms MatchesEvidence
theorem PremisesFirst : follows facts [] page = true := by decide
#print axioms PremisesFirst
theorem AllCovered : covered facts page = true := by decide
#print axioms AllCovered
