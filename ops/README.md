# GPT 메인과 담당 에이전트의 작업 방법

설치 프로젝트에서는 .ops, 하네스에서는 ops 명령을 해당 루트에서 실행한다. python -B .ops/context.py query로 공통 원칙과 질문 절차를 펼친다. 여러 작업명을 함께 지정할 수 있다. 원본 씨앗과 접근 권한을 보존한다. 로컬 위키가 권한별 서버를 제공하지 않으므로 동봉한 근거까지 읽어도 되는 자료만 넣는다.

## 공통 판단

View to OOP, Set up to DOP. 사람은 목적과 관계로 노드를 탐색한다. 판단은 실제 원본, 사건, 검사와 근거에서 다시 계산한다. 입력·결과·조건·부작용·예외·복구·미확인을 적는다. MUST, MAY, MUST NOT을 나누고 UNKNOWN은 지식 상태로 남긴다.

명령을 받으면 사용자와 대상·범위·동작·판이 일치하는 유효한 직접 답변과 권한부터 대조한다. 같은 질문을 반복하지 않는다. 답이 엇갈리거나 범위·권한이 바뀌면 달라진 부분만 확인한다. 새 외부 작업에 이전 결정을 전용하지 않는다. 실제 수락이 필요한 경우 해당 판의 직접 응답만 쓴다. context.py는 확인 필요성을 안내하며 실행 권한을 발급하지 않는다.

메인은 독립 범위를 정하고 구현·평가·읽기 검토를 분리한다. GPT 담당자만 사용한다. 다른 담당자와 겹치는 쓰기, 동일 주문의 이중 실행과 구현자의 독립 검토를 금지한다. 원장에서 배정·수신·회신·검토를 확인하고 실제 호출과 모의 시험을 구분한다. 위반이나 근거 부족은 거절 사유다.

## 2.0 설치 프로젝트의 초기 설정과 독립 검토

이 절차는 설치한 프로젝트에서 적용한다. 배포판 저장소 자체는 ops/flow.py와 전체 시험을 쓴다. 원본 0.7.0의 39개 파일과 계약 6을 유지하고 로컬 읽기 전용 프로필 하나를 지원한다. 프로젝트에 순서가 있는 세 가지 입력이 필요하다.

1. **접근 결정**　먼저 이전 오너 결정을 대조하고 역할, 문서 범위, 읽기·수정·승인·실행 권한 중 미확인 부분만 묻는다. 이 프로필은 단일 local 역할이 모든 동봉 문서를 읽는 경우에만 사용한다. 서버를 열지 않는다. 실제 결정 근거를 Work/owner.json에 `{"project":"프로젝트ID","mode":"loopback_read_only","role":"local","reference":"실제 결정 근거"}` 형식으로 남긴다. Work/access.json에는 `{"mode":"loopback_read_only","role":"local","source":"owner:Work/owner.json"}`을 적는다. 프로젝트 ID는 Work/project.json과 맞추고 근거를 임의로 만들지 않는다. 파일은 결정의 기록이며 사람의 신원을 증명하지 않는다.
2. **원본 초기 설정**　프로젝트 초안을 준비하고 outline, draft를 거친다. `python -B .ops/flow.py bootstrap`은 검토한 설치본에서 원본의 정책과 작업을 초기화하고 역할 위키와 노드맵이 같은 객체·관계를 사용하도록 한다. Work/bootstrap에 문서 원본을 만들고 docs/wiki/roles/local에 열람본을 둔다. 원본 실행 원장과 .local/bootstrap-binding.json을 다시 대조한다. 빈 시험 폴더의 재현 예제에서만 첫 실행에 `bootstrap exercise`를 사용한다. 이 경우 열람 설정과 최종 결과에 exercise가 남고 실제 오너 선택과 수락은 미확인이다. 실운영 폴더와 원장을 공유하지 않는다.
3. **독립 읽기**　Work/project.json의 required_jobs에 새 질의 ID를 먼저 넣는다. 기본은 READ-1이다. bootstrap이 만든 Work/review.json에는 설치, 설정과 실제 입력 지문이 있다. 메인이 `python -B .ops/agent.py assign READ-1 --mode query --worker reader --role 독립검토 --request "제품·검사·설명 대조" --criteria "현재 입력과 한계 확인"`으로 배정한다. 구현에 참여하지 않은 독자가 원본과 실행 근거를 읽고 receive, return에서 `--files Work/review.json Wiki/index.html` 두 파일을 포함한다. 메인은 결과와 지문을 검토하고 review한다. 질의 ID나 입력이 바뀌면 사용하지 않은 ID로 바꾼 뒤 bootstrap부터 다시 검증한다. 기존 검토를 덮어쓰지 않는다. 원장은 담당자 문자열과 파일 지문을 확인한다. 실제 사람의 신원 인증이나 별도 모델 호출을 보장하지 않는다.

