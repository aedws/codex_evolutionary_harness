# Codex Evolutionary Harness

GPT 메인 에이전트가 작업을 나누고, 실제 검사 결과와 위키를 같은 버전으로 관리하는 **로컬 CLI 개발 하네스**입니다. 게임에서 수문을 한 개 더 만들었다면 테스트는 새 수문을 조작해야 하고, 안내문과 실행 기록에도 바뀐 수가 나타나야 합니다. 등록된 검사나 문장이 실제 입력과 달라지면 인도용 ZIP 생성을 중단합니다.

<!-- lean:edition -->
이 문서는 로컬 CLI 2.0 기준입니다.

처음 읽는다면 **저장소 확인 → 프로젝트 설치 → 첫 변경 → 검증과 인도** 순서로 진행하세요. 제품 없이 절차만 시험하려면 1절의 설치 후 2절의 수문 예제로 시작하세요. 이미 설치한 프로젝트의 문제를 조사할 때는 아래의 복구 안내부터 보세요.

**2.0은 원본 씨앗 0.7.0과 계약 6을 보존한 설치 확장입니다.** 초기 설정과 제품 검사를 한 번에 점검하려면 설치한 프로젝트에서 `py -3.12 -B .ops/flow.py ready`를 실행하세요. 처음 멈춘 단계와 사유가 나옵니다. `eligible_local`은 로컬 ZIP을 만들 수 있다는 뜻입니다. 사람의 수락과 운영 배포는 별도로 확인합니다.

[이전 절차](docs/REUSE.md) · [두 회차 운영 예제](examples/Harbor/README.md) · [검사·위키 계약](ops/README.md)

## 하네스는 무엇을 맡는가

사용자는 원하는 동작을 설명하고, 현재 상태를 질문하고, 위키에서 근거를 찾습니다. 메인은 요청을 검사 가능한 조건으로 바꾸고 담당자와 변경 범위를 정합니다. 각 담당자는 구현 또는 조사를 마친 뒤 파일과 답변을 제출합니다. 메인은 파일 지문을 다시 대조하고 검사를 실행합니다.

| 알고 싶은 것 | 읽거나 실행할 곳 | 어느 기록을 믿는가 |
|---|---|---|
| 왜 이 기능이 필요한가 | `Wiki/objects.html`의 요구사항과 결정 | 사용자 요청, 검토한 결정 |
| 누가 무엇을 바꾸는가 | `.ops/agent.py list`, `show 작업ID` | `Work/agents.jsonl`의 배정·회신·검토 |
| 무엇을 검사하는가 | `Work/project.json`, `flow.py plan` | 원본, 등록한 의존성, 검사기와 검토한 정책 |
| 어느 버전이 통과했는가 | `flow.py check`, `proof` | `Work/runs.jsonl`, 파일 지문, Lean 증명 |
| 어떤 파일을 전달하는가 | `.delivery/delivery.py check Result.zip` | 제품과 위키의 파일별 지문 |

<!-- lean:families -->
위키에서 탐색하는 객체 유형은 6가지입니다.

**View to OOP**에서는 요구사항, 작업, 결정, 모듈, 검사, 배포를 따라가며 목적과 다음 행동을 읽습니다. **Set up to DOP**에서는 입력과 사건을 순서대로 계산해 상태를 정합니다. 설명문에 ‘완료’라고 써도 실행 기록은 달라지지 않습니다.

### 위키에서 기능과 검사 근거 찾기

<!-- lean:node-view -->
모든 새 프로젝트에 적용하는 노드맵 계약은 object-map-v1입니다.

`Wiki/index.html`에서 **노드맵**을 열면 프로젝트 → 객체 유형 → 개별 객체 → 연결과 근거 순으로 탐색할 수 있습니다. 예를 들어 수문 동작이 궁금하면 **모듈**을 골라 동작을 읽고, **검사 근거**에서 실제 입력과 판정 기록을 확인하세요. 상세 화면 상단의 **노드맵**을 누르면 같은 객체로 돌아옵니다. 공통 메뉴의 **노드맵**은 첫 요구사항을 엽니다. 화살표는 관계의 방향을, 그 아래 문구는 확인 방법을 나타냅니다.

