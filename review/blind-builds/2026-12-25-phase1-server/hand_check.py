"""Hand run (step 6) and scripted plugin replies the suite does not cover. Run from the package folder."""
import json, os, socket, subprocess, sys, threading, time
def free():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0)); return s.getsockname()[1]
def start(port, **env):
    e={k:v for k,v in os.environ.items() if not k.startswith("CAMEO_")}
    e.update(PYTHONPATH=os.path.abspath("../server"), CAMEO_BRIDGE_PORT=str(port), **env)
    return subprocess.Popen([sys.executable,"-S","-m","cameo_mcp_server"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=e)
n=0
def send(p, method, params=None):
    global n; n+=1
    p.stdin.write((json.dumps({"jsonrpc":"2.0","id":n,"method":method,"params":params or {}})+"\n").encode()); p.stdin.flush()
def rpc(p, method, params=None):
    send(p,method,params); return json.loads(p.stdout.readline())
def tool(p,toolname,**a):
    r=rpc(p,"tools/call",{"name":toolname,"arguments":a})["result"]
    print(toolname,a,"->","ERROR" if r["isError"] else "ok",json.dumps(r["structuredContent"])[:420]); return r["structuredContent"]
print("== by hand against the separately started fake plugin")
port=free()
fake=subprocess.Popen([sys.executable,"-m","fake_plugin","--scenario","sysml-project","--port",str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try: socket.create_connection(("127.0.0.1",port),1).close(); break
        except OSError: time.sleep(.1)
    p=start(port)
    print("initialize",rpc(p,"initialize",{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"hand","version":"0"}})["result"])
    p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); p.stdin.flush()
    print("tools/list",[t["name"] for t in rpc(p,"tools/list")["result"]["tools"]])
    tool(p,"cameo_status")
    root=tool(p,"cameo_get_project")["root_model_id"]
    pkg=tool(p,"cameo_create_element",type="Package",name="Hand é",parent_id=root)
    print("read back equal:",tool(p,"cameo_get_element",id=pkg["id"])==pkg)
    tool(p,"cameo_query_elements",parent_id=root)
    print("-- id 'query' (A-5)"); tool(p,"cameo_get_element",id="query")
    p.stdin.close(); print("server exit",p.wait(6))
finally:
    fake.terminate(); print("fake stopped",fake.wait(5))

print("== scripted replies the suite does not cover")
E=lambda d:json.dumps(d).encode()
routes=[["GET","/api/v1/status"],["GET","/api/v1/capabilities"],["GET","/api/v1/project"],["POST","/api/v1/elements"],["GET","/api/v1/elements/{id}"],["POST","/api/v1/elements/query"],["POST","/api/v1/elements/{id}/delete"]]
CAPS=E({"ok":True,"data":{"api_version":1,"min_client_api_version":1,"routes":[{"method":m,"path":q} for m,q in routes]}})
def http(status,body,length=None): return b"HTTP/1.1 %d X\r\nContent-Length: %d\r\n\r\n"%(status,length or len(body))+body
def scripted(reply, caps=http(200,CAPS)):
    ls=socket.create_server(("127.0.0.1",0)); hits=[]
    def one(c):
        head=c.recv(65536); hits.append(head)
        parts=[caps] if head.startswith(b"GET /api/v1/capabilities ") else reply
        try:
            for x in parts:
                if isinstance(x,(int,float)): time.sleep(x)
                else: c.sendall(x)
            c.close()
        except OSError: pass
    def loop():
        while True:
            c,_=ls.accept(); threading.Thread(target=one,args=(c,),daemon=True).start()
    threading.Thread(target=loop,daemon=True).start()
    return ls.getsockname()[1],hits
for name,reply in {"body cut short":[http(200,b'{"ok"',99)],"headers cut short":[b"HTTP/1.1 200 OK\r\nContent-Le"],
  "closed at once":[],"not HTTP":[b"SSH-2.0-x\r\n\r\n"],"plugin TIMEOUT":[http(504,E({"ok":False,"error":{"code":"TIMEOUT","message":"m","details":{"started":True}}}))],
  "dribble past the limit":[b"HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\n"]+[0.3,b"x"]*20}.items():
    port,hits=scripted(reply); p=start(port,CAMEO_BRIDGE_WRITE_TIMEOUT_S="1.5"); print("--",name)
    t=time.monotonic(); tool(p,"cameo_create_element",type="Class",name="c",parent_id="p"); print("   %.1f s, requests %d"%(time.monotonic()-t,len(hits)))
    p.stdin.close(); p.wait(6)
print("-- request head sent:",hits[-1])
port,hits=scripted([],caps=http(500,E({"ok":False,"error":{"code":"INTERNAL_ERROR","message":"m","details":{}}})))
p=start(port); print("-- failure envelope from capabilities (A-1)"); tool(p,"cameo_get_project"); p.stdin.close(); p.wait(6)
for delay in (1,20):
    port,_=scripted([delay,http(200,b'{"ok":true,"data":{}}')]); p=start(port); print("-- stdin closed with a",delay,"s request running")
    send(p,"tools/call",{"name":"cameo_get_project"}); time.sleep(.5); t=time.monotonic(); p.stdin.close(); out=p.stdout.read(); print("   exit",p.wait(9),"after %.1f s, reply delivered: %s"%(time.monotonic()-t,bool(out)))
print("-- malformed input"); p=start(free())
for line in (b'nope',b'[]',b'{"jsonrpc":"2.0","id":null,"method":"ping"}',b'{"jsonrpc":"2.0","id":1}',b'\xff',b'{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"cameo_status","arguments":null}}'):
    p.stdin.write(line+b"\n"); p.stdin.flush(); print("  ",line,p.stdout.readline())
p.stdin.close(); print("exit",p.wait(6))
