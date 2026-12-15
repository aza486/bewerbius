"""Phase 1: deterministic PDF section discovery and text-only replacement."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import hashlib, math, re, subprocess, unicodedata
import pymupdf as pdf
from font_library import font_key, exact_font, missing_glyphs, note_font_attempt

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 20
MAX_LINES = 3000

class PDFError(ValueError):
    def __init__(self, code, message, block_id=None, **details):
        super().__init__(message)
        self.problem = dict(code=code, message=message, block_id=block_id, **details)

def open_pdf(data):
    if len(data) > MAX_BYTES or not data.startswith(b'%PDF-'):
        raise PDFError('invalid_pdf', 'PDF erwartet (max. 20 MiB).')
    try:
        doc = pdf.open(stream=data, filetype='pdf')
    except Exception as e:
        raise PDFError('invalid_pdf', 'PDF konnte nicht gelesen werden.') from e
    if doc.needs_pass or not 1 <= doc.page_count <= MAX_PAGES:
        doc.close(); raise PDFError('unsupported_pdf', 'Keine verschlüsselten PDFs; 1–20 Seiten.')
    return doc

def rect(items):
    r = pdf.Rect(items[0]);
    for item in items[1:]: r |= pdf.Rect(item)
    return r

def rounded(r): return [round(x, 4) for x in r]
def name(s): return re.sub(r'^[A-Z]{6}\+', '', s)
def style(span): return (name(span['font']), round(span['size'], 2), span['color'], span['flags'], span.get('alpha',255))
def signature(ch): return (ch['c'], *(round(v, 1) for v in ch['origin']))
def visible_chars(lines): return Counter(signature(c) for l in lines for c in l['chars'] if c['c'].strip())

def page_lines(page):
    lines=[]
    for block in page.get_text('rawdict', flags=pdf.TEXTFLAGS_RAWDICT & ~pdf.TEXT_PRESERVE_IMAGES)['blocks']:
        for line in block.get('lines', []):
            spans=[s for s in line['spans'] if s['chars']]
            chars=[c for s in spans for c in s['chars']]
            text=''.join(c['c'] for c in chars)
            if not text.strip(): continue
            s=spans[0]
            homogeneous=all(style(v)==style(s) for v in spans)
            horizontal=abs(line['dir'][0]-1)<.001 and abs(line['dir'][1])<.001 and line['wmode']==0
            lines.append(dict(text=text.rstrip(), bbox=list(line['bbox']), origin=list(s['origin']),
                font=s['font'], size=s['size'], color=s['color'], flags=s['flags'], alpha=s.get('alpha',255),
                ascender=s['ascender'], descender=s['descender'], chars=chars,
                editable=homogeneous and horizontal and s.get('alpha',255)>0))
    return lines

def adaptive_areas(page, blocks):
    """Allocate whitespace, keeping old text and nearby graphics reserved.
    Existing coordinates/IDs remain stable. Explicit editor overrides take precedence.
    """
    bases=[pdf.Rect(b['area']) for b in blocks]
    old=[pdf.Rect(b['bbox']) for b in blocks]
    graphic=[]
    for d in page.get_drawings():
        r=pdf.Rect(d['rect']); pad=max(.5,float(d.get('width') or 0)/2)
        graphic.append(r+(-pad,-pad,pad,pad))
    graphic.extend(pdf.Rect(i['bbox']) for i in page.get_image_info())
    margin=min(36,max(0,min(r.x0 for r in old)))
    allocated=[]
    for i,b in enumerate(blocks):
        a=pdf.Rect(bases[i]); o=old[i]; gap=max(1,b['font_size']*.18)
        if not b['editable']:
            allocated.append(a); continue
        # A background containing the source text is a boundary, not an obstacle.
        bounds=pdf.Rect(page.rect); bounds.x1=max(a.x1,bounds.x1-margin); bounds.y1=max(a.y1,bounds.y1-margin)
        obstacles=[r for j,r in enumerate(bases) if j!=i]+allocated
        for r in graphic:
            if r.contains(o):
                bounds.x1=min(bounds.x1,max(a.x1,r.x1-gap)); bounds.y1=min(bounds.y1,max(a.y1,r.y1-gap))
            elif (r&o).get_area()==0: obstacles.append(r)
            else:
                # Ambiguous partial graphic overlap: do not grow into it.
                bounds.x1=min(bounds.x1,a.x1); bounds.y1=min(bounds.y1,a.y1)
        # Respect nearby right-hand columns even if their first line is slightly offset.
        band=max(b['line_height']*2, b['font_size']*2)
        right=bounds.x1
        for r in obstacles:
            if r.x0>=a.x1-.001 and r.y0<a.y1+band and r.y1>a.y0-band:
                right=min(right,r.x0-gap)
        a.x1=max(a.x1,right)
        bottom=bounds.y1
        for r in obstacles:
            if r.x0<a.x1 and r.x1>a.x0 and r.y0>=a.y1-.001:
                bottom=min(bottom,r.y0-gap)
        a.y1=max(a.y1,bottom)
        # Do not let a new rectangle intersect any other reserved text area.
        if any((a&r).get_area()>.02 for r in obstacles): a=pdf.Rect(bases[i])
        b['original_area']=rounded(bases[i]); b['area']=rounded(a)
        b['original_estimated_characters']=b['estimated_characters']
        b['estimated_characters']=min(20000,max(b['estimated_characters'],round(b['estimated_characters']*a.get_area()/max(1,bases[i].get_area()))))
        allocated.append(a)


def discover(doc,splits=None,*,resume_grouping=False):
    pages=[]; groups=[]; line_total=0; warnings=[]
    for p in doc:
        if p.rotation or next(p.widgets(),None) is not None or any(a.type[0]==pdf.PDF_ANNOT_REDACT for a in (p.annots() or [])):
            raise PDFError('unsupported_page','Gedrehte Seiten, Formularfelder und bestehende Redaktionen werden nicht unterstützt.')
        lines=page_lines(p); line_total += len(lines)
        if line_total > MAX_LINES: raise PDFError('too_complex','Zu viele Textzeilen.')
        if not lines: raise PDFError('no_text',f'Seite {p.number+1} hat keinen extrahierbaren Text (OCR/Pfade nicht unterstützt).')
        if any(t['type']==3 or t.get('opacity',1)==0 for t in p.get_texttrace()):
            raise PDFError('hidden_text','Unsichtbare Textebene erkannt. Bitte saubere Original-PDF verwenden.')
        for i,l in enumerate(lines):
            a=pdf.Rect(l['bbox'])
            if not p.rect.contains(a) or not l['editable']:
                l['editable']=False
            for other in lines[:i]:
                b=pdf.Rect(other['bbox']); inter=a & b
                if abs(l['origin'][1]-other['origin'][1]) < min(l['size'],other['size'])*.45 and inter.width > min(a.width,b.width)*.35 and inter.height > min(a.height,b.height)*.5:
                    raise PDFError('overlapping_text','Überlagerte Texte erkannt. Bitte saubere Original-PDF verwenden.')
        local=[]
        # Group nearby aligned lines with matching font and spacing, never across columns.
        for l in sorted(lines,key=lambda l:(l['origin'][1],l['origin'][0])):
            candidates=[]
            for g in local:
                last=g[-1]; dy=l['origin'][1]-last['origin'][1]
                if not l['editable'] or not last['editable'] or style(l)!=style(last): continue
                if abs(l['origin'][0]-last['origin'][0])>l['size']*.35 or not .72*l['size']<=dy<=1.95*l['size']: continue
                if len(g)>1 and abs(dy-(last['origin'][1]-g[-2]['origin'][1]))>l['size']*.3: continue
                candidates.append((dy,g))
            if candidates: min(candidates,key=lambda x:x[0])[1].append(l)
            else: local.append([l])
        local.sort(key=lambda g:(g[0]['origin'][1],g[0]['origin'][0]))
        pg=[]
        for i,g in enumerate(local):
            first=g[0]; box=rect([l['bbox'] for l in g]); size=first['size'];
            step=sum(b['origin'][1]-a['origin'][1] for a,b in zip(g,g[1:]))/(len(g)-1) if len(g)>1 else size*1.35
            # Reuse measured column width from multi-line neighbors only. Short fields keep their own width.
            width=box.width
            if len(g)>1:
                for h in local:
                    if len(h)>1 and style(h[0])==style(first) and abs(h[0]['origin'][0]-first['origin'][0])<size*.35:
                        width=max(width,rect([l['bbox'] for l in h]).x1-box.x0)
            right=min(p.rect.x1,box.x0+width+size*.15)
            for h in local:
                if h is g: continue
                b=rect([l['bbox'] for l in h]);
                if b.x0>=box.x1 and b.y0<box.y1 and b.y1>box.y0: right=min(right,b.x0)
            area=pdf.Rect(box.x0,box.y0,max(box.x1,right),box.y1)
            block_id=f'p{p.number+1}-b{i+1:03d}'
            text='\n'.join(l['text'] for l in g)
            item=dict(id=block_id,page=p.number+1,text=text,bbox=rounded(box),area=rounded(area),
                font=first['font'],font_size=round(size,4),color=first['color'],opacity=first['alpha']/255,line_height=round(step,4),
                line_count=len(g),estimated_characters=len(text),editable=all(l['editable'] for l in g),mode='locked')
            pg.append(item); groups.append((item,g))
        adaptive_areas(p,pg)
        pages.append(dict(page=p.number+1,width=p.rect.width,height=p.rect.height,blocks=pg))
    if splits:
        pages,groups=apply_splits(pages,groups,splits)
    if resume_grouping:
        pages,groups=group_resume_bullets(pages,groups)
    if any(not item['editable'] for item,_ in groups): warnings.append('Gemischte, gedrehte oder außerhalb der Seite liegende Textbereiche bleiben gesperrt.')
    return dict(schema_version='1.0',template_id='',pages=pages,warnings=warnings,block_count=len(groups)),groups

RESUME_BULLET=re.compile(r'^\s*(?:[•●▪◦‣–-]|\d+[.)])\s+')

def group_resume_bullets(pages,groups):
    """Join only geometrically unambiguous wrapped bullets, keeping stable base IDs.
    Never silently merge a split or a different font, page or column.
    New IDs are disjoint from base and split IDs.
    """
    used=set()
    output=[]
    for b,ls in groups:
        if b['id'] in used: continue
        if not b['editable'] or b.get('split_parent') or not RESUME_BULLET.match(ls[0]['text']):
            output.append((b,ls));continue
        parts=[b]; lines=list(ls)
        first=ls[0]; size=first['size']
        # Determine hanging indentation from the actual first text glyph.
        match=RESUME_BULLET.match(first['text'])
        chars=first['chars']
        if match.end()>=len(chars):
            output.append((b,ls));continue
        indent=chars[match.end()]['origin'][0]-first['origin'][0]
        if not .25*size<=indent<=3*size:
            output.append((b,ls));continue
        while len(lines)<12:
            last=lines[-1]; candidates=[]
            for other,ol in groups:
                if other['id']==b['id'] or other['id'] in used or any(x['id']==other['id'] for x in parts) or other['page']!=b['page'] or not other['editable'] or other.get('split_parent'): continue
                start=ol[0]; dy=start['origin'][1]-last['origin'][1]
                if not .8*size<=dy<=1.85*size or style(start)!=style(first): continue
                if any(RESUME_BULLET.match(x['text']) for x in ol): continue
                if any(abs(x['origin'][0]-(first['origin'][0]+indent))>size*.35 for x in ol): continue
                if len(lines)>1 and abs(dy-(last['origin'][1]-lines[-2]['origin'][1]))>size*.35: continue
                # A bullet start or other intervening line must not be crossed.
                if any(q['page']==b['page'] and q['id'] not in {x['id'] for x in parts} and q['id']!=other['id'] and
                    last['origin'][1]+.1<ql[0]['origin'][1]<start['origin'][1]-.1 and
                    abs(ql[0]['origin'][0]-first['origin'][0])<size*3 for q,ql in groups):
                    continue
                candidates.append((other,ol))
            if len(candidates)!=1: break
            other,ol=candidates[0];parts.append(other);lines.extend(ol)
        if len(parts)==1:
            output.append((b,ls));continue
        box=rect([l['bbox'] for l in lines])
        # Do not consume an unrelated block inside the new bounding box.
        ids={x['id'] for x in parts}
        if any(q['page']==b['page'] and q['id'] not in ids and (box & pdf.Rect(q['bbox'])).get_area()>max(.02,size*.01) for q,_ in groups):
            output.append((b,ls));continue
        used.update(ids)
        text='\n'.join(l['text'] for l in lines)
        item=dict(b,id=f"p{b['page']}-b{20000000+int(b['id'].split('-b')[1])}",text=text,
                  bbox=rounded(box),area=rounded(box),original_area=rounded(box),
                  line_count=len(lines),estimated_characters=len(text),original_estimated_characters=len(text),
                  line_height=round((lines[-1]['origin'][1]-first['origin'][1])/(len(lines)-1),4),
                  resume_parts=[x['id'] for x in parts],
                  line_origins=[rounded(l['origin']) for l in lines])
        output.append((item,lines))
    for p in pages:
        p['blocks']=[b for b,_ in output if b['page']==p['page']]
    return pages,output

def split_id(parent,start):
    # The base discovery can never exceed MAX_LINES. Reserve a disjoint
    # numeric range; n8n's existing pN-bN contract stays valid.
    page,number=parent.split('-b')
    return f'{page}-b{MAX_LINES+1+int(number)*(MAX_LINES+1)+start}'

def apply_splits(pages,groups,splits):
    roots={b['id']:(b,ls) for b,ls in groups}
    for parent,cuts in splits.items():
        if parent not in roots:
            raise PDFError('invalid_split','Unbekannter Originalblock.',parent)
        b,ls=roots[parent]
        if not b['editable'] or not isinstance(cuts,list) or not cuts or any(type(c) is not int or not 0<c<len(ls) for c in cuts) or cuts!=sorted(set(cuts)):
            raise PDFError('invalid_split','Nur bearbeitbare mehrzeilige Blöcke können an Zeilengrenzen getrennt werden.',parent)
    output=[]
    for b,ls in groups:
        parent=b['id']
        if parent not in splits:
            output.append((b,ls));continue
        bounds=[0,*splits[parent],len(ls)]
        for start,end in zip(bounds,bounds[1:]):
            part=ls[start:end]
            box=rect([l['bbox'] for l in part])
            area=pdf.Rect(box.x0,box.y0,max(box.x1,b['area'][2]),b['area'][3] if end==len(ls) else box.y1)
            orig=pdf.Rect(box.x0,box.y0,max(box.x1,b['original_area'][2]),box.y1)
            text='\n'.join(l['text'] for l in part)
            child=dict(b,id=split_id(parent,start),text=text,bbox=rounded(box),area=rounded(area),
                       original_area=rounded(orig),line_count=len(part),original_estimated_characters=len(text),
                       estimated_characters=min(20000,max(len(text),round(len(text)*area.get_area()/max(1,orig.get_area())))),
                       split_parent=parent,split_start=start,split_end=end,split_total=len(ls))
            output.append((child,part))
    for page in pages:
        page['blocks']=[b for b,_ in output if b['page']==page['page']]
    return pages,output

def areas_conflict(a,ab,b,bb,tolerance=.02):
    """Adjacent source lines can have overlapping font bounding boxes.
    Permit only the vertical overlap already present in sibling source boxes.
    Render still verifies protected glyphs and caps each split's line count.
    """
    overlap=pdf.Rect(a)&pdf.Rect(b)
    if overlap.get_area()<=tolerance: return False
    if ab.get('split_parent') and ab.get('split_parent')==bb.get('split_parent'):
        top=max(ab['bbox'][1],bb['bbox'][1])
        bottom=min(ab['bbox'][3],bb['bbox'][3])
        if bottom>top and overlap.y0>=top-.001 and overlap.y1<=bottom+.001:
            return False
    return True

def crosscheck(data,doc):
    # Poppler can expose text from clipped PDF Form XObjects that MuPDF omits.
    # Fail closed for substantial parser disagreement instead of importing hidden old letters.
    try:
        result=subprocess.run(['pdftotext','-raw','-','-'],input=data,capture_output=True,timeout=30,check=True)
    except (OSError,subprocess.SubprocessError) as e:
        raise PDFError('extractor_failed','Zweite Textextraktion fehlgeschlagen (Poppler/pdftotext erforderlich).') from e
    def chars(text): return Counter(c for c in unicodedata.normalize('NFKC',text) if not c.isspace())
    a=chars(''.join(p.get_text() for p in doc)); b=chars(result.stdout.decode('utf-8',errors='replace'))
    difference=sum((b-a).values())+sum((a-b).values())
    if difference>max(12,sum(a.values())*.025):
        raise PDFError('parser_disagreement','PDF-Parser erkennen unterschiedliche Textmengen. Mögliches überdecktes Original, Clip oder beschädigte Schriftkodierung.',difference=difference)

def analyze(data,splits=None,*,resume_grouping=False):
    with open_pdf(data) as doc:
        result,_=discover(doc,splits,resume_grouping=resume_grouping)
        crosscheck(data,doc)
        result['template_id']=hashlib.sha256(data).hexdigest()
        return result

def fallback_name(flags):
    bold=bool(flags & 16); italic=bool(flags & 2)
    family='cour' if flags&8 else 'tiro' if flags&4 else 'helv'
    return {'cour':['cour','cobo','coit','cobi'],'tiro':['tiro','tibo','tiit','tibi'],'helv':['helv','hebo','heit','hebi']}[family][int(bold)+2*int(italic)]

def choose_font(doc,p,l,text,allow_fallback):
    original=name(l['font']); attempts=[]
    # Prefer the exact embedded font (including usable subsets), with glyph coverage verified.
    for xref,ext,typ,base,res,enc,*_ in p.get_fonts(full=True):
        if font_key(base)!=font_key(original): continue
        try:
            if ext=='n/a':
                f=pdf.Font(fontname=base); buf=None
            else:
                buf=doc.extract_font(xref)[3]; f=pdf.Font(fontbuffer=buf)
            missing=missing_glyphs(f,text)
            note_font_attempt(attempts,missing)
            if not missing: return f,buf,False
        except Exception: note_font_attempt(attempts);continue
    # PDF exports often embed only a subset. Use a matching complete local
    # font before considering a different family or style.
    local=exact_font(original,text,attempts)
    if local is not None: return local
    if not allow_fallback:
        checked=[v for v in attempts if v is not None]
        missing=min(checked,key=len) if checked else []
        codes=[f'U+{cp:04X}' for cp in missing[:12]]
        if codes:
            reason='missing_glyphs'
            message=f'Schrift {original} gefunden, aber benötigte Zeichen fehlen: '+', '.join(codes)+'.'
        elif attempts:
            reason='font_read_failed'
            message=f'Schrift {original} gefunden, aber nicht nutzbar.'
        else:
            reason='font_not_found'
            message=f'Kein passender Schriftschnitt für {original} gefunden.'
        raise PDFError('font_unavailable',message+' Vollständige TTF/OTF unter Schriftarten hochladen oder Ersatzschrift ausdrücklich erlauben.',font_name=original,font_reason=reason,missing_codepoints=codes,matched_fonts=len(attempts))
    f=pdf.Font(fontname=fallback_name(l['flags']))
    if not all(f.has_glyph(ord(c),fallback=False) for c in text if not c.isspace()):
        raise PDFError('unsupported_glyph','Ersatzschrift enthält nicht alle Zeichen.')
    return f,None,True

def wrap(text,font,size,width):
    lines=[]
    for paragraph in text.split('\n'):
        row=''
        for word in paragraph.split():
            if font.text_length(word,fontsize=size)>width+.001: return None
            candidate=f'{row} {word}'.strip()
            if font.text_length(candidate,fontsize=size)>width+.001:
                lines.append(row); row=word
            else: row=candidate
        lines.append(row)
    return lines if text else []

def prepare(doc,groups,edits,draft_blocks=()):
    index={item['id']:(item,ls) for item,ls in groups}; used=set(); plans=[]
    for edit in edits:
        bid=edit['block_id']
        if bid not in index or bid in used: raise PDFError('invalid_block','Unbekannter oder doppelter Block.',bid)
        used.add(bid); item,ls=index[bid]; p=doc[item['page']-1]; l=ls[0]
        if not item['editable']: raise PDFError('locked_block','Dieser Textbereich ist technisch gesperrt.',bid)
        text=edit['text'];
        if len(text)>20000 or any(ord(c)<32 and c not in '\n\t' for c in text): raise PDFError('invalid_text','Ungültiger oder zu langer Text.',bid)
        if any(ord(c)>0xFFFF or 0x590<=ord(c)<=0x8FF or 0x900<=ord(c)<=0xDFF for c in text): raise PDFError('unsupported_script','Komplexe Schriften / Emojis noch nicht unterstützt.',bid)
        area=pdf.Rect(edit.get('area') or item['area']); old=pdf.Rect(item['bbox'])
        if not all(math.isfinite(x) for x in area) or area.is_empty or not p.rect.contains(area) or not (area+(-.001,-.001,.001,.001)).contains(old):
            raise PDFError('invalid_area','Fläche muss den ursprünglichen Block enthalten und innerhalb der Seite liegen.',bid)
        # Keep each replacement inside a region clear of other original text.
        for other,_ in groups:
            if other['id']==bid or other['page']!=item['page']: continue
            if areas_conflict(area,item,other['bbox'],other,max(.02,l['size']*.01)):
                raise PDFError('area_collision','Fläche überschneidet anderen Text.',bid,other_block=other['id'])
        try: f,buf,fallback=choose_font(doc,p,l,text,edit.get('allow_font_fallback',False))
        except PDFError as e: e.problem['block_id']=bid; raise
        original_size=l['size']; min_scale=edit.get('min_font_scale',1.0)
        if not .85<=min_scale<=1: raise PDFError('invalid_scale','Schriftgrößenfaktor muss zwischen 0,85 und 1 liegen.',bid)
        fit=None; capacity=0; target=edit.get('target_lines'); measured=None; metrics={}; issue=None
        width=min(area.width,edit.get('wrap_width',area.width))
        if target is not None and (target!=item['line_count'] or width<=0): raise PDFError('invalid_area','Ungültiges Absatzlayout.',bid)
        for i in range(1 if min_scale==1 else 17):
            factor=1-(1-min_scale)*i/16; size=original_size*factor
            step=max(item['line_height']*factor,size*1.05)
            # Preserve baseline for exact original font; move only enough to respect bounds.
            asc=max(f.ascender,0)*size; desc=max(-f.descender,0)*size
            base=max(l['origin'][1],area.y0+asc)
            capacity=max(0,math.floor((area.y1-base-desc+.02)/step)+1)
            if item.get('split_parent'): capacity=min(capacity,item['line_count'])
            if item.get('resume_parts'):
                # Use original per-line baselines and hanging indent; don't flatten a bullet.
                # Explicit line breaks are required, so no overflow into a neighboring item.
                rows=text.split('\n') if text else []
                if len(rows)!=len(ls) or any(not row.strip() or f.text_length(row,fontsize=size)>area.x1-line['origin'][0]+.001 for row,line in zip(rows,ls)):
                    rows=None
                elif any(line['origin'][1]-asc<area.y0-.05 or line['origin'][1]+desc>area.y1+.05 for line in ls):
                    rows=None
                capacity=len(ls)
            else:
                rows=wrap(text,f,size,width)
            if rows is not None:
                measured=len(rows)
                metrics=dict(wrap_width=round(width,3),line_widths=[round(f.text_length(row,fontsize=size),3) for row in rows])
                if measured<=capacity and (target is None or measured==target): fit=(rows,size,step,base); break
                if target is not None and measured<target and measured<=capacity and bid not in draft_blocks:
                    raise PDFError('underflow','KI-Absatz hat weniger Zeilen als das Original.',bid,actual_lines=measured,target_lines=target,max_lines=target,estimated_characters=item['original_estimated_characters'],reason='original_line_count',**metrics)
        if fit is None and target is not None and bid in draft_blocks:
            # Preview only: retain all text in the application draft, never
            # draw beyond the original line budget or the safe rectangle.
            visible=rows[:min(capacity,target)] if rows is not None else []
            issue=dict(code='underflow' if measured is not None and measured<target and measured<=capacity else 'overflow',target_lines=target,actual_lines=measured,visible_lines=len(visible),overflow_text='\n'.join(rows[len(visible):]) if rows is not None else text,**metrics)
            fit=(visible,size,step,base)
        if fit is None: raise PDFError('overflow','Text passt nicht in den ursprünglichen Absatz.' if target is not None else 'Text passt nicht in den gewählten Bereich.',bid,max_lines=min(capacity,target) if target is not None else capacity,estimated_characters=item['original_estimated_characters'] if target is not None else item['estimated_characters'],**({'target_lines':target,'actual_lines':measured,'reason':'original_line_count',**metrics} if target is not None else {}))
        plans.append(dict(item=item,lines=ls,text=text,area=area,font=f,buf=buf,fallback=fallback,fit=fit,target_lines=target if issue is None else None,issue=issue))
    for i,a in enumerate(plans):
        for b in plans[:i]:
            if a['item']['page']==b['item']['page'] and areas_conflict(a['area'],a['item'],b['area'],b['item']):
                raise PDFError('area_collision','Bearbeitungsflächen überschneiden sich.',a['item']['id'],other_block=b['item']['id'])
    return plans

def measure_candidates(data,edit,texts,splits=None,*,resume_grouping=False):
    """Use exactly the renderer's layout rules; no redaction or output per candidate."""
    results=[]
    with open_pdf(data) as doc:
        _,groups=discover(doc,splits,resume_grouping=resume_grouping)
        for text in texts:
            try:
                plan=prepare(doc,groups,[{**edit,'text':text}])[0]
                rows,size,_,_=plan['fit']
                results.append(dict(ok=True,actual_lines=len(rows),line_widths=[plan['font'].text_length(row,fontsize=size) for row in rows]))
            except PDFError as exc:
                results.append(dict(ok=False,**exc.problem))
    return results

