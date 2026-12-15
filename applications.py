"""Local orchestration. n8n only returns text; Python owns permissions and PDF output."""
import base64, json, os, re, threading, logging, time
from contextvars import ContextVar
from uuid import uuid4
from typing import Literal
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from urllib.request import Request as URLRequest, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
import pymupdf as fitz
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from editor import Configuration, validate_config, read_config, info, index, original, readiness
from profiles import current
from pdf_engine import render, measure_candidates, PDFError, analyze

router=APIRouter(prefix='/applications', tags=['applications'])
MAX_REQUEST=64*1024
MAX_CONTEXT=256*1024
MAX_REPLY=1024*1024
MAX_PDF=32*1024*1024
MAX_REPAIRS_PER_BLOCK=4
MAX_REPAIRS_TOTAL=20
BUSY=threading.Lock()
PENDING={}  # one local draft, expires after 30 minutes or process restart
PENDING_TTL=1800
RESULTS={}
RESULT_TTL=3600
MAX_REVISION_REQUEST=1024*1024
LOG=logging.getLogger('uvicorn.error')
TRACE=ContextVar('bewerbius_trace',default='-')
STAGES={'Auftrag validieren','Recherche-Eingabe','Eingabe und Rechercheauftrag','02 · Recherche-Agent + Websuche','Recherche auswerten + Quellen sichern','PLZ-Nachrecherche vorbereiten','02b · PLZ-Nachrecherche (Websuche)','PLZ-Nachrecherche auswerten','Firmendaten finalisieren','Dynamischen Schreibauftrag vorbereiten','OpenAI · Anschreiben schreiben und prüfen','Generierung validieren','Gezielte Layout-Kürzung vorbereiten','OpenAI · Betroffenen Absatz kürzen','Kürzung validieren','Inhaltliche Qualitätsprüfung vorbereiten','OpenAI · Inhalt unabhängig prüfen','Qualitätsprüfung validieren'}
def event(stage,**fields):
    LOG.info('bewerbius trace=%s stage=%s %s',TRACE.get(),stage,' '.join(f'{k}={v}' for k,v in fields.items()))
def workflow_error(result):
    e=result.get('error') if isinstance(result,dict) else None
    if not isinstance(e,dict) or e.get('code')!='workflow_step_failed' or not isinstance(e.get('stage'),str) or e['stage'] not in STAGES: return
    detail=e.get('detail','')
    if not isinstance(detail,str) or len(detail)>2000 or not re.fullmatch(r'KI_BLOCK_MISMATCH erwartet=\d+ erhalten=\d+ fehlend=(?:p\d+-b\d+|-)(?:,p\d+-b\d+)* unerwartet=(?:(?:p\d+-b\d+|-)(?:,p\d+-b\d+)*|ungültige-ID)|KI_BLOCK_TEXT p\d+-b\d+|KI_BLOCK_FORMAT',detail): detail=''
    event('workflow_error',node=e['stage'],detail=detail or '-')
    fail('workflow_step_failed',f'n8n-Schritt fehlgeschlagen: {e["stage"]}. '+(detail+' · ' if detail else '')+'Bitte den betreffenden Node in n8n prüfen.',502,stage=e['stage'])


class Application(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,str_strip_whitespace=True)
    template_id:str=Field(pattern=r'^[a-f0-9]{64}$')
    job:str=Field(min_length=80,max_length=18000)
    url:str=Field(default='',max_length=2000)
    company:str=Field(default='',max_length=160)
    contact:str=Field(default='',max_length=160)
    job_title:str=Field(default='',max_length=200)
    salutation:str=Field(default='',max_length=200)
    company_address:str=Field(default='',max_length=401)
    company_street:str=Field(default='',max_length=200)
    company_postal_city:str=Field(default='',max_length=200)
    notes:str=Field(default='',max_length=4000)
    language:Literal['auto','de','en']='auto'
    consent:bool=False

def fail(code,message,status=422,**extra):
    event('rejected',code=code,status=status)
    raise HTTPException(status,dict(code=code,message=message,**extra))

def settings(url_var='BEWERBIUS_N8N_URL'):
    url=os.getenv(url_var,'').strip(); key=os.getenv('BEWERBIUS_WEBHOOK_TOKEN','').strip()
    try:
        u=urlsplit(url)
        valid=u.scheme in ('http','https') and u.hostname and not u.username and not u.password and not u.query and not u.fragment and '/webhook/' in u.path and '/webhook-test/' not in u.path
        _=u.port
    except ValueError: valid=False
    if not valid or len(key)<32 or not re.fullmatch(r'[A-Za-z0-9_-]+',key): return None
    return url,key

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def call_n8n(payload, *, config=None):
    cfg=config if config is not None else settings()
    if not cfg: fail('not_configured','n8n fehlt: Produktions-Webhook und Token in .env konfigurieren.',503)
    raw=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode()
    if len(raw)>MAX_CONTEXT: fail('context_too_large','Profil und Textbereiche sind zu umfangreich (max. 256 KiB pro KI-Auftrag).')
    url,key=cfg
    event('workflow_start',action=payload.get('action'),blocks=len(payload.get('blocks',[])))
    req=URLRequest(url,data=raw,headers={'Content-Type':'application/json','X-Bewerbius-Token':key,'X-Bewerbius-Request-ID':TRACE.get(),'Accept':'application/json'},method='POST')
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=600) as r:
            data=r.read(MAX_REPLY+1)
        if len(data)>MAX_REPLY: raise ValueError('oversize')
        result=json.loads(data)
        if not isinstance(result,dict): raise ValueError('not object')
        workflow_error(result)
        event('workflow_ok',action=payload.get('action'))
        return result
    except HTTPError as e:
        try: error_result=json.loads(e.read(16384))
        except (ValueError,OSError): error_result=None
        workflow_error(error_result)
        fail('workflow_http',f'n8n meldet HTTP {e.code}. Workflow-Aktivierung, Credentials und Ausführung prüfen.',502)
    except (URLError,TimeoutError,OSError,ValueError,RecursionError):
        fail('workflow_failed','n8n nicht erreichbar, Zeitlimit überschritten oder ungültige Antwort. Ausführung in n8n prüfen.',502)

def invalid_chars(value, multiline=False):
    return any((ord(c)<32 or 127<=ord(c)<=159 or 0xD800<=ord(c)<=0xDFFF or c=='\ufffd') and not (multiline and c in '\n\t') for c in value)

