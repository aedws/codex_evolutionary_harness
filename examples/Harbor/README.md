# 별빛 도선 · Harbor

같은 프로젝트에서 두 판을 이어 검증하는 오프라인 콘솔 퍼즐이다. Python 3.12 표준 라이브러리로 실행한다. 위키 증명은 설치한 하네스의 Lean 4 도구를 사용한다.

## 시작

하네스 루트에서 새 경로를 지정한다. 아래 명령의 `../harbor-local`은 예시다.

```powershell
py -3.12 -B -X utf8 scripts/seed.py init --target ../harbor-local
py -3.12 -B -X utf8 ../harbor-local/.delivery/delivery.py prepare
py -3.12 -B -X utf8 examples/Harbor/project.py ../harbor-local 1
```

별빛 도선 전용의 새 프로젝트에서만 사용한다. 준비기는 제품, 검사 입력, 위키와 프로젝트 기준을 만든다. 첫 판은 `.ops/start.py`로 받은 프로필과 필수 작업 목록을 유지한다. `Proof/Harbor.json`은 준비기가 작성한 경로의 지문이다. 제품 수락과 판정은 위임받지 않는다. 현지에서 작성 파일을 변경했다면 덮어쓰지 않고 중단한다.

## 플레이와 검사

프로젝트 루트에서 `py -3.12 -B -X utf8 Build/harbor.py`를 실행한다. 배는 입력 방향으로 벽에 막힐 때까지 미끄러진다. 남은 부표를 모두 지나 항구에 닿는다. W·A·S·D는 이동, R은 재시작, N은 다음 항구, Q는 종료다. 두 번째 판의 Z는 되돌리기, ?는 길 안내다. `Tools/check.py`는 같은 게임 프로세스에 표준 입력을 전달하고 일반 화면과 JSON 상태를 대조한다.

## 2.0에서 두 판 검증

아래의 단계명은 프로젝트 루트에서 `py -3.12 -B -X utf8 .ops/flow.py` 뒤에 붙인다. 배정과 검토는 `.ops/agent.py`, 압축과 대조는 `.delivery/delivery.py`로 한다. 세부 명령은 설치본의 `.ops/README.md`에서 확인한다.

1. 첫 판의 `inventory`로 설치를 대조하고 `outline`과 `draft`로 문장과 근거를 확인한다. `Work/project.json`의 `required_jobs`에 기본 검토 ID인 `READ-1`이 있는지 본 뒤 `bootstrap`을 실행한다. 빈 시험 폴더에서 재현할 때만 첫 설정에 `bootstrap exercise`를 쓴다. 연습 기록은 남으며 실제 오너 선택과 사람의 수락은 미확인이다.
2. 메인이 구현에 참여하지 않은 독자에게 `READ-1`을 질의로 배정한다. 독자는 수신 후 게임과 위키를 대조하고 `Work/review.json`과 `Wiki/index.html`을 포함해 회신한다. 메인이 검토하기 전에는 `ready`가 차단되어야 한다. 첫 검토 뒤 입력을 고쳤다면 사용하지 않은 ID인 `READ-1B` 등으로 바꾼 뒤 `bootstrap`부터 다시 진행한다.
3. 메인이 회신과 지문을 확인해 검토를 마치고 `plan`의 검사기와 기준을 읽는다. `seal 검토한지문`, `run`, `check`, `proof`, `ready`를 순서대로 실행한다. 모두 통과하면 `package Harbor-R1.zip`과 `check Harbor-R1.zip`으로 첫 판을 대조한다.
4. 아래의 다음 판 적용 명령으로 같은 프로젝트를 갱신한다. 두 번째 판에서만 `offline-project-v2`의 필수 검토 ID `READ-1` 또는 `READ-1B`가 `READ-2`로 바뀐다. 나머지 필수 작업은 유지한다. 이전 근거가 거절되는지 확인한 뒤 첫 단계부터 다시 진행한다. 기존 설정에서 `bootstrap`을 실행하고 새 입력을 `READ-2`로 독립 검토한다. 최종 대조 파일은 `Harbor-R2.zip`이다.

## 1.3 기준선

아래 명령은 1.3 기준선의 예시다. 먼저 `outline`과 `draft`로 위키를 읽고 별도 독자 검토 후 `plan`의 정책, 종속 파일 및 문구를 검토한다. 필요한 작업 인계가 끝나야 확정 판정을 받을 수 있다.

```powershell
py -3.12 -B -X utf8 .ops/flow.py outline
py -3.12 -B -X utf8 .ops/flow.py draft
py -3.12 -B -X utf8 .ops/flow.py plan
py -3.12 -B -X utf8 .ops/flow.py seal 검토한지문
py -3.12 -B -X utf8 .ops/flow.py run
py -3.12 -B -X utf8 .ops/flow.py check
py -3.12 -B -X utf8 .ops/flow.py proof
py -3.12 -B -X utf8 .ops/flow.py ask 연료
py -3.12 -B -X utf8 .delivery/delivery.py package Harbor-R1.zip
py -3.12 -B -X utf8 .delivery/delivery.py check Harbor-R1.zip
```

## 같은 프로젝트에 다음 판 적용

첫 판의 검증과 압축 대조가 끝나면 하네스 루트로 돌아가 `py -3.12 -B -X utf8 examples/Harbor/project.py ../harbor-local 2`를 실행한다. 항로와 기능, 검사 데이터, 관측 파일과 위키 선언이 바뀐다. 원장과 기존 판정 문서는 보존된다. 다시 검사하기 전에는 기존 `status`, `check`, `proof`, 이전 ZIP 대조가 거절되는지 확인한다. 새 기준을 검토한 뒤 같은 검증 절차를 반복하고 `Harbor-R2.zip`으로 묶는다.

`baseline.json`은 1.3 독립 설치본의 실제 로컬 실행 결과다. 여기에 기록된 `project.py`와 `README.md` 지문은 입항 조건 설명 정정과 2.0 검토 ID 처리 추가 이전의 자료다. 명령 시간은 한 번씩 측정한 관측값이며 버전별 성능 우열이나 모델별 성공률을 뜻하지 않는다. 사람의 사용성 평가, 접근 제어, 외부 공개와 승격은 이 예제의 범위 밖이다.
