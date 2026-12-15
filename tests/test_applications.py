import base64,json,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from fastapi.testclient import TestClient
import pymupdf as pdf
import pytest
import server, applications as app
ROOT=Path(__file__).resolve().parents[1]
# Keep existing block IDs stable, adding the mandatory fields in unused test space.
with pdf.open(stream=(ROOT/'examples/demo.pdf').read_bytes(),filetype='pdf') as d:
    page=d[0]
    for y,t in [(530,'01234 Musterstadt'),(575,'Stellenbezeichnung'),(620,'01.01.2026')]:
        page.insert_text((40,y),t,fontsize=12,color=(1,1,1))
    DEMO=d.tobytes()
EXAMPLE=json.loads((ROOT/'examples/profile.example.json').read_text())
TEXT=json.loads((ROOT/'examples/edits.json').read_text())[0]['text']
BID='p1-b006'
RESEARCH=dict(company_name='Musterfirma GmbH',company_street='Musterstraße 1',company_postal_city='01234 Musterstadt',salutation='Sehr geehrte Damen und Herren,',sources=['https://example.org/impressum'])
@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DATA',tmp_path/'templates');monkeypatch.setenv('BEWERBIUS_N8N_URL','http://n8n:5678/webhook/bewerbius-v1');monkeypatch.setenv('BEWERBIUS_WEBHOOK_TOKEN','x'*32)
    c=TestClient(server.app);tid=c.post('/analyze',content=DEMO).json()['template_id']
    config={'name':'Test','rules':[{'block_id':BID,'mode':'adapt'},{'block_id':'p1-b003','mode':'field','field':'company_name'},{'block_id':'p1-b005','mode':'field','field':'salutation'},{'block_id':'p1-b004','mode':'field','field':'company_street'},{'block_id':'p1-b013','mode':'field','field':'company_postal_city'},{'block_id':'p1-b014','mode':'field','field':'job_title'},{'block_id':'p1-b015','mode':'field','field':'date'},{'block_id':'p1-b009','mode':'manual','manual_text':'Teamarbeit'}]}
    assert c.put('/editor/templates/'+tid+'/config',json=config).status_code==200
    assert c.put('/profiles/current',json=EXAMPLE).status_code==200
    return c,dict(template_id=tid,job='Wir suchen eine kaufmännische Assistenz zur Pflege von Bestandsdaten und Unterstützung in der Organisation unseres Büros.',consent=True),config

def response(text=TEXT):return {'version':1,'action':'generate','job_title':'Büroassistenz','research':RESEARCH,'blocks':[{'block_id':BID,'text':text}]}
def generate(c,p):return c.post('/applications/generate',json=p)
def test_success_and_privacy(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload): calls.append(payload);return response()
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300];v=r.json();assert v['repair_attempts']==0
    assert [b['block_id'] for b in calls[0]['blocks']]==[BID];assert 'personal_information' not in calls[0]['profile'];assert 'Alex Beispiel' not in json.dumps(calls)
    with pdf.open(stream=base64.b64decode(v['pdf_base64']),filetype='pdf') as d:
        text=d[0].get_text();assert 'möchte meine Erfahrung' in text and 'Teamarbeit' in text and 'Alex Beispiel' in text and 'Sehr geehrte Damen und Herren,' in text and 'ich interessiere mich' not in text
    assert c.get('/templates/'+p['template_id']+'/pdf').content==DEMO
    assert c.get('/assets/application.js').status_code==200 and 'Anschreiben erstellen' in c.get('/').text

