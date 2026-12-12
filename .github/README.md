![등대와 연결된 코드 노드 · Codex Evolutionary Harness 3.1 후보](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/assets/cover.png)

# AI가 프로젝트를 개발하는 속도를 당신은 따라갈 수 있습니까?

처음에는 AI가 작성한 코드를 하나씩 읽었습니다. 이제는 파일이 수백 개가 되었습니다.

무엇이 바뀌었는지, 어디까지 정상적으로 작동하는지, 문제가 생기면 어디로 돌아가야 하는지 파악하기 어려워졌습니다.

**Codex Evolutionary Harness**는 이 문제를 해결하기 위해 만든 CLI 개발 하네스입니다. 코딩 에이전트가 바꾼 파일을 검사·복구 기록과 연결해, 지금 어떤 결과를 믿어도 되는지 알려 줍니다.

**원하는 것을 명령하세요. 궁금한 것을 질문하세요. 이해하고 싶은 만큼만 펼쳐 보세요.**

[3.1 후보 내려받기](https://github.com/aedws/codex_evolutionary_harness/archive/dd0e3f2103f36435ec2a77f48ff39bea9d163aac.zip)　·　[첫 실행 코드](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/journey/now.py)　·　[내 프로젝트 연결](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/ops/README.md)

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

## “검사가 끝난 뒤에 파일을 고쳤어요. 지금 넘겨도 될까요?”

> **아직 넘기지 마세요.** 마지막 검사 뒤에 파일이 바뀌었습니다. 하네스에 이 변경 이후의 검사 통과 기록이 없습니다.
> **다음 할 일**은 바뀐 내용을 검토하고 지금 파일로 다시 검사하는 것입니다.

![직접 확인할 때는 지난 파일과 현재 파일을 찾아 대조합니다. 하네스는 인도를 보류하고 새 검토와 검사를 안내합니다. 새로 검사한 뒤 수락 여부는 사람이 판단합니다.](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/assets/decision.gif)

[정지 화면](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/assets/decision.png)　·　[실제 명령의 출력과 검사 기록](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/Wiki/change.json)

내보내기 기능의 코드 한 줄을 바꿨습니다. 직접 확인할 때는 지난번 검사한 파일과 지금 파일의 지문을 찾아 대조했습니다. 하네스에서는 **지금 넘길 수 있는지 한 번 물으면** 이 비교까지 해 줍니다.

두 곳에서 똑같이 다시 검사했고, **양쪽 모두 정상 작동했습니다.** 여기서 통과 기록은 하네스에 등록한 검사의 실행 기록입니다. 처음에 보류된 이유는 지난 검토가 현재 파일과 맞지 않아서입니다. 코드가 잘못됐다는 뜻은 아닙니다.

Windows에서 후보 ZIP을 풀고 하네스 폴더에서 다음 명령을 실행하면 **기록된 사례**를 읽을 수 있습니다. 내 프로젝트를 검사하려면 아래 첫 노드를 펼치세요.

```powershell
py -3.12 -B journey/now.py
```

<details open>
<summary><strong>지금 넘길 수 있나요?</strong>　·　내 파일을 직접 확인하기</summary>

설치를 마친 프로젝트 경로와 기능 ID를 지정합니다. `MOD`는 이 사례에서 내보내기를 가리키는 이름입니다. 관련 동작과 조건, 근거를 한곳에서 펼쳐 보는 단위를 **노드**라고 부릅니다.

```powershell
py -3.12 -B journey/cli.py now MOD --project ../MyProject
```

이 명령은 상태를 읽습니다. 코드를 고치거나 검사 결과를 새로 만들지 않습니다. 경로와 권한을 확인할 수 없으면 인도를 보류합니다.

<details>
<summary><strong>어떤 파일이 바뀌었나요?</strong>　·　검사한 버전과 현재 버전</summary>

내보내기 파일 `Build/export.py`의 지문은 `99c76e70d3d0`에서 `651623172d43`으로 바뀌었습니다. 지문은 파일 내용을 구분하는 값입니다. 여기에는 앞 열두 자리만 표시했습니다. 검사기와 입력은 유지했습니다.

이 사례에서 검토 절차는 격리된 사본에서 모의로 실행했습니다. 아래 검토 건수에는 실제 사용자의 응답이 포함되지 않습니다.

<!-- lean:sample-count -->
내보내기 검사에 쓴 입력은 6가지입니다.
<!-- lean:revision-count -->
비교한 파일 버전은 2개입니다.
<!-- lean:review-count -->
변경 전후에 기록한 검토는 2건입니다.

| 확인 시점 | 로컬 인도 상태 |
|---|---|
| 처음 검사한 뒤 | `eligible_local` |
| 파일을 고친 직후 | `blocked` |
| 새 검토와 검사 후 | `eligible_local` |
| 사람의 수락 | `pending` |

`blocked`는 인도 보류, `eligible_local`은 이 환경의 인도 조건을 충족했다는 뜻입니다. `pending`은 아직 사람이 수락하지 않았다는 뜻입니다.

</details>

<details>
<summary><strong>다음에 무엇을 하나요?</strong>　·　재검토와 복구의 경계</summary>

- 파일이 바뀌었다면 변경 내용을 검토하고 새 검토 ID로 초기 설정과 독립 검토를 마칩니다. 계획을 확인한 뒤 다시 검사합니다.
- 원본이 그대로이고 생성된 위키만 손상됐다면 마지막으로 통과한 실행을 확인한 뒤 위키를 복원할 수 있습니다. 원본 코드가 이전 상태로 돌아가지는 않습니다.
- 이전 검토 내용과 복구할 수 있는 범위를 자세히 보려면 다음 명령을 씁니다.

```powershell
py -3.12 -B journey/cli.py diagnose MOD --project ../MyProject
```

<details>
<summary>직접 같은 시험을 다시 하려면</summary>

[비교 스크립트](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/journey/benchmark.py)는 같은 파일로 검사 기록을 직접 대조하는 경로와 하네스에 묻는 경로를 실행합니다. 별도로 3.0과 3.1의 상태 조회도 비교합니다. [기준판](https://github.com/aedws/codex_evolutionary_harness/archive/1de1f636e45cedf9d6a3a791fa1576c01c62e87a.zip)을 `../Previous`에 풀고 논리 검증 환경을 준비하세요. `../Comparison`은 아직 없는 폴더여야 합니다.

```powershell
py -3.12 -B journey/benchmark.py ../Previous ../Comparison
```

GIF는 실제 결과를 읽기 쉽게 재구성한 것입니다. 이 시험은 격리된 사본에서 검토 절차를 모의로 실행합니다. 사용자 승인과 실제 프로젝트의 접근 권한은 생기지 않습니다.

</details>
</details>
</details>

## 에이전트와 함께 쓰기

- **명령하세요.** 만들고 싶은 기능을 평소처럼 설명합니다.
- **질문하세요.** 무엇이 바뀌었고, 왜 그렇게 작동하는지 물어봅니다.
- **탐색하세요.** 궁금한 기능을 위키에서 펼쳐 검사 결과와 구현을 직접 확인합니다.

메인 에이전트는 요청에 따라 작업을 나누고 바꿀 파일과 필요한 검사를 정합니다. 하네스는 그 결정과 실제 실행 기록이 서로 맞는지 확인합니다. 프로젝트를 처음 연결할 때는 접근 범위와 검사 방법을 정해야 합니다. 결과를 받아들일지는 사람이 결정합니다.

## 왜 이름에 Evolutionary가 들어가나요?

AI도 실수하고 AI의 작업을 관리하는 하네스도 실수합니다. 가령 이전 검토를 새 코드에 그대로 적용했다면, 검토가 끝난 뒤 코드를 바꾸는 시험을 추가합니다.

실수나 불편이 반복되면 개선안을 별도 환경에서 이전 판과 비교합니다. 다음 네 가지를 모두 확인해야 합니다.

- 전에 찾아내던 결함을 계속 찾아냅니다.
- 정상 작업과 선택 가능한 조합, 복구 경로를 유지합니다.
- 같은 목표를 이루는 데 필요한 사용자의 수고를 줄입니다.
- 이전판보다 하네스의 용도와 다음 행동을 이해하기 쉬워졌는지 사용자가 직접 확인합니다.

<details>
<summary><strong>사용자에게는 언제, 무엇을 묻나요?</strong></summary>

검증을 마친 후보마다 이전판과 새 화면, 대표 명령과 노드를 한 번 함께 보여 드립니다. 사용자가 이해하는 데 든 노력이 줄었다고 답해야 이 조건이 충족됩니다. 답이 없거나 판단하기 어려우면 후보의 승격만 보류합니다. 기존 기능과 개선 작업은 계속 쓸 수 있습니다. [승격 절차](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/promotion/README.md)에서 확인 범위를 읽을 수 있습니다.

</details>

사용만으로 자동 학습하거나 기존 프로젝트를 갱신하지 않습니다. 검사 비용과 누락된 의존성, 지표 왜곡과 노드가 표현하기 어려운 상황도 따로 확인합니다.

## 우리의 개발 철학

복잡한 시스템에는 우리가 아직 이해하지 못한 부분이 남습니다. 그 기능을 어떤 조건에서 쓸 수 있는지, 무엇을 보장하는지, 문제가 생겼을 때 어떻게 대응할지 함께 정합니다. 이 약속을 **계약**이라고 부릅니다.

**여러분이 이해해야 하는 범위를 스스로 결정할 수 있도록.** 그것이 이 하네스를 만든 이유입니다.

## 내 프로젝트에서 쓰기

Windows x64, Python 3.12 기준입니다. 논리 검증에는 지정된 Lean 실행 파일이 필요합니다. 이미 설치했다면 `HARNESS_LEAN`으로 경로를 지정하세요. 아래 첫 명령은 필요한 경우 고정한 Lean 배포본을 내려받아 검증합니다. 아직 없는 폴더를 설치 경로로 지정하세요.

```powershell
py -3.12 -B ops/install_lean.py
py -3.12 -B scripts/seed.py check
py -3.12 -B scripts/seed.py init --target ../MyProject
```

설치 계층은 2.0 규약을 유지합니다. 설치용 문서 검사기는 3.0 확정본을 보존하고, 이 페이지의 비교 기록은 배포 저장소에서 별도로 검사합니다. 이 공개판은 공통 스타일과 문서를 익명화해 설치 지문이 다릅니다. [설치 기준](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/installation.json)을 대조하세요. 하네스의 명령은 이 저장소 루트에서, 점으로 시작하는 `.ops`와 `.delivery` 명령은 프로젝트 루트에서 실행합니다.

<details>
<summary><strong>처음 설치한 프로젝트에서 검사하고 인도하기</strong></summary>

프로젝트에서 `py -3.12 -B .delivery/delivery.py prepare`를 실행하세요. Build에 제품을, Tools에 검사기를, Wiki에 결과를 준비합니다. [시작 안내](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/ops/README.md)를 따라 `.ops/start.py`로 노드 계약을 만들고 접근 범위를 기록합니다. 격리 시험은 `bootstrap exercise`로 명시합니다. 실사용자의 결정을 대신할 수 없습니다.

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
py -3.12 -B journey/cli.py explore MOD --include TEST --propose "검사 기록이 없을 때의 안내를 바꿔 줘" --project ../MyProject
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

![GPT 메인이 조건을 정하고 구현과 독립 검토를 배정한 뒤 결과와 위키를 대조하는 흐름](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/assets/harness.png)

- **View to OOP**에서 요구·작업·결정·모듈·검사·인도 노드를 따라갑니다. 각 노드의 명령과 입력·출력, 보장과 예외, 영향·부작용, 근거와 복구 방법을 읽습니다.
- **Set up to DOP**에서는 실제 원본과 사건, 검사 결과로 현재 상태를 다시 계산합니다. 코드 내부를 몰라도 사용할 수 있는 범위와 아직 관측하지 못한 영역을 구분합니다.
- **MUST**는 지켜야 하는 조건, **MAY**는 선택할 수 있는 행동, **MUST NOT**은 금지 행동입니다. **UNKNOWN**은 근거가 부족한 지식 상태입니다. 새 요구는 여러 노드를 연결한 제안으로 만들고, 사본에서 규칙을 수정해 반례를 재현한 다음 독립 검토를 받습니다.

메인이 작업 권한과 파일을 정하고 구현과 교차 검토를 분리합니다. [에이전트 운영 절차](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/ops/README.md)의 배정·수신·회신·검토 기록이 근거를 연결합니다. 실제 에이전트 호출은 지원하는 호스트에서 이뤄집니다. 첫 비교 명령은 에이전트를 호출하지 않습니다.


## 검증 결과를 읽는 방법

Lean은 문서에 적은 조건과 결론이 서로 맞는지 검사하는 증명 도구입니다. 실제 동작은 테스트로, 설명이 사람에게 자연스럽게 읽히는지는 별도 독자와 확인합니다.

공개판은 `py -3.12 -B journey/certify.py`로 봉인한 원본과 위키, 회귀·예제 검사, 정상 경로와 거부·복구를 재대조합니다. 이미 신뢰하는 별도 자료에서 판 지문을 받았다면 같은 명령 뒤에 `--expect-snapshot`과 그 지문을 붙이세요. 다른 판이면 회귀 시험 전에 중단합니다. 과거 원본과의 교차 측정에는 내부 자료가 필요합니다. [검증 위키](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/Wiki/index.html)와 [공개 규칙](https://github.com/aedws/codex_evolutionary_harness/blob/dd0e3f2103f36435ec2a77f48ff39bea9d163aac/AGENTS.md)을 참고하세요.

<details>
<summary><strong>Lean과 실제 실행이 확인한 범위</strong></summary>

<!-- lean:edition -->
이 문서는 로컬 CLI 3.1 기준입니다.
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
<!-- lean:criteria -->
후속 승급 전에 따로 판정한 위험은 4가지입니다.

<!-- lean:draft -->
초안으로 인도할 수 없습니다.
<!-- lean:distribution -->
이 검사의 범위는 로컬 인도까지입니다.
<!-- lean:human -->
사람의 수락 여부는 별도로 확인합니다.
<!-- lean:adoption -->
격리 시험이 끝나면 기존 프로젝트에 자동으로 적용되는 변경은 없습니다.

Lean은 선언한 사실·전제·결론과 위키의 노드 관계를 대조합니다. 누락된 전제와 자연어의 모호함은 독립 독자가 확인합니다. 승격을 위한 사용자 확인은 실제 사용률을 측정하지 않습니다. 검증된 사례를 쉽게 실행하도록 돕는 것이 공개판의 목표입니다.

</details>
