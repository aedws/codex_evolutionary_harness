"""Exercise only the harness's disposable loopback wiki with real project files."""
import http.client
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit
from cli import require
from desk import create
from probe import digest, sha


def panel_tests(root):
    base=digest(root)
    path=root/"Wiki/objects.html"
    saved=sha(path)
    server,url=create(root,"MOD")
    target=urlsplit(url)
    worker=threading.Thread(target=server.serve_forever,daemon=True)
    worker.start()

    def request(data=None,origin=None,expected=200):
        conn=http.client.HTTPConnection(target.hostname,target.port,timeout=100)
        try:
            if data is None:conn.request("GET",target.path)
            else:
                conn.request("POST",target.path,json.dumps(data),
                             {"Content-Type":"application/json","Origin":origin or "http://"+target.netloc})
            response=conn.getresponse()
            raw=response.read().decode()
            require(response.status==expected,"Unexpected HTTP status "+str(response.status))
            if data is None:
                require("no-store" in response.getheader("Cache-Control"),"Cached session")
                raw=re.search('<script id="snapshot" type="application/json">(.*?)</script>',raw,re.S)[1]
            return json.loads(raw)
        finally:conn.close()
    try:
        initial=request()
        require(initial["actions"]==["check"] and initial["model"]["impact"]["release"]=="full_required","Invalid preview")
        for action in ("run","repair","shell"):
            request({"action":action,"token":initial["token"]},expected=409)
        body={"action":"check","token":initial["token"]}
        request(body,origin="null",expected=403)
        request({**body,"project":"other"},expected=409)
        checked=request(body)
        require(checked["result"]["ok"] and checked["result"]["status"]=="verified","Check failed")
        request(body,expected=409)
        require(digest(root)==base,"Read path wrote files")
        path.write_bytes(b"damaged")
        broken=request()
        require(broken["actions"]==["repair"] and broken["result"] is None and
                broken["model"]["delivery"]=="blocked","Reload showed stale approval")
        request({"action":"check","token":checked["token"]},expected=409)
        path.write_bytes(b"different damage")
        request({"action":"repair","token":broken["token"]},expected=409)
        require(path.read_bytes()==b"different damage","Overwrote a new change")
        again=request()
        repair={"action":"repair","token":again["token"]}
        fixed=request(repair)
        require(fixed["actions"]==["check"] and sha(path)==saved,"Incomplete repair")
        request(repair,expected=409)
        require(fixed["model"]["run_head"]==initial["model"]["run_head"],"Repair changed execution log")
        require(request({"action":"check","token":fixed["token"]})["result"]["ok"],"Recovered check")
        return dict(checked=True,repaired=True,rechecked=True,attempts_blocked=9,read_only=True)
    finally:
        server.shutdown()
        server.server_close()
        worker.join(8)