- `/`로 이름·ID·별칭·문서 경로를 검색합니다. 위아래 키로 항목을 고르고 오른쪽 키로 다음 열을 엽니다. 왼쪽 키로 이전 열에 돌아갑니다. 스크립트가 차단된 환경에서는 유형, 객체, 관계와 문서 링크로 이동할 수 있습니다.
- 작성자는 `Work/project.json`의 `node_view`를 유지하고, 모든 객체를 한 관계망으로 연결합니다. 방향을 따지지 않고 두 객체 사이를 오갈 수 있어야 합니다. 지도에는 원래 방향과 확인 방법을 양쪽 끝에서 보여 줍니다. `Wiki` 아래 직접 작성한 HTML·Markdown 문서도 목록에 포함됩니다.
- 시작 페이지의 `<a href="objects.html#node-map">프로젝트 노드맵</a>`을 유지하세요. `draft`와 `run`에서 지도 항목과 경로를 원본에 대조하고, `check`와 인도 단계에서 산출물과 검증 기록을 다시 확인합니다. 링크나 상위 요소에 인라인 스타일을 넣지 마세요. 클래스 스타일이 링크를 가리지 않는지는 브라우저에서 확인하세요. 직접 만든 목록으로 지도를 대체할 수 없습니다.
- 이전 설치본은 자동으로 바뀌지 않습니다. 별도 폴더에 새 버전을 설치한 뒤 제품·검사기·작성 문서를 옮기고 새 계약에 맞춰 객체와 관계를 검토하세요. 예전 실행 기록은 원래 폴더에 보관하고 새 프로젝트에서 다시 검증하세요.

## 1. 저장소에서 시작하기

Windows x64, PowerShell, Git, Python 3.12를 기준으로 설명합니다. 외부 모델과 게임 엔진은 각 프로젝트에서 준비합니다. 서명에는 OpenSSH의 `ssh-keygen`이 필요합니다.

<!-- lean:lean -->
논리 검증에 쓰는 Lean 버전은 4.22.0입니다.

아래 명령은 저장소의 기본 브랜치를 받습니다. 재현할 때는 출력된 커밋을 보관하고 같은 커밋을 선택하세요. 씨앗 태그만 받으면 이 문서에서 설명하는 최신 로컬 확장이 빠질 수 있습니다.

```powershell
git clone https://github.com/aedws/codex_evolutionary_harness.git
Set-Location codex_evolutionary_harness
git rev-parse HEAD
py -3.12 -B scripts/seed.py check
py -3.12 -B scripts/check_contracts.py
py -3.12 -B ops/install_lean.py
py -3.12 -B ops/flow.py check
py -3.12 -B ops/flow.py proof
```

설치기는 공식 Windows ZIP의 지문을 확인하고 사용자 폴더의 `.toolchains`에 설치합니다. 경로를 직접 지정할 때는 `HARNESS_LEAN`에 해당 `lean.exe`의 절대 경로를 설정하세요. 오프라인에서는 설치기에 `--archive lean-4.22.0-windows.zip`을 붙입니다.

`check`는 마지막 실행과 현재 입력을 대조합니다. 파이썬 세부 버전이나 플랫폼이 달라져 `stale`이 나오면 먼저 차이를 검토한 뒤 `py -3.12 -B ops/flow.py run`으로 새 실행을 남기세요. 복제한 저장소에서 위키는 `Wiki/index.html`에 있습니다. 하네스 ZIP을 풀었다면 `Build`에서 명령을 실행하고 옆의 `Wiki`를 여세요.

## 2. 새 프로젝트에 설치하기

### 수문 예제로 먼저 실행하려면

