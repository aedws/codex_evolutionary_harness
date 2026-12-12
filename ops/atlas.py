"""Project the local object inventory into the pinned 0.7.0 wiki and bootstrap gate.

The public reader has no socket, credentials or write operation. Role names in the
object plan label navigation routes. Only Work/access.json can select read access.
"""
from html import escape
import importlib.util
from pathlib import Path, PureWindowsPath
import re
import sys

import nodes
from records import atomic, canonical, digest, key, require, safe


PROJECT = "Work/project.json"
DECISION = "Work/access.json"
TREE = "Work/bootstrap/tree.json"
CONTENT = "Work/bootstrap/content.json"
PAGES = "Work/bootstrap/pages/"
ROLE = "docs/wiki/roles/local/"
BINDING = ".local/bootstrap-binding.json"
ADAPTER = ".ops/atlas.py"
TESTER = ".ops/readiness.py"
MODE = "loopback_read_only"

# Only these three modules from the frozen release may be loaded from a project.
SEED = {
    "bootstrap.py": "94056b9f711ff7feac0791e70fc841d0de53540229e6e24123de7a6bba228b1a",
    "wiki_core.py": "0f7a44a72efa046c5c6d3007bb219926165dede86928b87c79311257004e6963",
    "wiki_template.py": "8884403e2e97fd72ad0385e2b9cfb6f5b08bd0bd8f11d8e7ef38a1e14cacaef4",
}
CATEGORIES = ("onboarding", "product", "design_data", "architecture_modules",
              "tools_workflows", "verification_troubleshooting", "decisions",
              "release_history", "role_workspaces")
TOPIC = {"Requirement": "product", "Module": "modules", "Decision": "decisions",
         "Test": "quality", "Release": "history"}


def _seed(root):
    for path in (root, *root.parents):
        require(not path.is_symlink() and not getattr(path.lstat(), "st_file_attributes", 0) & 0x400,
                "Linked project root")

    def load(name):
        filename = name + ".py"
        path = safe(root, filename)
        raw = path.read_bytes()
        require(digest(raw) == SEED[filename], "Changed seed component " + filename)
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        exec(compile(raw, str(path), "exec"), vars(module))
        return module

    bootstrap, core = load("bootstrap"), load("wiki_core")
    # wiki_template imports its sibling by name. Keep other projects' imports intact.
    previous = sys.modules.get("wiki_core")
    sys.modules["wiki_core"] = core
    try:
        template = load("wiki_template")
    finally:
        if previous is None:
            del sys.modules["wiki_core"]
        else:
            sys.modules["wiki_core"] = previous
    return bootstrap, core, template


def _content(p, core, template):
    objects = {key(o["id"]): o for o in p["objects"]}
    require(len(objects) == len(p["objects"]) and
            {o["type"] for o in objects.values()} == set(nodes.LABELS), "Invalid object inventory")
    nodes.validate(p)
    content = template.scaffold()
    content.update(template_only=False, project_name=p["title"], purpose=p["purpose"],
                   scope=p["boundary"], unknowns=[p["limit"]])
    require(len(p["topics"]) >= len(template.TOPICS), "Nine project topics required")
    for topic, (title, description, target) in zip(template.TOPICS, p["topics"]):
        obj = objects[target]
        content["topics"][topic] = dict(
            purpose=title, current_scope=description + " · " + obj["purpose"],
            actions=[obj["next"]], source_refs=[PROJECT, obj["source"]], unknowns=[obj["limit"]])
    tree = dict(schema_version=1, profile=core.PROFILE, root="index", nodes=[],
                roles={"local": "로컬 열람"}, access=dict(root_read=["local"], overrides={}),
                adapter=dict(kind=MODE, source_paths=[ADAPTER], test_paths=[TESTER], required_tests=["atlas"]))
    tree["interview"] = dict(status="confirmed", decision_ref=DECISION, policy_digest=core.policy_digest(tree))

    def node(ident, title, parent):
        tree["nodes"].append(dict(id=ident, title=title, parent=parent, page=ident+".html",
                                  grants=dict(read=["local"], edit=[], approve=[], execute=[])))

    node("index", p["title"], None)
    for ident, title in template.TOPICS.items():
        node(ident, title, "index")
    pages = {}
    used = {"index", *template.TOPICS}
    for ident, obj in objects.items():
        if obj["type"] != "Task":
            pages[ident] = TOPIC[obj["type"]] + ".html"
            continue
        # A task can share a name with a built-in topic or a Windows device.
        doc = ident
        while doc.casefold() in used or PureWindowsPath(doc + ".html").is_reserved():
            doc = "task-" + doc
        used.add(doc.casefold())
        node(doc, obj["title"], "workflows")
        pages[ident] = doc + ".html"
        content["tasks"].append(dict(
            id=doc, title=obj["title"], purpose=obj["purpose"], depends_on=[],
            deliverables=[obj["title"]], acceptance=[obj["criteria"]],
            owner_decision=obj["limit"], source_refs=[PROJECT, obj["source"]]))
    return content, tree, pages