def clean_text(value,maxlen=20000,allow_empty=False,field='text'):
    if not isinstance(value,str) or len(value)>maxlen or invalid_chars(value,True) or (not allow_empty and not value.strip()):
        event('invalid_text',field=field,reason='invalid_type_length_or_character')
        fail('invalid_workflow_result',f'n8n lieferte einen ungültigen oder leeren Text ({field}).',502,field=field)
    return value.strip()

def research_value(research,key):
    value=research.get(key,'')
    if not isinstance(value,str) or len(value)>1000 or invalid_chars(value):
        event('research_field_invalid',field=key)
        return ''
    return value.strip()

def parse_blocks(reply,expected):
    rows=reply.get('blocks')
    if not isinstance(rows,list): fail('invalid_workflow_result','KI-Antwort enthält keine Blockliste.',502)
    actual={r.get('block_id') for r in rows if isinstance(r,dict) and isinstance(r.get('block_id'),str)}
    missing=sorted(expected-actual)
    extra=sorted(x for x in actual-expected if re.fullmatch(r'p\d+-b\d+',x))
    if len(rows)!=len(expected) or actual!=expected:
        event('blocks_mismatch',expected=len(expected),received=len(rows),missing=','.join(missing) or '-',extra=','.join(extra) or '-')
        fail('invalid_workflow_result',f'KI-Blöcke: erwartet {len(expected)}, erhalten {len(rows)}. Fehlend: {", ".join(missing) or "-"}. Unerwartet: {", ".join(extra) or "-"}.',502)
    out={}
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('block_id'),str) or row['block_id'] not in expected or row['block_id'] in out: fail('invalid_workflow_result','KI-Antwort enthält unbekannte, doppelte oder gesperrte Bereiche.',502)
        out[row['block_id']]=clean_text(row.get('text'),field=row['block_id'])
    return out

def get_profile():
    # current() validates stored profile and returns JSONResponse.
    value=json.loads(current().body)
    if value is None: fail('profile_missing','Bitte zuerst unter Mein Profil ein Kompetenzprofil speichern.')
    return value

def manual_address(req):
    if req.company_address.strip():
        lines=[v.strip() for v in req.company_address.splitlines() if v.strip()]
        if len(lines)!=2 or any(len(v)>200 or invalid_chars(v) for v in lines):
            fail('invalid_address','Anschrift bitte zweizeilig eingeben: Straße/Hausnummer, dann PLZ/Ort.')
        return tuple(lines)
    street,city=req.company_street.strip(),req.company_postal_city.strip()
    if invalid_chars(street) or invalid_chars(city): fail('invalid_address','Anschrift enthält ungültige Zeichen.')
    if bool(street)!=bool(city): fail('partial_address','Straße und PLZ/Ort bitte gemeinsam angeben.')
    return street,city

MONTHS=('Januar','Februar','März','April','Mai','Juni','Juli','August','September','Oktober','November','Dezember')
def format_date(de, day=None):
    day=day or datetime.now(ZoneInfo('Europe/Berlin')).date()
    return f'{day.day:02d}. {MONTHS[day.month-1]} {day.year}' if de else day.isoformat()

def subject(title,de):
    title=title.strip()
    if de:
        title=re.sub(r'^(?:Bewerbung\s+als\s+)+','',title,flags=re.I).strip()
        return 'Bewerbung als '+title
    return title

def application_email(job_title, salutation, company, applicant, language='de'):
    """Build a short draft from the final local field values, never an AI call."""
    def single(value): return ' '.join(value.split())
    title=single(job_title)
    greeting=single(salutation).rstrip(',! .')
    company=single(company)
    applicant=single(applicant)
    if language=='de':
        title=re.sub(r'^(?:Bewerbung\s+als\s+)+','',title,flags=re.I).strip()
        if greeting.casefold() in ('','sehr geehrte damen und herren','guten tag','hallo','dear hiring team'):
            greeting=f'Hallo {company}-Team' if company else 'Guten Tag'
        mail_subject='Bewerbung als '+title if title else 'Bewerbung'
        body=f'{greeting},\n\nhiermit bewerbe ich mich als {title}. Mein Anschreiben finden Sie im Anhang.\n\nMit freundlichen Grüßen'
        if not title: body=f'{greeting},\n\nhiermit bewerbe ich mich auf die ausgeschriebene Stelle. Mein Anschreiben finden Sie im Anhang.\n\nMit freundlichen Grüßen'
    else:
        title=re.sub(r'^(?:Application\s+(?:for|as)\s+)+','',title,flags=re.I).strip()
        if greeting.casefold() in ('','dear hiring team','dear sir or madam','hello','hi'):
            greeting=f'Hello {company} team' if company else 'Hello'
        mail_subject='Application for '+title if title else 'Application'
        body=f'{greeting},\n\nI would like to apply for the {title} position. Please find my cover letter attached.\n\nKind regards' if title else f'{greeting},\n\nI would like to apply for the advertised position. Please find my cover letter attached.\n\nKind regards'
    if applicant: body+='\n'+applicant
    return dict(subject=mail_subject,body=body)

def result_email(fields,language):
    return application_email(fields['job_title'],fields['salutation'],fields['company_name'],fields['applicant_name'],language)

def length_budget(block):
    original=len(' '.join(block['text'].split()))
    return original,max(1,round(original*1.10))

def text_length(text): return len(' '.join(text.split()))

# Determine greeting continuation from the actual template, not the order of AI blocks.
def greeting_continuation(idx,active):
    greetings=[r for r in active if r.mode=='field' and r.field=='salutation']
    if len(greetings)!=1: return None
    b=idx[greetings[0].block_id][1]; x,y=b['bbox'][0],b['bbox'][3]
    if b.get('split_parent'):
        sibling=next((v[1] for v in idx.values() if v[1].get('split_parent')==b['split_parent'] and v[1].get('split_start')==b['split_end']),None)
        if sibling: return sibling['id']
    candidates=[v[1] for v in idx.values() if v[1]['page']==b['page'] and v[1]['bbox'][1]>=y-.01 and abs(v[1]['bbox'][0]-x)<=max(4,b['font_size']*.75)]
    return min(candidates,key=lambda v:v['bbox'][1])['id'] if candidates else None

