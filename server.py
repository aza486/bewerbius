"""Local PDF, editor, profile and application API."""
from pathlib import Path
import os,re,tempfile
from typing import Annotated
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from pdf_engine import analyze,render,PDFError,MAX_BYTES
from font_library import catalogue,save_font,delete_font,FontError,MAX_FONT_BYTES

VERSION='0.6.0-rc.1'
app=FastAPI(title='Bewerbius – PDF Engine',version=VERSION)
DATA=Path(os.environ.get('TEMPLATE_DIR','data/templates'))
class Edit(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    block_id: str=Field(pattern=r'^p\d+-b\d+$')
    text: str=Field(max_length=20000)
    area: tuple[float,float,float,float]|None=None
    min_font_scale: float=Field(default=1,ge=.85,le=1)
    allow_font_fallback: bool=False
class RenderRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    template_id: str=Field(pattern=r'^[a-f0-9]{64}$')
    edits: list[Edit]=Field(max_length=200)

def get_data(tid):
    if not re.fullmatch('[a-f0-9]{64}',tid): raise HTTPException(404,'Vorlage nicht gefunden.')
    path=DATA/(tid+'.pdf')
    if not path.is_file(): raise HTTPException(404,'Vorlage nicht gefunden.')
    return path.read_bytes()

def save(data):
    result=analyze(data); DATA.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=DATA,delete=False) as f: f.write(data); tmp=Path(f.name)
    try: os.replace(tmp,DATA/(result['template_id']+'.pdf'))
    finally: tmp.unlink(missing_ok=True)
    return result

@app.get('/health')
def health(): return {'ok':True,'version':VERSION,'phase':5}

@app.post('/analyze',openapi_extra={'requestBody':{'required':True,'content':{'application/pdf':{'schema':{'type':'string','format':'binary'}}}}})
async def upload(request:Request):
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>MAX_BYTES: raise HTTPException(413,'Maximal 20 MiB.')
    try: return await run_in_threadpool(save,bytes(data))
    except PDFError as e: raise HTTPException(422,e.problem)

@app.get('/fonts')
def fonts():
    return JSONResponse(catalogue(),headers={'Cache-Control':'no-store'})

@app.post('/fonts')
async def upload_font(request:Request):
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/octet-stream':
        raise HTTPException(415,'Bitte eine TTF/OTF-Datei als Binärdaten senden.')
    data=bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>MAX_FONT_BYTES: raise HTTPException(413,'Maximal 12 MiB je Schriftdatei.')
    try: return await run_in_threadpool(save_font,bytes(data))
    except FontError as e: raise HTTPException(422,dict(code='invalid_font',message=str(e))) from e

@app.delete('/fonts/{digest}')
def remove_font(digest:str):
    if not delete_font(digest): raise HTTPException(404,'Hochgeladene Schrift nicht gefunden.')
    return {'ok':True}

@app.get('/templates/{tid}')
def get_template(tid:str):
    from editor import info
    return info(tid)

@app.get('/templates/{tid}/pdf')
def get_original(tid:str): return Response(get_data(tid),media_type='application/pdf',headers={'Cache-Control':'no-store'})

@app.delete('/templates/{tid}')
def delete_template(tid:str):
    if not re.fullmatch('[a-f0-9]{64}',tid): raise HTTPException(404,'Vorlage nicht gefunden.')
    (DATA/(tid+'.pdf')).unlink(missing_ok=True)
    (DATA/(tid+'.json')).unlink(missing_ok=True)
    return {'ok':True}

def do_render(req):
    from editor import Configuration, read_config, info, validate_config, err
    c=Configuration.model_validate(read_config(req.template_id))
    if c.document_type=='resume':
        validate_config(c,info(req.template_id,c.splits,resume_grouping=c.resume_grouping))
        allowed={r.block_id for r in c.rules if r.mode in ('manual','adapt')}
        for edit in req.edits:
            if edit.block_id not in allowed:
                err('resume_protected','Lebenslauf: Textbereich nicht zur Bearbeitung freigegeben.',edit.block_id)
    return render(get_data(req.template_id),[e.model_dump(exclude_none=True) for e in req.edits],c.splits,resume_grouping=c.document_type=='resume' and c.resume_grouping)
@app.post('/preflight')
def preflight(req:RenderRequest):
    try:
        _,report=do_render(req); return {'ok':True,'blocks':report}
    except PDFError as e: return {'ok':False,'problem':e.problem}
@app.post('/render')
def generate(req:RenderRequest):
    try: data,_=do_render(req)
    except PDFError as e: raise HTTPException(422,e.problem)
    return Response(data,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="application.pdf"','Cache-Control':'no-store'})

# Local editor assets, no external scripts or fonts.
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from editor import router
app.include_router(router)
from profiles import router as profile_router
app.include_router(profile_router)
from applications import router as application_router, TRACE, LOG
from uuid import uuid4
import time
from fastapi.responses import JSONResponse
@app.middleware('http')
async def diagnostics(request,call_next):
    trace=uuid4().hex[:12]; token=TRACE.set(trace); started=time.monotonic()
    try:
        try: response=await call_next(request)
        except Exception as exc:
            # Never log exception bodies, profile data or credentials.
            LOG.error('bewerbius trace=%s unexpected=%s',trace,type(exc).__name__)
            response=JSONResponse({'detail':{'code':'internal_error','message':'Interner Fehler. Bitte Server-Logs prüfen.'}},status_code=500)
        response.headers['X-Bewerbius-Request-ID']=trace
        if request.url.path.startswith(('/applications','/resumes','/editor','/profiles','/analyze','/render','/preflight','/templates','/fonts')):
            LOG.info('bewerbius trace=%s method=%s route=%s status=%s duration_ms=%d',trace,request.method,getattr(request.scope.get('route'),'path','unknown'),response.status_code,int((time.monotonic()-started)*1000))
        return response
    finally: TRACE.reset(token)

app.include_router(application_router)
from resumes import router as resume_router
app.include_router(resume_router)
WEB=Path(__file__).resolve().parent/'web'
app.mount('/assets',StaticFiles(directory=WEB),name='assets')
@app.get('/',include_in_schema=False)
def editor_home():
    return FileResponse(WEB/'index.html',headers={'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"})
