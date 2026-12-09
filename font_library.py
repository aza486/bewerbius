"""Local font catalogue. Never fetch fonts over the network or expose raw uploads."""
from functools import lru_cache
from pathlib import Path
from io import BytesIO
from threading import RLock
import hashlib, os, re, tempfile
import pymupdf as pdf
from fontTools.ttLib import TTFont

MAX_FONT_BYTES=12*1024*1024
MAX_UPLOADS=64
MAX_TOTAL_BYTES=128*1024*1024
LOCK=RLock()
SYSTEM_ROOTS=(Path('/usr/share/fonts'),Path('/usr/local/share/fonts'))

class FontError(ValueError): pass

def font_key(value):
    # PDF subset prefixes and typographic spacing vary between exporters.
    # The unqualified regular face is often exported without "-Regular".
    # Only remove the explicit Regular suffix; retain every other style.
    value=re.sub(r'^[A-Z]{6}\+','',value).strip()
    value=re.sub(r'[\s-]+regular

def upload_dir():
    return Path(os.environ.get('TEMPLATE_DIR','data/templates')).parent/'fonts'

def metadata(source):
    with TTFont(source,lazy=True) as f:
        if f.flavor or 'fvar' in f or 'name' not in f or 'OS/2' not in f or not ('glyf' in f or 'CFF ' in f):
            raise FontError('Bitte eine statische TTF- oder OTF-Schrift verwenden.')
        if f['OS/2'].fsType & (0x0002|0x0200):
            raise FontError('Die Schrift erlaubt keine normale PDF-Einbettung.')
        names=f['name']
        ps=names.getDebugName(6) or ''
        full=names.getDebugName(4) or ''
        if not ps or len(ps)>127 or not re.fullmatch(r'[!-~]+',ps) or not full or len(full)>200 or any(ord(c)<32 for c in full):
            raise FontError('Ungültiger interner Schriftname.')
        return {'postscript':ps,'name':full,'family':names.getDebugName(16) or names.getDebugName(1) or full,'style':names.getDebugName(17) or names.getDebugName(2) or ''}

@lru_cache(maxsize=1)
def system_catalog():
    entries=[]
    for root in SYSTEM_ROOTS:
        for path in sorted(root.rglob('*')):
            if path.suffix.lower() not in ('.ttf','.otf') or not path.is_file(): continue
            try:
                if path.stat().st_size>MAX_FONT_BYTES: continue
                entries.append((path,metadata(path)))
            except Exception: continue
    return tuple(entries)

def uploaded_paths():
    return sorted(p for p in upload_dir().glob('*') if re.fullmatch(r'[a-f0-9]{64}\.(?:ttf|otf)',p.name) and p.is_file() and not p.is_symlink())

@lru_cache(maxsize=128)
def uploaded_metadata(path,mtime,size):
    return metadata(path)

def upload_catalog():
    entries=[]
    for path in uploaded_paths():
        try:
            st=path.stat()
            if st.st_size>MAX_FONT_BYTES: continue
            entries.append((path,uploaded_metadata(path,st.st_mtime_ns,st.st_size)))
        except Exception: continue
    return entries

def catalogue():
    return [{'id':p.stem if origin=='uploaded' else None,**m,'source':origin}
            for origin,items in [('uploaded',upload_catalog()),('system',system_catalog())] for p,m in items]

def exact_font(original,text,attempts=None):
    key=font_key(original)
    if not key: return None
    # User-supplied font takes precedence over installed versions, but never
    # over a usable embedded font. Match PS/full name, not family alone.
    for path,m in [*upload_catalog(),*system_catalog()]:
        if key not in (font_key(m['postscript']),font_key(m['name'])): continue
        try:
            buf=path.read_bytes()
            if len(buf)>MAX_FONT_BYTES:
                note_font_attempt(attempts);continue
            font=pdf.Font(fontbuffer=buf)
            missing=missing_glyphs(font,text)
            note_font_attempt(attempts,missing)
            if not missing: return font,buf,False
        except Exception: note_font_attempt(attempts);continue
    return None

def save_font(data):
    if not 0<len(data)<=MAX_FONT_BYTES: raise FontError('Maximal 12 MiB je Schriftdatei.')
    if data[:4] not in (b'\x00\x01\x00\x00',b'OTTO'): raise FontError('Nur statische TTF- oder OTF-Dateien werden unterstützt.')
    try:
        m=metadata(BytesIO(data))
        font=pdf.Font(fontbuffer=data)
        if font.glyph_count<2: raise FontError('Schrift enthält keine nutzbaren Zeichen.')
    except FontError: raise
    except Exception as exc: raise FontError('Schriftdatei ist beschädigt oder wird nicht unterstützt.') from exc
    digest=hashlib.sha256(data).hexdigest()
    ext='.otf' if data[:4]==b'OTTO' else '.ttf'
    with LOCK:
        directory=upload_dir()
        directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        path=directory/(digest+ext)
        existing=uploaded_paths()
        if path not in existing:
            if len(existing)>=MAX_UPLOADS or sum(p.stat().st_size for p in existing)+len(data)>MAX_TOTAL_BYTES:
                raise FontError('Schriftbibliothek voll (64 Dateien / 128 MiB).')
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as f:
                tmp=Path(f.name)
                try: f.write(data)
                except Exception:
                    tmp.unlink(missing_ok=True)
                    raise
            try: os.replace(tmp,path)
            finally: tmp.unlink(missing_ok=True)
    return {'id':digest,**m,'source':'uploaded'}

def delete_font(digest):
    if not re.fullmatch(r'[a-f0-9]{64}',digest): return False
    with LOCK:
        for p in uploaded_paths():
            if p.stem==digest:
                p.unlink(missing_ok=True)
                return True
    return False
,'',value,flags=re.I)
    return re.sub(r'[\s-]+','',value).casefold()