하네스 폴더에서 다음 명령을 실행하면 새 폴더에 수문 판정 함수와 세 가지 검사 사례, 위키와 작업 계약이 만들어집니다. 이 예제는 6절에 나오는 브라우저 게임과 별도로 실행하는 작은 Python 프로그램입니다. 기존 폴더는 덮어쓰지 않습니다. 이 경로를 선택했다면 3절까지의 준비를 마친 상태입니다. 예제 파일을 검토하고 4절에서 계속하세요. 수문 예제는 접근 결정을 시험용으로 분리합니다. 처음에는 아래 4절의 bootstrap 명령 끝에 `exercise`를 붙이세요. 실제 프로젝트에는 오너의 접근 결정이 필요합니다.

```powershell
py -3.12 -B scripts/example.py ../PortDemo
Set-Location ../PortDemo
```

### 내 프로젝트로 시작하려면

<!-- lean:seed -->
새 프로젝트의 씨앗 버전은 0.7.0입니다.
<!-- lean:contract -->
씨앗에는 계약 6이 적용됩니다.
<!-- lean:files -->
설치할 때 원본 파일 39개의 지문을 대조합니다.

씨앗은 프로젝트의 기본 규칙과 실행 원장을 제공합니다. 여기에 `.ops`가 작업 배정과 위키 검증을, `.delivery`가 Vstock 화면 기준과 ZIP 대조를 추가합니다. 기존 프로젝트에 다른 버전을 덮어쓰지 않습니다.

```powershell
py -3.12 -B scripts/seed.py init --target ../MyGame --dry-run
py -3.12 -B scripts/seed.py init --target ../MyGame
Set-Location ../MyGame
py -3.12 -B .ops/flow.py inventory
py -3.12 -B .delivery/delivery.py prepare
```

이제부터는 **대상 프로젝트 폴더**에서 실행합니다. 하네스 저장소의 `ops`와 설치된 프로젝트의 `.ops`를 구분하세요. 프로젝트의 `AGENTS.md`와 `BOOTSTRAP_PROMPT.md`를 에이전트에게 읽히고 다음처럼 요청하세요.

> 기존 파일과 위키를 확인하고 bootstrap을 진행해 줘. 사용자는 첫 플레이에서 무엇을 해야 하는지 알 수 있어야 해. 검사할 입력, 성공 조건, 근거를 먼저 정하고 불확실한 권한과 목표만 질문해 줘.

inventory의 sha256을 신뢰하는 배포본의 installation.json과 비교하세요. .harness-seed.json은 원본만, .harness-release.json은 설치 도구와 지침까지 확인하는 데 사용됩니다. 기존 폴더에 변경한 파일이 있으면 새 설치에서 다시 검토하세요.

설치가 끝나도 프로젝트의 초기 설정은 남아 있습니다. 기존 위키와 소유권을 확인하고 제품의 실제 정책과 접근 범위를 정하세요. 씨앗의 `harness.py`는 작업별 정책과 실행 기록을 관리합니다. `bootstrap.py --binding`은 준비한 바인딩 파일로 초기 설정을 검사합니다. 로컬 객체 위키가 생성됐다고 서버 계정이나 역할별 권한이 검증된 것은 아닙니다. [초기 설정](seed/docs/harness/bootstrap/README.md)과 [씨앗 실행 코어](seed/docs/harness/runtime/README.md)에 형식과 명령이 있습니다.

## 3. 첫 변경을 맡기고 검사 등록하기

예를 들어 ‘마지막 항구에 수문을 하나 추가하고, 실패한 뒤 다시 도전할 수 있게 해 줘’라고 요청합니다. 메인은 게임 구현과 규칙 조사를 나누고 쓰기 경로가 겹치지 않게 지정합니다. 질문 담당은 읽기 전용으로 근거를 조사합니다.

아래 예시는 Q-1을 배정하는 명령입니다. 실제 조사할 질문과 사용하지 않은 작업 ID를 넣으세요.

```powershell
py -3.12 -B .ops/agent.py assign Q-1 --worker rules --role "규칙 조사" --mode query --request "침수 후에 무엇이 초기화되는가?" --criteria "근거와 예외"
py -3.12 -B .ops/agent.py list
py -3.12 -B .ops/agent.py show Q-1
```

