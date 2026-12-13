import json
from pathlib import Path
from fastapi.testclient import TestClient
import server
from profiles import Profile, MAX_PROFILE_BYTES
ROOT=Path(__file__).resolve().parents[1]
EXAMPLE=json.loads((ROOT/'examples/profile.example.json').read_text())

def client(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DATA',tmp_path/'templates')
    return TestClient(server.app)

def test_profile_import_validate_save_reload_delete(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch)
    assert c.get('/profiles/current').json() is None
    res=c.post('/profiles/validate',json=EXAMPLE)
    assert res.status_code==200
    assert c.get('/profiles/current').json() is None
    assert c.put('/profiles/current',json=EXAMPLE).json()==res.json()
    assert (tmp_path/'profiles/profile.json').exists()
    c=TestClient(server.app)
    assert c.get('/profiles/current').json()==res.json()
    assert c.get('/profiles/current').headers['cache-control']=='no-store'
    assert c.delete('/profiles/current').json()=={'ok':True}
    assert c.get('/profiles/current').json() is None

def test_skill_only_profile_and_no_invented_values(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch)
    r=c.put('/profiles/current',json={'skills':[{'name':'Python'}]})
    assert r.status_code==200
    p=r.json()
    assert p['skills']==[{'name':'Python','level':'unspecified'}]
    assert p['work_experience']==[] and p['personal_information']=={}
    assert p['preferences']['invent_experience'] is False

def test_invalid_import_preserves_saved_data(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch); saved=c.put('/profiles/current',json=EXAMPLE).json()
    for invalid in [[],{'schema_version':'2.0'},{'skills':[{'name':'   '}]},{'skills':[{'name':'Python','level':'senior'}]},{'skills':[{'name':'Python','experience_years':-1}]},{'skills':[{'name':'Python','experience_years':'3'}]},{'skills':[{'name':'Python','unknown':'secret'}]},{'preferences':{'invent_experience':True}},{'work_experience':[{'employer':'Test','role':'Test','start':'2024-13'}]},{'work_experience':[{'employer':'Test','role':'Test','start':'2024-09','end':'2024-02'}]},{'work_experience':[{'employer':'Test','role':'Test','current':True,'end':'2025'}]}]:
        r=c.put('/profiles/current',json=invalid)
        assert r.status_code==422,(invalid,r.text)
        assert c.get('/profiles/current').json()==saved

def test_malformed_duplicate_nonfinite_size(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch); headers={'Content-Type':'application/json'}
    for raw in [b'{',b'{"skills":[],"skills":[]}',b'{"skills":[{"name":"Test","experience_years":NaN}]}',b'\xff',b'['*2000+b']'*2000,b'{"summary":"\\ud800"}']:
        r=c.put('/profiles/current',content=raw,headers=headers)
        assert r.status_code==422,(raw[:50],r.text)
    assert c.put('/profiles/current',content=b' '* (MAX_PROFILE_BYTES+1),headers=headers).status_code==413
    assert c.put('/profiles/current',content=b'{}').status_code==415
    assert c.get('/profiles/current').json() is None

def test_schema_assets_and_brand(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch)
    s=json.loads((ROOT/'schemas/profile.schema.json').read_text()); s.pop('$schema')
    assert c.get('/profiles/schema').json()==s==Profile.model_json_schema()
    home=c.get('/').text
    assert 'Bewerbius – Bewerbung in Rekordzeit' in home and 'Mein Profil' in home
    assert c.get('/assets/profile.js').status_code==200
    for name in ['profile.template.json','profile.example.json']:
        r=c.get('/assets/'+name); assert r.status_code==200
        assert c.post('/profiles/validate',json=r.json()).status_code==200
    assert c.get('/assets/profile-prompt.txt').status_code==200
    assert c.get('/health').json()=={'ok':True,'version':'0.5.0-rc.1','phase':4}

def test_profile_is_independent_of_template_delete(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch); saved=c.put('/profiles/current',json=EXAMPLE).json()
    a=c.post('/analyze',content=(ROOT/'examples/demo.pdf').read_bytes()).json()
    tid=a['template_id']; assert c.delete('/templates/'+tid).status_code==200
    assert c.get('/profiles/current').json()==saved


def test_optional_personal_interests_and_values(tmp_path,monkeypatch):
    c=client(tmp_path,monkeypatch)
    old=c.put('/profiles/current',json={'skills':[{'name':'Python'}]}).json()
    assert old['hobbies']==old['interests']==old['values']==[]
    new={**old,'hobbies':['Radfahren'],'interests':['Technik'],'values':['Nachvollziehbare Lösungen entwickeln']}
    r=c.put('/profiles/current',json=new)
    assert r.status_code==200,r.text
    assert c.get('/profiles/current').json()==r.json()
    assert r.json()['skills']==old['skills']
    assert c.put('/profiles/current',json={**new,'hobbies':[' ']}).status_code==422
    assert c.get('/profiles/current').json()==r.json()
