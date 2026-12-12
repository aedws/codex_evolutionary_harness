"""Project-scoped terminal host. Only the host may own the private state directory.

Every interactive question uses Session.question. Decisions can change the detail
of a read-only view. They cannot grant access, run a change or accept a release.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sys
import time

from cli import ROOT, PIN, installed, read_json
from records import atomic, canonical, exclusive, identity, require, safe, sha
from context import dispatch
from readiness import scope as access_scope


def mac(key, value):
    return hmac.new(key, canonical(value), hashlib.sha256).hexdigest()


def private_directory(folder, project):
    folder = folder.absolute()
    require(folder.resolve() == folder and not any(
        folder.is_relative_to(base) or base.is_relative_to(folder)
        for base in (project, ROOT)), "Use a separate private host directory")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


class Session:
    """Local host trust boundary. No entry point for importing project answers."""
    def __init__(self, project, folder):
        project = project.absolute()
        require(project == project.resolve(), "Ambiguous project path")
        installed(project)
        self.root = project
        self.home = private_directory(folder, project)
        self.subject = identity([getpass.getuser(), sys.platform])
        self.project = identity([str(project), read_json(project, "Work/project.json")["id"]])

    def revision(self):
        installed(self.root)
        access = access_scope(self.root)
        files = ["project", "review", "access", "policy"]
        if access == "owner_recorded":
            files.append("owner")
        digests = [sha(safe(self.root, "Work/"+p+".json")) for p in files]
        require(access_scope(self.root) == access, "Access source changed")
        return identity([PIN, sha(Path(__file__)), sha(ROOT/"ops/context.py"), access, digests])

    def _load(self):
        secret = safe(self.home, "host.key")
        state = safe(self.home, "decisions.json")
        if not secret.exists():
            require(not state.exists(), "Missing private host credential")
            with secret.open("xb") as stream:
                stream.write(secrets.token_bytes(32))
            if os.name != "nt":
                secret.chmod(0o600)
        key = secret.read_bytes()
        require(len(key)==32, "Invalid private host credential")
        rows = []
        if state.exists():
            packet = json.loads(state.read_bytes())
            rows = packet["rows"]
            require(isinstance(rows,list) and hmac.compare_digest(packet["mac"],mac(key,rows)),
                    "Host record changed")
        return key, state, rows

    def question(self, kind, target, scope, action, text, *, forget=False):
        """External operations are one-shot. Dedicated gates never enter the cache."""
        req = dict(subject=self.subject, project=self.project, target=target, scope=scope,
                   revision=self.revision(), action=action, question=text, kind=kind,
                   occasion=secrets.token_hex(16) if kind=="external" else "session")
        if kind in ("understanding","acceptance"):
            return dispatch(req, [], trusted=False, send=self._prompt, dedicated=self._gate)
        with exclusive(self.home,"questions"):
            key, path, rows = self._load()
            now = time.time_ns()
            history = []
            for row in rows:
                if row["request"]==req:
                    valid = row["issued"] <= now < row["expires"]
                    history.append(dict(row,active=valid and row["active"] and not forget))
            answers = []
            result = dispatch(req,history,trusted=True,send=lambda r:answers.append(self._prompt(r)),
                              dedicated=self._gate)
            if answers:
                answer = answers[0]
                require(req["revision"]==self.revision(), "Scope changed while answering")
                result.update(answer=answer)
                if kind!="external":
                    rows = [r for r in rows if r["request"]!=req]
                    rows.append(dict(request=req, answer=answer, origin="direct", active=True,
                                     binding=identity([req,answer]), issued=now,
                                     expires=now+86_400_000_000_000))
                    atomic(path,canonical(dict(rows=rows,mac=mac(key,rows))))
            return result

    @staticmethod
    def _gate(request):
        print("별도 수락 절차가 필요합니다. 이 호스트는 수락을 기록하지 않습니다.")

    @staticmethod
    def _prompt(request):
        require(sys.stdin.isatty(), "Interactive terminal required")
        answer = input(request["question"]+" [y/n] ").strip().lower()
        require(answer in ("y","n"), "No decision recorded")
        return answer


def main():
    p = argparse.ArgumentParser(description="현재 프로젝트의 조회 질문을 관리합니다.")
    p.add_argument("node")
    p.add_argument("--project",required=True,type=Path)
    p.add_argument("--vault",required=True,type=Path)
    p.add_argument("--forget",action="store_true",help="이번 선택을 다시 묻습니다.")
    args = p.parse_args()
    from now import describe
    session = Session(Path(os.path.abspath(args.project)),Path(os.path.abspath(args.vault)))
    result = session.question("answer", args.node, "now/details", "display",
                              "이 노드의 변경 지문을 자세히 표시할까요?", forget=args.forget)
    if not result["ask"]:
        print("저장한 표시 선택을 사용했습니다. 변경하려면 --forget을 사용하세요.")
    code, text = describe(session.root, args.node, details=result["answer"]=="y")
    print(text)
    return code


if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, TypeError, KeyError, EOFError, RuntimeError) as error:
        sys.exit("질문 보류 · "+str(error))
