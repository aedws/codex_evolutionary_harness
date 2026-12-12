"""Small, single-project local wiki. It never accepts shell text or filesystem paths."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from threading import Lock
import time
import webbrowser

from cli import require, contract, diagnose, guarded_influence, read_json, call, HERE
from records import sha, safe


def preview(root,key):
    model=diagnose(root,key)
    actions=[]
    state=model["next"]["state"]
    if state=="valid":
        plan=read_json(root,"Work/project.json")
        model["impact"]=guarded_influence(plan,key)
        model["limits"]={k:contract(plan,k)["UNKNOWN"] for k in model["impact"]["full"]}
        require(call(root,"check")["snapshot"]==model["snapshot"] and
                plan==read_json(root,"Work/project.json"),"Changed preview")
        actions=["check"]
    elif state=="damaged":
        plan=read_json(root,"Work/project.json")
        require(any(n["id"]==key for n in plan["objects"]),"Unknown node")
        actions=["repair"]
    model["derived"]={}
    for file in ("Wiki/objects.html","Work/projection.json"):
        loc=safe(root,file)
        model["derived"][file]=sha(loc) if loc.is_file() else None
    return model,actions


def public(value,root):
    if isinstance(value,str):
        return value.replace(str(root),"<project>").replace(str(Path.home()),"<home>")
    if isinstance(value,dict):return {k:public(v,root) for k,v in value.items()}
    if isinstance(value,list):return [public(v,root) for v in value]
    return value


class Session:
    def __init__(self,root,key):
        self.root=root
        self.key=key
        self.lock=Lock()
        self.token=None

    def refresh(self,result=None):
        self.token=secrets.token_hex(24)
        model,actions=preview(self.root,self.key)
        self.raw=model
        self.payload=public(dict(token=self.token,model=model,actions=actions,result=result),self.root)
        return self.payload

    def submit(self,data):
        require(isinstance(data,dict) and set(data)=={"action","token"},"Invalid request")
        require(self.lock.acquire(blocking=False),"Request already active")
        try:
            require(self.token and isinstance(data["token"],str) and secrets.compare_digest(data["token"],self.token),
                    "Expired preview")
            name=data["action"]
            if name=="refresh":return self.refresh()
            require(name in ("check","repair") and name in self.payload["actions"],"Action not available")
            self.token=secrets.token_hex(24)
            current,available=preview(self.root,self.key)
            require(current==self.raw and name in available,"Project changed. Refresh the preview.")
            head=current["run_head"]
            if name=="repair":
                call(self.root,"repair",head["hash"])
            checked=call(self.root,"check")
            require(checked["status"]=="verified" and call(self.root,"head")==head,"Head moved")
            result=dict(action=name,ok=True,message="생성 문서를 복원하고 현재 판을 확인했습니다." if name=="repair"
                        else "현재 판의 근거와 위키가 일치합니다.",run_head=head,
                        snapshot=checked["snapshot"],status=checked["status"],results=checked["results"])
            return self.refresh(result)
        finally:self.lock.release()


def create(root,key):
    session=Session(root,key)
    template=(HERE/"panel.html").read_text("utf8")
    require(template.count("__SNAPSHOT__")==1,"Invalid wiki template")
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def emit(self,status,payload,html=False):
            if html:
                js=json.dumps(payload,ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
                content=template.replace("__SNAPSHOT__",js).replace("<script>",'<script nonce="'+nonce+'">')
            else:content=json.dumps(payload,ensure_ascii=False)
            data=content.encode("utf8")
            self.send_response(status)
            self.send_header("Content-Type",("text/html" if html else "application/json")+"; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                             "form-action 'none'; script-src 'nonce-"+nonce+"'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; img-src data:")
            self.end_headers()
            self.wfile.write(data)

        def accepts(self):
            return self.path==path and self.headers.get_all("Host")==[host]

        def do_GET(self):
            if not self.accepts():return self.emit(404,{"error":"Unknown session"})
            with session.lock:
                # Reloading the browser must not revive a past success.
                self.emit(200,session.refresh(),True)

        def do_POST(self):
            if not self.accepts() or self.headers.get_all("Origin")!=[origin]:
                return self.emit(403,{"error":"Unknown origin"})
            if self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding"):
                return self.emit(415,{"error":"JSON required"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                require(0<size<=512,"Bad length")
                data=json.loads(self.rfile.read(size))
                payload=session.submit(data)
            except (ValueError,TypeError,KeyError,OSError,RuntimeError,TimeoutError):
                return self.emit(409,{"error":"요청을 실행할 수 없습니다. 새로고침 후 현재 상태를 확인하세요."})
            self.emit(200,payload)
    http=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    path="/wiki/"+secrets.token_hex(18)
    nonce=secrets.token_hex(18)
    host="127.0.0.1:"+str(http.server_port)
    origin="http://"+host
    return http,origin+path


def serve(root,key,launch):
    server,url=create(root,key)
    with server:
        print(url,flush=True)
        if launch:webbrowser.open(url)
        server.timeout=1
        end=time.monotonic()+900
        try:
            while time.monotonic()<end:server.handle_request()
        except KeyboardInterrupt:pass
    return 0
