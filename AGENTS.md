# AGENTS.md — Evolutionary Harness Operating Contract

This repository uses an evidence-driven, evolution-capable development harness.

## Mission
Do not treat your own narration as project truth.

```text
Reality → Evidence / Event → Derived State → Human-readable Projection → Interpretation / Action
```

Evolution flow:

```text
Failure / Friction → HARNESS-REQ → Candidate Harness Change → Sandbox Eval → Promotion Gate → Harness Release
```

## First Read Order
1. `docs/harness/README.md`
2. `docs/harness/source-authority.md`
3. `docs/harness/policy.md`
4. `docs/harness/checkpoint.md`
5. task-relevant files only

Do not load every harness document unless needed.

## Work Modes
- `query`: inspect/explain only
- `analysis`: inspect and propose; no mutation
- `plan`: register work/decision state; no implementation unless explicitly requested
- `execute`: implement within granted scope

Read-only requests do not authorize repository mutation.

## Required Execution Discipline
For any mutable task:
1. create/reuse stable Task ID;
2. create Execution ID;
3. inspect current evidence and relevant relations;
4. preserve unrelated state;
5. implement only authorized scope;
6. verify with smallest sufficient test set;
7. create evidence tied to tested code/data version;
8. append material events;
9. derive status from evidence;
10. update checkpoint/projections.

Never claim `implemented`, `verified`, `released`, `deployed`, `accepted`, or `current` without evidence.

## Side Effects
Explicit authorization is required unless already granted for this task: commit/push/merge, production deploy, destructive data changes, public publishing, paid resources, credential changes, external deletion.

Use idempotency protection for side-effecting operations.

## Relation Provenance
Use one of:
`confirmed_by_code`, `confirmed_by_test`, `confirmed_by_runtime`, `confirmed_by_user`, `inferred_by_static_analysis`, `inferred_by_llm`, `unknown`.

Never promote `inferred_by_llm` to confirmed without independent evidence.

## Human Judgment Boundary
Classify acceptance as `machine_verifiable`, `human_verifiable`, or `mixed`.
Do not convert subjective product quality into machine truth.

## Harness Evolution
Detect repeated failure, stale-evidence use, relation misses, missed tests, false policy blocks, manual workarounds, repeated human corrections, unnecessary retries, and redundant context loading.

Do not immediately rewrite the harness. When evidence is sufficient, create a `HARNESS-REQ` candidate.

All harness changes declare scope: `execution-local`, `project`, `domain`, or `core`.
Higher-scope promotion requires broader evidence.

At the boundary of an authorized mutable task, review relevant errors, corrections and skill use/change once against `seed/docs/harness/contracts/feedback.md`. Reuse existing evidence; record a justified candidate or `no_candidate`. Query/analysis stay read-only. Local preparation, export, submission, merge, release and adoption have distinct authority boundaries. This repository's distribution authorization does not transfer to projects using the seed.

## Stability Anchors
Do not automatically rewrite/delete historical evidence, disable event/audit history, change root source authority, expand destructive capabilities or credential scope, remove rollback, weaken eval integrity, or redefine human-verifiable acceptance as machine-verifiable.

## Completion Report
Report only: changed; verified; unverified/stale; blocked/conflicts; evidence created; events recorded; external actions; harness friction/improvement candidates; next allowed action.

## 위키 작성과 Lean 검증

- 위키를 작성하거나 수정할 때 내부 모순은 Lean 4로 검증한다. 요구사항, 조건별 동작, 수치, 예외와 수락 범위를 먼저 확인한다. 같은 조건을 다른 이름으로 나눠 충돌을 숨기지 않는다. 버전이나 대상이 다르면 그 차이를 본문에 적는다.
- Work/project.json의 logic에 검증할 사실·전제·결론을 선언하고 Wiki/index.html의 data-claim 문장과 일치시킨다. 결론에 필요한 관측과 전제를 먼저 보여 준다. 핵심 수치나 의사결정을 검증 밖의 자유 서술로만 남기지 않는다.
- 하네스 루트에서는 `python -B ops/flow.py`, 설치한 프로젝트에서는 `python -B .ops/flow.py`에 명령을 붙인다. 작성 중 outline과 draft를 실행한다. 초안은 인도 근거가 될 수 없다. 변경된 본문과 규칙을 검토한 뒤 plan, seal, run, check, proof 순서로 검사한다. Lean 부재, 증명 실패, 문장 불일치, 오래된 근거가 있으면 게시와 인도를 중단한다. sorry, 별도 공리, 검사 대역이나 수동 통과 문구로 대체하지 않는다.
- 별도 독자가 질문에서 결론까지 읽고 지시 대상, 생략된 전제, 단위, 예외, 중복과 모순을 찾는다. 독립 에이전트를 사용할 수 있으면 질문 담당으로 배정한다. 설명을 고칠 때 관련 문단을 통합하고 이전 지시는 제거하거나 해당 버전에 한정한다. 근거를 찾지 못한 결론은 미확인으로 적는다. 이 검토와 Lean의 유한 명제 검사를 구분한다.
- 실제 증명 결과와 한계는 생성한 Wiki/objects.html의 논리 검증에 포함한다. 생성물과 원장은 직접 고치지 않는다. 원본 씨앗 0.7.0은 보존한다.

