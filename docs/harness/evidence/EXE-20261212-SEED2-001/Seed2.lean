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

-- snapshot e760a8db9e26c9af43b905fe5398874e72469ffa97f08d396550a236974f12ee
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
  ⟨27, 1000039, [3]⟩,
  ⟨28, 1000080, [3]⟩,
  ⟨29, 1000213, [3]⟩,
  ⟨30, 1000023, [3]⟩,
  ⟨31, 1000065, [3]⟩,
  ⟨32, 1000067, [3]⟩,
  ⟨33, 1000003, [3]⟩,
  ⟨34, 1000005, [3]⟩,
  ⟨35, 1000005, [3]⟩,
  ⟨36, (1000000 + 14 + 8), [24,25]⟩,
  ⟨37, (1000000 + 213 + 23), [29,30]⟩,
  ⟨38, 39, [2]⟩,
  ⟨40, 1000006, [2]⟩,
  ⟨41, 42, [2]⟩,
  ⟨43, 44, [2]⟩,
  ⟨45, 46, [2]⟩,
  ⟨47, 1000006, [2]⟩,
  ⟨48, 1000039, [2]⟩,
  ⟨49, 50, [2]⟩,
  ⟨51, 1000004, [2]⟩,
  ⟨52, 1000018, [2]⟩,
  ⟨53, 1000236, [2]⟩,
  ⟨54, 1000003, [2]⟩,
  ⟨55, 1000004, [54]⟩,
  ⟨56, 1000005, [55]⟩,
  ⟨57, (1000000 + 108 + 11), [2]⟩,
  ⟨58, 50, [2]⟩,
  ⟨59, 60, [2]⟩,
  ⟨61, 60, [59]⟩,
  ⟨62, 60, [61]⟩,
  ⟨63, 60, [62]⟩,
  ⟨64, 60, [63]⟩,
  ⟨65, 60, [64]⟩,
  ⟨66, 60, [65]⟩,
  ⟨67, 60, [66]⟩,
  ⟨68, 60, [67]⟩,
  ⟨69, 60, [68]⟩,
  ⟨70, 60, [69]⟩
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
  ⟨36, 36, 1000022, [24,25]⟩,
  ⟨26, 26, 1000011, [3]⟩,
  ⟨27, 27, 1000039, [3]⟩,
  ⟨28, 28, 1000080, [3]⟩,
  ⟨29, 29, 1000213, [3]⟩,
  ⟨30, 30, 1000023, [3]⟩,
  ⟨37, 37, 1000236, [29,30]⟩,
  ⟨31, 31, 1000065, [3]⟩,
  ⟨32, 32, 1000067, [3]⟩,
  ⟨33, 33, 1000003, [3]⟩,
  ⟨34, 34, 1000005, [3]⟩,
  ⟨35, 35, 1000005, [3]⟩,
  ⟨38, 38, 39, [2]⟩,
  ⟨40, 40, 1000006, [2]⟩,
  ⟨41, 41, 42, [2]⟩,
  ⟨43, 43, 44, [2]⟩,
  ⟨45, 45, 46, [2]⟩,
  ⟨47, 47, 1000006, [2]⟩,
  ⟨48, 48, 1000039, [2]⟩,
  ⟨49, 49, 50, [2]⟩,
  ⟨51, 51, 1000004, [2]⟩,
  ⟨52, 52, 1000018, [2]⟩,
  ⟨53, 53, 1000236, [2]⟩,
  ⟨54, 54, 1000003, [2]⟩,
  ⟨55, 55, 1000004, [54]⟩,
  ⟨56, 56, 1000005, [55]⟩,
  ⟨57, 57, 1000119, [2]⟩,
  ⟨58, 58, 50, [2]⟩,
  ⟨71, 14, 15, [2]⟩,
  ⟨72, 16, 17, [2]⟩,
  ⟨73, 18, 19, [2]⟩,
  ⟨74, 20, 21, [2]⟩,
  ⟨75, 22, 23, [2]⟩,
  ⟨59, 59, 60, [2]⟩,
  ⟨61, 61, 60, [59]⟩,
  ⟨62, 62, 60, [61]⟩,
  ⟨63, 63, 60, [62]⟩,
  ⟨64, 64, 60, [63]⟩,
  ⟨65, 65, 60, [64]⟩,
  ⟨66, 66, 60, [65]⟩,
  ⟨67, 67, 60, [66]⟩,
  ⟨68, 68, 60, [67]⟩,
  ⟨69, 69, 60, [68]⟩,
  ⟨70, 70, 60, [69]⟩
]
def expectedMap : List Nat := [76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149,150,151,152,153,154,155,156,157,158,159,160,161]
def observedMap : List Nat := [76,77,78,79,80,81,82,83,84,85,86,87,88,89,90,91,92,93,94,95,96,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,136,137,138,139,140,141,142,143,144,145,146,147,148,149,150,151,152,153,154,155,156,157,158,159,160,161]
theorem NoContradictions : consistent page = true := by decide
#print axioms NoContradictions
theorem MatchesEvidence : page.all (agrees facts) = true := by decide
#print axioms MatchesEvidence
theorem PremisesFirst : follows facts [] page = true := by decide
#print axioms PremisesFirst
theorem AllCovered : (covered facts page && decide (observedMap = expectedMap)) = true := by decide
#print axioms AllCovered
