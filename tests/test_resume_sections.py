"""Fictitious, reproducible resume PDFs; no external data, OCR or AI."""
import json
import pytest
import pymupdf as pdf
from fastapi.testclient import TestClient
import server
from resume_sections import suggest_category, permits_edit

@pytest.mark.parametrize('text,expected',[
    ('BERUFSERFAHRUNG','heading'),
    ('01/2021 - 12/2024','period'),
    ('Mark Lertus GmbH','employer'),
    ('mark@example.invalid','personal'),
    ('Bachelor of Engineering','education'),
    ('Deutsch C2','language'),
    ('Zertifikat Scrum','certification'),
    ('Softwareentwickler','role'),
    ('2023 - heute\n- Projektkoordination','mixed'),
    ('- Technische Dokumentation\n- Planung','experience'),
    ('Skills: AutoCAD, Revit','skills'),
    ('Kurzprofil: Technische Planung','summary'),
    ('Mark Lertus','unknown'),
])
def test_local_suggestions(text,expected):
    assert suggest_category(text)==expected
    if expected not in ('experience','project','skills','summary','unknown'):
        assert not permits_edit('experience','adapt',text)

def test_permissions():
    assert not permits_edit(None,'adapt','Beschreibung')
    assert not permits_edit('unknown','manual','Beschreibung')
    assert not permits_edit('employer','adapt','Beschreibung')
    assert not permits_edit('experience','generate','Beschreibung')
    assert not permits_edit('experience','field','Beschreibung')
    assert permits_edit('experience','adapt','Beschreibung')
    assert permits_edit('mixed','locked','2023')

def fixture(columns=False, pages=1):
    with pdf.open() as doc:
        for i in range(pages):
            p=doc.new_page(width=595,height=842)
            p.insert_text((50,50),'Mark Lertus',fontsize=16)
            p.insert_text((50,90),'BERUFSERFAHRUNG',fontsize=12)
            p.insert_text((50,120),'Bauform GmbH',fontsize=11)
            p.insert_text((50,150),'2023 - heute',fontsize=11)
            p.insert_text((50,180),'- Technische Dokumentation',fontsize=11)
            p.insert_text((50,230),'2022\n- Planung',fontsize=11,lineheight=1.2)
            p.insert_text((340 if columns else 50,280 if not columns else 90),'Skills: AutoCAD, Revit',fontsize=11)
        return doc.tobytes()

def setup(tmp_path,monkeypatch,data):
    monkeypatch.setattr(server,'DATA',tmp_path)
    c=TestClient(server.app)
    res=c.post('/analyze',content=data)
    assert res.status_code==200,res.text
    a=res.json()
    return c,a,'/editor/templates/'+a['template_id']

def find(a,text):
    return next(b for p in a['pages'] for b in p['blocks'] if b['text']==text)

@pytest.mark.parametrize('columns,pages',[(False,1),(True,1),(True,2)])
def test_pdf_suggestions_and_identity(tmp_path,monkeypatch,columns,pages):
    c,a,b=setup(tmp_path,monkeypatch,fixture(columns,pages))
    s=c.post(b+'/resume-suggestions',json={'splits':{}})
    assert s.status_code==200,s.text
    items={x['block_id']:x for x in s.json()['suggestions']}
    assert len(items)==a['block_count']
    assert len(a['pages'])==pages
    assert items[find(a,'Bauform GmbH')['id']]['category']=='employer'
    assert items[find(a,'- Technische Dokumentation')['id']]['editable_candidate']
    assert items[find(a,'2022\n- Planung')['id']]['category']=='mixed'
    # Suggestions never save or change the PDF or existing IDs.
    assert c.get(b+'/config').json()['rules']==[]
    assert c.get('/templates/'+a['template_id']).json()==a