# Only unambiguous German grammatical openers are lowercased after a comma.
LOWER_OPENERS=set('als ich wir die der das ein eine einen einem einer mein meine meiner meinem meinen mir mich mit im in am an auf aus bei nach vor durch für über unter von zum zur besonders bereits dabei deshalb daher gleichzeitig während auch seit weil wenn da dass aktuell gerne gern vielen diese dieser dieses'.split())
def german_case(text,continuation=False):
    def start(m):
        prefix,word=m.groups()
        if continuation:
            if word.lower() in LOWER_OPENERS and (word.islower() or word.istitle()): word=word[0].lower()+word[1:]
        elif word.isalpha() and word.islower(): word=word[0].upper()+word[1:]
        return prefix+word
    text=re.sub(r'^([\s„“\"\']*)([^\W_]+)',start,text,count=1)
    # Conservative sentence-start fix after an unambiguous end of sentence.
    text=re.sub(r'(?<=[!?])\s+([^\W\d_]+)|(?<=\w{4}\.)\s+([^\W\d_]+)',lambda m: m.group(0) if (m.group(1) or m.group(2)) not in LOWER_OPENERS else m.group(0)[:-len(m.group(1) or m.group(2))]+(m.group(1) or m.group(2)).capitalize(),text)
    text=re.sub(r'\b[Vv]ielen dank\b',lambda m:m.group(0)[:-4]+'Dank',text)
    text=re.sub(r'\b(Ihre|Ihre[rnm]|meine[rnm]?) (zeit|aufmerksamkeit|bewerbung|berücksichtigung)\b',lambda m:m.group(1)+' '+m.group(2).capitalize(),text)
    text=re.sub(r'\b([Bb]erücksichtigung) meiner [Bb]ewerbung\b','Berücksichtigung meiner Bewerbung',text)
    return text

def pdf_typographic_hyphens(text):
    # U+2010 and U+2011 are typographic hyphens, not minus signs.
    # Convert only these variants; keep accents, mathematical symbols and
    # every other character intact so the font checks remain authoritative.
    return text.translate({0x2010: 0x002D, 0x2011: 0x002D})

def natural_style(text,language='de'):
    # Only generated prose, never company/contact data or protected text.
    # Preserve ordinary hyphens, negative signs and named technical terms.
    text=pdf_typographic_hyphens(text)
    text=re.sub(r'(?<=\d)\s*[xX×]\s*(?=\d)', ' × ',text)
    text=re.sub(r'(?<=\d)\s*[–—]\s*(?=\d)', ' bis ' if language=='de' else ' to ',text)
    text=re.sub(r'\s*[–—]\s*', ', ',text)
    return re.sub(r'\s+', ' ',text).strip()


def repair_targets(count,suggested,code):
    values=[max(1,round(suggested*f)) for f in (.88,1,1.12)]
    if code=='overflow': return [min(v,max(1,count-1)) for v in values]
    return [max(v,count+1) for v in values]


def select_repair(data,edit,old,variants,suggested,splits=None):
    # Deduplicate after local style/case normalization. The final full render
    # still validates all collisions, glyphs and protected text.
    variants=list(dict.fromkeys(variants))
    measurements=measure_candidates(data,edit,variants,splits)
    for text,measure in zip(variants,measurements):
        if measure['ok']: return text,measurements
    usable=[(t,m) for t,m in zip(variants,measurements) if m.get('code') in ('overflow','underflow')]
    if not usable: return old,measurements
    target=edit['target_lines']
    def score(pair):
        t,m=pair; lines=m.get('actual_lines'); widths=m.get('line_widths',[]); width=m.get('wrap_width',0)
        delta=abs(lines-target) if isinstance(lines,int) else 10000
        # Within the same line count, prefer measured total ink nearest a
        # naturally filled final line, then a different candidate.
        fill=abs(sum(widths)/width-(target-.3)) if width and widths else float('inf')
        return delta,fill,t==old,abs(text_length(t)-suggested)
    return min(usable,key=score)[0],measurements

def application_language(req,profile):
    """Resolve the output language once; free text supports common explicit requests."""
    if req.language in ('de','en'): return req.language
    notes=req.notes.casefold()
    en=r'\b(?:auf|in)\s+englisch\b|\b(?:auf|in)\s+english\b|\benglish\s+(?:cover letter|application|only)\b|\b(?:write|draft|compose)\b[^\n.]{0,80}\bin\s+english\b|^\s*(?:englisch|english)\s*[.!]?\s*$'
    de=r'\b(?:auf|in)\s+deutsch\b|\bin\s+german\b|\bgerman\s+(?:cover letter|application|only)\b|^\s*(?:deutsch|german)\s*[.!]?\s*$'
    english=bool(re.search(en,notes)); german=bool(re.search(de,notes))
    if english and german:
        fail('ambiguous_language','Bitte Deutsch oder Englisch im Sprachfeld eindeutig auswählen.')
    if english: return 'en'
    if german: return 'de'
    return profile.get('preferences',{}).get('language','de')

def effective_profile(profile,language):
    # Do not mutate the persistent profile or invalidate pending address snapshots.
    return {**profile,'preferences':{**profile.get('preferences',{}),'language':language}}

def english_greeting(value):
    raw=value.strip().rstrip(',').strip()
    if not raw or raw.casefold() in ('sehr geehrte damen und herren','guten tag','hallo','dear hiring team'):
        return 'Dear Hiring Team,'
    if re.match(r'^Dear\s+',raw,re.I): return raw+','
    m=re.match(r'^(?:Sehr geehrte Frau|Frau)\s+(.+)$',raw,re.I)
    if m: return 'Dear Ms '+m[1]+','
    m=re.match(r'^(?:Sehr geehrter Herr|Herr)\s+(.+)$',raw,re.I)
    if m: return 'Dear Mr '+m[1]+','
    raw=re.sub(r'^(?:Guten Tag|Hallo)\s+','',raw,flags=re.I)
    return 'Dear '+raw+','

