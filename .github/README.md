# AI에게 개발을 맡기세요.
# 프로젝트의 주도권은 당신이 가지세요.

코드를 전부 이해하지 않아도 프로젝트를 이해할 수 있습니다.

Codex Evolutionary Harness는 코딩 에이전트의 작업을 관리하고, 개발 과정을 검증하며, 프로젝트 전체를 탐색 가능한 위키로 구성하는 개발 보조 시스템입니다.

**명령으로 개발하고, 질문으로 이해하고, 노드로 탐색하세요.**

**View to OOP, Set up to DOP.**

<details>
<summary><strong>사람이 고르는 이해의 깊이와 시스템이 확인하는 사실</strong></summary>

우리는 자신이 무엇을 모르는지조차 모를 수 있습니다. 그래도 이해한 범위 안에서 기능을 고르고 조합할 수 있어야 합니다. 내부가 보이지 않는 기능은 사용 조건과 결과, 실패했을 때 되돌릴 수 있는 범위로 이해합니다.

**View to OOP**　사람은 목적에 맞는 기능을 고르고 관계를 따라가며 이해할 깊이를 선택합니다. 노드를 펼치면 입력과 결과, 다른 기능과 함께 쓸 조건, 예외와 미확인 영역을 볼 수 있습니다.

**Set up to DOP**　하네스는 원본 파일과 실행 기록, 검사 결과로 상태를 다시 계산합니다. 마지막 검사 뒤 검토에 등록한 파일이 달라졌다면 무엇이 바뀌었는지 보여 주고 새 검사가 끝날 때까지 인도를 보류합니다.

