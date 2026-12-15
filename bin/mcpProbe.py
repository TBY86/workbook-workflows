import json,subprocess,sys,os,select,time
cfgf,cwd=sys.argv[1],sys.argv[2]
cfg=json.loads(os.path.expandvars(open(cfgf).read()))
for name,c in cfg.items():
    if c.get('type')=='http': print(f'{name:32} http {c["url"]} (not probed)'); continue
    env=dict(os.environ,**c.get('env',{}))
    t0=time.time()
    try:
        p=subprocess.Popen([c['command']]+c.get('args',[]),cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def send(o): p.stdin.write(json.dumps(o)+'\n'); p.stdin.flush()
        def recv(want,timeout=40):
            end=time.time()+timeout
            while time.time()<end:
                r,_,_=select.select([p.stdout],[],[],1)
                if r:
                    line=p.stdout.readline()
                    if not line: return None
                    try:
                        m=json.loads(line)
                        if m.get('id')==want: return m
                    except: pass
                elif p.poll() is not None: return None
            return 'timeout'
        send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"probe","version":"0"}}})
        r=recv(1)
        if not isinstance(r,dict):
            err=p.stderr.read()[-300:] if p.poll() is not None else ''
            print(f'{name:32} FAIL init ({r}) {err.strip()[:250]}'); p.kill(); continue
        send({"jsonrpc":"2.0","method":"notifications/initialized"})
        send({"jsonrpc":"2.0","id":2,"method":"tools/list"})
        t=recv(2)
        tools=[x['name'] for x in t['result']['tools']] if isinstance(t,dict) and 'result' in t else t
        print(f'{name:32} OK {time.time()-t0:4.1f}s tools={tools}'[:400])
        p.kill()
    except Exception as e: print(f'{name:32} FAIL {e}')
