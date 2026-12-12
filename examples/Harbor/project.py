"""Prepare a two-edition local Harbor example in an initialized microproject.

Run 'project.py TARGET 1' on a fresh, trusted seed installation. After validation
and delivery, run 'project.py TARGET 2' in the same project. Neither step seals
a policy, writes a review or marks a result as accepted.
"""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PROJECT = "HARBOR"
TITLE = "별빛 도선"
INTENT = "방파제 사이를 미끄러지며 부표에 불을 켜고 남은 연료로 입항하세요."
CONTROLS = (
    ("REQ", "모든 부표에 불을 켜고 입항하기", INTENT, "입항", "play"),
    ("TASK", "항로 변경과 재검증", "항로를 바꾸면 이전 기록을 보존하고 새 입력에서 이동을 재현합니다.", "재검사", "verify"),
    ("DEC", "게임 판정과 사람의 수락", "플레이 기록과 난이도 체감은 따로 검토합니다.", "한계", "proof"),
    ("MOD", "항로와 연료", "부표가 남아 있으면 H에 닿아도 입항하지 않습니다. 마지막 연료로 입항해도 성공합니다.", "연료", "rules"),
    ("TEST", "직접 입력 재생", "게임을 별도 프로세스로 실행해 모든 항구와 연료 소진, 재시작을 대조합니다.", "검사", "verify"),
    ("REL", "오프라인 묶음", "압축 파일을 대조한 뒤 Build의 게임과 Wiki의 근거를 함께 엽니다.", "압축", "proof"),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def pack(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe(root, name):
    path = root / name
    require(path.resolve().is_relative_to(root), "Outside the project")
    for part in (path, *path.parents):
        if part == root:
            break
        require(not part.is_symlink() and not (part.exists() and getattr(part.stat(), "st_file_attributes", 0) & 1024),
                "Linked paths are not supported")
    return path


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(data)
        temp = Path(out.name)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def cli(root, *args):
    return subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=root, check=True,
                          stdout=subprocess.PIPE, timeout=45).stdout


def materials(edition):
    ports = load(HERE / "charts.json")[:3 if edition == 1 else 5]
    cases = []
    for port in ports:
        chart = port["map"]
        dock = "".join(chart).index("H")
        cases.append(dict(keys=port.pop("solution"), fuel=port["fuel"], lights="".join(chart).count("*"),
                          dock=list(divmod(dock, len(chart[0])))))
    files = {
        "Build/harbor.py": (HERE / "harbor.py").read_bytes(),
        "Build/routes.json": pack(dict(edition=edition, ports=ports)),
        "Tools/check.py": (HERE / "check.py").read_bytes(),
        "Tools/cases.json": pack(dict(edition=edition, routes=cases)),
    }
    if edition == 2:
        files["Build/rescue.py"] = (HERE / "rescue.py").read_bytes()
    return files


def specialize(spec, data):
    edition = data["edition"]
    if edition == 2 and spec.get("profile") == "offline-project-v2":
        jobs = spec.get("required_jobs", [])
        if any(job in ("READ-1", "READ-1B") for job in jobs):
            revised = []
            for job in jobs:
                if job in ("READ-1", "READ-1B", "READ-2"):
                    if "READ-2" in revised:
                        continue
                    job = "READ-2"
                revised.append(job)
            spec["required_jobs"] = revised
    spec["headline"] = TITLE + (" · 첫 출항" if edition == 1 else " · 구조 항법")
    spec["boundary"] = "오프라인 게임과 현재 검사 입력의 실행 결과만 다룹니다."
    spec["inputs"] = list(dict.fromkeys(spec["inputs"] + ["Tools", ".harness-seed.json"]))
    spec["policy_files"] = list(dict.fromkeys(spec["policy_files"] + ["Tools/cases.json"]))
    index = {o["id"]: o for o in spec["objects"]}
    guides = spec.setdefault("guides", {})
    for key, name, purpose, alias, anchor in CONTROLS:
        obj = index[key]
        obj.update(title=name, purpose=purpose, aliases=[alias, name])
        guides[key] = "#" + anchor
    index["MOD"]["source"] = "Build/harbor.py · Build/routes.json"
    if edition == 2:
        index["MOD"]["aliases"] += ["되돌리기", "힌트"]
        index["MOD"]["source"] += " · Build/rescue.py"
        index["MOD"]["purpose"] += " 입항 전에는 직전 이동을 취소해 연료와 부표를 되돌릴 수 있습니다."
    index["TEST"]["criteria"] = "각 항로를 게임에 입력하고 도착 지점, 남은 연료와 관측 파일을 대조합니다."
    observations = [
        ("edition", ["edition"], edition, "이 위키와 실행 기록은 게임 {value}판에 해당합니다."),
        ("arrivals", ["arrivals", "$length"], len(data["arrivals"]), "입항에 성공한 항로는 {value}곳입니다."),
        ("stranded", ["failed_voyages"], data["failed_voyages"], "별도 항해에서 연료가 소진된 횟수는 {value}회입니다."),
    ]
    if edition == 2:
        observations += [
            ("undo", ["undo_replays", "$length"], len(data["undo_replays"]), "되돌리기를 검증한 상황은 {value}가지입니다."),
            ("hint", ["preview_moves"], data["preview_moves"], "첫 항구 출발점에서 안내한 최소 이동 횟수는 {value}회입니다."),
        ]
    sources, steps, claims = [], [], []
    for subject, path, value, label in observations:
        sources.append(dict(id=subject, file="Wiki/results.json", path=path, test="TEST", label=label))
        name = "obs-" + subject
        steps.append(dict(id=name, subject=subject, value=value, after=["test/TEST"], inline=True))
        claims.append(f'<p data-claim="{name}">{html.escape(label.format(value=value))}</p>')
    total = len(data["arrivals"]) + data["failed_voyages"]
    summary = "위 두 항목에서 성공 또는 연료 소진으로 끝난 항해는 합계 {value}회입니다."
    sums = [dict(id="trials", terms=["arrivals", "stranded"], label=summary)]
    steps.insert(3, dict(id="combined", subject="trials", value=total,
                         after=["obs-arrivals", "obs-stranded"], inline=True))
    claims.insert(3, f'<p data-claim="combined">{summary.format(value=total)}</p>')
    logic = spec["logic"]
    owned = {"obs-" + name for name in ("edition", "arrivals", "stranded", "undo", "hint")} | {"combined"}
    original = [s for s in logic["steps"] if s["id"] not in owned]
    require(all(s["id"] in {src["id"] for src in sources} for s in logic["sources"]), "Unexpected project sources")
    require(all(s["id"] == "trials" for s in logic["sums"]), "Unexpected project sums")
    logic.update(sources=sources, sums=sums, steps=steps + original)
    return claims


def wiki(template, claims, edition):
    # Preserve the starter's node map link, stylesheet, disclosure and default claims.
    require(template.count("REPLACE_BEFORE_DELIVERY") == 1 and "objects.html#node-map" in template,
            "Expected a prepared offline wiki")
    extra = ""
    if edition == 2:
        extra = """<p>구조 항법이 추가됐습니다. 항해 중 <b>?</b>를 입력하면 현재 연료로 가능한 최단 경로의 첫 방향을 알려 줍니다.
        안내를 받아도 이동하거나 연료를 쓰지 않습니다. <b>Z</b>는 연료가 소진된 뒤에도 배 위치와 부표, 연료를 직전 이동 전으로 되돌립니다.
        입항한 뒤에는 취소할 수 없습니다.</p>"""
    more = ""
    if edition == 2:
        more = """<p>구조 항법은 연료 소진 직후와 부표를 막 지난 뒤의 상태 복원으로 검사했습니다.
        아래 안내 횟수는 첫 항구에서 확인한 값입니다. 이 보조 기능 검사는 위 항해 합계에 넣지 않았습니다.</p>""" + "".join(claims[4:])
    content = f"""
<div id="play"><small>HARBOR · 항로 안내</small><h2>{INTENT}</h2>
{claims[0]}
<p>압축을 모두 풀고 루트 폴더에서 <code>python -B -X utf8 Build/harbor.py</code>를 실행하세요.
명령을 입력하고 Enter를 누릅니다. <b>@</b>는 배, <b>*</b>는 부표, <b>#</b>는 방파제, <b>H</b>는 항구입니다.</p>
<h2 id="rules">연료를 아끼는 법</h2>
<p>W는 위, S는 아래, A는 왼쪽, D는 오른쪽입니다. 배는 방파제나 지도의 끝까지 미끄러집니다.
이동할 때만 연료가 한 칸 줄어듭니다. 모든 부표를 지나 H에 닿으면 즉시 입항합니다. 마지막 연료로 도착해도 성공합니다.</p>
<p>R로 현재 항로를 다시 시작하고 입항한 뒤 N으로 다음 항구에 갑니다. Q는 종료합니다. 진행 상황은 저장되지 않습니다.</p>
{extra}</div>
<div id="verify"><h2>실행 결과는 무엇인가요?</h2>
<p>모든 항구의 성공 경로를 이어서 재생했습니다. 별도 항해에서 연료 소진과 재시작을 확인했습니다.
아래 합계에는 이 두 검사만 포함합니다. 화면과 기계 판독용 출력으로 같은 항로를 재생해도 중복 집계하지 않습니다.</p>
{''.join(claims[1:4])}{more}
<p><a href="results.json">관측값</a> · 개발 폴더에서 <code>python -B Tools/check.py</code>로 다시 실행할 수 있습니다.
외부 접근 권한, 실제 사용성과 난이도는 미확인입니다.</p></div>"""
    style = """<style>header,main{max-width:760px;margin:auto;padding:16px}header{font-weight:700}
h1{margin-top:0}h2{font-size:20px;line-height:1.5}code,small{color:var(--accent-text)}
[id]{scroll-margin-top:78px}#verify{border-top:1px solid var(--border);margin-top:20px;padding-top:10px}
p[data-claim]{font-weight:600}code{overflow-wrap:anywhere}</style>"""
    page = template.replace("<title>프로젝트 위키</title>", "<title>별빛 도선 · 항로 안내</title>" + style)
    page = page.replace("프로젝트 안내", TITLE).replace("<h1>사용법</h1>", "<h1>밤바다 길잡이</h1>")
    page = page.replace("<p>REPLACE_BEFORE_DELIVERY</p>", content)
    require("REPLACE_BEFORE_DELIVERY" not in page, "Unexpected starter format")
    return page.encode()


def prepare(root, edition):
    root = root.resolve(strict=True)
    require(root.is_dir() and not HERE.is_relative_to(root), "Use a separate initialized project")
    receipt = load(safe(root, ".harness-seed.json"))
    require(receipt["distribution_version"] == "0.7.0", "Expected the unpromoted seed 0.7.0")
    for path in (".ops/start.py", "Wiki/vstock.css", "Wiki/index.html"):
        require(safe(root, path).is_file(), "Initialize and prepare the target first")
    owned = safe(root, "Proof/Harbor.json")
    entry = safe(root, "Wiki/index.html")
    project = safe(root, "Work/project.json")
    files = materials(edition)
    generated = list(files) + ["Wiki/index.html", "Wiki/results.json"]
    if owned.exists():
        prior = load(owned)
        require(prior["id"] == PROJECT, "Unexpected example")
        require(all(digest(safe(root, name)) == h for name, h in prior["files"].items()),
                "Edited game or wiki. Keep the existing project and inspect the differences")
        if prior["edition"] == edition:
            require(load(project)["id"] == PROJECT, "Wrong project")
            print("HARBOR unchanged", edition)
            return
        require(prior["edition"] == 1 and edition == 2 and load(project)["id"] == PROJECT,
                "Run edition 1 before edition 2")
        for name in generated:
            require(name in prior["files"] or not safe(root, name).exists(), "Existing file " + name)
        template = prior["template"]
    else:
        require(edition == 1 and not project.exists(), "Use edition 1 in a fresh project")
        for name in generated:
            require(name == "Wiki/index.html" or not safe(root, name).exists(), "Existing file " + name)
        template = entry.read_text("utf8")
        require("REPLACE_BEFORE_DELIVERY" in template, "Preserve an existing wiki")
    for name, data in files.items():
        write(safe(root, name), data)
    observations = json.loads(cli(root, "Tools/check.py", "--observe"))
    write(safe(root, "Wiki/results.json"), pack(observations))
    if edition == 1:
        cli(root, ".ops/start.py", PROJECT, TITLE, INTENT, "Tools/check.py", "HARBOR_OK", "Wiki/results.json")
    spec = load(project)
    claims = specialize(spec, observations)
    write(entry, wiki(template, claims, edition))
    write(project, pack(spec))
    cli(root, "Tools/check.py")
    write(owned, pack(dict(id=PROJECT, edition=edition, template=template,
                           files={name: digest(safe(root, name)) for name in generated})))
    print("HARBOR prepared", edition, "· inspect the draft and plan before sealing")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("edition", type=int, choices=(1, 2))
    args = parser.parse_args()
    try:
        prepare(args.target, args.edition)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit("BLOCKED · " + str(exc))