`assign`은 원장에 주문을 등록합니다. 메인이 네이티브 도구로 실제 에이전트를 호출하고, 수신자는 `receive`, `return` 순서로 회신합니다. 메인이 지문과 내용을 대조한 뒤 `review` 또는 `reject`를 기록합니다. 별도 CLI의 `launch`와 네이티브 호출을 중복 실행하지 마세요. 외부 모델 호출 성능은 기본 회귀 평가에 포함되지 않습니다.

제품은 `Build`, 사용 설명은 `Wiki/index.html`에 둡니다. `prepare`가 만든 `REPLACE_BEFORE_DELIVERY`를 실제 사용법으로 교체하세요. `human`과 `distribution` 문장, 스타일시트와 `objects.html#node-map` 링크는 유지하세요. 검사기는 실제 입력을 재현하고 예상 결과와 다르면 실패해야 합니다. 다음은 검사기와 근거 파일을 이미 만든 프로젝트의 예시입니다.

```powershell
py -3.12 -B .ops/start.py PORT 방파제 "모든 수문을 닫으면 항구가 안전하다" Tools/check.py PORT_OK Wiki/results.json
```

`start.py`는 처음에만 사용합니다. 이후에는 `Work/project.json`의 입력 경로, 필수 검사, 근거 파일, 관계와 `required_jobs`를 갱신하세요. `PORT_OK`는 검사기의 실제 성공 문구로 바꾸세요. [배정과 검사 예시](ops/README.md)에 명령별 인수와 위키 선언 예시가 있습니다.

## 4. 설명을 검증하고 위키와 함께 인도하기

위키에서는 질문을 먼저 적고, 독자가 판단에 사용할 조건과 관측값을 제시한 다음 결론을 설명합니다. `logic.sources`는 관측값을 검증한 JSON 경로에 연결합니다. `logic.steps`는 결론에 필요한 전제를 지정합니다. 화면에 보이는 문장과 `data-claim` 식별자가 맞아야 합니다.

<!-- lean:draft -->
초안으로 인도할 수 없습니다.

이 버전은 오프라인에서 단일 역할로 문서를 읽는 프로젝트용입니다. 실제 프로젝트에서는 오너가 정한 역할과 권한을 먼저 확인하고 [결정 기록 형식](ops/README.md)에 따라 Work/owner.json과 Work/access.json을 준비하세요. 처음 설치한 격리 예제에 한해 `bootstrap exercise`가 시험용 선택을 만들며 결과에는 exercise가 남습니다.

각 줄이 성공한 뒤 다음으로 넘어갑니다. **bootstrap 직후에는 멈추고 독립 검토를 받으세요.** 초기 설정 명령이 원본 실행 원장, 객체와 연결된 역할 위키, Work/review.json을 준비합니다. 기본 주문 READ-1을 메인이 query로 배정하고 구현자와 다른 독자가 제품·검사기·표시 문장을 확인합니다. 독자는 Work/review.json과 Wiki/index.html을 함께 반납하고 메인은 검토 내용을 확인해 review 또는 reject합니다. [실제 명령과 인수](ops/README.md)를 따르세요. 명령 실행만으로 검토가 자동 생성되지는 않습니다.

입력이나 검토 결과를 고치면 Work/project.json의 required_jobs에서 기존 검토 ID를 사용하지 않은 새 ID로 교체합니다. 이전 원장을 유지하고 outline부터 다시 진행합니다. `plan` 결과에서 검사기와 의존성, 정책을 확인하고 `검토한지문` 부분을 출력된 digest로 바꾸세요. 승인한 검사기는 현재 계정 권한으로 실행됩니다.

<!-- lean:workflow -->
```powershell
py -3.12 -B .ops/flow.py outline
py -3.12 -B .ops/flow.py draft
py -3.12 -B .ops/flow.py bootstrap
py -3.12 -B .ops/flow.py plan
py -3.12 -B .ops/flow.py seal 검토한지문
py -3.12 -B .ops/flow.py run
py -3.12 -B .ops/flow.py check
py -3.12 -B .ops/flow.py proof
py -3.12 -B .ops/flow.py ready
py -3.12 -B .delivery/delivery.py package Result.zip
py -3.12 -B .delivery/delivery.py check Result.zip
```

