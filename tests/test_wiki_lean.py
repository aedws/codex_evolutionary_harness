"""Real Lean integration, negative cases, proof replay and a rendered evidence chain."""
import json
import os
from unittest.mock import patch
import unittest
import test_flow as fixture
flow,records=fixture.flow,fixture.records
logic=flow.wiki_lean


class WikiLean(unittest.TestCase):
    def setUp(self):
        fixture.Workflow.setUp(self)
        self.page=self.root/"Wiki/index.html"
        self.steps=self.plan["logic"]["steps"]

    def seal(self):
        self.file.write_bytes(records.canonical(self.plan))
        (self.root/"Work/policy.json").write_bytes(records.canonical(flow.contract(self.root,self.plan)))

    def reject(self,reason):
        self.seal()
        with self.assertRaisesRegex(ValueError,reason):
            flow.execute(self.root)
        self.assertTrue(records.read(self.root,"runs")[-1]["data"]["logic_error"])
        self.assertRaisesRegex(ValueError,"failed",flow.verify,self.root)

    def test_map_reserved_heading_id(self):
        self.plan["objects"].append(dict(self.plan["objects"][0],id="title"))
        self.plan["relations"].append(["REQ","related","title","confirmed_by_code"])
        self.file.write_bytes(records.canonical(self.plan))
        self.assertRaisesRegex(ValueError,"colliding anchor",flow.load_plan,self.root)

    def test_map_entry_missing(self):
        self.page.write_text(self.page.read_text("utf8").replace("#node-map","#MOD"),"utf8")
        self.reject("Missing visible")

    def test_hidden_entry_rejected(self):
        self.page.write_text(self.page.read_text("utf8").replace('<a href="objects.html#node-map">Map</a>',
            '<div hidden><a href="objects.html#node-map">Map</a></div><a href="objects.html#node-map"></a>'),"utf8")
        self.reject("Missing visible")

    def test_direction_must_match_original(self):
        states={o["id"]:{"state":"verified"} for o in self.plan["objects"]}
        markup=logic.nodes.render(self.plan,states,[])
        invalid=markup.replace('data-dir="out"','data-dir="in"',1)
        self.assertRaisesRegex(ValueError,"projection mismatch",logic.nodes.witness,self.plan,invalid,[])

    def test_lean_refuses_changed_map_even_when_page_is_covered(self):
        rows=[("edge","0","REQ","out","confirmed_by_code","#node-TASK")]
        altered=[(*rows[0][:-1],"#node-TEST")]
        for graph in ((rows,rows),(rows,altered)):
            source,_=logic.encode({"x":("ok",[])},[("label","x","ok",[])],"0"*64,graph)
            if graph[0]==graph[1]:
                logic.prove(source)
            else:
                self.assertRaisesRegex(ValueError,"Lean rejected",logic.prove,source)

    def test_new_authored_documents_appear_in_projection(self):
        path=self.root/"Wiki/notes"
        path.mkdir()
        (path/"guide.md").write_text("Guide","utf8")
        self.seal()
        state=flow.execute(self.root)
        self.assertEqual(state["logic"]["map"]["documents"],2)
        self.assertIn('data-doc="notes/guide.md" href="notes/guide.md"',(self.root/"Wiki/objects.html").read_text("utf8"))

    def totals(self):
        (self.root/"Wiki/measure.json").write_bytes(b'{"a": 2, "b": [1,2,3]}')
        self.plan["checks"]["TEST"]["evidence"].append("Wiki/measure.json")
        spec=self.plan["logic"]
        for k in ("a","b"):
            spec["sources"].append(dict(id=k,file="Wiki/measure.json",test="TEST",label=k+" {value}",
                                  path=[k]+(["$length"] if k=="b" else [])))
            self.steps.append(dict(id=k,subject=k,value=2 if k=="a" else 3,after=["test/TEST"],inline=True))
        spec["sums"].append(dict(id="all",terms=["a","b"],label="Total {value}"))
        self.steps.append(dict(id="total",subject="all",value=5,after=["a","b"],inline=True))
        self.page.write_text(self.page.read_text("utf8")+'<p data-claim="a">a 2</p><p data-claim="b">b 3</p><p data-claim="total">Total 5</p>',"utf8")

    def test_no_axioms_and_replay(self):
        self.totals()
        self.seal()
        proof=flow.execute(self.root)["logic"]
        self.assertEqual(proof["transcript"].count("does not depend on any axioms"),4)
        self.assertIn("1000000 + 2 + 3",proof["program"])
        self.assertEqual(proof,flow.verify(self.root)["logic"])
        self.assertIn(proof["sha256"],(self.root/"Wiki/objects.html").read_text("utf8"))

    def test_contradictory_scope(self):
        self.steps.append(dict(self.steps[0],id="later",value="accepted",inline=False))
        self.reject("Lean rejected")

    def test_contradictory_repair(self):
        self.steps.append(dict(self.steps[2],id="conflict",value="run"))
        self.reject("Lean rejected")

    def test_missing_required_statement(self):
        self.steps.pop()
        self.reject("Lean rejected")

    def test_citation_absent(self):
        self.steps[1]["after"]=[]
        self.reject("Lean rejected")

    def test_self_reference(self):
        self.steps[0]["after"]=["human"]
        self.reject("Lean rejected")

    def test_future_premise(self):
        self.totals()
        self.steps.insert(-3,self.steps.pop())
        self.reject("Lean rejected")

    def test_duplicate_premise_cannot_replace_other(self):
        self.totals()
        self.steps[-1]["after"]=["a","a"]
        self.reject("Lean rejected")

    def test_wrong_total_even_if_prose_agrees(self):
        self.totals()
        self.steps[-1]["value"]=6
        self.page.write_text(self.page.read_text("utf8").replace("Total 5","Total 6"),"utf8")
        self.reject("Lean rejected")

    def test_changed_observation(self):
        self.totals()
        (self.root/"Wiki/measure.json").write_bytes(b'{"a": 3, "b": [1,2]}')
        self.reject("Lean rejected")

    def test_invented_source(self):
        self.totals()
        self.plan["checks"]["TEST"]["evidence"].pop()
        self.reject("outside verified")

    def test_display_disagrees(self):
        self.page.write_text(self.page.read_text("utf8").replace("별도로 확인합니다","승인됐습니다"),"utf8")
        self.reject("data-claim mismatch")

    def test_removing_all_visible_markers(self):
        self.page.write_text("<p>None</p>","utf8")
        for step in self.steps:step["inline"]=False
        self.reject("Show approval")

    def test_lean_missing_blocks_even_verified_revision(self):
        flow.execute(self.root)
        with patch.dict(os.environ,HARNESS_LEAN=str(self.root/"absent.exe")):
            self.assertRaisesRegex(ValueError,"Lean 4.22.0 required",flow.verify,self.root)

    def test_proof_tamper(self):
        flow.execute(self.root)
        receipt=self.root/"Work/projection.json"
        data=json.loads(receipt.read_bytes())
        data["logic"]["sha256"]="0"*64
        receipt.write_bytes(records.canonical(data))
        self.assertRaisesRegex(ValueError,"receipt differs",flow.verify,self.root)

    def test_no_injected_term(self):
        self.steps[0]["value"]="pending\naxiom inject : False"
        self.reject("Invalid fact")

    def test_free_prose_requires_a_new_review(self):
        self.page.write_text(self.page.read_text("utf8")+"<p>Changed reason.</p>","utf8")
        self.assertRaisesRegex(ValueError,"Policy changed",flow.execute,self.root)

    def test_draft_cannot_certify(self):
        self.totals()
        result=logic.draft(self.plan,self.root/"Wiki",flow.files(self.root,["Wiki"]))
        self.assertFalse(result["eligible_for_delivery"])
        self.assertFalse((self.root/"Work/projection.json").exists())
        self.assertFalse((self.root/"Work/runs.jsonl").exists())
        self.assertRaises(ValueError,flow.verify,self.root)

    def test_visible_conclusion_with_hidden_premise(self):
        self.totals()
        self.steps[-2]["inline"]=False
        self.page.write_text(self.page.read_text("utf8").replace('<p data-claim="b">b 3</p>',""),"utf8")
        self.reject("visible premises")
