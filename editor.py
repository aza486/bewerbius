"""Persistent, local template editor. Existing low-level engine API stays compatible."""
import json, math, os, tempfile, re
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt
import pymupdf as pdf
from pdf_engine import analyze, render, open_pdf, PDFError, areas_conflict
from resume_sections import ResumeCategory, permits_edit, suggestions, classify_candidates

router=APIRouter(prefix='/editor')
FIELDS=('company_name','company_address','company_recipient','company_street','company_postal_city','job_title','salutation','closing','date','applicant_name','applicant_email','applicant_phone','applicant_address')
# Legacy split mappings remain usable; new templates use one address block.
REQUIRED_FIELDS=('company_name','company_address','job_title','salutation','date')

def readiness(c):
    required=REQUIRED_FIELDS if c.document_type=='cover_letter' else ()
    assigned={r.field for r in c.rules if r.mode=='field'}
    if 'company_recipient' in assigned: assigned.update(('company_name','company_address'))
    if {'company_street','company_postal_city'} <= assigned: assigned.add('company_address')
    missing=[f for f in required if f not in assigned]
    return dict(ready=not missing,required_fields=list(required),assigned_fields=sorted(assigned),missing_fields=missing)

class Rule(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    block_id:str=Field(pattern=r'^p\d+-b\d+$')
    mode:Literal['locked','manual','field','adapt','generate']='locked'
    label:str=Field(default='',max_length=120)
    resume_category:ResumeCategory|None=None
    area:tuple[float,float,float,float]|None=None
    field:str=Field(default='',max_length=60)
    instruction:str=Field(default='',max_length=2000)
    manual_text:str=Field(default='',max_length=20000)
    min_font_scale:float=Field(default=1,ge=.85,le=1)
    allow_font_fallback:bool=False
class Configuration(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=120)
    # Legacy 'other' remains readable; only the two supported types can be saved.
    document_type:Literal['cover_letter','resume','other']='cover_letter'
    rules:list[Rule]=Field(max_length=3000)
    splits:dict[str,list[StrictInt]]=Field(default_factory=dict,max_length=3000)
    resume_grouping:bool=False
class SplitPreview(BaseModel):
    model_config=ConfigDict(extra='forbid')
    splits:dict[str,list[StrictInt]]=Field(max_length=3000)
    resume_grouping:bool=False
class ResumeAIRequest(SplitPreview):
    consent:bool=False
class Trial(BaseModel):
    model_config=ConfigDict(extra='forbid')
    replacements:dict[str,str]=Field(default_factory=dict,max_length=200)

def data_dir():
    import server
    return server.DATA

def original(tid):
    import server
    return server.get_data(tid)

def safe_id(tid):
    if not re.fullmatch('[a-f0-9]{64}',tid): raise HTTPException(404,'Vorlage nicht gefunden.')
    return tid

def config_path(tid): return data_dir()/(safe_id(tid)+'.json')
def info(tid,splits=None,*,resume_grouping=None):
    if splits is None:
        c=Configuration.model_validate(read_config(tid))
        splits=c.splits
        if resume_grouping is None: resume_grouping=c.document_type=='resume' and c.resume_grouping
    try: return analyze(original(tid),splits,resume_grouping=bool(resume_grouping))
    except PDFError as e: raise HTTPException(422,e.problem)

def index(a): return {b['id']:(p,b) for p in a['pages'] for b in p['blocks']}
def default_config(tid): return {'name':'Vorlage '+tid[:8],'document_type':'cover_letter','rules':[],'splits':{}}
def read_config(tid):
    path=config_path(tid)
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default_config(tid)

def err(code,message,bid=None): raise HTTPException(422,dict(code=code,message=message,block_id=bid))

def validate_config(c,a):
    if c.resume_grouping and c.document_type!='resume': err('invalid_resume_grouping','Nur Lebensläufe unterstützen die Aufzählungsgruppierung.')
    idx=index(a); used=set(); areas=[]
    for r in c.rules:
        bid=r.block_id
        if bid not in idx or bid in used: err('invalid_block','Unbekannter oder doppelter Bereich.',bid)
        used.add(bid); p,b=idx[bid]
        if c.document_type=='resume' and not permits_edit(r.resume_category, r.mode, b['text']):
            err('resume_protected','Lebenslauf: Nur ausdrücklich zugeordnete Beschreibungen dürfen bearbeitet werden. Fakten und gemischte Bereiche bleiben gesperrt.',bid)
        if c.document_type!='resume' and r.resume_category is not None:
            err('invalid_resume_category','Lebenslaufkategorien sind nur für Lebensläufe zulässig.',bid)
        if r.mode=='locked': continue
        if not b['editable']: err('locked_block','Dieser Bereich ist technisch gesperrt.',bid)
        if r.mode=='field' and r.field not in FIELDS: err('invalid_field','Bitte gültiges dynamisches Feld wählen.',bid)
        area=pdf.Rect(r.area or b['area']); old=pdf.Rect(b['bbox'])
        if not all(math.isfinite(x) for x in area) or area.is_empty or not pdf.Rect(0,0,p['width'],p['height']).contains(area) or not (area+(-.001,-.001,.001,.001)).contains(old): err('invalid_area','Fläche muss Originaltext enthalten und auf der Seite liegen.',bid)
        for ob in p['blocks']:
            if ob['id']!=bid and areas_conflict(area,b,ob['bbox'],ob,max(.02,b['font_size']*.01)): err('area_collision','Fläche überschneidet anderen Text.',bid)
        for pg,other,ob in areas:
            if pg==p['page'] and areas_conflict(area,b,other,ob): err('area_collision','Bearbeitungsflächen überschneiden sich.',bid)
        areas.append((p['page'],area,b))
    return c

def atomic(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',encoding='utf-8',delete=False) as f:
        json.dump(value,f,ensure_ascii=False,indent=2); tmp=Path(f.name)
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)

@router.get('/templates')
def list_templates():
    out=[]
    for p in sorted(data_dir().glob('*.pdf'),key=lambda p:p.stat().st_mtime,reverse=True):
        if not re.fullmatch('[a-f0-9]{64}',p.stem): continue
        c=read_config(p.stem); out.append(dict(template_id=p.stem,name=c['name'],document_type=c['document_type']))
    return out
@router.get('/templates/{tid}/config')
def get_config(tid:str):
    original(tid); return read_config(tid)
@router.get('/requirements')
def requirements(): return {'cover_letter':list(REQUIRED_FIELDS)}

@router.get('/templates/{tid}/readiness')
def template_readiness(tid:str):
    c=Configuration.model_validate(read_config(tid))
    return readiness(validate_config(c,info(tid,c.splits,resume_grouping=c.resume_grouping)))

@router.put('/templates/{tid}/config')
def set_config(tid:str,c:Configuration):
    if c.document_type not in ('cover_letter','resume'):
        err('invalid_document_type','Bitte Anschreiben oder Lebenslauf als Dokumenttyp wählen.')
    validate_config(c,info(tid,c.splits,resume_grouping=c.resume_grouping)); value=c.model_dump(mode='json')
    if not value['resume_grouping']: value.pop('resume_grouping')
    for rule in value['rules']:
        if rule['resume_category'] is None: rule.pop('resume_category')
    atomic(config_path(tid),value); return value

@router.post('/templates/{tid}/resume-suggestions')
def resume_suggestions(tid:str,body:SplitPreview):
    # Read-only suggestions also work for unsaved document type / split changes.
    return {'suggestions':suggestions(info(tid,body.splits,resume_grouping=body.resume_grouping))}

@router.get('/resume-ai-status')
def resume_ai_status():
    from applications import settings
    return {'configured':settings('BEWERBIUS_RESUME_N8N_URL') is not None}

@router.post('/templates/{tid}/resume-ai-suggestions')
def resume_ai_suggestions(tid:str,body:ResumeAIRequest):
    from applications import settings, call_n8n, BUSY
    if not body.consent: err('consent_required','Bitte der Übermittlung ausgewählter Lebenslauftexte an n8n und OpenAI zustimmen.')
    cfg=settings('BEWERBIUS_RESUME_N8N_URL')
    if cfg is None: raise HTTPException(503,dict(code='resume_not_configured',message='Der separate Lebenslauf-Webhook ist noch nicht eingerichtet. Lokale Vorschläge sind weiterhin verfügbar.'))
    if not BUSY.acquire(blocking=False): raise HTTPException(409,dict(code='busy',message='Eine KI-Anfrage läuft bereits.'))
    try:
        try:
            return {'suggestions':classify_candidates(info(tid,body.splits,resume_grouping=body.resume_grouping),lambda payload:call_n8n(payload,config=cfg))}
        except ValueError as exc:
            code=str(exc)
            if code=='resume_too_large': err(code,'Zu viele oder zu lange Textbereiche für eine KI-Klassifizierung. Lokale Vorschläge verwenden.')
            raise HTTPException(502,dict(code='resume_classification_failed',message='Ungültige KI-Klassifizierung. Keine Zuordnung übernommen.'))
    finally:
        BUSY.release()

@router.post('/templates/{tid}/split-preview')
def split_preview(tid:str,body:SplitPreview):
    return info(tid,body.splits,resume_grouping=body.resume_grouping)
@router.get('/templates/{tid}/pages/{page_number}.png')
def preview(tid:str,page_number:int):
    try:
        with open_pdf(original(tid)) as d:
            if not 1<=page_number<=len(d): raise HTTPException(404,'Seite nicht gefunden.')
            p=d[page_number-1]; scale=min(2.0,1800/max(p.rect.width,p.rect.height)); pix=p.get_pixmap(matrix=pdf.Matrix(scale,scale),alpha=False,annots=False)
            return Response(pix.tobytes('png'),media_type='image/png',headers={'Cache-Control':'no-store'})
    except PDFError as e: raise HTTPException(422,e.problem)

def trial_edits(tid,trial,c=None):
    c=c or Configuration.model_validate(read_config(tid)); a=info(tid,c.splits,resume_grouping=c.resume_grouping); c=validate_config(c,a); rules={r.block_id:r for r in c.rules}; idx=index(a)
    for bid,text in trial.replacements.items():
        if bid not in rules or rules[bid].mode=='locked' or not idx[bid][1]['editable']: err('locked_block','Nicht zur Bearbeitung freigegeben.',bid)
        if len(text)>20000: err('invalid_text','Text zu lang.',bid)
    edits=[]
    for bid,r in rules.items():
        if r.mode=='locked': continue
        text=trial.replacements.get(bid,r.manual_text if r.mode=='manual' else None)
        if text is None: continue
        if text==idx[bid][1]['text']: continue
        edits.append(dict(block_id=bid,text=text,area=r.area or idx[bid][1]['area'],min_font_scale=r.min_font_scale,allow_font_fallback=r.allow_font_fallback))
    if len(edits)>200: err('too_many_edits','Maximal 200 Änderungen pro PDF.')
    return edits
@router.post('/templates/{tid}/preflight')
def editor_preflight(tid:str,trial:Trial):
    try:
        c=Configuration.model_validate(read_config(tid))
        _,report=render(original(tid),trial_edits(tid,trial,c),c.splits,resume_grouping=c.document_type=='resume' and c.resume_grouping); return {'ok':True,'blocks':report}
    except PDFError as e: return {'ok':False,'problem':e.problem}
@router.post('/templates/{tid}/render')
def editor_render(tid:str,trial:Trial):
    try:
        c=Configuration.model_validate(read_config(tid))
        data,_=render(original(tid),trial_edits(tid,trial,c),c.splits,resume_grouping=c.document_type=='resume' and c.resume_grouping)
    except PDFError as e: raise HTTPException(422,e.problem)
    return Response(data,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="application.pdf"','Cache-Control':'no-store'})