def test_repair_only_one_ai_block(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        return response('Viel zu langer Text. '*60) if payload['action']=='generate' else {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':TEXT}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300];assert r.json()['repair_attempts']==1
    assert calls[1]['block_id']==BID and 'profile' not in calls[1]

def test_reject_injected_block(setup,monkeypatch):
    c,p,_=setup;r=response();r['blocks'][0]['block_id']='p1-b005';monkeypatch.setattr(app,'call_n8n',lambda _:r)
    assert generate(c,p).json()['detail']['code']=='invalid_workflow_result'

def test_missing_required_field(setup,monkeypatch):
    c,p,cfg=setup;cfg['rules'].append({'block_id':'p1-b010','mode':'field','field':'applicant_email'});assert c.put('/editor/templates/'+p['template_id']+'/config',json=cfg).status_code==200
    monkeypatch.setattr(app,'call_n8n',lambda _:pytest.fail('missing profile field must block before n8n'));assert generate(c,p).json()['detail']['code']=='missing_field'

def test_manual_overflow_never_repaired(setup,monkeypatch):
    c,p,cfg=setup;cfg['rules'][-1]['manual_text']='Viel zu lang '*100;assert c.put('/editor/templates/'+p['template_id']+'/config',json=cfg).status_code==200
    calls=[];monkeypatch.setattr(app,'call_n8n',lambda x:(calls.append(x) or response()))
    r=generate(c,p);assert r.status_code==422 and r.json()['detail']['block_id']=='p1-b009';assert len(calls)==1

def test_repair_limit(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(x):
        calls.append(x);return response('Langer Text '*600) if x['action']=='generate' else {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':x['text'][:-30]}]}
    monkeypatch.setattr(app,'call_n8n',fake);r=generate(c,p);assert r.status_code==200,r.text[:300]
    out=r.json();assert not out['layout_complete'] and out['pdf_base64'] is None
    issue=out['layout_issues'][0];assert issue['block_id']==BID and issue['code']=='overflow' and issue['overflow_text']
    assert len(calls)==1+app.MAX_REPAIRS_PER_BLOCK
    assert c.get('/applications/result/'+out['result_id']+'/pages/1.png').status_code==200
    repaired=c.post('/applications/revise',json={'result_id':out['result_id'],'revision':0,'replacements':{BID:TEXT}})
    assert repaired.status_code==200,repaired.text[:300]
    assert repaired.json()['layout_complete'] and repaired.json()['pdf_base64']
    assert len(calls)==1+app.MAX_REPAIRS_PER_BLOCK

def test_preconditions(setup,monkeypatch):
    c,p,cfg=setup
    def no(_): raise AssertionError('no network call permitted')
    monkeypatch.setattr(app,'call_n8n',no)
    assert generate(c,{**p,'consent':False}).json()['detail']['code']=='consent_required'
    assert generate(c,{**p,'company_street':'Straße 1'}).json()['detail']['code']=='partial_address'
    assert c.put('/editor/templates/'+p['template_id']+'/config',json={**cfg,'document_type':'resume'}).status_code==422
    assert c.put('/editor/templates/'+p['template_id']+'/config',json={**cfg,'document_type':'resume','rules':[]}).status_code==200
    assert generate(c,p).json()['detail']['code']=='document_type'
    assert c.put('/editor/templates/'+p['template_id']+'/config',json=cfg).status_code==200
    c.delete('/profiles/current')
    assert generate(c,p).json()['detail']['code']=='profile_missing'
    monkeypatch.delenv('BEWERBIUS_WEBHOOK_TOKEN');assert c.get('/applications/status').json()['configured'] is False;assert generate(c,p).status_code==503

def test_manual_field_priority_and_company_mismatch(setup):
    _,p,_=setup;req=app.Application(**p,company='Andere GmbH',contact='Frau Beispiel',job_title='Meine Stelle')
    f=app.field_values(req,EXAMPLE,RESEARCH,'KI Titel');assert f['company_street']=='' and f['company_name']=='Andere GmbH' and f['salutation']=='Sehr geehrte Frau Beispiel,' and f['job_title']=='Bewerbung als Meine Stelle'

def test_real_http_transport(setup,monkeypatch):
    c,p,_=setup;calls=[]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            calls.append((self.headers.get('X-Bewerbius-Token'),json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(response()).encode())
        def log_message(self,*_):pass
    srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
        monkeypatch.setenv('BEWERBIUS_N8N_URL',f'http://127.0.0.1:{srv.server_port}/webhook/bewerbius-v1');r=generate(c,p);assert r.status_code==200,r.text[:300];assert calls[0][0]=='x'*32 and calls[0][1]['action']=='generate'
    finally:srv.shutdown();srv.server_close();t.join()

def test_error_trace_and_unsaved_config(setup,monkeypatch,caplog):
    c,p,cfg=setup;cfg['rules']=[];c.put('/editor/templates/'+p['template_id']+'/config',json=cfg)
    monkeypatch.setattr(app,'call_n8n',lambda _:pytest.fail('must not call n8n'))
    with caplog.at_level('INFO',logger='uvicorn.error'):
        r=generate(c,p)
    assert r.status_code==422 and r.json()['detail']['code']=='no_dynamic_blocks'
    trace=r.headers['X-Bewerbius-Request-ID'];assert trace in caplog.text and 'no_dynamic_blocks' in caplog.text
    assert p['job'] not in caplog.text

def test_safe_workflow_error(setup,monkeypatch):
    c,p,_=setup
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            self.send_response(502);self.send_header('Content-Type','application/json');self.end_headers()
            self.wfile.write(json.dumps({'version':1,'error':{'code':'workflow_step_failed','stage':'Generierung validieren','detail':'KI_BLOCK_MISMATCH erwartet=2 erhalten=1 fehlend=p1-b017 unerwartet=-','secret':'do-not-forward'}}).encode())
        def log_message(self,*_):pass
    srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
    try:
        monkeypatch.setenv('BEWERBIUS_N8N_URL',f'http://127.0.0.1:{srv.server_port}/webhook/bewerbius-v1');r=generate(c,p)
        assert r.status_code==502 and r.json()['detail']['stage']=='Generierung validieren'
        assert 'p1-b017' in r.text and 'do-not-forward' not in r.text
    finally:srv.shutdown();srv.server_close();t.join()


def test_required_fields_block_before_n8n(setup,monkeypatch):
    c,p,cfg=setup;url='/editor/templates/'+p['template_id'];cfg['rules']=[r for r in cfg['rules'] if r.get('field')!='date']
    assert c.put(url+'/config',json=cfg).status_code==200 # draft remains saveable
    check=c.get(url+'/readiness').json();assert not check['ready'] and check['missing_fields']==['date']
    monkeypatch.setattr(app,'call_n8n',lambda _:pytest.fail('must not call n8n'))
    r=generate(c,p);assert r.status_code==422 and r.json()['detail']['missing_fields']==['date']
    assert r.json()['detail']['code']=='required_fields_missing'

def test_locked_date_not_counted(setup,monkeypatch):
    c,p,cfg=setup;url='/editor/templates/'+p['template_id'];r=next(r for r in cfg['rules'] if r.get('field')=='date');r['mode']='locked'
    assert c.put(url+'/config',json=cfg).status_code==200
    assert c.get(url+'/readiness').json()['missing_fields']==['date']

def test_required_fields_full_and_brand(setup):
    c,p,_=setup;check=c.get('/editor/templates/'+p['template_id']+'/readiness').json();assert check['ready'] and len(check['required_fields'])==5
    assert c.get('/editor/requirements').json()['cover_letter']==check['required_fields']
    assert '#ff3319' in c.get('/assets/logo.svg').text and 'href="/assets/logo.svg"' in c.get('/').text

def test_missing_researched_address_blocks_pdf(setup,monkeypatch):
    c,p,_=setup;r=response();r['research']={**RESEARCH,'company_street':'','company_postal_city':''}
    monkeypatch.setattr(app,'call_n8n',lambda _:r)
    out=generate(c,p);assert out.status_code==200 and out.json()['address_required']
    assert 'pdf_base64' not in out.json()
    monkeypatch.setattr(app,'call_n8n',lambda _:pytest.fail('must reuse existing text'))
    done=c.post('/applications/complete-address',json={'draft_id':out.json()['draft_id'],'company_address':'Neue Straße 2\n01234 Musterstadt'})
    assert done.status_code==200,done.text[:300]
    assert done.json()['ok'] and any(x['text']=='Neue Straße 2' for x in done.json()['replacements'])
    assert c.post('/applications/complete-address',json={'draft_id':out.json()['draft_id'],'company_address':'Neue Straße 2\n01234 Musterstadt'}).status_code==409


def test_combined_address_and_manual_priority(setup,monkeypatch):
    c,p,cfg=setup
    cfg['rules']=[r for r in cfg['rules'] if r.get('field')!='company_postal_city']
    next(r for r in cfg['rules'] if r.get('field')=='company_street')['field']='company_address'
    # The demo's old separate city text would otherwise remain locked; explicitly remove it.
    cfg['rules'].append({'block_id':'p1-b013','mode':'manual','manual_text':''})
    assert c.put('/editor/templates/'+p['template_id']+'/config',json=cfg).status_code==200
    assert c.get('/editor/templates/'+p['template_id']+'/readiness').json()['ready']
    monkeypatch.setattr(app,'call_n8n',lambda _:response())
    r=generate(c,{**p,'company_address':'Neue Straße 123\n98765 Neustadt'})
    assert r.status_code==200,r.text[:300]
    assert any(x['text']=='Neue Straße 123\n98765 Neustadt' for x in r.json()['replacements'])
    with pdf.open(stream=base64.b64decode(r.json()['pdf_base64']),filetype='pdf') as d:
        text=d[0].get_text();assert 'Neue Straße 123' in text and '98765 Neustadt' in text and '01234 Musterstadt' not in text
    assert generate(c,{**p,'company_address':'Nur eine Zeile'}).json()['detail']['code']=='invalid_address'

def test_original_length_budget_and_subject(setup,monkeypatch):
    from datetime import date
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        if payload['action']=='generate':
            b=payload['blocks'][0]
            assert b['target_characters']==len(' '.join(b['original_text'].split()))
            assert b['max_characters']<=round(b['target_characters']*1.1)
            return response('Langer Text '*100)
        assert payload['problem']['reason']=='original_line_count'
        assert payload['problem']['actual_lines']>payload['problem']['target_lines']
        assert payload['problem']['suggested_characters']<payload['problem']['actual_characters']
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':TEXT}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300]
    assert r.json()['repair_attempts']==1
    assert any(x['text']=='Bewerbung als Büroassistenz' for x in r.json()['replacements'])
    assert app.subject('Bewerbung als Bewerbung als Mechatroniker',True)=='Bewerbung als Mechatroniker'
    assert app.format_date(True,date(2026,9,2))=='02. September 2026'


def test_corrupted_research_address_can_be_completed(setup,monkeypatch):
    c,p,_=setup; r=response();r['research']={**RESEARCH,'company_postal_city':'80634 M\x00nchen'}
    calls=[];monkeypatch.setattr(app,'call_n8n',lambda x:(calls.append(x) or r))
    out=generate(c,p);assert out.status_code==200,out.text[:300];assert out.json()['address_required']
    done=c.post('/applications/complete-address',json={'draft_id':out.json()['draft_id'],'company_address':'Arnulfstraße 205\n80634 München'})
    assert done.status_code==200,done.text[:300];assert done.json()['ok'];assert len(calls)==1
    assert any(x['text']=='80634 München' for x in done.json()['replacements'])
    direct=generate(c,{**p,'company_address':'Arnulfstraße 205\n80634 München'})
    assert direct.status_code==200,direct.text[:300];assert direct.json()['ok']


def test_corrupted_ai_text_reports_block(setup,monkeypatch):
    c,p,_=setup;monkeypatch.setattr(app,'call_n8n',lambda _:response('kaputt\x00'))
    r=generate(c,p);assert r.status_code==502;assert r.json()['detail']['field']==BID


def test_german_paragraph_case_and_greeting_position(setup):
    c,p,cfg=setup
    a=c.get('/templates/'+p['template_id']).json()
    idx=app.index(a)
    config=app.Configuration.model_validate(cfg)
    assert app.greeting_continuation(idx,config.rules)==BID
    assert app.german_case('Als Automation Developer bewerbe ich mich.',True).startswith('als')
    for t in ['mein beruflicher Weg','mir ist wichtig','die Möglichkeit','ich freue mich']:
        assert app.german_case(t)==t[0].upper()+t[1:]
    assert app.german_case('Automation ist wichtig.',True)=='Automation ist wichtig.'
    assert app.german_case('KI ist wichtig.',True)=='KI ist wichtig.'
    assert app.german_case('n8n ist wichtig.')=='n8n ist wichtig.'
    assert app.german_case('ich freue mich. vielen dank für Ihre zeit und berücksichtigung meiner bewerbung.')=='Ich freue mich. Vielen Dank für Ihre Zeit und Berücksichtigung meiner Bewerbung.'
    # The first paragraph can be locked. Later KI paragraphs must not become the greeting continuation.
    cfg['rules']=[r for r in cfg['rules'] if r['block_id']!=BID]
    assert app.greeting_continuation(idx,app.Configuration.model_validate(cfg).rules)==BID


def test_short_paragraph_repaired_to_original_lines(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        if payload['action']=='generate':
            b=payload['blocks'][0]
            assert b['target_lines']==2 and b['paragraph_position']=='after_salutation'
            return response('Ich arbeite gerne.')
        assert payload['problem']['code']=='underflow'
        assert payload['problem']['actual_lines']==1 and payload['problem']['target_lines']==2
        assert payload['problem']['paragraph_position']=='after_salutation'
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':TEXT[0].upper()+TEXT[1:]}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300]
    out=r.json();assert out['repair_attempts']==1 and len(calls)==2
    assert next(x for x in out['layout'] if x['block_id']==BID)['lines']==2
    assert next(x for x in out['replacements'] if x['block_id']==BID)['text'].startswith('ich')


def test_underflow_is_not_silently_rendered(setup,monkeypatch):
    c,p,_=setup
    def fake(payload):
        if payload['action']=='generate': return response('Ich arbeite.')
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':'Ich arbeite.'}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300]
    assert not r.json()['layout_complete'] and r.json()['layout_issues'][0]['code']=='underflow'


def test_retry_unchanged_then_success(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        if payload['action']=='generate': return response('Ich arbeite.')
        text='Ich arbeite.' if len(calls)<4 else TEXT
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':text}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:300]
    assert r.json()['repair_attempts']==3
    assert calls[-1]['problem']['attempt']==3
    assert len(calls[-1]['problem']['previous_measurements'])==3


def test_character_hint_not_hard_limit(setup,monkeypatch):
    c,p,_=setup
    b=app.index(c.get('/templates/'+p['template_id']).json())[BID][1]
    # Synthetic narrow glyphs prove the geometry, not character count, controls acceptance.
    maximum=app.length_budget(b)[1]
    text=' '.join(['iiii']*((maximum//5)+10))
    assert app.text_length(text)>maximum
    monkeypatch.setattr(app,'call_n8n',lambda payload:response(text) if payload['action']=='generate' else pytest.fail('must not repair fitting text'))
    r=generate(c,p);assert r.status_code==200,r.text[:400]
    assert r.json()['repair_attempts']==0
    assert next(x for x in r.json()['layout'] if x['block_id']==BID)['lines']==2


def test_multiple_candidates_choose_exact_line_count(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        if payload['action']=='generate': return response('Viel zu langer Text. '*60)
        assert payload['candidate_count']==3
        assert len(payload['candidate_characters'])==3
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':'Ich arbeite.'}],'candidates':['Viel zu langer Text. '*60,TEXT]}
    monkeypatch.setattr(app,'call_n8n',fake)
    r=generate(c,p);assert r.status_code==200,r.text[:400]
    assert len(calls)==2 and r.json()['repair_attempts']==1
    assert next(x for x in r.json()['layout'] if x['block_id']==BID)['lines']==2


def test_natural_style_and_branding():
    assert app.natural_style('KI-Workflows – 13x18 cm, 3–8 Jahre')=='KI-Workflows, 13 × 18 cm, 3 bis 8 Jahre'
    assert app.natural_style('Ein Maß von 13 X 18 cm')=='Ein Maß von 13 × 18 cm'
    assert app.natural_style('E-Mail und OpenAI-API')=='E-Mail und OpenAI-API'
    c=TestClient(server.app)
    assert '/assets/developer-logo.svg' in c.get('/').text
    assert c.get('/assets/developer-logo.svg').status_code==200


def test_result_editor_revises_text_without_ai_or_template_changes(setup,monkeypatch):
    c,p,_=setup
    calls=[]
    monkeypatch.setattr(app,'call_n8n',lambda payload:(calls.append(payload) or response()))
    generated=generate(c,p)
    assert generated.status_code==200,generated.text[:300]
    v=generated.json()
    rid=v['result_id']
    assert v['revision']==0 and v['page_count']==1
    assert len(calls)==1
    png=c.get('/applications/result/'+rid+'/pages/1.png')
    assert png.status_code==200 and png.content.startswith(b'\x89PNG')
    endpoint='/applications/revise'
    request={'result_id':rid,'revision':0,'replacements':{'p1-b009':'Mitarbeit'}}
    revised=c.post(endpoint,json=request)
    assert revised.status_code==200,revised.text[:300]
    out=revised.json()
    assert out['revision']==1 and out['result_id']==rid and len(calls)==1
    assert out['layout']==v['layout']
    assert next(x for x in out['replacements'] if x['block_id']=='p1-b009')['text']=='Mitarbeit'
    with pdf.open(stream=base64.b64decode(out['pdf_base64']),filetype='pdf') as d:
        assert 'Mitarbeit' in d[0].get_text()
        assert 'Alex Beispiel' in d[0].get_text()
    assert c.get('/templates/'+p['template_id']+'/pdf').content==DEMO
    assert c.get('/editor/templates/'+p['template_id']+'/config').json()['rules'][-1]['manual_text']=='Teamarbeit'
    assert c.post(endpoint,json=request).status_code==409
    locked=c.post(endpoint,json={**request,'revision':1,'replacements':{'p1-b001':'Nicht erlaubt'}})
    assert locked.status_code==422 and locked.json()['detail']['code']=='locked_block'
    invalid=c.post(endpoint,json={**request,'revision':1,'replacements':{BID:'Viel zu langer Text. '*60}})
    assert invalid.status_code==422 and len(calls)==1
    assert app.RESULTS[rid]['revision']==1
    assert app.RESULTS[rid]['pdf']==base64.b64decode(out['pdf_base64'])
    again=c.post(endpoint,json={**request,'revision':1,'replacements':{'p1-b009':'Teamarbeit'}})
    assert again.status_code==200 and again.json()['revision']==2
    assert len(calls)==1

def test_result_editor_expired(setup,monkeypatch):
    c,p,_=setup
    monkeypatch.setattr(app,'call_n8n',lambda _:response())
    r=generate(c,p)
    assert r.status_code==200,r.text[:300]
    rid=r.json()['result_id']
    app.RESULTS[rid]['updated']-=app.RESULT_TTL+1
    assert c.get('/applications/result/'+rid+'/pages/1.png').status_code==409
    assert c.post('/applications/revise',json={'result_id':rid,'revision':0,'replacements':{'p1-b009':'Mitarbeit'}}).status_code==409
    assert rid not in app.RESULTS


@pytest.mark.parametrize('split', [False, True])
def test_recipient_combined_or_split_roundtrip(tmp_path,monkeypatch,split):
    monkeypatch.setattr(server,'DATA',tmp_path/'templates')
    monkeypatch.setenv('BEWERBIUS_N8N_URL','http://n8n:5678/webhook/bewerbius-v1')
    monkeypatch.setenv('BEWERBIUS_WEBHOOK_TOKEN','x'*32)
    c=TestClient(server.app)
    with pdf.open() as d:
        page=d.new_page()
        # A 12pt font has overlapping nominal bounding boxes at 14pt leading.
        for y,text in [(70,'Alte Firma GmbH'),(84,'Alte Strasse 1'),(98,'01234 Altstadt'),(150,'Bewerbung als Sachbearbeiter'),(190,'Sehr geehrte Damen und Herren,'),(230,'Ich arbeite gerne im Team.'),(244,'Ich bringe Erfahrung mit.'),(300,'Mit freundlichen Gruessen'),(350,'01. Januar 2026')]:
            page.insert_text((40,y),text,fontsize=12)
        source=d.tobytes()
    upload=c.post('/analyze',content=source)
    assert upload.status_code==200,upload.text[:400]
    a=upload.json();tid=a['template_id'];endpoint='/editor/templates/'+tid
    root=next(b for b in a['pages'][0]['blocks'] if b['text'].startswith('Alte Firma'))
    assert root['line_count']==3
    unchanged={b['id'] for b in a['pages'][0]['blocks'] if b['id']!=root['id'] and not (split and b['text'].startswith('Ich arbeite gerne'))}
    body_root=next(b for b in a['pages'][0]['blocks'] if b['text'].startswith('Ich arbeite gerne'))
    cuts={root['id']:[1],body_root['id']:[1]} if split else {}
    ai_bid=None
    if split:
        for bad in ([0],[3],[1,1],[2,1]):
            assert c.post(endpoint+'/split-preview',json={'splits':{root['id']:bad}}).status_code==422
        preview=c.post(endpoint+'/split-preview',json={'splits':cuts})
        assert preview.status_code==200,preview.text[:400]
        blocks=preview.json()['pages'][0]['blocks']
        parts=[b for b in blocks if b.get('split_parent')==root['id']]
        assert [b['line_count'] for b in parts]==[1,2]
        assert parts[0]['text']=='Alte Firma GmbH'
        assert unchanged.issubset({b['id'] for b in blocks})
        assert c.get('/templates/'+tid).json()==a  # preview does not save
        assignments=[(parts[0]['id'],'company_name'),(parts[1]['id'],'company_address')]
        ai_bid=next(b['id'] for b in blocks if b.get('split_parent')==body_root['id'] and b['split_start']==0)
    else:
        blocks=a['pages'][0]['blocks']
        assignments=[(root['id'],'company_recipient')]
    for prefix,field in [('Bewerbung als','job_title'),('Sehr geehrte','salutation'),('01. Januar','date')]:
        assignments.append((next(b['id'] for b in blocks if b['text'].startswith(prefix)),field))
    cfg={'name':'Empfänger-Test','splits':cuts,'rules':[{'block_id':bid,'mode':'field','field':field} for bid,field in assignments]}
    if ai_bid: cfg['rules'].append({'block_id':ai_bid,'mode':'adapt'})
    saved=c.put(endpoint+'/config',json=cfg)
    assert saved.status_code==200,saved.text[:400]
    assert c.get(endpoint+'/config').json()['splits']==cuts
    assert c.get('/templates/'+tid).json()['pages'][0]['blocks']==blocks
    assert c.get(endpoint+'/readiness').json()['ready']
    assert c.put('/profiles/current',json=EXAMPLE).status_code==200
    calls=[]
    def fake(payload):
        calls.append(payload)
        return {'version':1,'action':'generate','job_title':'Büroassistenz','research':RESEARCH,'blocks':[{'block_id':ai_bid,'text':'Ich arbeite gut im Team.'}] if ai_bid else []}
    monkeypatch.setattr(app,'call_n8n',fake)
    req=dict(template_id=tid,job='Wir suchen eine kaufmännische Assistenz zur Pflege von Bestandsdaten und Unterstützung in der Organisation unseres Büros.',consent=True)
    generated=generate(c,req)
    assert generated.status_code==200,generated.text[:500]
    result=generated.json()
    assert len(calls)==1 and [b['block_id'] for b in calls[0]['blocks']]==([ai_bid] if ai_bid else [])
    with pdf.open(stream=base64.b64decode(result['pdf_base64']),filetype='pdf') as d:
        text=d[0].get_text()
        assert 'Musterfirma GmbH' in text and 'Musterstraße 1' in text and '01234 Musterstadt' in text
        assert 'Alte Firma GmbH' not in text and 'Ich bringe Erfahrung mit.' in text
        if ai_bid: assert 'ich arbeite gut im Team.' in text
    bid=assignments[0][0]
    replacement='Neue Firma GmbH' if split else 'Neue Firma GmbH\nMusterstraße 1\n01234 Musterstadt'
    revised=c.post('/applications/revise',json={'result_id':result['result_id'],'revision':0,'replacements':{bid:replacement}})
    assert revised.status_code==200,revised.text[:500]
    assert revised.json()['company']=='Neue Firma GmbH'
    assert len(calls)==1
    assert c.get('/templates/'+tid+'/pdf').content==source
    if split:
        # A removed parent cannot be edited alongside its children.
        rejected=c.put(endpoint+'/config',json={**cfg,'rules':cfg['rules']+[{'block_id':root['id'],'mode':'manual','manual_text':'Unzulässig'}]})
        assert rejected.status_code==422
        assert c.get(endpoint+'/config').json()['splits']==cuts
        restored=c.put(endpoint+'/config',json={'name':'Zurückgesetzt','rules':[],'splits':{}})
        assert restored.status_code==200
        assert c.get('/templates/'+tid).json()==a


@pytest.mark.parametrize('greeting,company,expected', [
    ('Sehr geehrte Frau Beispiel,','Musterfirma GmbH','Sehr geehrte Frau Beispiel,'),
    ('Hallo Max,','Musterfirma GmbH','Hallo Max,'),
    ('Sehr geehrte Damen und Herren,','Musterfirma GmbH','Hallo Musterfirma GmbH-Team,'),
    ('','', 'Guten Tag,'),
])
def test_application_email_greeting(greeting,company,expected):
    mail=app.application_email('Bewerbung als Entwickler',greeting,company,'Alex Beispiel')
    assert mail['subject']=='Bewerbung als Entwickler'
    assert mail['body'].startswith(expected+'\n\n')
    assert 'hiermit bewerbe ich mich als Entwickler.' in mail['body']
    assert 'Mein Anschreiben finden Sie im Anhang.' in mail['body']
    assert mail['body'].endswith('Mit freundlichen Grüßen\nAlex Beispiel')

def test_application_email_english():
    mail=app.application_email('Developer','Dear Ms Example,','Example Ltd','Alex Example','en')
    assert mail['subject']=='Application for Developer'
    assert mail['body'].startswith('Dear Ms Example,\n\n')
    assert 'cover letter attached' in mail['body']
    assert mail['body'].endswith('Kind regards\nAlex Example')

def test_result_email_follows_manual_title_revision(setup,monkeypatch):
    c,p,cfg=setup
    calls=[]
    monkeypatch.setattr(app,'call_n8n',lambda payload:(calls.append(payload) or response()))
    res=generate(c,p)
    assert res.status_code==200,res.text[:300]
    out=res.json()
    assert out['email']['subject']=='Bewerbung als Büroassistenz'
    assert out['email']['body'].endswith('Alex Beispiel')
    bid=next(r['block_id'] for r in cfg['rules'] if r.get('field')=='job_title')
    revised=c.post('/applications/revise',json={'result_id':out['result_id'],'revision':0,'replacements':{bid:'Bewerbung als Assistenz'}})
    assert revised.status_code==200,revised.text[:300]
    assert revised.json()['email']['subject']=='Bewerbung als Assistenz'
    assert 'als Assistenz.' in revised.json()['email']['body']
    assert len(calls)==1


def test_generated_typographic_hyphens_are_pdf_compatible():
    assert app.pdf_typographic_hyphens('Full\u2011Stack und KI\u2010Workflows')=='Full-Stack und KI-Workflows'
    assert app.natural_style('Full\u2011Stack, OpenAI\u2010API, 13 × 18 cm, −5, Müller')=='Full-Stack, OpenAI-API, 13 × 18 cm, −5, Müller'
    assert app.pdf_typographic_hyphens('ÄÖÜ ß − × —')=='ÄÖÜ ß − × —'


def test_generated_title_normalizes_nonbreaking_hyphen(setup):
    c,p,_=setup
    req=app.Application.model_validate(p)
    result=app.field_values(req,EXAMPLE,RESEARCH,'Full\u2011Stack Developer')
    assert result['job_title']=='Bewerbung als Full-Stack Developer'


def test_regenerate_only_unresolved_block(setup,monkeypatch):
    c,p,_=setup;calls=[]
    def fake(payload):
        calls.append(payload)
        if payload['action']=='generate': return response('Langer Text '*200)
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':TEXT if payload.get('regenerate') else 'Langer Text '*200}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    res=generate(c,p);assert res.status_code==200,res.text[:300]
    out=res.json();assert not out['layout_complete']
    url='/applications/regenerate-block'
    req={'result_id':out['result_id'],'revision':0,'block_id':BID}
    assert c.post(url,json={**req,'block_id':'p1-b009'}).status_code==422
    fixed=c.post(url,json=req);assert fixed.status_code==200,fixed.text[:300]
    v=fixed.json();assert v['layout_complete'] and v['pdf_base64'] and v['revision']==1
    assert calls[-1]['regenerate'] and calls[-1]['block_id']==BID and calls[-1]['context']['job']==p['job']
    assert {x['block_id']:x['text'] for x in v['replacements'] if x['block_id']!=BID}=={x['block_id']:x['text'] for x in out['replacements'] if x['block_id']!=BID}
    assert c.post(url,json=req).status_code==409


@pytest.mark.parametrize('notes,choice,default,expected', [
    ('Anschreiben in Englisch verfassen','auto','de','en'),
    ('in englisch','auto','de','en'),
    ('Bitte auf Deutsch schreiben','auto','en','de'),
    ('Englischkenntnisse hervorheben','auto','de','de'),
    ('Keine Hobbys erwähnen','auto','en','en'),
    ('Anschreiben in Englisch verfassen','de','en','de'),
    ('','en','de','en'),
])
def test_application_language_is_resolved_once(setup,notes,choice,default,expected):
    _,p,_=setup
    req=app.Application.model_validate({**p,'notes':notes,'language':choice})
    profile={**EXAMPLE,'preferences':{**EXAMPLE['preferences'],'language':default}}
    assert app.application_language(req,profile)==expected
    effective=app.effective_profile(profile,expected)
    assert effective['preferences']['language']==expected
    assert profile['preferences']['language']==default

def test_english_dynamic_fields_and_profile_unchanged(setup,monkeypatch):
    c,p,_=setup
    req=app.Application.model_validate({**p,'notes':'Anschreiben in Englisch verfassen','contact':'Frau Beispiel'})
    fields=app.field_values(req,EXAMPLE,RESEARCH,'Developer')
    assert fields['salutation']=='Dear Ms Beispiel,'
    assert fields['closing']=='Kind regards,'
    assert fields['job_title']=='Developer'
    assert fields['date']==app.format_date(False)
    assert c.get('/profiles/current').json()['preferences']['language']=='de'

def test_english_workflow_payload_and_repair_instructions(setup,monkeypatch):
    c,p,_=setup
    calls=[]
    def fake(payload):
        calls.append(payload)
        # Intercept the request; this test is about propagation, not translation quality.
        if payload['action']=='generate':
            return {**response('A long text '*200),'job_title':'Developer'}
        return {'version':1,'action':'repair','blocks':[{'block_id':BID,'text':TEXT}]}
    monkeypatch.setattr(app,'call_n8n',fake)
    # Rendering is independently tested; stop after the request so that existing
    # German fixture fonts and exact line budgets do not obscure this test.
    monkeypatch.setattr(app,'finish_application',lambda req,*args: {'language':req.language})
    r=generate(c,{**p,'notes':'In Englisch verfassen. Keine Hobbys erwähnen.'})
    assert r.status_code==200,r.text[:300]
    assert r.json()['language']=='en'
    assert calls[0]['language']=='en'
    assert calls[0]['profile']['preferences']['language']=='en'
    assert calls[0]['notes']=='In Englisch verfassen. Keine Hobbys erwähnen.'
    assert c.get('/profiles/current').json()['preferences']['language']=='de'