def test_persist_and_reject_protected_edits(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch,fixture())
    employer=find(a,'Bauform GmbH')['id']
    description=find(a,'- Technische Dokumentation')['id']
    mixed=find(a,'2022\n- Planung')['id']
    base={'name':'CV','document_type':'resume'}
    for bid,category,mode in [(employer,'experience','adapt'),(mixed,'experience','manual'),
                              (description,'unknown','adapt'),(description,'skills','generate'),
                              (description,'skills','field')]:
        r=c.put(b+'/config',json={**base,'rules':[{'block_id':bid,'resume_category':category,'mode':mode}]})
        assert r.status_code==422,r.text
        assert r.json()['detail']['code']=='resume_protected'
    rules=[{'block_id':employer,'resume_category':'employer','mode':'locked'},
           {'block_id':description,'resume_category':'experience','mode':'adapt'}]
    res=c.put(b+'/config',json={**base,'rules':rules})
    assert res.status_code==200,res.text
    assert c.get(b+'/config').json()['rules'][0]['resume_category']=='employer'
    assert c.post(b+'/render',json={'replacements':{employer:'Andere GmbH'}}).status_code==422
    assert c.post('/render',json={'template_id':a['template_id'],'edits':[{'block_id':employer,'text':'Andere GmbH'}]}).status_code==422
    res=c.post(b+'/render',json={'replacements':{description:'- Dokumentation'}})
    assert res.status_code==200,res.text if res.status_code!=200 else ''
    with pdf.open(stream=res.content,filetype='pdf') as doc:
        text=doc[0].get_text()
        assert 'Bauform GmbH' in text and '2023 - heute' in text
        assert '- Dokumentation' in text and '- Technische Dokumentation' not in text

def test_split_changes_suggestion_not_original(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch,fixture())
    mixed=find(a,'2022\n- Planung')['id']
    result=c.post(b+'/split-preview',json={'splits':{mixed:[1]}})
    assert result.status_code==200,result.text
    result=result.json()
    s=c.post(b+'/resume-suggestions',json={'splits':{mixed:[1]}})
    assert s.status_code==200,s.text
    items={x['block_id']:x['category'] for x in s.json()['suggestions']}
    assert items[find(result,'2022')['id']]=='period'
    assert items[find(result,'- Planung')['id']]=='experience'
    assert c.get(b+'/config').json()['rules']==[]
    assert c.get('/templates/'+a['template_id']).json()==a

def test_legacy_config_remains_readable(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch,fixture())
    bid=find(a,'Bauform GmbH')['id']
    legacy={'name':'Alt','document_type':'resume','rules':[{'block_id':bid,'mode':'adapt'}]}
    (tmp_path/(a['template_id']+'.json')).write_text(json.dumps(legacy),encoding='utf-8')
    assert c.get(b+'/config').json()==legacy
    assert c.post(b+'/render',json={'replacements':{bid:'Andere GmbH'}}).status_code==422
    assert c.put(b+'/config',json={**legacy,'rules':[{'block_id':bid,'mode':'locked'}]}).status_code==200