def field_values(req,profile,research,title):
    p=profile.get('personal_information',{})
    de=application_language(req,profile)=='de'
    values={k:research_value(research,k) for k in ('company_name','company_street','company_postal_city','salutation')}
    if not values['salutation']: values['salutation']='Sehr geehrte Damen und Herren,' if de else 'Dear Hiring Team,'
    if req.company:
        if values['company_name'].casefold()!=req.company.casefold(): values.update(company_street='',company_postal_city='')
        values['company_name']=req.company.strip()
    if not values['company_name']: fail('missing_field','Kein gültiger Firmenname. Bitte Unternehmen manuell angeben.',missing_fields=['company_name'])
    street,city=manual_address(req)
    if street and city: values.update(company_street=street,company_postal_city=city)
    elif not values['company_street'] or not values['company_postal_city'] or not any(isinstance(x,str) and x.startswith('https://') and not invalid_chars(x) for x in (research.get('sources') if isinstance(research.get('sources'),list) else [])): values.update(company_street='',company_postal_city='')
    values['company_address']='\n'.join(filter(None,[values['company_street'],values['company_postal_city']]))
    values['company_recipient']='\n'.join((values['company_name'],values['company_address'])) if values['company_address'] else ''
    if req.salutation: values['salutation']=req.salutation.strip()
    elif not de: values['salutation']=english_greeting(req.contact or values['salutation'])
    elif req.contact:
        raw=req.contact.rstrip(',').strip()
        if re.match(r'^(Sehr geehrte[r]?|Guten Tag|Hallo|Dear)\s',raw,re.I): values['salutation']=raw+','
        elif not de: values['salutation']='Dear '+re.sub(r'^(Herr|Frau)\s+','',raw,flags=re.I)+','
        elif re.match(r'^Frau\s+',raw,re.I): values['salutation']='Sehr geehrte '+raw+','
        elif re.match(r'^Herr\s+',raw,re.I): values['salutation']='Sehr geehrter '+raw+','
        else: values['salutation']='Guten Tag '+raw+','
    values.update(job_title=subject(req.job_title.strip() or pdf_typographic_hyphens(title),de),date=format_date(de),closing='Mit freundlichen Grüßen' if de else 'Kind regards,',applicant_name=' '.join(filter(None,[p.get('first_name'),p.get('last_name')])),applicant_email=p.get('email',''),applicant_phone=p.get('phone',''),applicant_address=p.get('address',''))
    return values

FIELD_LABELS={'company_recipient':'Unternehmen + Anschrift','company_name':'Unternehmen','company_address':'Anschrift','company_street':'Straße / Hausnummer','company_postal_city':'PLZ / Ort','job_title':'Stellenbezeichnung','salutation':'Anrede','closing':'Grußformel','date':'Datum','applicant_name':'Name','applicant_email':'E-Mail','applicant_phone':'Telefon','applicant_address':'Adresse'}

def profile_missing_fields(cfg,profile):
    p=profile.get('personal_information',{})
    values={'applicant_name':' '.join(filter(None,[p.get('first_name'),p.get('last_name')])), 'applicant_email':p.get('email') or '','applicant_phone':p.get('phone') or '','applicant_address':p.get('address') or ''}
    return sorted({r.field for r in cfg.rules if r.mode=='field' and r.field in values and not values[r.field].strip()})

def generate_application(req):
    PENDING.clear()
    event('validation_start')
    if not req.consent: fail('consent_required','Bitte der Übermittlung an n8n und OpenAI zustimmen.')
    if len(req.job.strip())<80: fail('job_missing','Bitte mindestens 80 Zeichen Stellenbeschreibung eingeben.')
    if req.url:
        try: u=urlsplit(req.url); valid=u.scheme in ('http','https') and u.hostname and not u.username and not u.password
        except ValueError: valid=False
        if not valid: fail('invalid_url','Bitte eine gültige öffentliche HTTP(S)-Stellen-URL eingeben.')
    manual_address(req)
    # Snapshot all relevant input once; never trust model with renderer permissions.
    data=original(req.template_id); cfg=Configuration.model_validate(read_config(req.template_id))
    try: a=analyze(data,cfg.splits)
    except PDFError as exc: raise HTTPException(422,exc.problem)
    cfg=validate_config(cfg,a)
    if cfg.document_type!='cover_letter': fail('document_type','Phase 4 unterstützt Anschreiben. Lebensläufe folgen in Phase 5.')
    idx=index(a); active=[r for r in cfg.rules if r.mode!='locked']
    if not active or not any(r.mode in ('field','adapt','generate') for r in active): fail('no_dynamic_blocks','Bitte mindestens ein dynamisches Feld oder einen KI-Bereich konfigurieren und speichern.')
    missing=readiness(cfg)['missing_fields']
    if missing:
        event('required_fields_missing',fields=','.join(missing))
        fail('required_fields_missing','Vorlage unvollständig. Bitte dynamische Pflichtfelder zuordnen und speichern: '+', '.join(FIELD_LABELS[f] for f in missing)+'.',missing_fields=missing)
    if len(active)>200: fail('too_many_edits','Maximal 200 freigegebene Bereiche.')
    event('template_valid',active=len(active))
    profile=get_profile(); req=req.model_copy(update={'language':application_language(req,profile)}); event('profile_valid'); event('application_language',language=req.language); ai={r.block_id:r for r in active if r.mode in ('adapt','generate')}
    missing=profile_missing_fields(cfg,profile)
    if missing:
        event('profile_fields_missing',fields=','.join(missing))
        fail('missing_field','Bitte fehlende Profilwerte ergänzen: '+', '.join(FIELD_LABELS[f] for f in missing)+'.',missing_fields=missing)
    if len(ai)>50: fail('too_many_ai_blocks','Maximal 50 KI-Bereiche pro Anschreiben.')
    blocks=[]
    first=greeting_continuation(idx,active)
    ordered_ai=sorted(ai.items(),key=lambda entry:(idx[entry[0]][1]['page'],idx[entry[0]][1]['bbox'][1],idx[entry[0]][1]['bbox'][0]))
    for position,(bid,r) in enumerate(ordered_ai):
        b=idx[bid][1]
        area=r.area or b['area']; capacity=max(1,round(b['estimated_characters']*(area[2]-area[0])*(area[3]-area[1])/max(1,(b['area'][2]-b['area'][0])*(b['area'][3]-b['area'][1]))))
        target,maximum=length_budget(b)
        role='introduction' if bid==first else 'closing' if re.match(r'^(?:über (?:die|eine) (?:gelegenheit|einladung)|ich freue mich (?:auf|über)|gerne (?:möchte|würde) ich|für ein persönliches gespräch|i look forward|i would welcome)',b['text'].strip(),re.I) else 'body'
        blocks.append(dict(block_id=bid,mode=r.mode,label=r.label,instruction=r.instruction,original_text=b['text'] if r.mode=='adapt' else '',section_role=role,section_index=position+1,section_count=len(ordered_ai),estimated_characters=min(20000,capacity,maximum),target_characters=target,max_characters=maximum,target_lines=b['line_count'],original_line_height=b['line_height'],paragraph_position='after_salutation' if bid==first else 'independent'))
    # Contact data goes to deterministic local fields, not the model as a separate profile object.
    facts={k:v for k,v in effective_profile(profile,req.language).items() if k!='personal_information'}
    payload=dict(version=1,action='generate',job=req.job.strip(),url=req.url,company=req.company,contact=req.contact,job_title=req.job_title,salutation=req.salutation,notes=req.notes,language=req.language,profile=facts,blocks=blocks)
    event('blocks_requested',ids=','.join(ai) or '-')
    reply=call_n8n(payload)
    if reply.get('version')!=1 or reply.get('action')!='generate' or not isinstance(reply.get('research'),dict): fail('invalid_workflow_result','Unerwartetes Workflow-Antwortformat.',502)
    research=reply['research']; texts=parse_blocks(reply,set(ai))
    event('blocks_valid',count=len(texts))
    title=req.job_title or clean_text(reply.get('job_title',''),300,field='job_title')
    return finish_application(req,data,cfg,idx,active,profile,ai,research,title,texts)

