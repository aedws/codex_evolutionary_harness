"""Independent regression workload, executed in a fresh Python process for each selected seed."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile


def evaluate(seed):
    spec=importlib.util.spec_from_file_location("checked_wiki",seed/"wiki_core.py")
    wiki=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wiki)
    roles=["owner","reader"]
    c=dict(schema_version=1,profile=wiki.PROFILE,root="home",nodes=[],roles=dict(owner="Author",reader="Observer"),
           access=dict(root_read=roles,overrides=dict(secret=["owner"])),
           interview=dict(status="confirmed",decision_ref="approval.json",policy_digest=""),
           adapter=dict(kind="authenticated_read_only",source_paths=["adapter.py"],test_paths=["test.py"],required_tests=["access"]))
    for key,parent in [("home",None),("guide","home"),("secret","guide")]:
        c["nodes"].append(dict(id=key,title=key,page=key+".html",parent=parent,
            grants=dict(read=["owner"] if key=="secret" else roles,edit=[],approve=[],execute=[])))
    c["interview"]["policy_digest"]=wiki.policy_digest(c)
    wiki.validate(c)
    result={"positive":wiki.allowed(c,"secret","owner") and not wiki.allowed(c,"secret","reader")}
    other=copy.deepcopy(c)
    other["nodes"][-1]["page"]="relocated.html"
    try:wiki.validate(other);result["remap"]=False
    except ValueError:result["remap"]=True
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        paths=["map.json","approval.json","adapter.py","test.py"]
        binding=dict(wiki_contract="map.json",input_sha256={p:"test" for p in paths},documents=[n["page"] for n in c["nodes"]])
        (root/"map.json").write_text(json.dumps(c),encoding="utf8")
        for n in c["nodes"]:
            for role in n["grants"]["read"]:
                p="docs/wiki/roles/"+role+"/"+n["page"]
                file=root/p;file.parent.mkdir(parents=True,exist_ok=True)
                file.write_text(wiki.navigation(c,n["id"],role),encoding="utf8")
                binding["input_sha256"][p]="fixture"
        def inspect():wiki.inspect_artifacts(root,binding,lambda root,p:root/p)
        inspect()
        view=root/"docs/wiki/roles/reader/guide.html"
        initial=view.read_text(encoding="utf8")
        for key,link in {"quote":"<a href='secret.html'>","upper":"<A HREF=secret.html>",
                         "entity":"<a href='secret&#46;html'>","double":'<a href="secret.html">',
                         "duplicate":"""<a href="home.html" href='secret.html'>""",
                         "base":"<base href='elsewhere/'>","valid":"<a href='home.html'>","fragment":"<a href='#part'> "}.items():
            view.write_text(initial+link,encoding="utf8")
            try:inspect();accepted=True
            except ValueError:accepted=False
            result[key]=accepted==(key in ("valid","fragment"))
    return result

if __name__=="__main__":print(json.dumps(evaluate(Path(sys.argv[1]))))
