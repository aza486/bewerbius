import argparse,json,sys
from pathlib import Path
from pdf_engine import analyze,render,PDFError
from server import Edit
from pydantic import TypeAdapter
p=argparse.ArgumentParser(description='PDF-Engine Phase 1')
s=p.add_subparsers(dest='cmd',required=True)
for cmd in ['analyze','preflight','render']:
    q=s.add_parser(cmd); q.add_argument('pdf',type=Path)
    if cmd!='analyze': q.add_argument('edits',type=Path)
    if cmd=='render': q.add_argument('output',type=Path)
args=p.parse_args()
try:
    data=args.pdf.read_bytes()
    if args.cmd=='analyze': print(json.dumps(analyze(data),ensure_ascii=False,indent=2))
    else:
        edits=TypeAdapter(list[Edit]).validate_json(args.edits.read_text())
        result,report=render(data,[e.model_dump(exclude_none=True) for e in edits])
        if args.cmd=='render':
            if args.pdf.resolve()==args.output.resolve(): raise ValueError('Originaldatei darf nicht überschrieben werden.')
            args.output.write_bytes(result)
        print(json.dumps({'ok':True,'blocks':report},ensure_ascii=False,indent=2))
except (PDFError,ValueError,OSError) as e:
    print(json.dumps({'ok':False,'problem':getattr(e,'problem',{'message':str(e)})},ensure_ascii=False),file=sys.stderr); sys.exit(1)
