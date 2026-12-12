"""Read the shipped Markdown, perturb observable assertions and use the real Lean executable."""
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"ops"))
import flow
import manual
import wiki_lean as lean
from records import digest

class Manual(unittest.TestCase):
    def setUp(self):
        self.plan=json.loads((ROOT/"Work/project.json").read_bytes())
        self.text=(ROOT/"README.md").read_text("utf8")
        self.rows,self.commands=manual.parse(self.text)

    def verify(self,text):
        data=text.encode()
        rules={"verified":("verified",[])}
        steps=[("verified","verified","verified",[])]
        for k,(v,_) in lean.TEXT.items():
            rules[k]=(v,["verified"])
            steps.append((k,k,v,["verified"]))
        class Markdown:
            def read_bytes(self):return data
        original=manual.safe
        def substitute(root,name):
            return Markdown() if name=="README.md" else original(root,name)
        with patch.object(manual,"safe",substitute):
            result=manual.extend(ROOT,self.plan,lean.VERSION,lean.THEOREMS,None,
                    {"README.md":digest(data)},rules,steps,lean.TEXT)
        src,_=lean.encode(rules,steps,digest(data))
        lean.prove(src)
        return result

    def wrong(self,original,replacement,reason="Lean rejected"):
        changed=self.text.replace(original,replacement,1)
        self.assertNotEqual(changed,self.text)
        self.assertRaisesRegex(ValueError,reason,self.verify,changed)

    def test_real_readme_proof(self):
        result=self.verify(self.text)
        self.assertEqual(result["sha256"],digest(self.text.encode()))
        self.assertEqual(len(result["sentences"]),21)
        self.assertEqual(result["workflow"],list(manual.STAGES))

    def test_optional_node_view_rejected(self):
        self.wrong(self.rows["node-view"],manual.FORMATS["node-view"].format(v="optional"))

    def test_false_seed(self):
        self.wrong(self.rows["seed"],manual.FORMATS["seed"].format(v="9.9.9"))

    def test_false_edition(self):
        self.wrong(self.rows["edition"],manual.FORMATS["edition"].format(v="9.0"))

    def test_wrong_lean_runtime(self):
        self.wrong(self.rows["lean"],manual.FORMATS["lean"].format(v="3.1.2"))

    def test_false_file_count(self):
        self.wrong(self.rows["files"],manual.FORMATS["files"].format(v=13))

    def test_missing_mandatory_rule(self):
        self.wrong("<!-- lean:draft -->","","README coverage")

    def test_double_claim(self):
        self.wrong("<!-- lean:files -->","<!-- lean:files -->\n<!-- lean:files -->","duplicate README")

    def test_false_adoption(self):
        self.wrong(self.rows["adoption"],manual.FORMATS["adoption"].format(v="있습니다"))

    def test_draft_as_release(self):
        self.wrong(self.rows["draft"],manual.FORMATS["draft"].format(v="있습니다"))

    def test_scope_conflicts_with_wiki(self):
        self.wrong(self.rows["human"],"사람이 이미 수락했습니다.")

    def test_repair_conflicts_with_wiki(self):
        original=self.rows["same-input-passed-damaged"]
        self.wrong(original,original.replace("repair","run"))

    def test_command_out_of_order(self):
        a="py -3.12 -B .ops/flow.py outline"
        b="py -3.12 -B .ops/flow.py draft"
        self.wrong(a+"\n"+b,b+"\n"+a)

    def test_dropped_proof(self):
        self.wrong("py -3.12 -B .ops/flow.py proof\n","","Missing workflow")

    def test_unreviewed_paragraph(self):
        plan=json.loads((ROOT/"Work/policy.json").read_bytes())
        self.assertIn("README.md",plan["verifiers"])
        self.assertEqual(plan["verifiers"]["README.md"],digest((ROOT/"README.md").read_bytes()))
        self.assertNotEqual(plan["verifiers"]["README.md"],digest((self.text+"\nnew paragraph").encode()))
