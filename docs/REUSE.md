# 로컬 CLI 2.0 설치·이전·복구

## 설치 기준 확인

기준은 원본 씨앗 0.7.0과 설치 확장 2.0이다. 저장소의 검토한 커밋을 별도 경로에 받아 지문을 남긴다. Python 3.12와 Lean 4.22.0을 준비한다.

```powershell
git clone https://github.com/aedws/codex_evolutionary_harness.git
Set-Location codex_evolutionary_harness
git rev-parse HEAD
py -3.12 -B scripts/seed.py check
py -3.12 -B scripts/seed.py init --target ../MyProject --dry-run
py -3.12 -B scripts/seed.py init --target ../MyProject
Set-Location ../MyProject
py -3.12 -B .ops/flow.py inventory
py -3.12 -B .delivery/delivery.py prepare
```

inventory의 sha256과 검토한 배포본의 installation.json을 대조한다. .harness-seed.json은 원본 39개, .harness-release.json은 설치 확장과 운영 지침까지 식별한다. 설치용 ZIP은 배포 폴더에서 `py -3.12 -B scripts/seed.py pack --out Seed-2.0.zip`으로 만들고 빈 폴더에 푼다. 포함한 Wiki/index.html의 설치 안내와 미완료 문구를 프로젝트 내용으로 교체한다. [시작 절차](../README.md)와 [독립 검토 및 인도](../ops/README.md)를 따른다.

## 이전과 복구

기존 원장과 제품을 먼저 보존한다. 0.7.0이나 1.3 폴더에 설치본을 덮어쓰지 않는다. 새 설치에 제품과 검사 소스, 직접 작성한 위키만 옮긴다. 접근 결정과 프로젝트 의존성을 다시 확인하고 bootstrap, 검토 및 실행을 새로 한다. 옛 설치기의 unchanged는 새 확장을 검증하지 않는다. 목적지에 충돌이나 .harness-seed.pending.json이 있으면 자동으로 비우지 말고 내용을 점검한다. 실제 프로젝트로의 승격 적용은 별도 결정이다.

## 과거 계약을 읽을 때

아래 기록은 각 버전 당시의 절차를 설명한다. 현재판의 설치 명령은 위 절을 따른다.

## 6. v0.1.0 / contract 1에서 v0.2.0 / contract 2로

contract 2는 작업 경계의 자가피드백 검토와 세부 운영 의무를 추가한다. 원본 v0.1.0 태그는 유지한다. 새 설치 도구는 두 manifest contract 번호를 읽지만, 이것은 기존 프로젝트의 의미 호환이나 자동 업그레이드를 증명하지 않는다.

새 버전을 별도 빈 경로에 설치하여 `AGENTS.md`, `BOOTSTRAP_PROMPT.md`, `contract.md`, `contracts/` 변경을 검토한다. 프로젝트가 소유한 객체·이벤트·증거·checkpoint·스킬·overlay와 기존 결정은 보존한다. `feedback/config.json`은 외부 권한 없이 추가하고 필요한 프로젝트 정보만 출처와 함께 설정한다. `templates/` 예제를 실제 사건이나 실행 증거로 등록하지 않는다.

공통 파일의 검토된 diff만 적용하고 overlay의 base contract 변경은 호환성 판단 뒤 기록한다. 기존 설치 영수증은 과거 설치 사실로 보존하며 migration 영수증에 이전/새 원본 manifest, 적용 diff·결정·검사·복구 범위를 남긴다. 새 원본을 그대로 설치했다는 영수증으로 수동 병합을 가장하지 않는다. 전역 스킬 설치·캐시 수정·프로젝트 간 데이터 공유 권한을 이관하지 않는다.

자가피드백 첫 사용에서는 상향 제출 대상, 제출/공유 권한, 로컬 평가 예산 중 필요한 미확정 항목만 인터뷰한다. 설정이 없어도 승인된 로컬 작업과 후보 준비는 계속할 수 있다. 자동 PR, 자동 merge, scheduler, canary, rollback controller는 제공하지 않는다.

## 7. contract 1/2에서 v0.3.0 / contract 3로

기존 v0.1.0/v0.2.0 태그와 설치 이력은 유지한다. v0.3.0은 일곱 영역의 필수 판정·기록 의무를 보강하므로 단순 버전 숫자 교체로 호환된다고 표시하지 않는다. contract 1이면 먼저 6절의 피드백/스킬 의무도 함께 검토한다.

별도 checkout에서 기존 조항 V01/V03/E01/E02/E03/E04/X02의 diff, review-protocol, review-cases와 빈 assurance-review 예제를 확인한다. 현재 프로젝트의 records·overlay·스킬·인간 판단·권한은 보존한다. 영역별 적용/비적용 이유, 새로 필요한 근거, 호환/복구 계획을 먼저 기록한 후 승인된 범위만 적용한다. 과거 결과에 generator digest, 독립 평가자, Canary 관측량이나 비용을 추정해서 채우지 않는다.

설치 도구는 manifest contract 1/2/3의 번호를 읽지만 이 지원이 의미 migration 검증은 아니다. 최신 check_contracts는 contract 3의 빈 배포 원본 전용이며 실제 프로젝트의 채워진 검토 패킷이나 과거 씨앗의 운영 검증기로 사용하지 않는다. 정책/Canary/최적화 runtime 테스트는 별도 구현 뒤 관측해야 한다.

## 8. v0.4.0 / contract 4와 로컬 코어

이 버전부터 `harness.py`와 runtime 문서를 payload에 포함한다. 새 파일과 기존 계약/record 소유권 diff를 검토하며 contract 1/2/3 기록을 보존한다. 기존 프로젝트에 같은 경로의 harness.py가 있으면 설치는 충돌로 중단된다. 수동 기록의 passed/approved를 새 원장의 실제 관측으로 자동 import하지 않는다.

bootstrap 후 실제 policy와 task spec을 준비하고 [runtime 가이드](../seed/docs/harness/runtime/README.md)에 따라 명시적으로 초기화한다. 예제는 빈 ID·권한·검사 바인딩을 가진다. source 배포 검사는 설치 원본을 검사하고, `python harness.py check/status`는 초기화된 프로젝트 원장의 구조·판정을 검사한다.

로컬 코어는 engine/policy를 pin한다. 새 버전으로 덮어쓰면 실행이 차단되므로 이전 runner·원장·policy·프로젝트 snapshot을 보존하고 reviewed migration을 계획한다. 자동 engine/storage migration, 권한 확대 또는 활성 원장 덮어쓰기 복구는 제공하지 않는다. 별도 경로 복원은 사건 보존 검증이며 원래 실행 권한을 새 경로에 전달하지 않는다.

## v0.5.0 예방장치의 기존 프로젝트 적용

기존 harness.py와 .harness 원장은 유지한다. bootstrap.py를 hash 확인 후 추가하고, 기존 위키에서 project-owned binding을 파생한다. 프로젝트 필수 검사에 artifacts-only Gate를 연결하고 종료 후 전체 Gate를 실행한다. 기존 설치 영수증을 덮어쓰지 않고 adoption 영수증에 새 component/version/hash·검증·되돌릴 파일을 남긴다. 로컬 증거와 수동 파일을 새 빈 seed로 덮어쓰지 않는다.
