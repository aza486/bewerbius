"""CV optimization: explicit permissions, local evidence and verified PDF export."""
import base64
from collections import Counter
import hashlib
import json
import re
from typing import Annotated
import pymupdf as pdf
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from editor import Configuration, read_config, original, index, validate_config
from pdf_engine import analyze, render, measure_candidates, PDFError
from resume_sections import BULLET, suggest_category, EDITABLE
from applications import BUSY, settings, call_n8n, get_profile, invalid_chars, event

router=APIRouter(prefix='/resumes', tags=['resumes'])
Text=Annotated[str,Field(min_length=1,max_length=20000)]

class Optimize(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,str_strip_whitespace=True)
    template_id:str=Field(pattern=r'^[a-f0-9]{64}$')
    job:str=Field(min_length=80,max_length=18000)
    notes:str=Field(default='',max_length=4000)
    url:str=Field(default='',max_length=2000)
    consent:bool=False

class Review(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    template_id:str=Field(pattern=r'^[a-f0-9]{64}$')
    fingerprint:str=Field(pattern=r'^[a-f0-9]{64}$')
    replacements:dict[str,Text]=Field(max_length=50)
    page:int=Field(default=1,ge=1,le=20)
    confirmed:bool=False

def fail(code,message,status=422,**extra):
    event('resume_rejected',code=code,status=status)
    raise HTTPException(status,dict(code=code,message=message,**extra))

def snapshot(tid):
    cfg=Configuration.model_validate(read_config(tid))
    if cfg.document_type!='resume': fail('document_type','Bitte eine gespeicherte Lebenslaufvorlage wählen.')
    data=original(tid)
    try: a=analyze(data,cfg.splits,resume_grouping=cfg.resume_grouping)
    except PDFError as exc: raise HTTPException(422,exc.problem)
    validate_config(cfg,a)
    idx=index(a)
    active={r.block_id:r for r in cfg.rules if r.mode=='adapt'}
    if not active: fail('no_resume_blocks','Bitte mindestens eine Beschreibung im Vorlageneditor zur KI-Anpassung freigeben und speichern.')
    if len(active)>50: fail('too_many_resume_blocks','Maximal 50 KI-Bereiche pro Lebenslauf.')
    h=hashlib.sha256(data)
    h.update(cfg.model_dump_json().encode())
    return data,cfg,idx,active,h.hexdigest()

def matched_skills(profile,text):
    # Only existing literal skill names are relevance hints, not new claims.
    names=[]
    for skill in profile.get('skills',[]):
        name=skill.get('name','')
        if name and len(name)<=200 and re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text,re.I) and name not in names:
            names.append(name)
    return names[:50]

def bullet_shape(text):
    return [m.group().strip() if (m:=BULLET.match(line)) else '' for line in text.splitlines()]

def numbers(text):
    return Counter(re.findall(r'\d+(?:[.,]\d+)*',text))

def skill_entries(text):
    # Preserve the heading and literal entries in recognizable skill lists.
    match=re.match(r'^([^:\n]{1,60}:\s*)?(.*)$',text,re.S)
    if not match: return None
    heading,body=match.groups()
    entries=[s.strip() for s in re.split(r'[,;·|\n]',body) if s.strip()]
    return (heading or '').strip(),Counter(entries)

def safe_text(old,new,category,skills=()):
    if not isinstance(new,str) or not new.strip() or len(new)>20000 or invalid_chars(new,True):
        return False
    if old==new: return True
    if numbers(old)!=numbers(new): return False
    before=bullet_shape(old); after=bullet_shape(new)
    if any(before) or any(after):
        if before!=after: return False
    # Reject introduction of recognizable protected facts, even if a model proposes them.
    if suggest_category(new) not in EDITABLE | {'unknown'}: return False
    if category=='skills' and skill_entries(old)!=skill_entries(new): return False
    for name in skills:
        if not re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',new,re.I): return False
    return True

def edit_for(rule,block,text):
    # Preserve original font size unless user explicitly allowed reduction.
    # No exact line-count forcing for prose; bullet lists use exact lines to avoid losing indentation.
    edit=dict(block_id=rule.block_id,text=text,area=rule.area or block['area'],
              min_font_scale=rule.min_font_scale,allow_font_fallback=rule.allow_font_fallback)
    if any(bullet_shape(block['text'])):
        edit.update(target_lines=block['line_count'],wrap_width=block['bbox'][2]-block['bbox'][0])
    return edit

def parse_reply(reply,expected):
    if reply.get('version')!=1 or reply.get('action')!='optimize_resume' or not isinstance(reply.get('blocks'),list):
        fail('invalid_resume_reply','Ungültige Antwort des Lebenslauf-Workflows. Bitte aktuellen Workflow importieren.',502)
    out={}
    for row in reply['blocks']:
        if not isinstance(row,dict) or set(row)!={'block_id','text','short_text','reason'}:
            fail('invalid_resume_reply','Ungültige KI-Blockantwort.',502)
        bid=row['block_id']
        if not isinstance(bid,str) or bid not in expected or bid in out:
            fail('invalid_resume_reply','Unerwartete oder doppelte KI-Block-ID.',502)
        if any(not isinstance(row[k],str) or not row[k].strip() or len(row[k])>(1000 if k=='reason' else 20000) or invalid_chars(row[k],True) for k in ('text','short_text','reason')):
            fail('invalid_resume_reply','Ungültiger KI-Text.',502)
        out[bid]=row
    if set(out)!=set(expected): fail('invalid_resume_reply','KI-Antwort enthält nicht alle Blöcke.',502)
    return out

