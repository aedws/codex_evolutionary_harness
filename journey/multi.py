"""Multiple-check installation with an actual, deliberately undeclared module dependency."""
import json
from cli import HERE,require,proposal
from probe import isolated,fixture_review,flow,invoke
from desk import Session
from boundary import compare_commands


def inspect():
    with isolated() as root:
        spec=root/"Work/project.json"
        plan=json.loads(spec.read_bytes())
        plan["relations"]=[[l,"feeds",r,"confirmed_by_runtime"] for l,_,r,_ in plan["relations"]]
        plan["relations"].append(["REQ","feeds","EXTRA","confirmed_by_runtime"])
        second=dict(next(n for n in plan["objects"] if n["id"]=="TEST"),id="EXTRA",title="추가 검사",
                    source="Tools/extra.py",tests=["EXTRA"],aliases=["추가 확인"],limit="새 템플릿은 미확인",
                    criteria="EXTRA_OK",purpose="수문 모듈이 있는지 확인합니다.")
        plan["objects"].append(second)
        extra=root/"Tools/extra.py"
        extra.write_text("from pathlib import Path\nif not Path('Build/port.py').read_bytes(): raise ValueError('No source')\nprint('EXTRA_OK')\n","utf8")
        plan["checks"]["EXTRA"]=dict(file=second["source"],marker="EXTRA_OK",timeout=60,evidence=["Wiki/results.json"])
        from records import identity
        extra_card=dict(inputs=["원본 모듈과 추가 검사기"],outputs=["모듈이 존재할 때 EXTRA_OK 신호"],
                        effects=["모듈 파일을 읽어 확인하며 내용을 바꾸지 않습니다."],
                        conditions=["주 검사와 함께 실행합니다."],exceptions=["원본이 없거나 비면 거절합니다."],
                        recovery=["모듈 원본을 대조한 뒤 새 검토와 검사를 진행하세요."],
                        unknown=["파일이 있다는 사실만으로 의미가 올바른지 판단할 수 없습니다."])
        plan["features"]["EXTRA"]=extra_card
        plan["feature_index"]["EXTRA"]=dict(role="Test",checks=["EXTRA"],card=identity(extra_card))
        spec.write_bytes((json.dumps(plan,ensure_ascii=False,indent=2)+"\n").encode())
        flow(root,"bootstrap","exercise")
        fixture_review(root)
        flow(root,"seal",flow(root,"plan")["digest"])
        flow(root,"run")
        args=["MOD","--project",str(root)]
        def command(*values):
            return json.loads(invoke(root,[str(HERE/"cli.py"),*values,*args]))
        view=command("impact")["impact"]
        result=command("explore","--propose","새 조건")
        model=Session(root,"MOD").refresh()["model"]
        require("새 템플릿은 미확인" in model["limits"]["EXTRA"],"Required exception lost")
        browser=model["impact"]
        draft=result["draft"]
        inspection=result["exploration"]
        scope=inspection["coverage"]
        require(view==browser==result["impact"] and scope==draft["coverage"] and
                view["estimated"]==scope["estimated"]==["TEST"] and
                view["fallback"]==scope["unresolved"]==["no observed coverage"] and
                sorted(view["checks"])==scope["preview"]==scope["required"]==["EXTRA","TEST"] and
                "새 템플릿은 미확인" in draft["unresolved"] and "새 템플릿은 미확인" in inspection["unknown"] and
                not draft["approved"] and not draft["execution"],"Scope lost between surfaces")
        require(draft["basis"]["snapshot"]==result["snapshot"] and
                draft["basis"]["execution"]==result["run_head"]["hash"],"Draft execution missing")
        previous=[("py -3.12 -B journey/cli.py "+a+" MOD --project ../trial",
                   invoke(root,[str(HERE/"cli.py"),a,*args])) for a in ["diagnose","impact"]]
        answer=invoke(root,[str(HERE/"cli.py"),"summary",*args])
        compare_commands(previous,answer,plan)
        second["limit"]="추가 결합 관계 미확인"
        require(proposal(plan,["MOD"],"새 조건",context=draft["basis"])["id"]!=draft["id"],"Stale proposal")
        return scope


if __name__=="__main__":print(inspect())