def render(data,edits,splits=None,*,draft_blocks=(),resume_grouping=False):
    with open_pdf(data) as doc:
        _,groups=discover(doc,splits,resume_grouping=resume_grouping); crosscheck(data,doc); plans=prepare(doc,groups,edits,draft_blocks)
        report=[]; expected_pages={}
        for p in doc:
            pp=[a for a in plans if a['item']['page']==p.number+1]
            if not pp: continue
            remove=Counter(signature(c) for a in pp for l in a['lines'] for c in l['chars'] if c['c'].strip())
            expected=visible_chars(page_lines(p))-remove
            # Group redactions per original line when no protected glyph intersects
            # the thin center band. Fall back to the original per-glyph method if unsafe.
            protected=[pdf.Rect(c['bbox']) for l in page_lines(p) for c in l['chars']
                       if c['c'].strip() and signature(c) not in remove]
            for a in pp:
                for l in a['lines']:
                    glyph_rects=[]
                    for c in l['chars']:
                        r=pdf.Rect(c['bbox']); x=(r.x0+r.x1)/2; y=(r.y0+r.y1)/2
                        if r.is_empty: continue
                        pad=min(.05,r.width/4,r.height/4)
                        glyph_rects.append(pdf.Rect(x-pad,y-pad,x+pad,y+pad))
                    if not glyph_rects: continue
                    band=rect(glyph_rects)
                    safe=not any((band & r).get_area()>0 for r in protected)
                    for r in ([band] if safe else glyph_rects):
                        p.add_redact_annot(r,fill=False,cross_out=False)
            p.apply_redactions(images=pdf.PDF_REDACT_IMAGE_NONE,graphics=pdf.PDF_REDACT_LINE_ART_NONE,text=pdf.PDF_REDACT_TEXT_REMOVE)
            if visible_chars(page_lines(p))!=expected:
                raise PDFError('redaction_verification_failed','Alte Zeichen konnten nicht sicher entfernt werden, ohne geschützten Text zu ändern.')
            for link in p.get_links():
                if any((pdf.Rect(link['from']) & a['area']).get_area()>0 for a in pp): p.delete_link(link)
            for i,a in enumerate(pp):
                rows,size,step,base=a['fit']; color=a['item']['color']; rgb=((color>>16&255)/255,(color>>8&255)/255,(color&255)/255)
                fname=f'PhaseOne{i}' if a['buf'] else (fallback_name(a['lines'][0]['flags']) if a['fallback'] else a['font'].name)
                try:
                    if a['buf']: p.insert_font(fontname=fname,fontbuffer=a['buf'])
                    for j,row in enumerate(rows):
                        if row: p.insert_text(tuple(a['lines'][j]['origin']) if a['item'].get('resume_parts') else (a['area'].x0,base+j*step),row,fontname=fname,fontsize=size,color=rgb,fill_opacity=a['item']['opacity'])
                except Exception as e: raise PDFError('font_render_failed','Schrift konnte nicht geschrieben werden.',a['item']['id']) from e
                report.append(dict(block_id=a['item']['id'],lines=len(rows),font_size=round(size,3),font=a['font'].name,font_fallback=a['fallback'],**({'layout_issue':a['issue']} if a['issue'] is not None else {})))
            expected_pages[p.number]=(expected,Counter(c for a in pp for row in a['fit'][0] for c in row if c.strip()),[a for a in pp if a['target_lines'] is not None])
        if not plans: return data,report
        result=doc.tobytes(garbage=4,deflate=True)
        # Re-open the serialized result; verify preserved and newly written visible text.
        with pdf.open(stream=result,filetype='pdf') as check:
            crosscheck(result,check)
            for pn,(kept,added,strict_plans) in expected_pages.items():
                actual=visible_chars(page_lines(check[pn]))
                remaining=actual-kept
                actual_added=Counter()
                for (ch,*_),n in remaining.items(): actual_added[ch]+=n
                if kept-actual or actual_added!=added:
                    raise PDFError('output_verification_failed','Erzeugte PDF enthält nicht exakt die erwarteten sichtbaren Zeichen.')
                # Count the actual newly written text baselines in each AI block.
                # Coordinates are rounded to 0.1pt by signature(). Every line is
                # inserted explicitly; verify against the serialized PDF as well.
                for a in strict_plans:
                    rows,size,step,base=a['fit']; area=a['area']
                    expected_y=[a['lines'][j]['origin'][1] if a['item'].get('resume_parts') else base+j*step for j,row in enumerate(rows) if row.strip()]
                    seen=set()
                    unexpected=set()
                    for (ch,x,y),count in remaining.items():
                        if not count or not (area.x0-.15<=x<=area.x1+.15 and area.y0-.15<=y<=area.y1+.15): continue
                        closest=min(range(len(expected_y)),key=lambda j:abs(y-expected_y[j]),default=None)
                        if closest is not None and abs(y-expected_y[closest])<=.15: seen.add(closest)
                        else: unexpected.add(y)
                    actual_lines=len(seen)+len(unexpected)
                    if actual_lines!=a['target_lines'] or unexpected or len(seen)!=len(expected_y):
                        raise PDFError('output_line_count_mismatch','PDF enthält nicht exakt die vorgesehenen KI-Textzeilen.',a['item']['id'],actual_lines=actual_lines,target_lines=a['target_lines'])
        return result,report