def _render(p, template, content, tree, pages):
    """Keep the seed navigation intact and attach both ends of every named edge."""
    outputs = template.render(content, tree)
    sections = {n["page"]: [] for n in tree["nodes"]}

    def link(ident, label):
        return f'<a href="{pages[ident]}">{escape(label)} · {ident}</a>'

    def listing(page, title, paths):
        items = "".join("<li>" + link(row[-1], row[0]) + "</li>" for row in paths)
        sections[page].append(f"<section><h2>{title}</h2><ul>{items}</ul></section>")

    listing("index.html", "프로젝트 안내", p["topics"])
    listing("workspaces.html", "목적별 시작 경로 · 로컬 열람 전용", p["roles"])
    edges = {k: [] for k in pages}
    for a, label, b, basis in p["relations"]:
        text = f" · {escape(label)} · {nodes.BASIS[basis]}"
        edges[a].append(f'{a} → <a href="{pages[b]}">{b}</a>' + text)
        edges[b].append(f'<a href="{pages[a]}">{a}</a> → {b}' + text)
    for obj in p["objects"]:
        ident = obj["id"]
        tests = " · ".join(link(k, "검사") for k in obj["tests"])
        related = "".join("<li>" + row + "</li>" for row in edges[ident])
        sections[pages[ident]].append(
            f'<article id="object-{ident}"><h2>{nodes.LABELS[obj["type"]]} · {ident} · {escape(obj["title"])}</h2>'
            f'<p>{escape(obj["purpose"])}</p><p>담당 · {escape(obj["owner"])}</p>'
            f'<p>출처 · {PROJECT} · {escape(obj["source"])}</p>'
            f'<p>판정 기준 · {escape(obj["criteria"])}</p><p>{tests}</p>'
            f'<p>범위와 한계 · {escape(obj["limit"])}</p><p>다음 행동 · {escape(obj["next"])}</p>'
            f'<h3>연결과 근거</h3><ul>{related}</ul></article>')
    for page, rows in sections.items():
        name = "local/" + page
        # The original navigation contract allows page names and local fragments separately.
        jumps = "".join(f'<li><a href="#object-{obj["id"]}">{obj["id"]} · {escape(obj["title"])}</a></li>'
                        for obj in p["objects"] if pages[obj["id"]] == page)
        menu = f'<nav><h2>이 페이지의 노드</h2><ul>{jumps}</ul></nav>' if jumps else ""
        extra = (menu+"".join(rows)).encode()
        outputs[name] = outputs[name].replace(b"</main>", extra + b"</main>")
        require(all(f'id="object-{i}"'.encode() in outputs[name] for i,target in pages.items()
                    if target==page),"Missing article")
    return outputs


