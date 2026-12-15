import json
from pathlib import Path
from fastapi.testclient import TestClient
import pymupdf as pdf
import server
ROOT=Path(__file__).resolve().parents[1]
DEMO=(ROOT/'examples/demo.pdf').read_bytes()
EDIT=json.loads((ROOT/'examples/edits.json').read_text())[0]

def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DATA',tmp_path); c=TestClient(server.app)
    a=c.post('/analyze',content=DEMO).json(); return c,a,'/editor/templates/'+a['template_id']

def test_assets_preview(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch)
    assert 'Bewerbius' in c.get('/').text
    assert c.get('/assets/app.js').status_code==200
    assert c.get(b+'/pages/1.png').content.startswith(b'\x89PNG')
    assert c.get(b+'/pages/2.png').status_code==404

def test_config_persist_delete(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch)
    config={'name':'Test','document_type':'resume','rules':[{'block_id':EDIT['block_id'],'mode':'locked','resume_category':'unknown','instruction':'Individuell'}]}
    assert c.put(b+'/config',json=config).status_code==200
    assert c.get(b+'/config').json()['rules'][0]['instruction']=='Individuell'
    assert c.get(b+'/config').json()['rules'][0]['resume_category']=='unknown'
    assert c.get('/editor/templates').json()[0]['name']=='Test'
    c.delete('/templates/'+a['template_id']); assert not list(tmp_path.iterdir())

def test_locked_default_and_explicit(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch); req={'replacements':{EDIT['block_id']:EDIT['text']}}
    assert c.post(b+'/render',json=req).status_code==422
    assert c.put(b+'/config',json={'name':'Test','rules':[{'block_id':EDIT['block_id'],'mode':'locked'}]}).status_code==200
    assert c.post(b+'/render',json=req).json()['detail']['code']=='locked_block'

def test_manual_render_and_overflow(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch); bid=EDIT['block_id']
    assert c.put(b+'/config',json={'name':'Test','rules':[{'block_id':bid,'mode':'manual','manual_text':EDIT['text']}]}).status_code==200
    assert c.post(b+'/preflight',json={}).json()['ok']
    res=c.post(b+'/render',json={}); assert res.status_code==200
    with pdf.open(stream=res.content,filetype='pdf') as d: assert 'möchte meine Erfahrung' in d[0].get_text()
    assert c.post(b+'/preflight',json={'replacements':{bid:'Zu lang '*500}}).json()['problem']['code']=='overflow'

def test_invalid_config(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch); bid=EDIT['block_id']
    for r in [{'block_id':'p1-b999','mode':'manual'},{'block_id':bid,'mode':'field','field':'bogus'},{'block_id':bid,'mode':'generate','area':[0,0,595,842]}]:
        assert c.put(b+'/config',json={'name':'Test','rules':[r]}).status_code==422
    assert c.get(b+'/config').json()['rules']==[]


def test_only_cover_letter_and_resume_can_be_saved(tmp_path,monkeypatch):
    c,a,b=setup(tmp_path,monkeypatch)
    cfg={'name':'Test','rules':[]}
    for kind in ('cover_letter','resume'):
        assert c.put(b+'/config',json={**cfg,'document_type':kind}).status_code==200
    rejected=c.put(b+'/config',json={**cfg,'document_type':'other'})
    assert rejected.status_code==422
    assert rejected.json()['detail']['code']=='invalid_document_type'
    assert c.get(b+'/config').json()['document_type']=='resume'
    # Existing legacy data remains accessible until the user chooses a type.
    legacy={**cfg,'document_type':'other'}
    (tmp_path/(a['template_id']+'.json')).write_text(json.dumps(legacy),encoding='utf-8')
    assert c.get(b+'/config').json()==legacy
    assert c.get('/templates/'+a['template_id']).status_code==200
    assert c.get('/editor/templates').json()[0]['document_type']=='other'
    assert c.put(b+'/config',json={**legacy,'document_type':'resume'}).status_code==200
    assert 'value="other"' not in c.get('/').text