`run`은 입력 지문을 기록하고 실제 검사와 Lean 증명을 수행합니다. `check`는 현재 입력과 생성된 문서를 다시 대조합니다. `proof`는 증명 결과와 적용 범위를 보여 줍니다. `Result.zip`에는 제품과 설명, 객체 페이지, 파일 목록이 함께 들어갑니다. 변경된 결과에는 새 ZIP 이름을 지정하세요.

<!-- lean:distribution -->
이 검사의 범위는 로컬 인도까지입니다.
<!-- lean:human -->
사람의 수락 여부는 별도로 확인합니다.

## 5. 질문과 복구

```powershell
py -3.12 -B .ops/flow.py ask "검사"
py -3.12 -B .ops/flow.py view MOD
py -3.12 -B .ops/flow.py head
```

`ask`는 등록한 이름, 별칭과 설명을 검색합니다. 근거가 부족하면 메인에게 조사 작업을 요청하세요. `head`는 마지막 사건의 종류와 지문을 보여 줍니다. 아래 명령의 `지문`에는 그 사건의 전체 hash를 사용합니다.

프로세스가 살아 있으면 기다리세요. 이미 종료됐다면 실행 기록과 원본의 상태에 따라 다음 중 하나를 선택합니다.

<!-- lean:abandoned-attempt -->
작업이 종료되고 시작 기록만 남았다면 recover로 해당 시도를 실패로 닫습니다.
<!-- lean:same-input-passed-damaged -->
입력이 그대로이고 마지막 검사가 통과했다면 손상된 생성 문서를 repair로 복원합니다.
<!-- lean:changed-input -->
입력이 바뀌었다면 변경 내용을 검토한 뒤 run으로 다시 검사합니다.

설치한 프로젝트의 제품·검사기·설명·정책이 바뀌었다면 4절로 돌아가세요. 새 검토 ID를 지정하고 `bootstrap`과 독립 검토를 거쳐 다시 실행합니다. `repair`가 복원하는 대상은 `Wiki/objects.html`과 `Work/projection.json`입니다.

`py -3.12 -B .ops/flow.py` 뒤에 `recover 지문` 또는 `repair 지문`을 붙입니다. `recover` 뒤에는 `run`으로 새 시도를 시작합니다. 두 경로 모두 `check`로 최종 확인하세요. 원장 자체가 손상되면 자동 복원을 중단하고 보존본을 확인합니다. 서명한 배포본은 신뢰하는 외부 공개키 지문과 버전을 확인한 뒤 별도 명령 `py -3.12 -B .ops/attest.py restore`로 아직 존재하지 않는 폴더에 복원하세요. 파일·서명 폴더·공개키·지문·프로젝트 ID·버전·목적지의 순서는 [서명과 복원 예시](ops/README.md)에서 확인할 수 있습니다.

## 6. 이 README와 하네스 자체의 검증

<!-- lean:theorems -->
Lean은 동일한 입력에 대해 정리 4개를 검사합니다.

| 검사 | 실패하는 예 |
|---|---|
| 결론의 일관성 | README와 위키가 같은 조건에 다른 복구 명령을 지정한다 |
| 근거와의 일치 | 설명에 적은 파일 수나 테스트 수가 원본과 다르다 |
| 전제의 순서 | 실행하기 전에 그 결과를 검증했다고 적는다 |
| 필수 항목의 포함 | 선언한 근거나 인도 절차 일부가 빠진다 |

README의 표시 문장에서 핵심 값과 명령 순서를 읽고, 위키와 같은 Lean 입력에 넣습니다. 등록되지 않은 문장도 파일 지문에 포함됩니다. 자유 서술의 정확성, 용어의 일관성, 서로 다른 이름으로 표현한 같은 조건과 실제 사용자의 이해도는 독립 검토가 필요합니다. `Wiki/objects.html`의 **논리 검증**에서 검증 대상과 코드를 확인하세요.