def _derive(root, p, bootstrap, core, template):
    from readiness import scope

    source = {name: safe(root, name).read_bytes() for name in (PROJECT, DECISION, ADAPTER, TESTER)}
    require(canonical(bootstrap.strict(source[PROJECT])) == canonical(p), "Project plan differs from disk")
    access = bootstrap.strict(source[DECISION])
    require(isinstance(access, dict) and isinstance(access.get("source"), str), "Missing decision source")
    if access["source"].startswith("owner:"):
        reference = access["source"][6:]
        require(reference.casefold() not in {"wiki/objects.html", BINDING}
                and not reference.casefold().startswith(("work/bootstrap/", "docs/wiki/roles/")),
                "The access decision must precede the generated wiki")
        source[reference] = safe(root, reference).read_bytes()
        require(isinstance(bootstrap.strict(source[reference]), dict), "Invalid owner decision")
    selection = scope(root)
    content, tree, pages = _content(p, core, template)
    if selection == "exercise":
        content["unknowns"].append("격리 시험용 열람 설정입니다. 실제 오너의 선택은 미확인입니다.")
    outputs = _render(p, template, content, tree, pages)
    files = {TREE: template.encoded(tree), CONTENT: template.encoded(content)}
    for n in tree["nodes"]:
        page = n["page"]
        files[PAGES + page] = files[ROLE + page] = outputs["local/" + page]
    hashes = {**SEED, **{k: digest(v) for k, v in {**source, **files}.items()}}
    views = [dict(id=o["id"], type=o["type"].lower(), path=PAGES+pages[o["id"]],
                  purpose=o["purpose"], source_refs=[PROJECT], next_action=o["next"],
                  rule=o["criteria"], acceptance_class="mixed", unknowns=[o["limit"]])
             for o in p["objects"]]
    # bootstrap-wiki-2 only allows endpoints and provenance. The binding also
    # pins the full labelled relations in the project and in both rendered views.
    relations = [{"from": a, "to": b, "basis": basis} for a, _, b, basis in p["relations"]]
    journey = [PAGES + name + ".html" for name in ("index", "workflows", content["tasks"][0]["id"])]
    binding = dict(schema_version=1, profile=bootstrap.PROFILE, entrypoint=journey[0],
                   documents=[PAGES + n["page"] for n in tree["nodes"]],
                   categories={k: [PAGES + v + ".html"] for k, v in zip(CATEGORIES, template.TOPICS, strict=True)},
                   object_views=views, relations=relations, journeys=[dict(role="local", paths=journey)],
                   input_sha256=hashes, validation_task="BOOTSTRAP", wiki_contract=TREE)
    return binding, files


def _inventory(root):
    """Do not leave an earlier role, stale task page or direct-file copy exposed."""
    roles = safe(root, "docs/wiki/roles")
    if roles.exists():
        require(all(d.name == "local" for d in roles.iterdir()), "Only the local role is supported")
    found = set()
    for folder in (PAGES, ROLE):
        directory = safe(root, folder.rstrip("/"))
        if directory.exists():
            for item in directory.iterdir():
                name = folder + item.name
                require(safe(root, name).is_file() and re.fullmatch(r"[A-Za-z0-9_-]+\.html", item.name),
                        "Unexpected role or page " + name)
                found.add(name)
    return found


def _publish(root, files, bootstrap):
    """Preflight the previous generated set before advancing a single-writer snapshot."""
    path = safe(root, BINDING)
    old = path.read_bytes() if path.exists() else None
    previous = bootstrap.strict(old) if old is not None else {}
    require(old is None or (isinstance(previous, dict) and previous.get("profile") == bootstrap.PROFILE
            and previous.get("wiki_contract") == TREE and previous.get("entrypoint") == PAGES + "index.html"
            and previous.get("validation_task") == "BOOTSTRAP"), "Existing bootstrap binding must be reviewed")
    pins = previous.get("input_sha256", {})
    present = _inventory(root)
    changed = []
    for name in sorted(present | set(files)):
        dest = safe(root, name)
        current = dest.read_bytes() if dest.exists() else None
        if current == files.get(name):
            continue
        if name != BINDING and current is not None:
            require(digest(current) == pins.get(name), "Preserve changed or unowned wiki file " + name)
        changed.append(name)
    # A renamed/removed task must disappear from the active tree. Retain its
    # previously bound bytes outside the read scope instead of deleting them.
    for name in changed:
        if name not in files:
            archive = safe(root, "Work/bootstrap/retired/" + digest(old) + "/" + name)
            require(not archive.exists() or digest(archive.read_bytes()) == pins[name], "Retired page conflict")
            archive.parent.mkdir(parents=True, exist_ok=True)
            current = safe(root, name)
            require(digest(current.read_bytes()) == pins[name], "Changed retired page")
            current.replace(archive)
    for name in changed:
        if name in files and name != BINDING:
            atomic(safe(root, name), files[name])
    if BINDING in changed:
        atomic(path, files[BINDING])


