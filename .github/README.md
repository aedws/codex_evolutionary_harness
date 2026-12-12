![Codex Evolutionary Harness 3.0 · 등대와 연결된 코드 노드](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/072816fd8f967afe053260270d82ee9a15d13025/assets/cover.png)

# Codex Evolutionary Harness

### AI에게 개발을 맡겼다면, 어디까지 이해해야 할까요?

AI는 우리가 읽는 것보다 빠르게 코드를 작성합니다. 수백 개의 파일이 서로 연결되면 어제까지 되던 기능이 오늘도 작동하는지, 방금 바꾼 코드는 어디까지 영향을 주는지, 문제가 생기면 무엇을 되돌릴 수 있는지 파악하기 어렵습니다.

**Codex Evolutionary Harness는 코딩 에이전트의 작업을 관리하는 개발 하네스입니다.** 요청을 확인할 수 있는 조건으로 바꾸고, 실제 검사 결과와 복구 방법을 기능별로 연결해 둡니다.

**[3.0 ZIP 받기](https://github.com/aedws/codex_evolutionary_harness/archive/072816fd8f967afe053260270d82ee9a15d13025.zip)** · [시연 코드](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/demo.py) · [검증 요약](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Wiki/summary.json)

Windows에서 ZIP을 풀고 `demo.py`가 있는 폴더에서 Python 3.12로 실행하세요. 아래 명령은 동봉한 사례만 재현합니다. 모델 계정이나 별도 키는 필요하지 않습니다.

```powershell
py -3.12 -B demo.py
```

<details>
<summary><strong>어디까지 보장할 수 있나요?</strong></summary>

<!-- scope:inference -->
- 관측하지 않은 의존성이나 숨은 이력은 화면만 보고 모두 알아낼 수 없습니다.

<!-- scope:meaning -->
- 명시한 전제를 증명해도, 사람이 뜻한 조건이 빠짐없이 담겼는지는 그 증명만으로 알 수 없습니다.

<!-- scope:cost -->
- 명령 수와 읽는 분량으로 개인의 이해도나 만족도를 확정할 수 없습니다.

<!-- scope:trust -->
- 같은 묶음에 든 기록만으로는 누가 승인했는지, 외부 원본과 같은지 독립적으로 증명할 수 없습니다.

</details>

## 원하는 변경을 말하고, 필요한 만큼만 펼쳐 보세요.

- **명령하세요.** 만들고 싶은 기능을 평소처럼 설명합니다.
- **질문하세요.** 무엇이 바뀌었고, 왜 그렇게 작동하는지 물어봅니다.
- **탐색하세요.** 궁금한 기능을 위키에서 펼쳐 검사 결과와 구현을 직접 확인합니다.

메인 에이전트는 요청에 따라 작업을 나누고 바꿀 파일과 필요한 검사를 정합니다. 하네스는 그 결정과 실제 실행 기록이 서로 맞는지 확인합니다. 프로젝트를 처음 연결할 때는 접근 범위와 검사 방법을 정해야 합니다. 결과를 받아들일지는 사람이 결정합니다.

## 실제로 어떻게 달라질까요?

> “연료가 바닥나도 마지막 이동을 한 번 되돌릴 수 있게 해 줘.”

개인 개발 프로젝트의 게임을 익명으로 소개합니다. 요청이 실제 검사로 이어지는 과정을 보여 주는 사례입니다.

1. **어떤 상태를 돌려야 할까요?** 연료가 0이어도 직전 이동 전의 위치와 부표, 연료를 함께 복원합니다.
2. **어느 때 그대로 둬야 할까요?** 이동한 적이 없거나 입항을 마쳤을 때입니다. 이력을 확인하지 못했다면 결과를 미확인으로 남깁니다.
3. **이전 동작은 유지됐을까요?** 같은 입력을 다시 실행해 매 단계의 상태를 비교합니다. 벽에 부딪힌 경우와 여러 번 되돌린 경우도 확인합니다.

![한 수 되돌리기 모듈에서 영향과 검사 결과를 살펴보는 녹화 시연. 실행은 위 명령을 사용합니다.](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/072816fd8f967afe053260270d82ee9a15d13025/assets/walk.gif)

그림은 녹화된 시연입니다. 직접 실행하려면 위 명령을 사용하세요.

기능을 쓰는 데 필요한 정보가 충분하다면 여기서 멈춰도 됩니다. 더 알고 싶다면 아래 제목을 눌러 보세요. 기능 하나에 조작법과 예외, 검사 결과를 묶어 둔 단위를 **노드**라고 부릅니다.

<details open>
<summary><strong>한 수 되돌리기</strong>　·　Z를 누르면 무엇이 돌아올까요?</summary>

![입력 Z에서 한 수 되돌리기 모듈을 거쳐 직전 상태로](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/072816fd8f967afe053260270d82ee9a15d13025/assets/capsule.png)

**위치와 연료, 남은 부표가 함께 돌아옵니다.** [예제 노드맵](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/Wiki/objects.html)은 조건을 읽는 곳입니다. 직접 해 보려면 `py -3.12 -B Demo/Build/game.py`를 실행하고 첫 항로에서 `DZ`를 입력하세요. 오른쪽으로 이동한 뒤 한 수를 되돌립니다. 연료가 없어도 이동 기록이 남으면 다시 움직일 수 있습니다. 입항할 수 있다는 보장은 없습니다.

![출발 시 연료 4와 부표 2개, 오른쪽으로 이동한 뒤 연료 3과 부표 1개, 복원 후 연료 4와 부표 2개](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/072816fd8f967afe053260270d82ee9a15d13025/assets/states.png)

<details>
<summary><strong>검증 노드</strong>　·　연료가 없거나 이미 입항했다면?</summary>

매 행은 첫 항로에서 새로 시작합니다. D는 오른쪽, A는 왼쪽, W는 위쪽으로 이동합니다. Z가 한 수를 되돌립니다.

| 입력 | 마지막 상태 |
|---|---|
| `D Z` | 항해 중 · 연료 4 · 부표 2 |
| `D A D A Z` | 항해 중 · 연료 1 · 부표 1 |
| `D W A Z` | 입항 완료 · 연료 1 · 부표 0 |
| `Z` | 항해 중 · 연료 4 · 부표 2 |

입항을 마쳤거나 이동 기록이 없으면 되돌리지 않습니다. 표시된 위치와 연료, 부표가 같아도 지나온 길에 따라 복원 결과가 달라질 수 있습니다. `DADAZZ`와 `DWSAZZ`를 [입력 기록](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/Wiki/trace.json)에서 비교해 보세요. 첫 번째 Z의 결과는 같고 두 번째 Z에서 위치가 달라집니다. 직전 이력을 알 수 없을 때는 결과를 미확인으로 남깁니다.

</details>

<details>
<summary><strong>구현 노드</strong>　·　어디에서 기록하고 어떤 시험이 확인하나요?</summary>

[이동 처리](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/Build/game.py)가 실제로 움직인 경우의 직전 상태를 기록합니다. [되돌리기](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/Build/rescue.py)는 마지막 기록을 꺼냅니다. 벽에 막힌 입력과 힌트는 새 기록을 만들지 않습니다. [제품 검사](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/Tools/check.py)가 입력 순서별로 관측값을 대조합니다.

```powershell
'DADAZ' | py -3.12 -B Demo/Build/game.py --json
py -3.12 -B demo.py --check
py -3.12 -B demo.py --wiki
```

한국어 출력이 깨질 때는 PowerShell의 UTF-8 터미널에서 `py -3.12 -X utf8 -B demo.py`를 사용하세요. 첫 명령은 항로의 변화를 출력합니다. 두 번째는 예제 검사와 근거를 출력합니다. 세 번째는 브라우저에서 저장된 노드맵을 엽니다. GitHub에서는 HTML 소스가 표시됩니다. 현장 원본의 인도 상태와 실행 지문은 [기록](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Demo/record.json)에 남습니다. 새 사본에서는 파일을 대조한 뒤 임시 폴더에서 제품을 재검사합니다. 현장의 권한과 검토 내역은 이전되지 않습니다.

</details>
</details>


## 왜 이름에 Evolutionary가 들어가나요?

AI도 실수하고 AI의 작업을 관리하는 하네스도 실수합니다. 예를 들어 두 화면이 같아 보여도 지나온 경로가 다르면 두 번째 되돌리기에서 다른 위치에 도착할 수 있습니다. 이 차이를 놓쳤다면 다음부터 같은 실수를 잡아낼 입력을 남깁니다.

실수나 불편이 반복되면 개선안을 별도 환경에서 이전 판과 비교합니다. 다음 세 가지를 모두 확인해야 합니다.

- 전에 찾아내던 결함을 계속 찾아냅니다.
- 정상 작업과 선택 가능한 조합, 복구 경로를 유지합니다.
- 같은 목표를 이루는 데 필요한 사용자의 수고를 줄입니다.

사용만으로 자동 학습하거나 기존 프로젝트를 갱신하지 않습니다. 검사 비용과 누락된 의존성, 지표 왜곡과 노드가 표현하기 어려운 상황도 따로 확인합니다.

## 우리의 개발 철학

복잡한 시스템에는 우리가 아직 이해하지 못한 부분이 남습니다. 그 기능을 어떤 조건에서 쓸 수 있는지, 무엇을 보장하는지, 문제가 생겼을 때 어떻게 대응할지 함께 정합니다. 이 약속을 **계약**이라고 부릅니다.

**여러분이 이해해야 하는 범위를 스스로 결정할 수 있도록.** 그것이 이 하네스를 만든 이유입니다.

## 내 프로젝트에서 쓰기

Windows x64, Python 3.12 기준입니다. 논리 검증에는 지정된 Lean 실행 파일이 필요합니다. 이미 설치했다면 `HARNESS_LEAN`으로 경로를 지정하세요. 아래 첫 명령은 필요한 경우 고정한 Lean 배포본을 내려받아 검증합니다. 새 경로를 지정하고 기존 게임은 보존하세요.

```powershell
py -3.12 -B ops/install_lean.py
py -3.12 -B scripts/seed.py check
py -3.12 -B scripts/seed.py init --target ../MyProject
```

설치 계층은 2.0 규약을 유지합니다. 이 공개판은 공통 스타일과 문서를 익명화해 설치 지문이 다릅니다. [설치 기준](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/installation.json)을 대조하세요. 하네스의 명령은 이 저장소 루트에서, 점으로 시작하는 `.ops`와 `.delivery` 명령은 프로젝트 루트에서 실행합니다.

<details>
<summary><strong>처음 설치한 프로젝트에서 검사하고 인도하기</strong></summary>

프로젝트에서 `py -3.12 -B .delivery/delivery.py prepare`를 실행하세요. Build에 제품을, Tools에 검사기를, Wiki에 결과를 준비합니다. [시작 안내](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/ops/README.md)를 따라 `.ops/start.py`로 노드 계약을 만들고 접근 범위를 기록합니다. 격리 시험은 `bootstrap exercise`로 명시합니다. 실사용자의 결정을 대신할 수 없습니다.

다음은 작업 순서입니다. 초안 검토 후 초기 설정을 진행하고, **bootstrap 다음에 독립 독자의 검토를 완료**하세요. plan이 출력한 지문과 근거를 확인한 뒤 `검토한지문`을 실제 값으로 바꿉니다. 처음부터 한꺼번에 붙여 넣지 마세요.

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

`run`은 등록한 제품 검사를 실행합니다. `check`는 현재 파일과 지난 실행의 유효성을 대조합니다. `proof`에서 위키 명제의 증명 결과를 읽습니다. `ready`의 설치·초기 설정·검토·검증 상태를 함께 확인하세요.

</details>

<details>
<summary><strong>노드 탐색, 제안, 위키 실행과 복구</strong></summary>

검증한 프로젝트와 실제 노드 ID를 지정합니다. `summary`는 현재 실행 지문과 검사 범위, 예외와 다음 명령을 함께 보여 줍니다. `guide`의 2.5 수치는 과거 위키 과제의 비교값입니다. `desk`는 임시 로컬 주소에서 열립니다. 이 화면에서 현재 근거를 대조하거나 조건에 맞을 때 생성 문서 복원을 요청할 수 있습니다.

```powershell
py -3.12 -B journey/cli.py summary MOD --project ../MyProject
py -3.12 -B journey/cli.py guide MOD --project ../MyProject
py -3.12 -B journey/cli.py explore MOD --include TEST --propose "이동 기록이 없을 때의 안내를 바꿔 줘" --project ../MyProject
py -3.12 -B journey/cli.py desk MOD --project ../MyProject
```

제안은 원본을 수정하지 않습니다. 그래프가 추정한 영향과 인도에 필요한 전체 검사를 따로 읽으세요. 관측이 부족할 때는 모든 검사를 포함합니다. 임의의 의존성을 전부 찾는다는 보장은 없습니다.

실행 잠금이 있으면 기다립니다. `.ops/flow.py head`로 마지막 사건을 확인하고 `recover`와 `repair`에는 해당 사건의 전체 지문을 인자로 줍니다.

<!-- lean:abandoned-attempt -->
작업이 종료되고 시작 기록만 남았다면 recover로 해당 시도를 실패로 닫습니다.
<!-- lean:same-input-passed-damaged -->
입력이 그대로이고 마지막 검사가 통과했다면 손상된 생성 문서를 repair로 복원합니다.
<!-- lean:changed-input -->
입력이 바뀌었다면 변경 내용을 검토한 뒤 run으로 다시 검사합니다.

</details>


<details>
<summary><strong>시험 사본을 다른 폴더에서 다시 시작하려면</strong></summary>

기존 폴더를 통째로 복사해도 이전 실행 권한은 따라가지 않습니다. 아래 명령은 검증된 격리 시험의 등록 입력을 새 폴더로 옮깁니다. Build·Wiki·Tools 밖에 별도 소스가 필요하거나 이미 목적지가 있으면 중단합니다.

```powershell
py -3.12 -B journey/transfer.py ../MyProject ../FreshTrial
```

새 폴더에서 원본과 초안을 확인하고 `bootstrap exercise`와 새 독립 검토를 진행하세요. 이전 위치의 실행이나 사람의 수락은 승계하지 않습니다.

</details>

## 명령이 위키에 남기까지

![GPT 메인이 조건을 정하고 구현과 독립 검토를 배정한 뒤 결과와 위키를 대조하는 흐름](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/072816fd8f967afe053260270d82ee9a15d13025/assets/harness.png)

- **View to OOP**에서 요구·작업·결정·모듈·검사·인도 노드를 따라갑니다. 각 노드의 명령과 입력·출력, 보장과 예외, 영향·부작용, 근거와 복구 방법을 읽습니다.
- **Set up to DOP**에서는 실제 원본과 사건, 검사 결과로 현재 상태를 다시 계산합니다. 코드 내부를 몰라도 사용할 수 있는 범위와 아직 관측하지 못한 영역을 구분합니다.
- **MUST**는 지켜야 하는 조건, **MAY**는 선택할 수 있는 행동, **MUST NOT**은 금지 행동입니다. **UNKNOWN**은 근거가 부족한 지식 상태입니다. 새 요구는 여러 노드를 연결한 제안으로 만들고, 사본에서 규칙을 수정해 반례를 재현한 다음 독립 검토를 받습니다.

메인이 작업 권한과 파일을 정하고 구현과 교차 검토를 분리합니다. [에이전트 운영 절차](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/ops/README.md)의 배정·수신·회신·검토 기록이 근거를 연결합니다. 실제 에이전트 호출은 지원하는 호스트에서 이뤄집니다. 예제 실행에는 에이전트 호출이 없습니다.


## 검증 결과를 읽는 방법

Lean은 문서에 적은 조건과 결론이 서로 맞는지 검사하는 증명 도구입니다. 실제 동작은 테스트로, 설명이 사람에게 자연스럽게 읽히는지는 별도 독자와 확인합니다.

공개판은 `py -3.12 -B journey/certify.py`로 봉인한 원본과 위키, 회귀·예제 검사, 정상 경로와 거부·복구를 재대조합니다. 이미 신뢰하는 별도 자료에서 판 지문을 받았다면 같은 명령 뒤에 `--expect-snapshot`과 그 지문을 붙이세요. 다른 판이면 회귀 시험 전에 중단합니다. 과거 원본과의 교차 측정에는 내부 자료가 필요합니다. [검증 위키](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/Wiki/index.html)와 [공개 규칙](https://github.com/aedws/codex_evolutionary_harness/blob/072816fd8f967afe053260270d82ee9a15d13025/AGENTS.md)을 참고하세요.

<details>
<summary><strong>Lean과 실제 실행이 확인한 범위</strong></summary>

<!-- lean:edition -->
이 문서는 로컬 CLI 3.0 기준입니다.
<!-- lean:seed -->
새 프로젝트의 씨앗 버전은 0.7.0입니다.
<!-- lean:contract -->
씨앗에는 계약 6이 적용됩니다.
<!-- lean:files -->
설치할 때 원본 파일 39개의 지문을 대조합니다.
<!-- lean:families -->
위키에서 탐색하는 객체 유형은 6가지입니다.
<!-- lean:node-view -->
모든 새 프로젝트에 적용하는 노드맵 계약은 object-map-v1입니다.
<!-- lean:lean -->
논리 검증에 쓰는 Lean 버전은 4.22.0입니다.
<!-- lean:theorems -->
Lean은 동일한 입력에 대해 정리 4개를 검사합니다.
<!-- lean:modules -->
하네스의 회귀 검사 대상은 테스트 모듈 18개입니다.
<!-- lean:tests -->
현재 버전의 필수 회귀 검사는 236건입니다.
<!-- lean:examples -->
개인 개발 프로젝트에서 재실행하는 입력 순서는 22종입니다.
<!-- lean:undo-fuel -->
연료가 소진된 뒤 DADAZ의 마지막 입력으로 돌아오는 연료는 1입니다.
<!-- lean:undo-buoys -->
DZ 뒤 남은 부표는 2개입니다.
<!-- lean:criteria -->
후속 승급 전에 따로 판정한 위험은 4가지입니다.

<!-- lean:draft -->
초안으로 인도할 수 없습니다.
<!-- lean:distribution -->
이 검사의 범위는 로컬 인도까지입니다.
<!-- lean:human -->
사람의 수락 여부는 별도로 확인합니다.
<!-- lean:adoption -->
격리 시험이 끝나면 게임에 자동으로 적용되는 변경은 없습니다.

Lean은 선언한 사실·전제·결론과 위키의 노드 관계를 대조합니다. 누락된 전제와 자연어의 모호함은 독립 독자가 확인합니다. 실제 사용률과 주관적 이해도는 측정하지 않았습니다. 검증된 사례를 쉽게 실행하도록 돕는 것이 공개판의 목표입니다.

</details>