## README와 인도 검증

README 변경 시 새 사용자에게 보이는 수치와 절차를 기준으로 삼는다. 핵심 사실에는 lean 표식을 유지하고 ops/manual.py에서 실제 출처, 위키와 공유하는 조건, 명령의 전제를 함께 갱신한다. 새 주장도 등록한다. 전체 문서를 별도 독자에게 검토시키고 최신 검토 주문을 Work/project.json에 연결한다. scripts/example.py로 새 폴더에서 README의 명령을 재현한다. Git에 올리기 전에 인덱스의 파일을 빈 폴더로 내보내 check와 proof를 다시 실행한다. 개인 경로, 실행 잠금, 외부 프로젝트와 게임 빌드는 배포 범위에서 제외한다.

## 모든 프로젝트의 View to OOP 계약

새 프로젝트에는 `Work/project.json`의 `"node_view": "object-map-v1"`과 `Wiki/index.html`의 표시 링크 `<a href="objects.html#node-map">프로젝트 노드맵</a>`이 필수다. 설치된 원본 씨앗을 직접 편집하지 않는다. 메인은 다음 기준을 초안, 실행, 인도 때 확인한다.

1. 프로젝트 → 여섯 가지 객체 유형 → 개별 객체 → 연결과 근거를 따라갈 수 있어야 한다. 모든 객체에 고유 ID와 상세·검사 근거·안내 링크를 둔다. `node-`로 시작하는 ID는 지도용으로 비워 둔다. 직접 쓴 HTML·Markdown도 문서 목록에서 찾을 수 있어야 한다.
2. 방향을 제외하면 모든 객체가 하나의 관계망으로 연결돼야 한다. 같은 출발·관계·도착을 중복 등록하지 않는다. 관계를 양쪽에서 원래 방향 및 근거 출처와 함께 표시한다. 생성기는 각 항목의 경로를 원본과 대조하고 Lean의 AllCovered에서 두 목록의 일치를 확인한다.
3. 생성물은 `Wiki/objects.html`과 `Work/projection.json`이다. 링크 기반 탐색을 유지한다. 검색·방향키 이동에는 지문이 고정된 생성기 내장 코드 하나만 허용한다. 지도의 핵심 동작을 바꿀 때는 데스크톱·모바일에서 스크립트를 켜고 끄며 실제 링크, 검색, 뒤로 가기와 화면 너비를 확인한다. 지문만 다시 계산해 수동 편집을 통과시킬 수 없다.
4. 이전 프로젝트는 별도 폴더에 재설치해 원본과 검사기를 옮기고 새로 검증한다. 과거 기록을 덮어쓰거나 옛 판정을 이어 쓰지 않는다.

## 설치 확장 2.0

배포본은 installation.json과 동봉 파일을 대조한다. 원본 0.7.0과 39개 파일은 유지한다. 검토한 확장 소스만 바뀌었을 때 scripts/seed.py의 distribution(with_delivery(payload), receipt)로 별도 설치 명세를 재생성하고 변경 내역을 검토한다. 기존 설치에서 앵커나 정책을 수동 재발행하지 않는다.

설치한 프로젝트에서는 .ops/README.md에 따라 오너의 로컬 접근 결정과 Work/project.json을 준비한다. outline과 draft 후 bootstrap, 독립 질의 반납과 검토, plan, seal, run, check, proof, ready 순으로 진행한다. 초기 설정만 통과하거나 ZIP이 존재하는 것으로 전체 완료를 판정하지 않는다. 개발자와 다른 독자가 Work/review.json과 Wiki/index.html을 함께 반납한다. 입력을 바꾸면 새 검토 ID를 지정하고 다시 실행한다. exercise는 격리된 운영 시험으로 한정하고 사람 수락과 구분한다.