def build(root, p, write: bool) -> dict:
    """Regenerate from the project, never from the mutable local delivery projection."""
    root = Path(root).absolute()
    bootstrap, core, template = _seed(root)
    binding, files = _derive(root, p, bootstrap, core, template)
    files[BINDING] = template.encoded(binding)
    if write:
        _publish(root, files, bootstrap)
    expected = {name for name in files if name.startswith((PAGES, ROLE))}
    require(_inventory(root) == expected, "Bootstrap document inventory differs")
    require(safe(root, BINDING).read_bytes() == files[BINDING], "Stale bootstrap binding")
    # The original gate rehashes every generated and source file in this
    # independently derived binding and checks real links, grants and journeys.
    bootstrap.artifacts(root, binding)
    return binding


def read_page(root, role, page, *, peer="127.0.0.1", host="127.0.0.1", method="GET") -> bytes:
    """Read one canonical name in-process. Never interpret a URL or filesystem path."""
    require(peer == host == "127.0.0.1" and method == "GET" and role == "local",
            "Only a local read is allowed")
    require(type(page) is str and re.fullmatch(r"[A-Za-z0-9_-]+\.html", page),
            "Expected a canonical role page")
    root = Path(root).absolute()
    bootstrap, core, template = _seed(root)
    plan = bootstrap.strict(safe(root, PROJECT).read_bytes())
    binding, files = _derive(root, plan, bootstrap, core, template)
    require(ROLE + page in files, "Page outside the approved tree")
    require(_inventory(root) == {k for k in files if k.startswith((PAGES, ROLE))}, "Role inventory differs")
    require(safe(root, BINDING).read_bytes() == template.encoded(binding), "Stale bootstrap binding")
    tree = safe(root, TREE).read_bytes()
    require(tree == files[TREE] and core.allowed(bootstrap.strict(tree), page[:-5], role), "Denied page")
    raw = safe(root, ROLE + page).read_bytes()
    require(raw == files[ROLE + page], "Role page differs from the project")
    return raw


def check_access(root, p, binding):
    """Exercise the real offline reader and its denial paths. No HTTP listener."""
    root = Path(root).absolute()
    bootstrap, core, _ = _seed(root)
    require(bootstrap.strict(safe(root, PROJECT).read_bytes()) == p and
            bootstrap.strict(safe(root, BINDING).read_bytes()) == binding, "Different bootstrap scope")
    tree = bootstrap.strict(safe(root, TREE).read_bytes())
    for path in binding["journeys"][0]["paths"]:
        page = Path(path).name
        require(read_page(root, "local", page) == safe(root, path).read_bytes(), "Role journey differs")
    for action in ("edit", "approve", "execute"):
        require(not core.allowed(tree, "index", "local", action), "Unexpected grant " + action)
    denied = [("other", "index.html", {}), ("local", "index.html", {"method": "POST"}),
              ("local", "index.html", {"peer": "192.0.2.1"}),
              ("local", "index.html", {"host": "localhost.example"})]
    missing = "absent.html"
    while PAGES + missing in binding["documents"]:
        missing = "x" + missing
    denied.extend(("local", page, {}) for page in (
        missing, "../index.html", ROLE + "index.html", "file:///index.html",
        "https://example.org/", "index.html?raw", "index.html#detail", "manifest.json",
        "search.json", "sitemap.xml", BINDING, TREE, DECISION, PROJECT))
    for role, page, options in denied:
        try:
            read_page(root, role, page, **options)
        except ValueError:
            continue
        raise ValueError("Unexpected access to " + page)
