# 노드맵 계약 재현

[사용 안내](../../../../README.md) · [위키](../../../../Wiki/index.html) · [노드맵](../../../../Wiki/objects.html#node-map) · [판정 기록](validation.json)

저장소 루트에서 Python 3.12와 Lean 4.22.0을 준비한다. 먼저 `py -3.12 -B ops/flow.py check`로 보존한 실행과 현재 파일을 대조한다. `py -3.12 -B ops/flow.py proof`는 검증한 문장과 기호표를, 뒤에 `source`를 붙인 명령은 Lean 입력을 출력한다. [이번 Lean 입력](Readme.lean)과 [기호표](proof.json)에서 expectedMap, observedMap, AllCovered를 확인할 수 있다.

| 시험 | 재현 조건과 결과 파일 |
|---|---|
| 설치와 인도 | README의 수문 예제를 새 폴더에서 실행한다. [example.json](example.json)은 새 설치와 설치용 ZIP을 따로 검사한 결과다. |
| 회귀 검사 | `py -3.12 -B Work/suite.py`로 전체를 실행한다. [portable.json](portable.json)은 하네스 ZIP을 새 폴더에 풀어 검사한 결과다. |
| 브라우저 | Node.js와 Playwright에서 [browser.cjs](browser.cjs)를 실행한다. [데스크톱](map-1440.png)과 [모바일](map-390.png)은 지도 영역만 캡처했다. [여덟 조건의 탐색 결과](browser.json)를 확인한다. |
| 규모 | [scale.py](scale.py)는 별도 프로젝트에서 105개 객체와 105개 문서를 생성하고 실제 실행과 재검증을 거친다. [scale.cjs](scale.cjs)는 마지막 객체에서 모듈로 돌아갈 수 있는지 확인한다. [실행 기록](scale.json)과 [탐색 결과](large-browser.json)를 구분한다. |

아래 재현 명령은 증거 파일을 시험 디렉터리에 기록한다. 기존 증거를 보존하려면 별도 복사본에서 실행한다. Playwright가 사용하는 Chromium이 설치돼 있어야 한다. 설치한 Chrome을 쓰려면 CHROME 환경 변수에 실행 파일 경로를 지정한다.

```powershell
$d = "docs/harness/evidence/EXE-20261212-NODES-001"
node "$d/browser.cjs"
py -3.12 -B "$d/scale.py" ../MapTrial
node "$d/scale.cjs" ../MapTrial
```

MapTrial은 아직 존재하지 않는 경로를 사용한다. 새로 실행하면 시각과 사건 지문이 달라진다. 브라우저 시험은 경로와 동작, 화면 폭을 확인한다. 설명의 자연스러움과 사용자 이해도는 별도로 검토한다. [서명 시험](signatures.json)은 임시 키로 진행한 로컬 복원 시험이다.
