import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ops"))
from context import dispatch,identity

class Host(unittest.TestCase):
    def test_sink(self):
        req=dict(subject="owner",project="lake",target="stream",scope="local",action="read",
                 revision="4",question="read?",kind="permission",occasion="first")
        def record(a):
            return dict(request=req,active=True,answer=a,origin="direct",binding=identity([req,a]))
        def run(expected,rows,trusted=True,**changes):
            sent=[]
            r=dispatch(dict(req,**changes),rows,trusted=trusted,send=lambda q:sent.append("ask"),
                       dedicated=lambda q:sent.append("gate"))
            self.assertEqual(sent,expected)
            self.assertFalse(r["execute"] or r["accept"] or r["adopt"])
            return r
        for a in ("permit","deny"):
            row=record(a)
            self.assertEqual(run([], [row])["answer"],a)
            run(["ask"],[row],False)
            for k in req:
                run(["ask"],[row],**{k:"external" if k=="kind" else "new"})
            run(["ask"],[dict(row,active=False)])
            run(["ask"],[dict(row,answer="changed")])
        run(["ask"],[record("permit"),record("deny")])
        for kind in ("understanding","acceptance"):
            run(["gate"],[],kind=kind)
        external=dict(req,kind="external")
        run(["ask"],[dict(record("permit"),request=external,binding=identity([external,"permit"]))],
            kind="external",occasion="second")
