"""Call one tool on one MCP server from an mcp/*.json config. Usage: mcpCall.py CONFIG SERVER TOOL '{json args}' [cwd]"""
import json, os, select, subprocess, sys, time
cfg, name, tool, args = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
cwd = sys.argv[5] if len(sys.argv) > 5 else os.getcwd()
c = json.loads(os.path.expandvars(open(cfg).read()))[name]  # ${HOME} in workbook .archon/mcp files
p = subprocess.Popen([c['command']] + c.get('args', []), cwd=cwd, env=dict(os.environ, **c.get('env', {})),
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
def send(o): p.stdin.write(json.dumps(o) + '\n'); p.stdin.flush()
def recv(i, t=120):
    end = time.time() + t
    while time.time() < end:
        if select.select([p.stdout], [], [], 1)[0]:
            line = p.stdout.readline()
            if not line: break
            try:
                m = json.loads(line)
                if m.get('id') == i: return m
            except ValueError: pass
    return {'error': 'timeout or exit'}
send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "call", "version": "0"}}})
recv(1); send({"jsonrpc": "2.0", "method": "notifications/initialized"})
send({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": tool, "arguments": args}})
r = recv(2); p.kill()
print(json.dumps(r.get('result', r), ensure_ascii=False)[:int(os.environ.get('MAXOUT', '1500'))])