@router.get('/status')
def status():
    return JSONResponse({'configured':settings('BEWERBIUS_RESUME_N8N_URL') is not None},headers={'Cache-Control':'no-store'})

@router.post('/optimize')
def optimize(req:Optimize):
    if not req.consent: fail('consent_required','Bitte der Datenübermittlung an n8n und OpenAI zustimmen.')
    if len(req.job.strip())<80 or invalid_chars(req.job,True) or invalid_chars(req.notes,True): fail('invalid_job','Bitte eine gültige Stellenbeschreibung angeben.')
    if req.url:
        from urllib.parse import urlsplit
        try:
            u=urlsplit(req.url)
            valid=u.scheme in ('https','http') and bool(u.hostname) and not u.username and not u.password and not invalid_chars(req.url) and not any(ch.isspace() for ch in req.url)
            _=u.port
        except ValueError: valid=False
        if not valid: fail('invalid_url','Bitte eine gültige öffentliche Stellen-URL (HTTP/HTTPS) angeben.')
    config=settings('BEWERBIUS_RESUME_N8N_URL')
    if config is None: fail('resume_not_configured','Lebenslauf-Webhook fehlt. Bitte BEWERBIUS_RESUME_N8N_URL konfigurieren.',503)
    if not BUSY.acquire(blocking=False): fail('busy','Eine KI-Anfrage läuft bereits.',409)
    try:
        data,cfg,idx,active,fingerprint=snapshot(req.template_id)
        profile=get_profile()
        blocks=[]
        for bid,r in active.items():
            b=idx[bid][1]
            blocks.append(dict(block_id=bid,category=r.resume_category,text=b['text'],max_characters=min(20000,max(1,b['estimated_characters'])),matched_skills=matched_skills(profile,b['text']),instruction=r.instruction))
        payload=dict(version=1,action='optimize_resume',job=req.job,url=req.url,notes=req.notes,blocks=blocks)
        if len(json.dumps(payload,ensure_ascii=False).encode())>160000: fail('resume_too_large','Zu viele Textdaten für einen KI-Auftrag.')
        reply=parse_reply(call_n8n(payload,config=config),active)
        results=[]
        for block in blocks:
            bid=block['block_id']; r=active[bid]; b=idx[bid][1]; old=b['text']; row=reply[bid]
            candidates=list(dict.fromkeys(t.strip() for t in (row['text'],row['short_text']) if safe_text(old,t.strip(),r.resume_category,block['matched_skills']) and t.strip()!=old))
            selected=old; warning=''
            if candidates:
                try:
                    checks=measure_candidates(data,edit_for(r,b,old),candidates,cfg.splits,resume_grouping=cfg.resume_grouping)
                    for candidate,check in zip(candidates,checks):
                        if check['ok']:
                            selected=candidate
                            break
                except PDFError:
                    pass
            if selected==old:
                warning='Original beibehalten: kein sicher passender Änderungsvorschlag.'
            results.append(dict(block_id=bid,label=r.label or bid,category=r.resume_category,page=b['page'],original=old,text=selected,matched_skills=block['matched_skills'],reason=row['reason'] if selected!=old else '',warning=warning))
        event('resume_optimized',blocks=len(results),changed=sum(x['text']!=x['original'] for x in results))
        return JSONResponse(dict(template_id=req.template_id,fingerprint=fingerprint,blocks=results,page_count=len(idx and {p['page'] for p,b in idx.values()} or [])),headers={'Cache-Control':'no-store'})
    finally:
        BUSY.release()

def render_review(req):
    data,cfg,idx,active,fingerprint=snapshot(req.template_id)
    if req.fingerprint!=fingerprint: fail('resume_stale','Die Vorlage wurde geändert. Bitte neu optimieren.',409)
    if set(req.replacements)-set(active): fail('resume_protected','Nicht freigegebener Textbereich.')
    profile=get_profile()
    edits=[]
    for bid,text in req.replacements.items():
        r=active[bid]; b=idx[bid][1]
        if text==b['text']: continue
        if not safe_text(b['text'],text,r.resume_category,matched_skills(profile,b['text'])):
            fail('resume_fact_check','Text enthält nicht zulässige Fakten-, Zahlen-, Skill- oder Aufzählungsänderungen.',block_id=bid)
        edits.append(edit_for(r,b,text))
    try: output,report=render(data,edits,cfg.splits,resume_grouping=cfg.resume_grouping)
    except PDFError as exc: raise HTTPException(422,exc.problem)
    if len(output)>32*1024*1024: fail('output_too_large','PDF-Ausgabe zu groß.')
    return output,report

@router.post('/preview')
def preview(req:Review):
    output,report=render_review(req)
    with pdf.open(stream=output,filetype='pdf') as doc:
        if req.page>len(doc): fail('invalid_page','Seite nicht vorhanden.')
        p=doc[req.page-1]
        scale=min(1.5,1200/max(p.rect.width,p.rect.height))
        image=p.get_pixmap(matrix=pdf.Matrix(scale,scale),alpha=False,annots=False).tobytes('png')
        return JSONResponse(dict(ok=True,layout=report,page_count=len(doc),page=req.page,image_base64=base64.b64encode(image).decode('ascii')),headers={'Cache-Control':'no-store'})

@router.post('/export')
def export(req:Review):
    if not req.confirmed: fail('review_required','Bitte die inhaltliche Richtigkeit ausdrücklich bestätigen.')
    data,_=render_review(req)
    return Response(data,media_type='application/pdf',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="Bewerbius-Lebenslauf.pdf"'})
