/-!
3.1부터 적용한 승격 조건. 이 모형이 증명하는 것은 주어진 기록에서 내릴 수 있는 판정이다.
사람이 실제로 느낀 부담, 응답자의 신원, 입력의 진위와 측정의 공정성은 증명하지 않는다.
지문과 사용자 식별자는 외부에서 검증하고 일대일로 대응시킨 기호다. 0은 미확인을 뜻한다.
아래 예제는 모두 논리 검사이며 실제 사용자 응답이나 프로젝트 채택 기록이 아니다.
-/

structure Cost where
  actions : Nat
  rows : Nat
  typed : Nat
  scrolls : Nat
  setup : Nat
  retries : Nat
  deriving DecidableEq

def noMore (old new : Cost) : Bool :=
  decide (new.actions ≤ old.actions ∧ new.rows ≤ old.rows ∧
          new.typed ≤ old.typed ∧ new.scrolls ≤ old.scrolls ∧
          new.setup ≤ old.setup ∧ new.retries ≤ old.retries)

def lower (old new : Cost) : Bool :=
  (noMore old new && decide (new ≠ old)) && decide (0 < new.actions)

structure Risks where
  waitTime : Bool
  dependencies : Bool
  distortion : Bool
  history : Bool

def allRisks (r : Risks) : Bool :=
  r.waitTime && r.dependencies && r.distortion && r.history

structure Evidence where
  sameTask : Bool
  fullTests : Bool
  preserved : Bool
  risks : Risks
  repeatable : Bool
  noRegressions : Bool
  cognitiveIndependence : Bool
  expressionFreedom : Bool

structure Comparison where
  baseline : Nat
  revision : Nat
  baselineEvidence : Nat
  revisionEvidence : Nat
  views : Nat  -- 두 첫 화면, 대표 명령과 노드를 포함한 자료의 지문
  task : Nat
  user : Nat
  deriving DecidableEq

def complete (c : Comparison) : Bool :=
  decide (c.baseline ≠ 0 ∧ c.revision ≠ 0 ∧ c.baseline ≠ c.revision ∧
          c.baselineEvidence ≠ 0 ∧ c.revisionEvidence ≠ 0 ∧
          c.views ≠ 0 ∧ c.task ≠ 0 ∧ c.user ≠ 0)

inductive Origin where
  | direct | proxy | simulation | automatic
  deriving DecidableEq

inductive Answer where
  | less | same | more | unclear
  deriving DecidableEq

structure Response where
  comparison : Comparison
  origin : Origin
  answer : Answer
  message : Nat  -- 직접 응답 원문을 가리키는 근거

-- 이 비교에 연결된 응답이 정확히 하나여야 한다. 미응답과 중복 응답은 보류한다.
def confirmed (c : Comparison) : List Response → Bool
  | [r] => complete c && decide (r.comparison = c ∧ r.origin = .direct ∧
                                 r.answer = .less ∧ r.message ≠ 0)
  | _ => false

def candidate (e : Evidence) (old new : Cost) (c : Comparison) (rs : List Response) : Bool :=
  e.sameTask && e.fullTests && e.preserved && allRisks e.risks &&
  e.repeatable && e.noRegressions && e.cognitiveIndependence && e.expressionFreedom && lower old new && confirmed c rs

def adopt (eligible authorized : Bool) : Bool :=
  eligible && authorized

private theorem both {x y : Bool} (h : (x && y) = true) :
    x = true ∧ y = true := by
  cases x <;> cases y <;> first | exact ⟨rfl, rfl⟩ | contradiction

theorem passRequiresAll (e : Evidence) (o n : Cost) (c : Comparison) (rs : List Response)
    (h : candidate e o n c rs = true) :
    e.sameTask = true ∧ e.fullTests = true ∧ e.preserved = true ∧
    e.risks.waitTime = true ∧ e.risks.dependencies = true ∧
    e.risks.distortion = true ∧ e.risks.history = true ∧
    e.repeatable = true ∧ e.noRegressions = true ∧
    e.cognitiveIndependence = true ∧ e.expressionFreedom = true ∧
    noMore o n = true ∧ n ≠ o ∧ 0 < n.actions ∧ confirmed c rs = true := by
  have h7 := both h
  have h6 := both h7.1
  have free := both h6.1
  have cog := both free.1
  have h5 := both cog.1
  have h4 := both h5.1
  have h3 := both h4.1
  have h2 := both h3.1
  have h1 := both h2.1
  have r3 := both h3.2
  have r2 := both r3.1
  have r1 := both r2.1
  have active := both h6.2
  have k := both active.1
  exact ⟨h1.1, h1.2, h2.2, r1.1, r1.2, r2.2, r3.2, h4.2, h5.2, cog.2, free.2,
         k.1, of_decide_eq_true k.2, of_decide_eq_true active.2, h7.2⟩