`python -B .ops/flow.py inventory`는 설치 계층과 지침을 재계산한다. 신뢰하는 배포본의 installation.json과 비교한다. `python -B .ops/flow.py ready`는 실패한 첫 단계와 남은 판정을 보여 준다. 초기 설정·검토·실행·위키가 모두 유효할 때만 로컬 인도를 허용한다. 실제 ZIP 대조와 사람 수락은 별도다. 서버, 다중 역할 또는 기존 코어 정책과 충돌하는 설치는 자동으로 전환하지 않는다.

## 위키 작성과 Lean 검증

같은 조건은 하나의 이름으로 기록한다. Work/project.json의 logic에 관측·전제·수치·예외·결론과 수락 경계를 등록한다. Wiki/index.html의 data-claim 문구와 순서를 맞추고 결론 앞에 근거를 놓는다. 독립 독자가 질문에서 결론까지 읽고 대상·단위·생략·중복·모순을 검토한다. 증거 없는 주장은 미확인으로 두고 충돌하는 설명은 대상 판을 명시하거나 통합한다.

작성 중 outline과 draft를 실행한다. 초안은 인도 근거가 아니다. 검토 뒤 plan, seal, run, check, proof 순서로 진행한다. Lean 4 부재, 증명 실패, 문장 불일치, 오래된 근거는 인도와 게시를 막는다. 별도 공리, sorry, 대역이나 수동 통과로 바꾸지 않는다. 유한 명제의 증명과 독립 독해를 구분한다. 원장과 생성된 Wiki/objects.html은 직접 고치지 않는다.

### 실행 환경과 선언 방법