[설계 문서 5절](https://github.com/aedws/codex_evolutionary_harness/blob/6b978ebd7d0be205634b5609e18f0b95f86f9dde/docs/rfcs/RFC-0002-hierarchical-evolutionary-architecture.md#5-검증-가능한-블랙박스) · [원본 계약 7절](https://github.com/aedws/codex_evolutionary_harness/blob/6b978ebd7d0be205634b5609e18f0b95f86f9dde/seed/docs/harness/contract.md#7-verifiable-black-boxes)

</details>

<details>
<summary><strong>0.7.0에서 출발한 17개 대원칙 · G01–G17</strong></summary>

[최초 목표 원문](https://github.com/aedws/codex_evolutionary_harness/blob/6b978ebd7d0be205634b5609e18f0b95f86f9dde/docs/requirements/HARNESS-GOALS.md#L30-L50)의 순서와 문구를 유지했습니다. 아래 표는 설계 목표입니다. 구현과 시험 범위는 [검증 기록](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/index.html)에서 따로 확인하세요.

| ID | 사용자 원칙 | 최소 계약에 요구되는 결과 |
|---|---|---|
| G01 | View to OOP, Set up to DOP | 사람의 객체 표면과 내부 데이터 계약 분리 |
| G02 | AI의 서술을 진실로 취급하지 않는다 | 사실 주장마다 외부 source/evidence 연결 |
| G03 | 상태보다 증거가 먼저다 | verified/released/ready는 조건과 근거로 도출 |
| G04 | 객체는 인터페이스이고 데이터가 진실이다 | Task 상태 대신 TestRun·Evidence·Acceptance로 판정 |
| G05 | 모든 것을 추적할 수 있다고 가정하지 않는다 | unknown/unverified/stale/conflicted/blocked 허용 |
| G06 | 검증 가능한 블랙박스로 만든다 | 입력·출력·상태 변화·실패 조건·검증 경계 기록 |
| G07 | 상태의 생성 경로를 추적한다 | 입력 snapshot → rule version → projection 계보 |
| G08 | Core를 포크하지 않고 Overlay로 확장한다 | 공통 규격 유지, domain/project 확장 지점과 충돌 처리 |
| G09 | 로컬 성공을 보편적 진실로 승격하지 않는다 | 여러 프로젝트·여러 도메인의 독립 평가 |
| G10 | 하네스 자체도 프로젝트처럼 관리한다 | Harness Requirement/Change/Eval/Release와 rollback |
| G11 | 자기개선과 자기승격을 분리한다 | 제안·sandbox 평가와 위험 변경 승인 권한 분리 |
| G12 | 자동화와 함께 검증·통제도 강화한다 | 자율 범위에 맞는 증거·policy·eval·auditability |
| G13 | 프롬프트보다 실행 계층 강제를 선호한다 | 중요한 권한은 tool capability/policy에서 차단 |
| G14 | 계속 진화하는 시스템이다 | V2 신뢰 기반 → V3 프로젝트 개선 → V4 계층 진화 |
| G15 | 진화는 복잡도 증가가 아니다 | 규칙·workflow·context 축소도 개선으로 평가 |
| G16 | 인간 판단의 영역을 남긴다 | human_verifiable/mixed의 명시적 인간 수락 |
| G17 | 자동화 양보다 높은 신뢰도가 목적이다 | 더 적은 개입으로 재현성·검증 가능성·안전성 유지/개선 |

</details>

지난 검사 뒤 바뀐 파일과 다음 행동을 한 번에 확인하세요. 검사가 멈춘 동안에도 권한과 입력이 확인되면 노드를 읽고 새 기능을 제안할 수 있습니다.

![등대에서 이어지는 요청과 검증 기록 · Codex Evolutionary Harness 3.5](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/e9f60d5380333f3e247d9d0995d89f9d77af63a9/assets/cover.png)

**3.5 검증 후보**　·　[3.4 확정판](https://github.com/aedws/codex_evolutionary_harness/tree/release/3.4)

[3.5 내려받기](https://github.com/aedws/codex_evolutionary_harness/archive/e9f60d5380333f3e247d9d0995d89f9d77af63a9.zip)　·　[시연 코드](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/journey/names.py)　·　[내 프로젝트에 연결하기](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/ops/README.md)

### AI에게 간단한 수정을 부탁했습니다.

AI와 함께 회원 명단을 관리하는 프로그램을 만들었다고 해 보세요. 회원의 이름과 거주 도시를 입력하고 명단을 파일로 내보냅니다.

그런데 파일을 열어 보니 이름을 입력할 때 실수로 넣은 공백까지 남아 있었습니다. 그래서 AI에게 부탁했습니다.

> “명단을 내보낼 때 이름 앞뒤의 불필요한 공백만 제거해 줘. 나머지는 그대로 유지하고.”

AI는 수정을 마쳤다고 답했습니다. 그런데 문득 궁금해졌습니다.

**이름만 수정한 게 맞을까요? 다른 데이터까지 변경되지는 않았을까요?**

| 항목 | 수정 전 | 수정 후 |
| --- | --- | --- |
| 이름 | `··이·하나··` | `이·하나` |
| 거주 도시 | `·부산·` | `·부산·` |

점 하나는 공백 하나입니다. 모든 칸의 공백을 한꺼번에 지워도 이름만 보면 맞아 보입니다. 그래서 **같은 행의 거주 도시**를 함께 확인했습니다.

이제 하네스에 물어봅니다.

> “내가 요청한 부분만 바뀐 게 맞아?”

**검사한 행에서 이름 앞뒤의 공백만 사라졌습니다.** 성명 가운데 공백과 거주 도시 값은 유지됐습니다. 회원 관리 프로그램은 상황을 설명하기 위한 예입니다. 실제로 실행한 부분은 표를 읽어 파일에 쓸 데이터를 만드는 내보내기 기능입니다.

에이전트는 코드를 고치고 검사 조건을 적습니다. 하네스는 그 파일에 실행한 검사와 결과를 연결합니다. 위키에서 기능을 펼쳐 확인한 범위를 읽고, 결과를 받아들일지 다른 입력도 검사할지 직접 정하세요.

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

## 명단 내보내기에서 근거를 따라가 보세요

기존 코드로는 새 검사가 실패했습니다. 에이전트가 이름을 처리하는 부분을 고친 뒤 같은 검사를 다시 실행했습니다.

![회원 명단의 이름에 남은 공백을 정리하고 같은 행의 도시 값을 확인하는 과정. 두 경로 모두 검사하고, 하네스에서는 명단 노드에 연결된 조건과 미확인 범위를 펼칩니다.](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/e9f60d5380333f3e247d9d0995d89f9d77af63a9/assets/decision.gif)

[정지 화면](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/e9f60d5380333f3e247d9d0995d89f9d77af63a9/assets/decision.png)　·　[명단을 내보낸 실제 값과 검사 기록](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/names.json)　·　[검증 위키](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/index.html)

두 경로 모두 같은 코드와 입력을 검사했습니다. 직접 확인할 때는 코드와 결과 파일을 열어 도시 값이 같은지 대조했습니다. 하네스를 연결하면 **명단 노드에서 어떤 조건으로 검사했는지 찾아보고**, 더 궁금할 때만 입력과 구현까지 내려갈 수 있습니다.

Windows에서 후보를 풀고 하네스 폴더에서 실행하세요. Python 3.12로 작은 명단을 임시 폴더에 만들어 변경 전후를 다시 검사합니다. 위키와 복구 정보는 저장된 시연 기록에서 읽습니다.

```powershell
py -3.12 -B journey/names.py
```

<details open>
<summary><strong>도시 칸도 바뀌었나요?</strong>　·　명단 내보내기</summary>

이름 안의 공백과 도시 칸은 그대로 둡니다. 검사한 행에서 도시 값은 변경 전후 모두 앞뒤에 공백이 있는 `" 부산 "`이었습니다. 중복 열 이름과 다른 문자 인코딩은 확인하지 않았습니다.

<details>
<summary><strong>어떤 수정을 요청했고 코드가 어떻게 바뀌었나요?</strong></summary>

요청은 이름 앞뒤의 공백 제거였습니다. 에이전트가 `Build/export.py`에 추가한 부분입니다. `name`이 있을 때 양끝의 일반 공백만 지웁니다. 탭이나 줄바꿈까지 지우도록 요청하지 않았습니다.

```python
for row in rows:
    if "name" in row:
        row["name"] = row["name"].strip(" ")
```

</details>

<details>
<summary><strong>기존 기능도 그대로인가요?</strong>　·　검사와 한계</summary>

명단 검사에 쓴 입력은 9가지입니다. 기존 여섯 가지에 공백이 섞인 행, 공백뿐인 이름, 이름 열이 없는 명단을 더했습니다. 형식이 틀린 행을 거절하는지도 확인했습니다. [입력과 예상 결과](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/journey/names.py)를 확인할 수 있습니다.

이전 구현은 `Unexpected conversion`으로 실패했고, 변경한 구현은 `EXPORT_OK`를 출력했습니다. 하네스는 검사한 코드와 위키에 표시한 근거가 같은 판인지 대조합니다. 이 시연은 검토 절차를 격리 사본에서 모의로 실행했습니다. 실제 사용자의 수락은 아직 확인하지 않았습니다.

<details>
<summary>직접 위키를 만들고 노드를 펼치려면</summary>

아래 설치 안내에 따라 Lean을 준비하세요. 첫 명령은 아직 없는 폴더에 시연용 사본을 만들고 검사와 위키 생성, 손상된 노드맵 복원을 재현합니다. 다음 명령은 현재 판을 읽습니다.

```powershell
py -3.12 -B journey/names.py --create ../Example
py -3.12 -B journey/cli.py summary MOD --project ../Example/Names
```

`../Example/Names/Wiki/index.html`을 로컬에서 열고 **노드맵 열기 → 모듈 → 명단 내보내기 동작 → 상세 보기**를 누르세요. 검사 근거에서 같은 판의 기록을 볼 수 있습니다. GIF에는 실제 실행을 요약한 자막과 생성된 노드맵을 담았습니다.

</details>
</details>

<details>
<summary><strong>무엇을 되돌릴 수 있나요?</strong></summary>

원본이 같고 마지막 검사가 통과했다면 사라진 노드맵을 `repair`로 다시 만듭니다. 시연에서는 복원 전후의 위키 파일이 일치했고 코드는 그대로였습니다. 제품 코드와 사용자 데이터는 별도 백업이나 버전 관리로 되돌려야 합니다.

</details>
</details>

## 제품과 검사 파일이 함께 바뀌었다면

내보내기 코드와 그 코드를 검사하는 파일을 함께 고쳤다고 해 보세요. 예전 통과 기록은 어디까지 믿을 수 있을까요?

**두 파일을 모두 검토하기 전에는 인도를 보류합니다.** 이제 `now`에서 마지막 검토 이후 달라진 등록 파일과 다음 행동을 함께 봅니다. [실제 변경 기록](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/scope.json)을 열어 보세요.

<details>
<summary><strong>어떤 파일을 다시 검토해야 하나요?</strong></summary>

제품 `Build/export.py`와 검사 `Tools/check.py`가 함께 바뀌었습니다. 마지막 검토는 만료됐고 오류 여부는 아직 모릅니다. 등록한 파일의 변경만 표시합니다.

두 파일을 확인하고 새 검토 ID로 초기 설정과 독립 검토를 마친 뒤 다시 검사하세요.

<details>
<summary>시연에서 직접 변경하고 지문 확인하기</summary>

위 명단 시연에서 만든 사본은 처음에 통과 상태입니다. 사본의 두 파일 끝에 빈 줄을 하나씩 추가하고 저장하세요. 하네스 폴더에서 `py -3.12 -B journey/cli.py now MOD --project ../Example/Names --details`를 실행하면 이전 지문과 현재 지문을 볼 수 있습니다. 등록하지 않은 파일과 숨은 의존성은 목록 밖입니다.

</details>

</details>

## 내 프로젝트에서는 어떻게 쓰나요?

**처음이라면 아래 설치 절차부터 진행하세요.** 이미 연결한 프로젝트가 있다면 하네스 폴더에서 아래 명령에 프로젝트 위치를 넣습니다. `../MyProject`는 실제 폴더로, `MOD`는 그 프로젝트 위키에 표시된 기능의 ID로 바꿔 주세요. 프로젝트를 바꾸거나 검사를 실행하지 않고, 설치된 도구와 지금 연 하네스에서 쓸 명령을 구분합니다.

```powershell
py -3.12 -B journey/start.py --project ../MyProject
```

프로젝트 폴더에는 설치한 검사 도구가 있습니다. 예를 들어 `.ops/flow.py ready`는 프로젝트 폴더에서 씁니다. 아래 `journey/cli.py` 명령은 이 배포판의 하네스 폴더에서 실행하세요. 예전에 동봉한 도구는 같은 버전 이름이라도 지원하는 명령이 다를 수 있습니다. [명령 확인 방법](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/journey/start.py)을 펼쳐 보면 어떤 파일을 대조하는지 알 수 있습니다.

코딩 에이전트에 요청을 전달하고 검사할 조건과 접근 범위를 먼저 정합니다. 하네스는 명령줄(CLI)에서 동작합니다. 에이전트와 대화하는 동안 하네스가 남기는 기록을 위키에서도 따라갈 수 있습니다.

<details>
<summary><strong>다른 사람이 파일을 고쳤는데 지난 검사 결과를 써도 되나요?</strong></summary>

마지막 검사 뒤 파일이 바뀌면 지난 검토가 만료됩니다. 코드 오류 여부는 다시 검사해야 알 수 있습니다. 내 프로젝트에서는 폴더와 노드 ID를 지정합니다.

```powershell
py -3.12 -B journey/cli.py now MOD --project ../MyProject
```

<details>
<summary>이전 비교 시험의 실제 판정 펼치기</summary>

다음은 명단을 정리하기 전의 내보내기 기능으로 실행한 **별도 시험**입니다. 같은 동작을 다른 방식으로 쓰면서 파일 지문이 `99c76e70d3d0`에서 `651623172d43`으로 바뀌었습니다. 모의 검토와 재검사 과정을 [기록](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/change.json)에서 읽을 수 있습니다.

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


`blocked`는 인도 보류, `eligible_local`은 이 환경에서 인도 조건 충족, `pending`은 사람의 수락 대기입니다. 저장된 결과를 다시 읽으려면 다음 명령을 쓰세요.

```powershell
py -3.12 -B journey/now.py
```

</details>
</details>

<details>
<summary><strong>화면은 똑같은데 되돌리기 결과가 다르다면?</strong></summary>

편집기에서 ‘초안 → 완료’와 ‘교정 → 완료’를 각각 실행했습니다. 되돌리기를 한 번 하면 첫 문서는 초안으로, 둘째는 교정으로 돌아옵니다. 이력이 비어 있는 경우와 기록을 관측하지 못한 경우도 구분합니다. [확인한 사건과 한계](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/history.json)를 펼치거나 아래 명령을 실행하세요.

```powershell
py -3.12 -B journey/history_view.py
```

</details>

## 왜 이름에 Evolutionary가 들어가나요?

AI도 실수하고 AI의 작업을 관리하는 하네스도 실수합니다. 가령 이전 검토를 새 코드에 그대로 적용했다면, 검토가 끝난 뒤 코드를 바꾸는 시험을 추가합니다.

실수나 불편이 반복되면 개선안을 별도 환경에서 이전 판과 비교합니다. 다음 여섯 가지를 모두 확인해야 합니다.

- 전에 찾아내던 결함을 계속 찾아냅니다.
- 정상 작업과 선택 가능한 조합, 복구 경로를 유지합니다.
- 같은 목표를 이루는 데 필요한 사용자의 수고를 줄입니다.
- 직전 확정판보다 하네스의 용도와 다음 행동을 이해하기 쉬워졌는지 사용자가 직접 확인합니다.
- **인지 독립성**을 확인합니다. 구현을 읽지 않은 독자가 기능 설명만으로 예측한 결과와 실제 동작을 대조합니다.
- **표현의 자유도**를 확인합니다. 기존 목록에 없던 요구를 여러 노드와 연결하고, 조건과 모르는 부분을 보존한 채 독립 사본에서 시험합니다.

<details>
<summary><strong>사용자에게는 언제, 무엇을 묻나요?</strong></summary>

검증을 마친 후보마다 이전판과 새 화면, 대표 명령과 노드를 한 번 함께 보여 드립니다. 사용자가 이해하는 데 든 노력이 줄었다고 답해야 이 조건이 충족됩니다. 답이 없거나 판단하기 어려우면 후보의 승격만 보류합니다. 기존 기능과 개선 작업은 계속 쓸 수 있습니다. [승격 절차](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/promotion/README.md)에서 확인 범위를 읽을 수 있습니다.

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

설치한 폴더에서 `py -3.12 -B .ops/start.py --help`로 설정을 확인하세요. 새 프로젝트의 기본 종류는 `project`입니다. 명령줄 도구는 `--kind cli`로 시작합니다. 기존 `game`도 같은 검증을 거칩니다.

검사나 검토가 보류된 뒤에는 `show`로 기능을 읽고 `impact`로 검사 범위를 찾으세요. `explore`에 새 ID를 쓰고 `--include`로 기존 노드를 하나 이상 지정하세요. 이어서 `--propose`, `--condition`, `--expect`, `--unknown`을 붙여 설계안을 만듭니다. 현재 결과는 미확인입니다. 제안은 실행 권한을 주지 않습니다. 격리된 사본에서 조건과 검사를 등록하고 새 검토를 받으세요.

설치 계층은 2.0 규약을 유지합니다. 설치용 문서 검사기는 3.0 확정본을 보존하고, 이 페이지의 비교 기록은 배포 저장소에서 별도로 검사합니다. 이 공개판은 공통 스타일과 문서를 익명화해 설치 지문이 다릅니다. [설치 기준](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/installation.json)을 대조하세요. 하네스의 명령은 이 저장소 루트에서, 점으로 시작하는 `.ops`와 `.delivery` 명령은 프로젝트 루트에서 실행합니다.

<details>
<summary><strong>처음 설치한 프로젝트에서 검사하고 인도하기</strong></summary>

프로젝트에서 `py -3.12 -B .delivery/delivery.py prepare`를 실행하세요. Build에 제품을, Tools에 검사기를, Wiki에 결과를 준비합니다. [시작 안내](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/ops/README.md)를 따라 `.ops/start.py`로 노드 계약을 만들고 접근 범위를 기록합니다. 격리 시험은 `bootstrap exercise`로 명시합니다. 실사용자의 결정을 대신할 수 없습니다.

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

<details>
<summary><strong>기존 프로젝트에 기능 설명이 빠져 있다면</strong></summary>

먼저 설치한 폴더에서 `py -3.12 -B .ops/context.py query`로 읽기 작업에 필요한 지침을 확인하세요. 같은 대상과 범위에서 이미 받은 답을 다시 활용할 때는 출처와 유효 기간을 확인합니다. 외부 작업을 새로 시작하거나 사람의 수락이 필요할 때는 그 작업에 맞는 별도 근거가 필요합니다.

현재 도구로 이전 형식의 계획을 열면 `py -3.12 -B .ops/start.py --features`로 원본을 바꾸지 않고 부족한 설명을 볼 수 있습니다. 기능별로 입력과 출력, 조건과 부작용, 예외, 복구 방법, 아직 모르는 부분을 채웁니다. 초안은 사람이 실제 동작과 대조해야 합니다. [이관 절차와 검토 순서](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/ops/README.md)에 따라 원본을 보관하고 독립 검토와 검사를 다시 진행하세요.

</details>

## 명령이 위키에 남기까지

![GPT 메인이 조건을 정하고 구현과 독립 검토를 배정한 뒤 결과와 위키를 대조하는 흐름](https://raw.githubusercontent.com/aedws/codex_evolutionary_harness/e9f60d5380333f3e247d9d0995d89f9d77af63a9/assets/harness.png)

- **View to OOP**에서 요구·작업·결정·모듈·검사·인도 노드를 따라갑니다. 각 노드의 명령과 입력·출력, 보장과 예외, 영향·부작용, 근거와 복구 방법을 읽습니다.
- **Set up to DOP**에서는 실제 원본과 사건, 검사 결과로 현재 상태를 다시 계산합니다. 코드 내부를 몰라도 사용할 수 있는 범위와 아직 관측하지 못한 영역을 구분합니다.
- **MUST**는 지켜야 하는 조건, **MAY**는 선택할 수 있는 행동, **MUST NOT**은 금지 행동입니다. **UNKNOWN**은 근거가 부족한 지식 상태입니다. 새 요구는 여러 노드를 연결한 제안으로 만들고, 사본에서 규칙을 수정해 반례를 재현한 다음 독립 검토를 받습니다.

메인이 작업 권한과 파일을 정하고 구현과 교차 검토를 분리합니다. [에이전트 운영 절차](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/ops/README.md)의 배정·수신·회신·검토 기록이 근거를 연결합니다. 실제 에이전트 호출은 지원하는 호스트에서 이뤄집니다. 시연 명령은 에이전트를 호출하지 않습니다.


## 검증 결과를 읽는 방법

Lean은 문서에 적은 조건과 결론이 서로 맞는지 검사하는 증명 도구입니다. 실제 동작은 테스트로, 설명이 사람에게 자연스럽게 읽히는지는 별도 독자와 확인합니다.

공개판은 `py -3.12 -B journey/certify.py`로 봉인한 원본과 위키, 회귀·예제 검사, 정상 경로와 거부·복구를 재대조합니다. 이미 신뢰하는 별도 자료에서 판 지문을 받았다면 같은 명령 뒤에 `--expect-snapshot`과 그 지문을 붙이세요. 다른 판이면 회귀 시험 전에 중단합니다. 과거 원본과의 교차 측정에는 내부 자료가 필요합니다. [문장별 확인 목록](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/claims.json)에서 설명과 근거의 연결을 확인할 수 있습니다. [검증 위키](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/Wiki/index.html)와 [공개 규칙](https://github.com/aedws/codex_evolutionary_harness/blob/e9f60d5380333f3e247d9d0995d89f9d77af63a9/AGENTS.md)을 참고하세요.

<details>
<summary><strong>Lean과 실제 실행이 확인한 범위</strong></summary>

<!-- lean:edition -->
이 문서는 로컬 CLI 3.5 기준입니다.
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