theorem passRequiresDirect (e : Evidence) (o n : Cost) (c : Comparison) (rs : List Response)
    (h : candidate e o n c rs = true) :
    complete c = true ∧ ∃ r, rs = [r] ∧ r.comparison = c ∧ r.origin = .direct ∧
      r.answer = .less ∧ r.message ≠ 0 := by
  have accepted := (both h).2
  cases rs with
  | nil => contradiction
  | cons r tail =>
    cases tail with
    | nil =>
      have ok := both accepted
      exact ⟨ok.1, r, rfl, of_decide_eq_true ok.2⟩
    | cons _ _ => contradiction

theorem noAutoAdopt (x : Bool) : adopt x false = false := by
  cases x <;> rfl

theorem noBypass (authorized : Bool) : adopt false authorized = false := by
  cases authorized <;> rfl

namespace Examples
def good : Evidence := ⟨true, true, true, ⟨true, true, true, true⟩, true, true, true, true⟩
def before : Cost := ⟨1,20,3,0,0,0⟩
def after : Cost := ⟨1,1,3,0,0,0⟩
def view : Comparison := ⟨1,2,3,4,5,6,7⟩
def input : Response := ⟨view, .direct, .less, 8⟩

example : candidate good before after view [input] = true := by decide
example : candidate {good with cognitiveIndependence := false} before after view [input] = false := by decide
example : candidate {good with expressionFreedom := false} before after view [input] = false := by decide
example : candidate good before before view [input] = false := by decide
example : candidate good before {after with setup := 1} view [input] = false := by decide
example : candidate good before {after with retries := 1} view [input] = false := by decide
example : candidate {good with preserved := false} before after view [input] = false := by decide
example : candidate {good with fullTests := false} before after view [input] = false := by decide
example : candidate {good with sameTask := false} before after view [input] = false := by decide
example : candidate {good with repeatable := false} before after view [input] = false := by decide
example : candidate {good with noRegressions := false} before after view [input] = false := by decide
example : candidate {good with risks.waitTime := false} before after view [input] = false := by decide
example : candidate {good with risks.dependencies := false} before after view [input] = false := by decide
example : candidate {good with risks.distortion := false} before after view [input] = false := by decide
example : candidate {good with risks.history := false} before after view [input] = false := by decide

def check := candidate good before after view
example : check [] = false := by decide
example : check [input, input] = false := by decide
example : check [{input with message := 0}] = false := by decide
example : check [{input with answer := .same}] = false := by decide
example : check [{input with answer := .more}] = false := by decide
example : check [{input with answer := .unclear}] = false := by decide
example : check [{input with origin := .proxy}] = false := by decide
example : check [{input with origin := .simulation}] = false := by decide
example : check [{input with origin := .automatic}] = false := by decide
example : check [{input with comparison.baseline := 9}] = false := by decide
example : check [{input with comparison.revision := 9}] = false := by decide
example : check [{input with comparison.baselineEvidence := 9}] = false := by decide
example : check [{input with comparison.revisionEvidence := 9}] = false := by decide
example : check [{input with comparison.views := 9}] = false := by decide
example : check [{input with comparison.task := 9}] = false := by decide
example : check [{input with comparison.user := 9}] = false := by decide
example : adopt (check [input]) false = false := by decide
example : adopt (check []) true = false := by decide
example : lower before ⟨0,0,0,0,0,0⟩ = false := by decide
end Examples

#print axioms passRequiresAll
#print axioms passRequiresDirect
#print axioms noAutoAdopt
#print axioms noBypass


-- 같은 입력으로 관찰되는 두 경우의 정답이 다르면, 그 입력만 받는 전함수는 둘 다 맞힐 수 없다.
theorem observationLimit {World Observation Answer : Type}
    (observe : World → Observation) (truth : World → Answer)
    (a b : World) (same : observe a = observe b) (diff : truth a ≠ truth b)
    (predict : Observation → Answer) :
    ¬ (predict (observe a) = truth a ∧ predict (observe b) = truth b) := by
  intro h
  exact diff (h.1.symm.trans ((congrArg predict same).trans h.2))

-- 관측 가능한 기록을 버려서 생긴 한계는 위 정리의 대상이 아니다.
structure Capture where
  reviewed : Nat
  current : Nat
  independent : Bool
  checked : Bool

def mayDeliver (s : Capture) : Bool :=
  decide (s.reviewed = s.current) && s.independent && s.checked

theorem changedVeto (s : Capture) (h : s.reviewed ≠ s.current) : mayDeliver s = false := by
  have q : decide (s.reviewed = s.current) = false := decide_eq_false h
  unfold mayDeliver
  rw [q]
  rfl

-- 기록이 같아도 물건의 실제 전달 여부는 외부 관측이다.
structure Handoff where
  journal : Nat
  physical : Bool

theorem journalCannotCertifyDelivery (f : Nat → Bool) (n : Nat) :
    ¬ (f n = true ∧ f n = false) :=
  observationLimit Handoff.journal Handoff.physical ⟨n,true⟩ ⟨n,false⟩ rfl (show true ≠ false from by decide) f

#print axioms observationLimit
#print axioms changedVeto
#print axioms journalCannotCertifyDelivery
