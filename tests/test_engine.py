import json
from pathlib import Path
import pytest
import pymupdf as p
from fastapi.testclient import TestClient
from pdf_engine import analyze,render,PDFError
import server
ROOT=Path(__file__).resolve().parents[1]
DEMO=(ROOT/'examples/demo.pdf').read_bytes()
EDITS=json.loads((ROOT/'examples/edits.json').read_text())
def extract(data):
    with p.open(stream=data,filetype='pdf') as d: return ''.join(pg.get_text() for pg in d)
def test_grouping():
    a=analyze(DEMO); assert a['block_count']==12
    b=next(b for b in a['pages'][0]['blocks'] if b['id']==EDITS[0]['block_id']); assert b['line_count']==2 and b['mode']=='locked'
def test_replace_and_keep():
    data,report=render(DEMO,EDITS); t=extract(data)
    assert 'ausgeschriebene Stelle' not in t and 'möchte meine Erfahrung' in t and 'Kommunikation' in t
    assert 'Ich arbeite gerne strukturiert' in t and not report[0]['font_fallback']
def test_original_unchanged(): assert render(DEMO,[])[0]==DEMO
def test_overflow():
    with pytest.raises(PDFError) as e: render(DEMO,[dict(EDITS[0],text='Sehr langer Text. '*100)])
    assert e.value.problem['code']=='overflow'
def test_collision():
    with pytest.raises(PDFError) as e: render(DEMO,[dict(EDITS[0],area=[0,0,595,842])])
    assert e.value.problem['code']=='area_collision'
def test_unknown():
    with pytest.raises(PDFError): render(DEMO,[{'block_id':'p1-b999','text':'Test'}])
def test_duplicate():
    with pytest.raises(PDFError): render(DEMO,EDITS*2)
def test_image_only():
    with p.open() as d:
        d.new_page(); data=d.tobytes()
    with pytest.raises(PDFError) as e: analyze(data)
    assert e.value.problem['code']=='no_text'
def test_hidden():
    with p.open() as d:
        pg=d.new_page(); pg.insert_text((50,50),'hidden',render_mode=3); data=d.tobytes()
    with pytest.raises(PDFError) as e: analyze(data)
    assert e.value.problem['code']=='hidden_text'
def test_overlay():
    with p.open() as d:
        pg=d.new_page(); pg.insert_text((50,50),'first'); pg.insert_text((50,50),'second'); data=d.tobytes()
    with pytest.raises(PDFError) as e: analyze(data)
    assert e.value.problem['code']=='overlapping_text'
def test_multipage():
    with p.open() as d:
        d.insert_pdf(p.open(stream=DEMO,filetype='pdf')); d.insert_pdf(p.open(stream=DEMO,filetype='pdf')); data=d.tobytes()
    out,_=render(data,[dict(EDITS[0],block_id=EDITS[0]['block_id'].replace('p1-','p2-'))])
    with p.open(stream=out,filetype='pdf') as d:
        assert 'ausgeschriebene Stelle' in d[0].get_text() and 'ausgeschriebene Stelle' not in d[1].get_text()
def test_api(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'DATA',tmp_path); c=TestClient(server.app)
    a=c.post('/analyze',content=DEMO,headers={'content-type':'application/pdf'}); assert a.status_code==200
    tid=a.json()['template_id']; req={'template_id':tid,'edits':EDITS}
    assert c.get('/templates/'+tid+'/pdf').content==DEMO
    assert c.post('/preflight',json=req).json()['ok']
    out=c.post('/render',json=req); assert out.status_code==200 and 'möchte meine Erfahrung' in extract(out.content)
    assert c.post('/preflight',json=dict(req,edits=[dict(EDITS[0],text='Langer Text '*200)])).json()['ok'] is False
    assert c.delete('/templates/'+tid).status_code==200 and c.get('/templates/'+tid).status_code==404
def test_clipped_source():
    with p.open() as original,p.open() as target:
        page=original.new_page(); page.insert_text((50,50),'Visible'); page.insert_text((50,100),'Previously hidden personal application text that must not leak.')
        out=target.new_page(); out.show_pdf_page(p.Rect(20,20,220,60),original,0,clip=p.Rect(20,20,220,60)); data=target.tobytes()
    with pytest.raises(PDFError) as e: analyze(data)
    assert e.value.problem['code'] in ('parser_disagreement','overlapping_text','hidden_text')


def test_adaptive_field_uses_whitespace_and_protects_neighbours():
    with p.open() as d:
        page=d.new_page(width=400,height=300)
        page.insert_text((30,45),'AG',fontsize=12)
        page.insert_text((280,45),'DATE',fontsize=12)
        page.draw_rect(p.Rect(240,26,260,55),color=(1,0,0),fill=(1,0,0))
        page.insert_text((30,105),'Protected paragraph',fontsize=12)
        data=d.tobytes()
    b=analyze(data)['pages'][0]['blocks'][0]
    assert b['area'][2]>b['original_area'][2]+100
    assert b['area'][2]<240 and b['area'][3]<93
    text='International Solutions GmbH'
    out,report=render(data,[{'block_id':b['id'],'text':text}]); assert report[0]['lines']==1
    assert text in extract(out) and 'DATE' in extract(out) and 'Protected paragraph' in extract(out)
    with pytest.raises(PDFError) as err:
        render(data,[{'block_id':b['id'],'text':text,'area':b['original_area']}])
    assert err.value.problem['code']=='overflow'


def test_strict_ai_line_count_rejects_eight_rows_and_serializes_five():
    with p.open() as doc:
        pg=doc.new_page(width=400,height=400)
        for i in range(5): pg.insert_text((40,60+i*15),'Original text row',fontsize=12)
        data=doc.tobytes()
    block=analyze(data)['pages'][0]['blocks'][0]
    assert block['line_count']==5
    edit=dict(block_id=block['id'],target_lines=5,wrap_width=block['original_area'][2]-block['original_area'][0])
    with pytest.raises(PDFError) as err:
        render(data,[dict(edit,text='\n'.join(['Text row']*8))])
    assert err.value.problem['code']=='overflow'
    assert err.value.problem['actual_lines']==8
    out,report=render(data,[dict(edit,text='\n'.join(['New row']*5))])
    assert report[0]['lines']==5
    with p.open(stream=out,filetype='pdf') as doc:
        assert len([line for line in doc[0].get_text().splitlines() if line.strip()])==5
