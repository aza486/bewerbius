"""CV optimization regression: no real OpenAI calls."""
import base64
import pytest
import pymupdf as pdf
from fastapi.testclient import TestClient
import server, applications, resumes
from test_resume_sections import fixture, setup, find

JOB='Wir suchen einen Bauingenieur für technische Dokumentation, Projektplanung und Koordination von Fachplanern.'

def prepare(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch,fixture(columns=True,pages=2))
    description=find(a,'- Technische Dokumentation')['id']
    employer=find(a,'Bauform GmbH')['id']
    cfg={'name':'CV','document_type':'resume','rules':[
        {'block_id':description,'mode':'adapt','resume_category':'experience'},
        {'block_id':employer,'mode':'locked','resume_category':'employer'},
    ]}
    assert c.put(b+'/config',json=cfg).status_code==200
    assert c.put('/profiles/current',json={'skills':[{'name':'Dokumentation'},{'name':'Python'}],'personal_information':{'email':'private@example.invalid'}}).status_code==200
    monkeypatch.setenv('BEWERBIUS_RESUME_N8N_URL','http://n8n:5678/webhook/bewerbius-resume-v1')
    monkeypatch.setenv('BEWERBIUS_WEBHOOK_TOKEN','x'*32)
    return c,a,b,cfg,description,employer

def test_fact_checks():
    assert resumes.safe_text('- Technische Dokumentation','- Dokumentation','experience',['Dokumentation'])
    assert not resumes.safe_text('- 10 Projekte','- 20 Projekte','experience')
    assert not resumes.safe_text('- Dokumentation','Dokumentation','experience')
    assert not resumes.safe_text('Planung','Planung bei Muster GmbH','experience')
    assert not resumes.safe_text('Planung mit AutoCAD','Planung','experience',['AutoCAD'])
    assert resumes.safe_text('Skills: AutoCAD, Revit','Skills: Revit, AutoCAD','skills')
    assert not resumes.safe_text('Skills: AutoCAD, Revit','Skills: Python, Revit','skills')
    assert resumes.matched_skills({'skills':[{'name':'CAD'},{'name':'AutoCAD'}]},'AutoCAD')==['AutoCAD']

def test_cv_end_to_end(tmp_path,monkeypatch):
    c,a,b,cfg,bid,employer=prepare(tmp_path,monkeypatch)
    calls=[]
    def mock(payload, *, config):
        calls.append(payload)
        assert payload['action']=='optimize_resume'
        assert payload['url']=='https://example.invalid/job'
        assert config[0].endswith('/bewerbius-resume-v1')
        assert [x['block_id'] for x in payload['blocks']]==[bid]
        assert payload['blocks'][0]['matched_skills']==['Dokumentation']
        assert 'private@example.invalid' not in str(payload)
        assert 'Python' not in str(payload)
        return {'version':1,'action':'optimize_resume','blocks':[{'block_id':bid,'text':'- Dokumentation','short_text':'- Dokumentation','reason':'Passend zur Stelle'}]}
    monkeypatch.setattr(resumes,'call_n8n',mock)
    req={'template_id':a['template_id'],'job':JOB,'url':'https://example.invalid/job','consent':True}
    assert c.post('/resumes/optimize',json={**req,'consent':False}).status_code==422
    assert not calls
    assert c.post('/resumes/optimize',json={**req,'url':'file:///etc/passwd'}).status_code==422
    assert not calls
    assert c.get('/resumes/status').json()['configured']
    r=c.post('/resumes/optimize',json=req)
    assert r.status_code==200,r.text
    result=r.json()
    assert result['page_count']==2
    assert len(calls)==1
    assert result['blocks'][0]['text']=='- Dokumentation'
    review={'template_id':a['template_id'],'fingerprint':result['fingerprint'],'replacements':{bid:'- Dokumentation'}}
    assert c.post('/resumes/export',json=review).status_code==422
    preview=c.post('/resumes/preview',json={**review,'page':2})
    assert preview.status_code==200,preview.text
    assert base64.b64decode(preview.json()['image_base64']).startswith(b'\x89PNG')
    assert preview.json()['page_count']==2
    r=c.post('/resumes/export',json={**review,'confirmed':True})
    assert r.status_code==200,r.text if r.status_code!=200 else ''
    with pdf.open(stream=r.content,filetype='pdf') as doc:
        assert len(doc)==2
        assert 'Bauform GmbH' in doc[0].get_text()
        assert '2023 - heute' in doc[0].get_text()
        assert '- Dokumentation' in doc[0].get_text()
        assert '- Technische Dokumentation' in doc[1].get_text()
    assert c.post('/resumes/export',json={**review,'confirmed':True,'replacements':{employer:'Neue GmbH'}}).status_code==422
    assert c.post('/resumes/export',json={**review,'confirmed':True,'replacements':{bid:'- Dokumentation für 100 Kunden'}}).status_code==422
    assert c.put(b+'/config',json={**cfg,'name':'CV geändert'}).status_code==200
    assert c.post('/resumes/export',json={**review,'confirmed':True}).status_code==409

def test_invalid_or_unfitting_candidates(tmp_path,monkeypatch):
    c,a,b,cfg,bid,_=prepare(tmp_path,monkeypatch)
    req={'template_id':a['template_id'],'job':JOB,'consent':True}
    monkeypatch.setattr(resumes,'call_n8n',lambda *args,**kwargs:{'version':1,'action':'optimize_resume','blocks':[]})
    assert c.post('/resumes/optimize',json=req).status_code==502
    monkeypatch.setattr(resumes,'call_n8n',lambda *args,**kwargs:{'version':1,'action':'optimize_resume','blocks':[{'block_id':bid,'text':'- Dokumentation für 100 Kunden','short_text':'- Dokumentation '+('zu lang '*100),'reason':'Test'}]})
    r=c.post('/resumes/optimize',json=req)
    assert r.status_code==200,r.text
    block=r.json()['blocks'][0]
    assert block['text']==block['original']
    assert block['warning']
