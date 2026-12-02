"""Exercise the local API using only fictional demo data and Python stdlib."""
import argparse,json,urllib.request
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('--url',default='http://127.0.0.1:18084'); p.add_argument('--output',default='phase1-test.pdf'); a=p.parse_args()
root=Path(__file__).parent
base=a.url.rstrip('/')
def call(path,data=None,method=None,ctype='application/json'):
    if isinstance(data,dict): data=json.dumps(data).encode()
    r=urllib.request.Request(base+path,data=data,method=method,headers={'Content-Type':ctype})
    with urllib.request.urlopen(r,timeout=120) as res: return res.read()
print('Health:',json.loads(call('/health')))
info=json.loads(call('/analyze',(root/'examples/demo.pdf').read_bytes(),ctype='application/pdf'))
print('Erkannte Bereiche:',info['block_count'])
req={'template_id':info['template_id'],'edits':json.loads((root/'examples/edits.json').read_text())}
preflight=json.loads(call('/preflight',req)); print('Preflight:',preflight)
if not preflight['ok']: raise SystemExit(1)
out=call('/render',req); assert out.startswith(b'%PDF-')
Path(a.output).write_bytes(out); print('Erzeugte PDF:',Path(a.output).resolve())
