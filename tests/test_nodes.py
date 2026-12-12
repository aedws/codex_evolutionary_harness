"""Object-map contract and projection recovery against the real isolated workflow."""
from collections import Counter, defaultdict
from html.parser import HTMLParser
import json
import unittest

import test_flow as fixture

flow, records = fixture.flow, fixture.records
CONTRACT = "object-map-v1"


class MapLinks(HTMLParser):
    """Observe rendered links independently of the projection generator."""
    def __init__(self, html):
        super().__init__()
        self.ids = Counter()
        self.objects = Counter()
        self.panels = Counter()
        self.scripts = []
        self.edges = Counter()
        self.links = defaultdict(set)
        self.adjacent = Counter()
        self.stack = []
        self.feed(html.decode("utf8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if "id" in data:
            self.ids[data["id"]] += 1
        if "data-object" in data:
            self.objects[tag, data["data-object"], data.get("id"), data.get("href")] += 1
        if "data-focus" in data:
            self.panels[tag, data["data-focus"]] += 1
        if tag == "script":
            self.scripts.append(data)
        if "data-edge" in data:
            self.edges[data["data-edge"]] += 1
        _, owner, edge = self.stack[-1] if self.stack else (None, None, None)
        owner = data.get("data-focus", owner)
        edge = data.get("data-edge", edge)
        if tag == "a" and "href" in data:
            href = data["href"]
            self.links[owner].add(href)
            if edge is not None and href.startswith("#node-"):
                self.adjacent[edge, owner, href] += 1
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
                       "meta", "param", "source", "track", "wbr"}:
            self.stack.append((tag, owner, edge))

    def handle_endtag(self, tag):
        for i in reversed(range(len(self.stack))):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


class NodeProjection(unittest.TestCase):
    def setUp(self):
        fixture.Workflow.setUp(self)
        self.page = self.root / "Wiki/objects.html"
        self.receipt = self.root / "Work/projection.json"

    def save(self):
        fixture.Workflow.write_plan(self)

    def test_scaffold_declares_required_contract(self):
        self.assertEqual(self.plan["node_view"], CONTRACT)
        del self.plan["node_view"]
        self.save()
        self.assertRaises(ValueError, flow.load_plan, self.root)
        self.plan["node_view"] = "object-map-v0"
        self.save()
        self.assertRaises(ValueError, flow.load_plan, self.root)

    def test_duplicate_relation_rejected(self):
        self.plan["relations"].append(self.plan["relations"][0].copy())
        self.save()
        self.assertRaises(ValueError, flow.load_plan, self.root)

    def test_disjoint_components_rejected_even_when_every_object_has_an_edge(self):
        edges = self.plan["relations"]
        edges[:] = [r for r in edges if {r[0], r[2]} != {"TASK", "MOD"}]
        self.assertEqual({end for r in edges for end in (r[0], r[2])},
                         {o["id"] for o in self.plan["objects"]})
        self.save()
        self.assertRaises(ValueError, flow.load_plan, self.root)

    def test_connectivity_ignores_direction_without_rewriting_edges(self):
        for row in self.plan["relations"][::2]:
            row[0], row[2] = row[2], row[0]
        self.save()
        self.assertEqual(flow.load_plan(self.root)["relations"], self.plan["relations"])

    def test_reserved_identifier_rejected_after_consistent_rename(self):
        module = next(o for o in self.plan["objects"] if o["id"] == "MOD")
        module["id"] = "node-map"
        for group in ("topics", "roles"):
            for row in self.plan[group]:
                if row[-1] == "MOD":
                    row[-1] = module["id"]
        for row in self.plan["relations"]:
            for i in (0, 2):
                if row[i] == "MOD":
                    row[i] = module["id"]
        self.save()
        self.assertRaises(ValueError, flow.load_plan, self.root)

    def test_each_node_links_to_its_unique_detail_and_proof(self):
        flow.execute(self.root)
        html = MapLinks(self.page.read_bytes())
        ids = [obj["id"] for obj in self.plan["objects"]]
        self.assertEqual(html.ids["node-map"], 1)
        self.assertEqual(html.objects, Counter(("a", i, "node-" + i, "#node-" + i) for i in ids))
        self.assertEqual(html.panels, Counter(("div", i) for i in ids))
        for subject in ids:
            with self.subTest(subject=subject):
                for anchor in ("node-" + subject, subject, subject + "-proof"):
                    self.assertEqual(html.ids[anchor], 1)
                self.assertIn("#" + subject, html.links[subject])
                self.assertIn("#" + subject + "-proof", html.links[subject])

    def test_every_relation_has_two_correct_endpoints(self):
        flow.execute(self.root)
        html = MapLinks(self.page.read_bytes())
        expected = Counter()
        for i, (source, _, target, _) in enumerate(self.plan["relations"]):
            expected[str(i), source, "#node-" + target] += 1
            expected[str(i), target, "#node-" + source] += 1
        self.assertEqual(html.edges, Counter({str(i): 2 for i in range(len(self.plan["relations"]))}))
        self.assertEqual(html.adjacent, expected)

    def test_projection_receipt_has_exact_node_inventory(self):
        flow.execute(self.root)
        meta = json.loads(self.receipt.read_bytes())["nodes"]
        self.assertEqual(set(meta), {"contract", "objects", "relations", "sha256"})
        self.assertEqual(meta["contract"], CONTRACT)
        self.assertEqual(meta["objects"], len(self.plan["objects"]))
        self.assertEqual(meta["relations"], len(self.plan["relations"]))
        self.assertRegex(meta["sha256"], r"^[0-9a-f]{64}$")

    def test_map_title_is_text_and_only_pinned_search_controls_are_allowed(self):
        self.plan["objects"][0]["title"] = "<script>fake()</script>"
        self.save()
        policy = flow.contract(self.root, self.plan)
        (self.root / "Work/policy.json").write_bytes(records.canonical(policy))
        flow.execute(self.root)
        page = self.page.read_bytes()
        self.assertIn(b"&lt;script&gt;fake()&lt;/script&gt;", page)
        scripts = MapLinks(page).scripts
        self.assertEqual([s.get("id") for s in scripts], ["node-controls"])
        self.assertNotIn("src", scripts[0])
        for name, modified in (
            ("extra", page + b"<script>fake()</script>"),
            ("changed", page.replace(b"</script>", b"/*altered*/</script>", 1)),
        ):
            with self.subTest(mutation=name):
                self.assertNotEqual(modified, page)
                self.page.write_bytes(modified)
                self.assertRaises(ValueError, flow.validate_site, self.root, self.plan)

    def test_missing_projection_repaired_from_verified_head(self):
        state = flow.execute(self.root)
        original = self.page.read_bytes()
        self.page.unlink()
        self.assertRaises((ValueError, FileNotFoundError), flow.verify, self.root)
        result = flow.repair(self.root, state["head"])
        self.assertEqual(result["preserved"], {"objects.html": "missing"})
        self.assertEqual(self.page.read_bytes(), original)
        self.assertEqual(flow.verify(self.root), state)

    def test_rehashed_broken_edge_cannot_replace_derived_map(self):
        state = flow.execute(self.root)
        original = self.page.read_bytes()
        forged = original.replace(b'data-edge="0"', b'data-edge="999"', 1)
        self.assertNotEqual(forged, original)
        self.page.write_bytes(forged)
        meta = json.loads(self.receipt.read_bytes())
        meta["output"] = records.digest(forged)
        self.receipt.write_bytes(records.canonical(meta))
        self.assertRaises(ValueError, flow.verify, self.root)
        result = flow.repair(self.root, state["head"])
        self.assertEqual(result["preserved"]["objects.html"], records.digest(forged))
        self.assertEqual(self.page.read_bytes(), original)

    def test_forged_node_receipt_rejected_and_restored(self):
        state = flow.execute(self.root)
        original = self.receipt.read_bytes()
        for field, wrong in (("contract", "unknown"), ("objects", 0), ("relations", 0), ("sha256", "f" * 64)):
            with self.subTest(field=field):
                meta = json.loads(original)
                meta["nodes"][field] = wrong
                self.receipt.write_bytes(records.canonical(meta))
                self.assertRaises(ValueError, flow.verify, self.root)
        result = flow.repair(self.root, state["head"])
        self.assertEqual(set(result["preserved"]), {"projection.json"})
        self.assertEqual(self.receipt.read_bytes(), original)
        self.assertEqual(flow.verify(self.root), state)