def missing_glyphs(font,text):
    return sorted({ord(c) for c in text if not c.isspace() and not font.has_glyph(ord(c),fallback=False)})

def note_font_attempt(attempts,missing=None):
    if attempts is not None: attempts.append(missing)


def upload_dir():
    return Path(os.environ.get('TEMPLATE_DIR','data/templates')).parent/'fonts'

def metadata(source):
    with TTFont(source,lazy=True) as f:
        if f.flavor or 'fvar' in f or 'name' not in f or 'OS/2' not in f or not ('glyf' in f or 'CFF ' in f):
            raise FontError('Bitte eine statische TTF- oder OTF-Schrift verwenden.')
        if f['OS/2'].fsType & (0x0002|0x0200):
            raise FontError('Die Schrift erlaubt keine normale PDF-Einbettung.')
        names=f['name']
        ps=names.getDebugName(6) or ''
        full=names.getDebugName(4) or ''
        if not ps or len(ps)>127 or not re.fullmatch(r'[!-~]+',ps) or not full or len(full)>200 or any(ord(c)<32 for c in full):
            raise FontError('Ungültiger interner Schriftname.')
        return {'postscript':ps,'name':full,'family':names.getDebugName(16) or names.getDebugName(1) or full,'style':names.getDebugName(17) or names.getDebugName(2) or ''}

@lru_cache(maxsize=1)
def system_catalog():
    entries=[]
    for root in SYSTEM_ROOTS:
        for path in sorted(root.rglob('*')):
            if path.suffix.lower() not in ('.ttf','.otf') or not path.is_file(): continue
            try:
                if path.stat().st_size>MAX_FONT_BYTES: continue
                entries.append((path,metadata(path)))
            except Exception: continue
    return tuple(entries)

def uploaded_paths():
    return sorted(p for p in upload_dir().glob('*') if re.fullmatch(r'[a-f0-9]{64}\.(?:ttf|otf)',p.name) and p.is_file() and not p.is_symlink())

@lru_cache(maxsize=128)
def uploaded_metadata(path,mtime,size):
    return metadata(path)

def upload_catalog():
    entries=[]
    for path in uploaded_paths():
        try:
            st=path.stat()
            if st.st_size>MAX_FONT_BYTES: continue
            entries.append((path,uploaded_metadata(path,st.st_mtime_ns,st.st_size)))
        except Exception: continue
    return entries

def catalogue():
    return [{'id':p.stem if origin=='uploaded' else None,**m,'source':origin}
            for origin,items in [('uploaded',upload_catalog()),('system',system_catalog())] for p,m in items]

def exact_font(original,text):
    key=font_key(original)
    if not key: return None
    # User-supplied font takes precedence over installed versions, but never
    # over a usable embedded font. Match PS/full name, not family alone.
    for path,m in [*upload_catalog(),*system_catalog()]:
        if key not in (font_key(m['postscript']),font_key(m['name'])): continue
        try:
            buf=path.read_bytes()
            if len(buf)>MAX_FONT_BYTES: continue
            font=pdf.Font(fontbuffer=buf)
            if all(font.has_glyph(ord(c),fallback=False) for c in text if not c.isspace()):
                return font,buf,False
        except Exception: continue
    return None

def save_font(data):
    if not 0<len(data)<=MAX_FONT_BYTES: raise FontError('Maximal 12 MiB je Schriftdatei.')
    if data[:4] not in (b'\x00\x01\x00\x00',b'OTTO'): raise FontError('Nur statische TTF- oder OTF-Dateien werden unterstützt.')
    try:
        m=metadata(BytesIO(data))
        font=pdf.Font(fontbuffer=data)
        if font.glyph_count<2: raise FontError('Schrift enthält keine nutzbaren Zeichen.')
    except FontError: raise
    except Exception as exc: raise FontError('Schriftdatei ist beschädigt oder wird nicht unterstützt.') from exc
    digest=hashlib.sha256(data).hexdigest()
    ext='.otf' if data[:4]==b'OTTO' else '.ttf'
    with LOCK:
        directory=upload_dir()
        directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        path=directory/(digest+ext)
        existing=uploaded_paths()
        if path not in existing:
            if len(existing)>=MAX_UPLOADS or sum(p.stat().st_size for p in existing)+len(data)>MAX_TOTAL_BYTES:
                raise FontError('Schriftbibliothek voll (64 Dateien / 128 MiB).')
            with tempfile.NamedTemporaryFile(dir=directory,delete=False) as f:
                tmp=Path(f.name)
                try: f.write(data)
                except Exception:
                    tmp.unlink(missing_ok=True)
                    raise
            try: os.replace(tmp,path)
            finally: tmp.unlink(missing_ok=True)
    return {'id':digest,**m,'source':'uploaded'}

def delete_font(digest):
    if not re.fullmatch(r'[a-f0-9]{64}',digest): return False
    with LOCK:
        for p in uploaded_paths():
            if p.stem==digest:
                p.unlink(missing_ok=True)
                return True
    return False