def finish_application(req,data,cfg,idx,active,profile,ai,research,title,texts):
    fields=field_values(req,profile,research,title)
    if not fields['company_address']:
        draft_id=uuid4().hex
        PENDING.clear()
        PENDING[draft_id]=(time.monotonic(),(req,data,cfg,idx,active,profile,ai,research,title,texts))
        event('address_required')
        return dict(ok=False,address_required=True,draft_id=draft_id,company=fields['company_name'],message='Keine vollständige Anschrift gefunden. Bitte manuell ergänzen. Die KI-Texte bleiben erhalten.')
    replacements={}; warnings=[]
    language=application_language(req,profile)
    for bid,(_,block) in idx.items():
        rule=next((r for r in active if r.block_id==bid),None)
        if rule is not None and rule.mode!='manual': continue
        text=(rule.manual_text if rule is not None else block['text']).strip()
        if language=='en' and re.search(r'^(?:Mit freundlichen Grüßen|Viele Grüße|Beste Grüße|Sehr geehrte|Bewerbung als|Freundliche Grüße)\b',text,re.I):
            warnings.append(f'{bid}: Fester deutscher Text bleibt unverändert. Bitte bei Bedarf in der Vorlage freigeben, Grußformel als dynamisches Feld zuordnen oder manuell übersetzen.')
    first=greeting_continuation(idx,active)
    def continuation(bid): return bid==first and fields['salutation'].rstrip().endswith(',')
    def normalized(bid,text):
        text=natural_style(' '.join(text.split()),language)  # no artificial line breaks or empty rows
        return german_case(text,continuation(bid)) if language=='de' else text
    for field in sorted({r.field for r in active if r.mode=='field'}):
        if sum(r.mode=='field' and r.field==field for r in active)>1:
            warnings.append(f'Dynamisches Feld mehrfach zugeordnet: {FIELD_LABELS[field]}. Bitte Zuordnung kontrollieren.')
    assigned={r.field for r in active if r.mode=='field'}
    if 'company_recipient' in assigned and assigned.intersection({'company_name','company_address','company_street','company_postal_city'}):
        warnings.append('Unternehmen + Anschrift und einzelne Empfängerfelder sind gleichzeitig zugeordnet. Bitte doppelte Zuordnungen prüfen.')
    if 'company_address' in assigned and assigned.intersection({'company_street','company_postal_city'}):
        warnings.append('Anschrift und alte getrennte Adressfelder sind gleichzeitig zugeordnet. Bitte doppelte Zuordnungen prüfen.')
    if req.company and research_value(research,'company_name').casefold()!=req.company.casefold(): warnings.append('Recherchierter Firmenname weicht ab; bitte die Angaben prüfen.')
    for r in active:
        if r.mode=='manual': text=r.manual_text
        elif r.mode=='field':
            text=fields[r.field]
            if not text: fail('missing_field',f'Kein verlässlicher Wert für {FIELD_LABELS[r.field]}. Bitte Profil oder Bewerbungsangaben ergänzen.',block_id=r.block_id,missing_fields=[r.field])
        else: text=normalized(r.block_id,texts[r.block_id])
        replacements[r.block_id]=text
    if isinstance(research.get('notes'),str) and 'Abweichender Arbeitgebername' in research['notes']: warnings.append('Recherchierter Firmenname weicht ab. Die Firmenfakten und Anschrift wurden verworfen.')
    if not fields['company_street'] or not fields['company_postal_city']: warnings.append('Keine vollständige Firmenanschrift recherchiert. Bitte bei Bedarf manuell ergänzen.')
    def block_edit(r):
        return dict(block_id=r.block_id,text=replacements[r.block_id],area=r.area or idx[r.block_id][1]['area'],min_font_scale=1.0 if r.block_id in ai else r.min_font_scale,allow_font_fallback=r.allow_font_fallback,**({'target_lines':idx[r.block_id][1]['line_count'],'wrap_width':(r.area or idx[r.block_id][1]['original_area'])[2]-(r.area or idx[r.block_id][1]['original_area'])[0]} if r.block_id in ai else {}))
    def edits():
        return [block_edit(r) for r in active if replacements[r.block_id]!=idx[r.block_id][1]['text']]
    # Only the affected AI block can be revised. Never change fixed fields/manual text.
    attempts=0; per_block={}; history={}; draft_blocks=set()
    while True:
        event('layout_start',attempt=attempts+1)
        try:
            pdf,report=render(data,edits(),cfg.splits,draft_blocks=draft_blocks); break
        except PDFError as exc:
            problem=exc.problem; bid=problem.get('block_id')
            event('layout_failed',code=problem.get('code'),block=bid,actual_lines=problem.get('actual_lines','-'),target_lines=problem.get('target_lines','-'))
            if problem.get('code')=='font_unavailable':
                event('font_diagnostic',block=bid,reason=problem.get('font_reason','-'),matched_fonts=problem.get('matched_fonts',0),missing_codepoints=','.join(problem.get('missing_codepoints',[])) or '-')
            if problem.get('code') not in ('overflow','underflow') or bid not in ai:
                raise HTTPException(422,problem)
            if per_block.get(bid,0)>=MAX_REPAIRS_PER_BLOCK or attempts>=MAX_REPAIRS_TOTAL:
                if bid in draft_blocks: raise HTTPException(422,problem)
                draft_blocks.add(bid)
                event('paragraph_draft',block=bid,target_lines=problem.get('target_lines'),actual_lines=problem.get('actual_lines'))
                continue
            old=replacements[bid]
            target,maximum=length_budget(idx[bid][1])
            lines=idx[bid][1]['line_count']; actual=problem.get('actual_lines'); count=text_length(old)
            # Measured wrap determines direction; character counts are only estimates.
            suggested=max(1,round(count*lines/actual)) if isinstance(actual,int) and actual>0 else target
            widths=problem.get('line_widths',[]); width=problem.get('wrap_width',0)
            if isinstance(actual,int) and actual>lines and width>0 and widths and sum(widths)>0:
                # Use measured ink, not just row count: keep a modest allowance
                # for line breaks and avoid filling the last line to its edge.
                suggested=min(suggested,max(1,round(count*width*(lines-.25)/sum(widths))))
            if problem['code']=='overflow': suggested=min(suggested,max(1,round(count*.90))) if actual is None or actual>lines else suggested
            if problem['code']=='underflow': suggested=max(suggested,round(count*1.10))
            history.setdefault(bid,[]).append({'actual_lines':actual,'characters':count,'code':problem['code']})
            problem={**problem,'target_lines':lines,'target_characters':target,'suggested_characters':suggested,'actual_characters':count,'attempt':per_block.get(bid,0)+1,'previous_measurements':history[bid][-12:],'paragraph_position':'after_salutation' if continuation(bid) else 'independent'}
            event('paragraph_repair',block=bid,attempt=problem['attempt'],actual_lines=actual,target_lines=lines,actual_characters=count,suggested_characters=suggested)
            repair_research={k:research.get(k) for k in ('company_name','facts','company_insights','sources') if k in research}
            if req.company and research_value(research,'company_name').casefold()!=req.company.casefold():
                repair_research={'company_name':fields['company_name'],'facts':[],'sources':[]}
            context=dict(job=req.job.strip(),job_title=fields['job_title'],company=fields['company_name'],salutation=fields['salutation'],notes=req.notes,profile={k:v for k,v in effective_profile(profile,language).items() if k!='personal_information'},research=repair_research,block=dict(mode=ai[bid].mode,label=ai[bid].label,instruction=ai[bid].instruction),other_paragraphs=[{'block_id':other,'text':replacements[other]} for other in ai if other!=bid])
            # Bound optional surrounding context; the current job and confirmed profile remain available.
            if len(json.dumps(context,ensure_ascii=False))>240000: context['other_paragraphs']=[]
            fix=call_n8n(dict(version=1,action='repair',block_id=bid,text=old,problem=problem,language=language,candidate_count=3,candidate_characters=repair_targets(count,suggested,problem['code']),context=context))
            if fix.get('version')!=1 or fix.get('action')!='repair': fail('invalid_workflow_result','Ungültige Layout-Korrekturantwort.',502)
            revised=normalized(bid,parse_blocks(fix,{bid})[bid])
            variants=[revised]
            extra=fix.get('candidates',[])
            if not isinstance(extra,list) or len(extra)>2: fail('invalid_workflow_result','Ungültige Korrekturvarianten.',502,block_id=bid)
            for candidate in extra:
                variants.append(normalized(bid,clean_text(candidate,field=bid)))
            # Older workflow replies with one candidate remain valid.
            if len(variants)>1:
                unique=list(dict.fromkeys(variants))
                revised,measured=select_repair(data,block_edit(ai[bid]),old,unique,suggested,cfg.splits)
                for candidate,m in zip(unique,measured):
                    event('repair_candidate',block=bid,lines=m.get('actual_lines'),fits=m['ok'],characters=text_length(candidate))
                    history[bid].append(dict(actual_lines=m.get('actual_lines'),characters=text_length(candidate),code=m.get('code','fit')))
            if revised==old: event('paragraph_repair_unchanged',block=bid,attempt=problem['attempt'])
            replacements[bid]=revised; attempts+=1; per_block[bid]=per_block.get(bid,0)+1
    for bid in ai:
        target,_=length_budget(idx[bid][1])
        if text_length(replacements[bid])<target*.85:
            warnings.append(f'{bid}: KI-Text ist kürzer als 85 % des Originals. Bitte Inhalt prüfen.')
    for entry in report:
        bid=entry['block_id']
        if bid in ai:
            target=idx[bid][1]['line_count']
            event('paragraph_fit',block=bid,target_lines=target,actual_lines=entry['lines'])
            if entry.get('layout_issue'): continue
            if entry['lines']!=target:
                fail('output_line_count_mismatch','KI-Absatz entspricht nicht der Originalzeilenzahl.',block_id=bid,target_lines=target,actual_lines=entry['lines'])
        else:
            event('field_layout',block=bid,mode=next(r.mode for r in active if r.block_id==bid),original_lines=idx[bid][1]['line_count'],actual_lines=entry['lines'])
    event('layout_draft' if draft_blocks else 'layout_ok',repairs=attempts)
    if len(pdf)>MAX_PDF: fail('output_too_large','Die fertige PDF überschreitet 32 MiB.')
    sources=research.get('sources',[])
    sources=[s for s in sources if isinstance(s,str) and s.startswith('https://') and len(s)<=2000 and not invalid_chars(s)][:4] if isinstance(sources,list) else []
    result=dict(ok=True,language=language,replacements=[dict(block_id=r.block_id,label=r.label or FIELD_LABELS.get(r.field) or r.block_id,mode=r.mode,text=replacements[r.block_id],page=idx[r.block_id][1]['page'],target_lines=idx[r.block_id][1]['line_count'] if r.block_id in ai else next((x['lines'] for x in report if x['block_id']==r.block_id),idx[r.block_id][1]['line_count'])) for r in active],sources=sources,warnings=warnings,company=fields['company_name'],repair_attempts=attempts,layout=report)
    mail_fields={k:fields[k] for k in ('job_title','salutation','company_name','applicant_name')}
    set_layout_status(result)
    result['email']=result_email(mail_fields,language)
    draft_id=uuid4().hex
    draft=dict(context=dict(job=req.job.strip(),notes=req.notes,profile={k:v for k,v in effective_profile(profile,language).items() if k!='personal_information'},research={k:research.get(k) for k in ('company_name','facts','company_insights','sources') if k in research} if not req.company or research_value(research,'company_name').casefold()==req.company.casefold() else {'company_name':fields['company_name'],'facts':[],'sources':[]}),mail_fields=mail_fields,language=language,id=draft_id,revision=0,updated=time.monotonic(),original=data,idx=idx,rules=active,ai=set(ai),splits=cfg.splits,pdf=pdf,result=result)
    RESULTS.clear()
    RESULTS[draft_id]=draft
    return result_response(draft)

