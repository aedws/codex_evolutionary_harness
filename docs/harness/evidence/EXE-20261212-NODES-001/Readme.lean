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

-- snapshot 079941d19b73e01e1dc092f99b9dba4a43e3a448737cee87379a863303d551e5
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
  ⟨35, 36, [2]⟩,
  ⟨37, 1000006, [2]⟩,
  ⟨38, 1000039, [2]⟩,
  ⟨39, 40, [2]⟩,
  ⟨41, 1000004, [2]⟩,
  ⟨42, 1000016, [2]⟩,
  ⟨43, 1000213, [2]⟩,
  ⟨44, 1000003, [2]⟩,
  ⟨45, 1000004, [44]⟩,
  ⟨46, 1000005, [45]⟩,
  ⟨47, (1000000 + 108 + 11), [2]⟩,
  ⟨48, 40, [2]⟩,
  ⟨49, 50, [2]⟩,
  ⟨51, 50, [49]⟩,
  ⟨52, 50, [51]⟩,
  ⟨53, 50, [52]⟩,
  ⟨54, 50, [53]⟩,
  ⟨55, 50, [54]⟩,
  ⟨56, 50, [55]⟩,
  ⟨57, 50, [56]⟩,
  ⟨58, 50, [57]⟩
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
  ⟨35, 35, 36, [2]⟩,
  ⟨37, 37, 1000006, [2]⟩,
  ⟨38, 38, 1000039, [2]⟩,
  ⟨39, 39, 40, [2]⟩,
  ⟨41, 41, 1000004, [2]⟩,
  ⟨42, 42, 1000016, [2]⟩,
  ⟨43, 43, 1000213, [2]⟩,
  ⟨44, 44, 1000003, [2]⟩,
  ⟨45, 45, 1000004, [44]⟩,
  ⟨46, 46, 1000005, [45]⟩,
  ⟨47, 47, 1000119, [2]⟩,
  ⟨48, 48, 40, [2]⟩,
  ⟨59, 14, 15, [2]⟩,
  ⟨60, 16, 17, [2]⟩,
  ⟨61, 18, 19, [2]⟩,
  ⟨62, 20, 21, [2]⟩,
  ⟨63, 22, 23, [2]⟩,
  ⟨49, 49, 50, [2]⟩,
  ⟨51, 51, 50, [49]⟩,
  ⟨52, 52, 50, [51]⟩,
  ⟨53, 53, 50, [52]⟩,
  ⟨54, 54, 50, [53]⟩,
  ⟨55, 55, 50, [54]⟩,
  ⟨56, 56, 50, [55]⟩,
  ⟨57, 57, 50, [56]⟩,
  ⟨58, 58, 50, [57]⟩
]
def expectedMap : List Nat := [64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149]
def observedMap : List Nat := [64,65,66,67,68,69,70,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149]
theorem NoContradictions : consistent page = true := by decide
#print axioms NoContradictions
theorem MatchesEvidence : page.all (agrees facts) = true := by decide
#print axioms MatchesEvidence
theorem PremisesFirst : follows facts [] page = true := by decide
#print axioms PremisesFirst
theorem AllCovered : (covered facts page && decide (observedMap = expectedMap)) = true := by decide
#print axioms AllCovered