def test_non_text_pdf_rejected(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DATA',tmp_path)
    with pdf.open() as d:
        p=d.new_page()
        p.draw_rect(pdf.Rect(30,30,150,150),fill=(0,0,0))
        data=d.tobytes()
    r=TestClient(server.app).post('/analyze',content=data)
    assert r.status_code==422
    assert r.json()['detail']['code']=='no_text'


def test_ai_classification_review_and_consent(tmp_path,monkeypatch):
    import applications
    c,a,b=setup(tmp_path,monkeypatch,fixture())
    monkeypatch.setenv('BEWERBIUS_RESUME_N8N_URL','http://n8n:5678/webhook/bewerbius-resume-v1')
    monkeypatch.setenv('BEWERBIUS_WEBHOOK_TOKEN','x'*32)
    calls=[]
    def mock(payload, *, config):
        calls.append(payload)
        assert config[0].endswith('/bewerbius-resume-v1')
        assert payload['action']=='classify_resume'
        assert all('Bauform GmbH' not in row['text'] and '2023 - heute' not in row['text'] for row in payload['blocks'])
        return {'version':1,'action':'classify_resume','blocks':[
            {'block_id':row['block_id'],'category':'personal' if row['text']=='Mark Lertus' else 'experience','recommend_adapt':row['text']!='Mark Lertus'}
            for row in payload['blocks']]}
    monkeypatch.setattr(applications,'call_n8n',mock)
    assert c.post(b+'/resume-ai-suggestions',json={'splits':{}}).status_code==422
    assert not calls
    assert c.get('/editor/resume-ai-status').json()=={'configured':True}
    res=c.post(b+'/resume-ai-suggestions',json={'splits':{},'consent':True})
    assert res.status_code==200,res.text
    rows={x['block_id']:x for x in res.json()['suggestions']}
    assert rows[find(a,'Mark Lertus')['id']]['category']=='personal'
    assert rows[find(a,'Mark Lertus')['id']]['recommend_adapt'] is False
    assert rows[find(a,'- Technische Dokumentation')['id']]['recommend_adapt'] is True
    assert rows[find(a,'Bauform GmbH')['id']]['source']=='local'
    assert rows[find(a,'- Technische Dokumentation')['id']]['source']=='ai'
    assert c.get(b+'/config').json()['rules']==[]
    assert len(calls)==1

def test_ai_classification_rejects_bad_response(tmp_path,monkeypatch):
    import applications
    c,a,b=setup(tmp_path,monkeypatch,fixture())
    monkeypatch.setenv('BEWERBIUS_RESUME_N8N_URL','http://n8n:5678/webhook/bewerbius-resume-v1')
    monkeypatch.setenv('BEWERBIUS_WEBHOOK_TOKEN','x'*32)
    for result in [
        {'version':1,'action':'classify_resume','blocks':[]},
        {'version':1,'action':'classify_resume','blocks':[{'block_id':'p1-b999','category':'skills'}]},
        {'version':1,'action':'classify_resume','blocks':[{'block_id':find(a,'Mark Lertus')['id'],'category':[]}]},
        {'version':1,'action':'classify_resume','blocks':[{'block_id':find(a,'Mark Lertus')['id'],'category':'personal','text':'extra'}]},
    ]:
        monkeypatch.setattr(applications,'call_n8n',lambda payload,config:result)
        r=c.post(b+'/resume-ai-suggestions',json={'splits':{},'consent':True})
        assert r.status_code==502,r.text
        assert c.get(b+'/config').json()['rules']==[]
    monkeypatch.delenv('BEWERBIUS_RESUME_N8N_URL')
    assert c.post(b+'/resume-ai-suggestions',json={'splits':{},'consent':True}).status_code==503


def test_wrapped_bullet_grouping(tmp_path,monkeypatch):
    with pdf.open() as doc:
        p=doc.new_page(width=595,height=842)
        indent=pdf.get_text_length('- ',fontname='helv',fontsize=11)
        p.insert_text((50,80),'BERUFSERFAHRUNG',fontsize=12)
        p.insert_text((50,120),'- Technische Dokumentation und',fontsize=11)
        p.insert_text((50+indent,137),'Planung von Projekten',fontsize=11)
        p.insert_text((50,175),'- Weitere Aufgaben',fontsize=11)
        p.insert_text((330,137),'Andere Spalte',fontsize=11)
        data=doc.tobytes()
    c,a,b=setup(tmp_path,monkeypatch,data)
    plain_ids={x['id'] for p in a['pages'] for x in p['blocks']}
    r=c.post(b+'/split-preview',json={'splits':{},'resume_grouping':True})
    assert r.status_code==200,r.text
    grouped=r.json()
    block=find(grouped,'- Technische Dokumentation und\nPlanung von Projekten')
    assert len(block['resume_parts'])==2
    assert set(block['resume_parts'])<=plain_ids
    assert block['line_origins'][1][0]>block['line_origins'][0][0]
    assert block['id'] not in plain_ids
    assert find(grouped,'Andere Spalte')['id']==find(a,'Andere Spalte')['id']
    cfg={'name':'CV','document_type':'resume','resume_grouping':True,'rules':[{'block_id':block['id'],'mode':'adapt','resume_category':'experience'}]}
    r=c.put(b+'/config',json=cfg)
    assert r.status_code==200,r.text
    assert c.get('/templates/'+a['template_id']).json()==grouped
    replacement='- Technische Dokumentation\nProjektplanung'
    r=c.post(b+'/render',json={'replacements':{block['id']:replacement}})
    assert r.status_code==200,r.text if r.status_code!=200 else ''
    with pdf.open(stream=r.content,filetype='pdf') as doc:
        assert 'Andere Spalte' in doc[0].get_text()
        assert 'Weitere Aufgaben' in doc[0].get_text()
        assert 'Projektplanung' in doc[0].get_text()
        words=doc[0].get_text('words')
        origin=next(w for w in words if w[4]=='Projektplanung')
        assert abs(origin[0]-block['line_origins'][1][0])<.2
    assert c.get('/templates/'+a['template_id']+'/pdf').content==data