@router.get('/status')
def status(): return {'configured':settings() is not None,'document_type':'cover_letter'}

@router.post('/generate')
async def generate(request:Request):
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json': fail('content_type','Bitte application/json verwenden.',415)
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>MAX_REQUEST: fail('request_too_large','Maximal 64 KiB.',413)
    try: req=Application.model_validate_json(bytes(raw))
    except (ValidationError,ValueError): fail('invalid_request','Ungültige Eingabedaten. Bitte Felder und Längen prüfen.')
    if not settings(): fail('not_configured','n8n fehlt: Produktions-Webhook und Token in .env konfigurieren.',503)
    if not BUSY.acquire(blocking=False): fail('busy','Eine Bewerbung wird bereits erstellt.',409)
    try: result=await run_in_threadpool(generate_application,req)
    finally: BUSY.release()
    return JSONResponse(result,headers={'Cache-Control':'no-store'})


class AddressCompletion(BaseModel):
    model_config=ConfigDict(extra='forbid')
    draft_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    company_address:str=Field(min_length=1,max_length=401)

@router.post('/complete-address')
async def complete_address(body:AddressCompletion):
    if not BUSY.acquire(blocking=False): fail('busy','Eine Bewerbung wird bereits erstellt.',409)
    try:
        entry=PENDING.get(body.draft_id)
        if not entry or time.monotonic()-entry[0]>PENDING_TTL:
            PENDING.pop(body.draft_id,None)
            fail('draft_expired','Entwurf abgelaufen. Bitte Bewerbung erneut erstellen.',409)
        req,*args=entry[1]
        # Do not silently use superseded template rules or profile data.
        if Configuration.model_validate(read_config(req.template_id)) != args[1] or get_profile()!=args[4]:
            PENDING.pop(body.draft_id,None)
            fail('draft_changed','Vorlage oder Profil wurde geändert. Bitte Bewerbung erneut erstellen.',409)
        req=req.model_copy(update={'company_address':body.company_address,'company_street':'','company_postal_city':''})
        if not manual_address(req)[0]: fail('invalid_address','Bitte vollständige Anschrift angeben.')
        result=await run_in_threadpool(finish_application,req,*args)
        if result.get('ok'): PENDING.pop(body.draft_id,None)
        return JSONResponse(result,headers={'Cache-Control':'no-store'})
    finally: BUSY.release()