Windows x64에서는 처음에 `python -B .ops/install_lean.py`로 [Lean 4.22.0](https://github.com/leanprover/lean4/releases/tag/v4.22.0)을 설치한다. 하네스 폴더에서 실행할 때는 경로의 .ops를 ops로 바꾼다. 오프라인 설치 시 `--archive lean-4.22.0-windows.zip`을 붙인다. 도구는 공식 압축 파일의 SHA-256을 확인하고 사용자 폴더의 .toolchains에 설치한다. 준비된 lean.exe가 있으면 HARNESS_LEAN에 해당 경로를 지정한다. [Lean 증명 검증 안내](https://lean-lang.org/doc/reference/latest/ValidatingProofs/)도 참고할 수 있다.

새 프로젝트는 start.py가 기본 전제를 만든다. Wiki/index.html의 두 기본 판정 문장을 유지한다. 수치 문장을 추가할 때는 아래 예처럼 각 배열에 원소를 추가한다. 각 test는 실제 프로젝트의 검사 ID여야 한다. 해당 검사가 검사한 Wiki JSON을 evidence에 포함한다. 아래 예시의 값은 설명용이다.

```json
{
  "sources": [
    {"id":"west","test":"TEST","file":"Wiki/results.json","path":["west","$length"],"label":"서쪽에서 {value}건을 확인했습니다."},
    {"id":"east","test":"TEST","file":"Wiki/results.json","path":["east","$length"],"label":"동쪽에서 {value}건을 확인했습니다."}
  ],
  "sums":[{"id":"total","terms":["west","east"],"label":"두 지역의 합계는 {value}건입니다."}],
  "steps":[
    {"id":"w","subject":"west","value":2,"after":["test/TEST"],"inline":true},
    {"id":"e","subject":"east","value":3,"after":["test/TEST"],"inline":true},
    {"id":"t","subject":"total","value":5,"after":["w","e"],"inline":true}
  ]
}
```

```html
<p data-claim="w">서쪽에서 2건을 확인했습니다.</p>
<p data-claim="e">동쪽에서 3건을 확인했습니다.</p>
<p data-claim="t">두 지역의 합계는 5건입니다.</p>
```

- id는 문장 식별자, subject는 동일 조건에서 하나의 값만 갖는 사실이다. inline이 true인 문장은 HTML과 같은 순서여야 한다. after에는 앞서 나온 전제의 식별자를 쓴다. 결론을 화면에 표시할 때 필요한 전제를 숨길 수 없다.
- path는 객체 키와 배열 인덱스의 경로다. 배열의 길이는 $length로 지정한다. 값은 음수가 아닌 정수 또는 제한된 식별자다. 합계의 각 항은 중복되지 않는 수치 출처여야 한다. 같은 사건의 중복 집계나 출처 자체의 정확성은 별도 검사가 필요하다.
- draft는 현재 입력으로 조건부 증명만 실행한다. 인도용 run은 실제 성공한 검사와 파일 지문을 대조하고 Lean으로 다시 증명한다. proof source는 재실행 가능한 Lean 코드를 출력한다. 네 정리의 공리 의존성 결과, 기호표, 입력과 증명 지문은 위키와 영수증에서 대조한다. 지문이 바뀐 자유 서술은 다시 읽고 검토한 뒤 seal한다.

## 명령과 질문 처리

변경할 파일을 정한 뒤 서로 독립된 주문은 병렬로 배정한다. 질문은 읽기 전용이다. 아래 명령은 설치한 프로젝트의 예시다.

1. `python -B .ops/agent.py assign TASK-A --worker logic --role "규칙 개발" --mode change --scope src/game.py tests/check.py --request "규칙 수정" --criteria "실제 실패와 복구를 재현"`으로 배정한다. 질의는 --mode query와 함께 --scope를 생략한다.
2. 메인이 Codex의 서브 에이전트 도구를 사용해 주문을 전달한다. 담당자는 `python -B .ops/agent.py receive TASK-A --worker logic --revision 배정해시`로 수신하고 `show TASK-A`로 범위를 읽는다. 질의는 인계 기록 외 쓰기를 하지 않는다.
3. `python -B .ops/agent.py return TASK-A --worker logic --revision 수신해시 --notes "확인한 내용과 미확인 범위" --files src/game.py tests/check.py`로 실제 근거 파일을 보낸다.
4. 메인은 결과를 직접 확인하고 `python -B .ops/agent.py review TASK-A --revision 회신해시 --notes "검토 근거"`를 실행한다. 잘못된 결과는 reject로 남긴다. 실행 중단은 cancel을 사용한다. 새 시도는 새 ID로 등록한다. 필요한 인계 ID를 Work/project.json의 required_jobs에 넣어 근거 변경을 검사한다.
5. CLI에서 별도 GPT 호출을 명시적으로 선택할 때만 수신 전에 `python -B .ops/agent.py launch TASK-A --revision 배정해시 --model 설치한GPT모델`을 쓴다. Codex 로그인과 사용량이 필요할 수 있다. 같은 주문에 두 전송 방법을 함께 실행하지 않는다. 네이티브 전달은 호스트가 제공하는 도구를 사용한다. 이 저장소에서 CLI 모델 호출은 대역으로만 검사했다.

로컬 원장은 서명과 사용자 인증을 제공하지 않는다. 제출 경로를 검사하고 충돌을 거부하지만 OS의 파일 접근 권한을 대신하지 않는다. 범위 밖 변경을 막으려면 별도 쓰기 제한이 필요하다. 작업 회신과 메인 검토는 제품 수락과 구별한다.

## 객체와 실행

1. `python -B .delivery/delivery.py prepare`를 실행한다. Wiki/index.html에 사용법과 근거, 한계, common.css 및 objects.html#node-map 연결을 넣는다. 제품은 Build에 둔다.
2. `python -B .ops/start.py PROJECT 이름 "사용 목적" Tools/check.py 실제성공문구 Proof/play.json`으로 초안을 만든다. 실제 검사기와 근거가 먼저 있어야 한다. Work/project.json에 여섯 객체 유형의 목적·담당·기준·관계·출처와 주제, 역할을 적는다. inputs에는 코드·데이터·의존성·원본을, policy_files에는 검사기의 의존 파일을 넣는다. 각 검사에 필수 근거, 제한 시간과 출력 문구를 지정한다. 상태를 직접 입력하지 않는다.
3. `python -B .ops/flow.py outline`으로 문장과 전제를 펼치고 `python -B .ops/flow.py draft`로 초안을 검사한다. 위의 bootstrap과 독립 검토 후 `python -B .ops/flow.py plan`이 표시한 검사기와 기준을 직접 검토한다. `python -B .ops/flow.py seal 검토한지문`으로 고정한다. 신뢰할 수 없는 검사기에 seal을 사용하지 않는다. 검사기는 현재 계정 권한으로 실행된다.
4. `python -B .ops/flow.py run`으로 실행하고 `check`로 원본·검사·위키·증거를 대조한다. `status`는 현재 판정, `view MOD`는 모듈의 근거, `ask "질문"`은 이름·별칭·설명에 따른 관련 항목을 보여 준다. 핵심 질문은 필요에 따라 담당자에게 의뢰한다. 생성한 객체 문서를 직접 고치지 않는다.
5. check, proof로 실행 근거와 증명을 다시 대조하고 ready로 인도 자격을 확인한다.
6. `python -B .delivery/delivery.py package Result.zip`과 `python -B .delivery/delivery.py check Result.zip`으로 동봉하고 대조한다. 최신 근거가 깨지면 먼저 원인과 파일 변경을 확인한다. 실행 중단 시 아래 복구 절차를 사용한다.

제품·위키·도구를 수정하면 기존 증거는 현재 판정으로 쓸 수 없다. 권한 정책 변경과 전역 승격은 별도 절차다.

기능 계약은 노드마다 features의 inputs, outputs, conditions, effects, exceptions, recovery, unknown을 작성한다. 시작 시 만든 기본 문안을 실제 기능과 대조한다. 구판은 보존하고 새 설치에 제품과 설명만 옮긴다. .ops/start.py --features로 먼저 초안을 읽는다. 명시적 --write-features로 누락을 보완하고 수동 편집 뒤 --reindex로 검토 대상 색인을 갱신한다. 검토와 실제 실행은 별도다.

## 중단과 위키 복구

- `python -B .ops/flow.py head`에서 최근 사건의 kind와 hash를 읽는다. 프로세스가 잠금을 보유하는 동안 복구는 중단된다. .lck 파일은 남을 수 있다. 존재 여부로 프로세스의 생사를 결정하거나 직접 지우지 않는다.
- started만 남고 실제 작업과 그 하위 프로세스가 모두 종료된 경우 `python -B .ops/flow.py recover 시작지문`을 실행한다. 실패가 기록된다. 새 run에서 검사를 다시 실행해야 한다.
- 최신 통과 버전에서 생성한 Wiki/objects.html 또는 Work/projection.json만 손상됐으면 `python -B .ops/flow.py repair 종료지문`으로 다시 만든다. 손상본은 Work/recovery에 남고 원래 입력이나 근거가 달라졌으면 복원하지 않는다. run과 check는 최신 입력을 검사한다. 원장이 손상됐다면 보존한 버전에서 새 폴더로 복원한다.
- 원본 설명은 Work/project.json과 Wiki/index.html에 있다. guides는 객체 ID를 index.html의 앵커에 연결한다. 관련 근거를 다시 제출하고 검토한 후 required_jobs를 갱신한다. 과거 사건은 그대로 남긴다. policy와 검사기 수정은 plan과 seal로 재검토한다.

## 로컬 배포 증명

Python 3.12와 OpenSSH의 ssh-keygen을 사용한다. 먼저 flow.py check와 ZIP 재대조를 통과한 뒤 독립적으로 보관하는 공개키 목록과 빌드·검토 담당의 개인키로 오프라인에서 증명한다. 서명 도구는 조직의 신원을 등록하거나 사용자 수락을 만들지 않는다. 공개키 목록 JSON에는 builder와 reviewer에 서로 다른 ssh-ed25519 공개키 문자열을 넣는다. 각 값은 알고리즘 이름, 공백, base64 본문으로 구성한다. 공개키 목록의 SHA-256은 배포 경로 밖에서 확인한다.

```powershell
python -B .ops/attest.py prepare Result.zip Work/projection.json Proof-R1 R1
python -B .ops/attest.py sign Proof-R1 builder 빌드담당키경로
python -B .ops/attest.py sign Proof-R1 reviewer 검토담당키경로
python -B .ops/attest.py verify Result.zip Proof-R1 public.json 신뢰지문 프로젝트ID R1
python -B .ops/attest.py restore Result.zip Proof-R1 public.json 신뢰지문 프로젝트ID R1 복원할새폴더
```

서명 전 두 담당자는 ZIP과 대상 시점, 프로젝트 ID, 원장 지문을 직접 확인한다. 개인키는 대상 폴더와 ZIP에 넣지 않는다. 과거 서명본이라도 지정한 버전이 다르면 검증을 통과할 수 없다. 예상 버전과 외부 공개키 지문은 호출자가 관리한다. 복원은 배포된 파일을 꺼내는 과정이다. 개발 원장과 원본 프로젝트를 복원하려면 별도로 보존한 개발 자료가 필요하다.

## 모든 프로젝트의 View to OOP 계약

새 프로젝트에는 `Work/project.json`의 `"node_view": "object-map-v1"`과 `Wiki/index.html`의 표시 링크 `<a href="objects.html#node-map">프로젝트 노드맵</a>`이 필수다. 설치된 원본 씨앗을 직접 편집하지 않는다. 메인은 다음 기준을 초안, 실행, 인도 때 확인한다.

1. 프로젝트 → 여섯 가지 객체 유형 → 개별 객체 → 연결과 근거를 따라갈 수 있어야 한다. 모든 객체에 고유 ID와 상세·검사 근거·안내 링크를 둔다. `node-`로 시작하는 ID는 지도용으로 비워 둔다. 직접 쓴 HTML·Markdown도 문서 목록에서 찾을 수 있어야 한다.
2. 방향을 제외하면 모든 객체가 하나의 관계망으로 연결돼야 한다. 같은 출발·관계·도착을 중복 등록하지 않는다. 관계를 양쪽에서 원래 방향 및 근거 출처와 함께 표시한다. 생성기는 각 항목의 경로를 원본과 대조하고 Lean의 AllCovered에서 두 목록의 일치를 확인한다.
3. 생성물은 `Wiki/objects.html`과 `Work/projection.json`이다. 링크 기반 탐색을 유지한다. 검색·방향키 이동에는 지문이 고정된 생성기 내장 코드 하나만 허용한다. 지도의 핵심 동작을 바꿀 때는 데스크톱·모바일에서 스크립트를 켜고 끄며 실제 링크, 검색, 뒤로 가기와 화면 너비를 확인한다. 지문만 다시 계산해 수동 편집을 통과시킬 수 없다.
4. 이전 프로젝트는 별도 폴더에 재설치해 원본과 검사기를 옮기고 새로 검증한다. 과거 기록을 덮어쓰거나 옛 판정을 이어 쓰지 않는다.

## 공개와 인도

Codex Evolutionary Harness의 이름은 유지한다. 다른 개인 프로젝트는 공개 자료에서 ‘개인 개발 프로젝트’로 표기한다. 원본과 내부 검토 자료, 사용자의 경로와 권한은 내부에 보존한다. 공개본은 별도 빈 폴더에 허용한 파일만 복사해 만든다. 본문·위키·명령 기록·대체 텍스트·캡처·그림·GIF의 모든 장면·경로·파일명·링크·메타데이터·압축 내부까지 확인한다. 원래 이름이나 개인 식별자가 발견되면 공개를 중단하고 사본을 새로 만든다. 인도본에 다른 작업 공간의 접근 결정과 실행 원장을 복사하지 않는다.

노드에서 필수 행동 MUST, 선택 MAY, 금지 MUST NOT을 나눈다. UNKNOWN은 지식 상태다. 표시 상태가 같아도 이력이 다르면 결과가 다를 수 있다. 기존 계약으로 표현할 수 없는 요구는 확인된 노드에 연결한 제안으로 남긴다. 사본에서 반례와 조건을 관측하고 설명·근거·검사를 개정한 후 독립 검토와 새로운 실행을 거친다. 프로젝트 규칙을 변경해 하네스의 검토, 권한, 증거 무결성이나 원본 보존 조건을 완화할 수 없다.

조회·설계·격리 시험은 인도나 승격과 별도다. 새 요구를 기존 노드에 연결해 추가할 수 있다. 구현 변경이나 프로젝트 규칙 개정으로 기존 권한과 근거 검사를 완화하지 않는다.

승격에는 검출력 유지, 정상 작업과 복구 보존, 동일 과제의 수고 감소, 실제 사용자가 확인한 이해 비용 감소, 구현을 읽지 않은 독자의 예측 대조, 등록되지 않은 요구의 격리 조합 시험이 모두 필요하다. 검증 비용·숨은 의존성·지표 왜곡·표현 한계를 각각 대조한다. 선별은 미리보기다. 전체 회귀와 독립 검증을 마친 판에서만 한 번 확인한다. 무응답은 보류하며 사용은 계속할 수 있다. 프로젝트 적용은 별도 결정이다.

## 4.0 질문과 복귀
신뢰하는 호스트가 현재 대화에서 확인한 직접 답만 사용한다. 질문 직전 context.py --dispatch에 request, history, trusted를 표준입력 JSON으로 전달한다. known이면 허용과 거절을 그대로 읽고 재질문하지 않는다. prompt가 있을 때만 해당 범위를 묻는다. gate는 별도 수락 절차에 맡긴다. 이 출력으로 실행하지 않는다. 만료·철회는 active=false, 외부 작업은 매번 새 occasion을 쓴다. 로컬 파일에서 권한을 가져오지 않는다. 호스트가 이 절차를 호출하지 않으면 자동 차단은 없다.