<!-- lean:modules -->
하네스의 회귀 검사 대상은 테스트 모듈 18개입니다.
<!-- lean:tests -->
현재 버전의 필수 회귀 검사는 236건입니다.

`Work/suite.py`는 회귀 검사를, `Work/samples.py`는 보존한 게임 관측 자료를 확인합니다. 게임 엔진을 새로 실행하는 단계는 각 게임의 개발 환경에서 따로 수행합니다.

### 게임 변경으로 확인한 사례

아래 게임 수치는 1.2에서 보존한 실행 기록입니다. 1.3부터 새 프로젝트의 노드맵 생성과 탐색, 손상 감지와 복구를 검증합니다.

<!-- lean:first-ports -->
방파제 첫 회차에서 지킨 항구는 3곳입니다.
<!-- lean:second-ports -->
두 번째 회차에서 지킨 항구는 4곳입니다.
<!-- lean:rejections -->
레벨을 변경한 직후 기존 근거 사용을 거부한 검사는 5건입니다.

두 번째 회차에는 새 항구와 함께 힌트와 되돌리기가 추가됐습니다. 하네스는 변경된 파일을 가리키는 이전 검토를 거부했습니다. 새 검토 뒤 같은 조작을 브라우저에서 다시 재현했습니다.

<!-- lean:unity -->
Tidewire의 변경 후 검사 합계는 119건입니다.

회로 편집을 취소하고 다시 적용할 때 화면과 상태가 함께 바뀌는지 확인했습니다. 실행마다 바뀌는 ID는 위키 문장에 복사하지 말고 검사가 확인하는 JSON 파일에 기록하세요. 다른 경로로 프로젝트를 복제할 때는 기존 원장을 보존하고 새 경로에 맞는 실행 기록을 만드세요.

### 2.0에서 달라진 판정

동일한 0.7.0 원본 위에 설치 확장, 실제 초기 설정 검사, 독립 검토, 위키와 결과 ZIP의 버전 대조를 연결했습니다. 설치한 프로젝트에서 `ready`와 `check`를 사용하세요. 원본 bootstrap.py를 단독 실행한 결과만으로 새 설치의 완료 여부를 결정하지 않습니다. 로컬 검토 원장은 파일과 담당자 기록을 검사하며 신원 인증을 대신하지 않습니다. 운영 서버, 공유 역할과 자동 승격은 이 범위 밖입니다. 배포판의 회차별 결과는 함께 제공되는 Wiki/index.html에서 확인할 수 있습니다.

### 직접 검사하기

다음 명령은 **하네스 저장소로 돌아와서** 실행합니다.

```powershell
py -3.12 -B ops/flow.py draft
py -3.12 -B ops/flow.py run
py -3.12 -B ops/flow.py proof
py -3.12 -B scripts/kit.py Reviewed.zip
py -3.12 -B scripts/kit.py Reviewed.zip --check
```

`Reviewed.zip`은 새 파일명으로 바꾸세요. 입력이 달라졌을 때 기존 ZIP과 비교하면 대조가 실패합니다. 검사기나 설명이 바뀌면 먼저 검토 주문과 정책을 갱신합니다. `scripts/kit.py`는 하네스 도구와 위키를 담습니다. `scripts/seed.py pack --out Seed.zip`은 새 프로젝트를 시작할 파일만 묶습니다.

## 7. 개선 후보와 승격

반복된 실패와 수동 우회는 근거를 남기고 개선 후보로 정리합니다. `py -3.12 -B promotion/channel.py exercise`는 후보 선택, 잘못된 영수증 거부, 재검사와 원복을 격리된 채널에서 시험합니다.

<!-- lean:adoption -->
격리 시험이 끝나면 게임에 자동으로 적용되는 변경은 없습니다.

[승격 절차](promotion/README.md)와 [인도 기준](standards/README.md)을 참고하세요. 상위 범위의 적용, 운영 배포, 사용자 수락에는 각각 해당 범위의 근거와 권한이 필요합니다.