def set_layout_status(result):
    issues=[dict(block_id=x['block_id'],**x['layout_issue']) for x in result['layout'] if x.get('layout_issue')]
    result['layout_issues']=issues
    result['layout_complete']=not issues

def result_response(draft):
    with fitz.open(stream=draft['pdf'],filetype='pdf') as doc:
        pages=len(doc)
    return dict(**draft['result'],result_id=draft['id'],revision=draft['revision'],page_count=pages,pdf_base64=base64.b64encode(draft['pdf']).decode('ascii') if draft['result'].get('layout_complete',True) else None)

def get_result(draft_id):
    draft=RESULTS.get(draft_id)
    if not draft or time.monotonic()-draft['updated']>RESULT_TTL:
        if draft and RESULTS.get(draft_id) is draft:
            RESULTS.pop(draft_id,None)
        fail('result_expired','Ergebnis-Entwurf nicht mehr verfügbar. Bitte Bewerbung neu erstellen.',409)
    return draft

class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    result_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    revision:int=Field(ge=0)
    replacements:dict[str,str]=Field(min_length=1,max_length=200)

def revise_result(req):
    draft=get_result(req.result_id)
    if req.revision!=draft['revision']:
        fail('result_conflict','Ergebnis wurde inzwischen geändert. Bitte den aktuellen Entwurf erneut öffnen.',409)
    current={x['block_id']:x['text'] for x in draft['result']['replacements']}
    rules={r.block_id:r for r in draft['rules']}
    idx=draft['idx']
    for bid,text in req.replacements.items():
        if bid not in rules or rules[bid].mode=='locked' or not idx[bid][1]['editable']:
            fail('locked_block','Dieser Bereich ist nicht zur Ergebnisbearbeitung freigegeben.',block_id=bid)
        text=text.replace('\r\n','\n').replace('\r','\n')
        if len(text)>20000 or invalid_chars(text,True) or (not text.strip() and rules[bid].mode!='manual'):
            fail('invalid_text','Bitte gültigen Text eingeben (max. 20.000 Zeichen).',block_id=bid)
        current[bid]=text
    baseline={x['block_id']:x for x in draft['result']['layout']}
    edits=[]
    for bid,r in rules.items():
        b=idx[bid][1];text=current[bid]
        if text==b['text'] and bid not in baseline: continue
        area=r.area or b['area']
        edit=dict(block_id=bid,text=text,area=area,min_font_scale=1.0 if bid in draft['ai'] else r.min_font_scale,allow_font_fallback=r.allow_font_fallback)
        if bid in draft['ai']:
            wrap=r.area or b['original_area']
            edit.update(target_lines=b['line_count'],wrap_width=wrap[2]-wrap[0])
        edits.append(edit)
    draft_blocks={x['block_id'] for x in draft['result'].get('layout_issues',[])}
    try: output,report=render(draft['original'],edits,draft.get('splits'),draft_blocks=draft_blocks)
    except PDFError as exc: raise HTTPException(422,exc.problem)
    new_layout={x['block_id']:x for x in report}
    for bid in rules:
        b=idx[bid][1]
        old=baseline.get(bid)
        new=new_layout.get(bid)
        old_lines=old['lines'] if old else b['line_count']
        new_lines=new['lines'] if new else b['line_count']
        old_size=old['font_size'] if old else round(b['font_size'],3)
        new_size=new['font_size'] if new else round(b['font_size'],3)
        if bid in draft_blocks:
            old_lines=new_lines  # an unresolved paragraph may move toward its original target
        if old_lines!=new_lines or abs(old_size-new_size)>.001 or bool(old and old['font_fallback'])!=bool(new and new['font_fallback']) or (old and new and old['font']!=new['font']):
            fail('revision_layout','Text muss in das bestehende Layout passen. Bitte Textlänge anpassen.',block_id=bid,target_lines=old_lines,actual_lines=new_lines)
    if len(output)>MAX_PDF: fail('output_too_large','Die fertige PDF überschreitet 32 MiB.')
    result={**draft['result'],'layout':report,'replacements':[{**x,'text':current[x['block_id']]} for x in draft['result']['replacements']]}
    set_layout_status(result)
    companies=[current[bid] for bid,r in rules.items() if r.mode=='field' and r.field=='company_name']
    if len(companies)==1: result['company']=companies[0]
    elif not companies:
        recipients=[current[bid].split('\n',1)[0] for bid,r in rules.items() if r.mode=='field' and r.field=='company_recipient']
        if len(recipients)==1: result['company']=recipients[0]
    mail_fields={**draft['mail_fields'],'company_name':result['company']}
    for field in ('job_title','salutation','applicant_name'):
        values=[current[bid] for bid,r in rules.items() if r.mode=='field' and r.field==field]
        if len(values)==1: mail_fields[field]=values[0]
    result['email']=result_email(mail_fields,draft['language'])
    updated={**draft,'mail_fields':mail_fields,'pdf':output,'result':result,'revision':draft['revision']+1,'updated':time.monotonic()}
    RESULTS[req.result_id]=updated
    event('result_revised',blocks=len(req.replacements),revision=updated['revision'])
    return result_response(updated)

