from io import BytesIO
from pathlib import Path
import pytest
import pymupdf as pdf
from fontTools import subset
from fontTools.ttLib import TTFont
from fastapi.testclient import TestClient
import font_library as library
from pdf_engine import choose_font, PDFError
import server

@pytest.fixture
def local_font(tmp_path,monkeypatch):
    monkeypatch.setattr(library,'upload_dir',lambda:tmp_path/'fonts')
    paths=sorted(Path('/usr/share/fonts').rglob('LiberationSans-Bold.ttf'))
    if not paths: pytest.skip('Liberation Sans Bold not installed')
    data=paths[0].read_bytes()
    monkeypatch.setattr(library,'system_catalog',lambda:())
    return data

def test_names_and_styles():
    assert library.font_key('ABCDEF+LiberationSans-Bold')==library.font_key('Liberation Sans Bold')
    assert library.font_key('LiberationSans-Bold')!=library.font_key('LiberationSans-Regular')
    assert library.font_key('Calibri')!=library.font_key('Carlito')

def test_upload_and_subset_recovery(local_font):
    client=TestClient(server.app)
    assert client.post('/fonts',content=b'fake',headers={'Content-Type':'application/octet-stream'}).status_code==422
    assert client.post('/fonts',content=local_font).status_code==415
    with TTFont(BytesIO(local_font)) as font:
        sub=subset.Subsetter()
        sub.populate(text='ABC')
        sub.subset(font)
        out=BytesIO();font.save(out)
    with pdf.open() as doc:
        page=doc.new_page()
        page.insert_font(fontname='Test',fontbuffer=out.getvalue())
        page.insert_text((50,50),'ABC',fontname='Test')
        line={'font':'LiberationSans-Bold','flags':16}
        _,_,fallback=choose_font(doc,page,line,'ABC',False)
        assert not fallback
        with pytest.raises(PDFError) as err: choose_font(doc,page,line,'DEF',False)
        assert err.value.problem['code']=='font_unavailable'
        headers={'Content-Type':'application/octet-stream'}
        response=client.post('/fonts',content=local_font,headers=headers)
        assert response.status_code==200,response.text
        fid=response.json()['id']
        assert client.post('/fonts',content=local_font,headers=headers).json()['id']==fid
        assert len(client.get('/fonts').json())==1
        f,buf,fallback=choose_font(doc,page,line,'DEF',False)
        assert buf==local_font and not fallback and f.has_glyph(ord('D'),fallback=False)
        assert library.exact_font('LiberationSans-Regular','DEF') is None
        assert client.delete('/fonts/'+fid).status_code==200
        assert client.get('/fonts').json()==[]
        assert choose_font(doc,page,line,'DEF',True)[2]

def test_native_exact_font():
    paths=sorted(Path('/usr/share/fonts').rglob('LiberationSans-Bold.ttf'))
    if not paths: pytest.skip('Liberation Sans Bold not installed')
    chosen=library.exact_font('LiberationSans-Bold','Bewerbung als Entwickler')
    assert chosen is not None and not chosen[2]


def test_regular_face_alias_without_style_confusion():
    assert library.font_key('LiberationSans')==library.font_key('LiberationSans-Regular')
    assert library.font_key('ABCDEF+Liberation Sans Regular')==library.font_key('LiberationSans')
    assert library.font_key('LiberationSans-Bold')!=library.font_key('LiberationSans')
    assert library.font_key('LiberationSans-Italic')!=library.font_key('LiberationSans')

def test_installed_regular_without_suffix():
    paths=sorted(Path('/usr/share/fonts').rglob('LiberationSans-Regular.ttf'))
    if not paths: pytest.skip('Liberation Sans Regular not installed')
    picked=library.exact_font('LiberationSans','Bewerbung für Entwickler')
    assert picked is not None and not picked[2]
    assert library.font_key(picked[0].name)==library.font_key('LiberationSans')

def test_font_diagnoses_absent_glyph(local_font):
    library.save_font(local_font)
    with pdf.open() as doc:
        page=doc.new_page()
        with pytest.raises(PDFError) as err:
            choose_font(doc,page,{'font':'LiberationSans-Bold','flags':16},'\u0378',False)
        assert err.value.problem['font_reason']=='missing_glyphs'
        assert err.value.problem['missing_codepoints']==['U+0378']
        with pytest.raises(PDFError) as err:
            choose_font(doc,page,{'font':'NotInstalled','flags':0},'ABC',False)
        assert err.value.problem['font_reason']=='font_not_found'
