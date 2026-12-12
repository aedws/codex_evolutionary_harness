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