@router.post('/revise')
async def revise(request:Request):
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':
        fail('content_type','Bitte application/json verwenden.',415)
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>MAX_REVISION_REQUEST: fail('request_too_large','Maximal 1 MiB pro Textkorrektur.',413)
    try: body=Revision.model_validate_json(bytes(raw))
    except (ValidationError,ValueError): fail('invalid_request','Ungültige Textkorrektur.')
    if not BUSY.acquire(blocking=False): fail('busy','Eine Bewerbung wird bereits verarbeitet.',409)
    try: result=await run_in_threadpool(revise_result,body)
    finally: BUSY.release()
    return JSONResponse(result,headers={'Cache-Control':'no-store'})

class RegenerateBlock(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    result_id:str=Field(pattern=r'^[a-f0-9]{32}$')
    revision:int=Field(ge=0)
    block_id:str=Field(pattern=r'^p\d+-b\d+$')

def regenerate_block(req):
    draft=get_result(req.result_id)
    if req.revision!=draft['revision']:
        fail('result_conflict','Ergebnis wurde inzwischen geändert.',409)
    bid=req.block_id
    issue=next((x for x in draft['result'].get('layout_issues',[]) if x['block_id']==bid),None)
    if bid not in draft['ai'] or issue is None:
        fail('invalid_block','Nur KI-Absätze mit offenem Layoutproblem können hier neu generiert werden.',block_id=bid)
    r=next(r for r in draft['rules'] if r.block_id==bid)
    b=draft['idx'][bid][1]
    texts={x['block_id']:x['text'] for x in draft['result']['replacements']}
    old=texts[bid]; target,maximum=length_budget(b)
    actual=issue.get('actual_lines'); count=text_length(old); lines=b['line_count']
    suggested=max(1,round(count*lines/actual)) if isinstance(actual,int) and actual>0 else target
    code=issue['code']
    first=greeting_continuation(draft['idx'],draft['rules'])
    continuation=bid==first and draft['mail_fields']['salutation'].rstrip().endswith(',')
    problem={k:v for k,v in issue.items() if k not in ('overflow_text','visible_lines')}
    problem.update(reason='original_line_count',block_id=bid,target_lines=lines,target_characters=target,suggested_characters=suggested,actual_characters=count,paragraph_position='after_salutation' if continuation else 'independent')
    context={**draft['context'],**{k:draft['mail_fields'][k] for k in ('company_name','job_title','salutation')},'block':{'mode':r.mode,'label':r.label,'instruction':r.instruction},'other_paragraphs':[{'block_id':x,'text':texts[x]} for x in draft['ai'] if x!=bid]}
    if len(json.dumps(context,ensure_ascii=False).encode())>220000: context['other_paragraphs']=[]
    fix=call_n8n(dict(version=1,action='repair',block_id=bid,text=old,problem=problem,language=draft['language'],candidate_count=3,candidate_characters=repair_targets(count,suggested,code),context=context,regenerate=True))
    if fix.get('version')!=1 or fix.get('action')!='repair': fail('invalid_workflow_result','Ungültige Layout-Korrekturantwort.',502)
    candidates=fix.get('candidates',[])
    if not isinstance(candidates,list) or len(candidates)>2: fail('invalid_workflow_result','Ungültige Korrekturvarianten.',502)
    def normalize(text):
        text=natural_style(clean_text(text,field=bid),draft['language'])
        return german_case(text,continuation) if draft['language']=='de' else text
    variants=[normalize(parse_blocks(fix,{bid})[bid])]+[normalize(x) for x in candidates]
    wrap=r.area or b['original_area']
    edit=dict(block_id=bid,text=old,area=r.area or b['area'],min_font_scale=1.0,allow_font_fallback=r.allow_font_fallback,target_lines=lines,wrap_width=wrap[2]-wrap[0])
    # Never discard the existing text for an objectively worse candidate.
    revised,_=select_repair(draft['original'],edit,old,[*variants,old],suggested,draft.get('splits'))
    event('manual_ai_repair',block=bid)
    return revise_result(Revision(result_id=req.result_id,revision=req.revision,replacements={bid:revised}))

@router.post('/regenerate-block')
def regenerate(req:RegenerateBlock):
    if not BUSY.acquire(blocking=False): fail('busy','Eine Bewerbung wird bereits verarbeitet.',409)
    try: result=regenerate_block(req)
    finally: BUSY.release()
    return JSONResponse(result,headers={'Cache-Control':'no-store'})

@router.get('/result/{draft_id}/pages/{page_number}.png')
def result_page(draft_id:str,page_number:int):
    draft=get_result(draft_id)
    with fitz.open(stream=draft['pdf'],filetype='pdf') as doc:
        if not 1<=page_number<=len(doc): fail('invalid_page','Seite nicht gefunden.',404)
        p=doc[page_number-1]
        scale=min(2.0,1800/max(p.rect.width,p.rect.height))
        image=p.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False,annots=False)
        return Response(image.tobytes('png'),media_type='image/png',headers={'Cache-Control':'no-store'})
