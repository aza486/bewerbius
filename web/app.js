'use strict';
const $=id=>document.getElementById(id);
const modes={locked:'Gesperrt',manual:'Manuell',field:'Dynamisches Feld',adapt:'KI-Anpassung',generate:'KI-Neugenerierung'};
const types={cover_letter:'Anschreiben',resume:'Lebenslauf'};
const fields={company_name:'Unternehmen',company_address:'Anschrift',company_recipient:'Unternehmen + Anschrift',company_street:'Straße / Hausnummer (Altbestand)',company_postal_city:'PLZ / Ort (Altbestand)',job_title:'Stellenbezeichnung',salutation:'Anrede',closing:'Grußformel',date:'Datum',applicant_name:'Name',applicant_email:'E-Mail',applicant_phone:'Telefon',applicant_address:'Adresse'};
let requiredPolicy=null;
const resumeCategories={unknown:'Nicht zugeordnet',heading:'Überschrift',personal:'Persönliche Daten',period:'Zeitraum',employer:'Arbeitgeber',role:'Berufsbezeichnung',education:'Ausbildung',certification:'Zertifikat',language:'Sprache / Niveau',mixed:'Gemischte Fakten',experience:'Tätigkeiten',project:'Projektbeschreibung',skills:'Kenntnisse',summary:'Kurzprofil'};
const resumeEditable=new Set(['experience','project','skills','summary']);
let resumeSuggestions=new Map(),resumeSelected=new Set(),resumeGrouping=false;
const isResume=()=>$('type').value==='resume';
function resumeReviewEligible(b,s){const r=rule(b);return !!s&&['locked','adapt'].includes(r.mode)&&(s.category!=='unknown'||r.mode==='adapt')}
function paintResumeReview(){
  const root=$('resumeReview'),list=$('resumeReviewList');
  root.hidden=!isResume()||!resumeSuggestions.size;
  if(root.hidden)return;
  list.replaceChildren();let count=0,total=0;
  for(const p of info.pages)for(const b of p.blocks){
    const s=resumeSuggestions.get(b.id);if(!s)continue;
    const eligible=resumeReviewEligible(b,s);if(eligible){total++;if(resumeSelected.has(b.id))count++}
    const row=make('label',undefined,'resume-review-row'),check=make('input');check.type='checkbox';check.checked=eligible&&resumeSelected.has(b.id);check.disabled=!eligible;
    check.onchange=()=>{if(check.checked)resumeSelected.add(b.id);else resumeSelected.delete(b.id);paintResumeReview()};
    const body=make('span');body.append(make('strong',resumeCategories[s.category]+(s.recommend_adapt?' · KI-Anpassung empfohlen':s.editable_candidate?' · Original behalten (bearbeitbar)':' · gesperrt')),make('span',b.text.slice(0,240)+(b.text.length>240?' …':'')),make('small',b.id+' · '+(s.source==='ai'?'KI':'Lokal')+(!eligible?' · manuelle Bearbeitung bleibt erhalten':'')));
    row.append(check,body);list.append(row);
  }
  $('resumeReviewTitle').textContent=count+' von '+total+' neuen Zuordnungen ausgewählt';
  $('resumeApplyAll').disabled=count===0;
}
function loadResumeSuggestions(data){
  resumeSuggestions=new Map(data.suggestions.map(x=>[x.block_id,x]));
  resumeSelected=new Set(info.pages.flatMap(p=>p.blocks.filter(b=>resumeReviewEligible(b,resumeSuggestions.get(b.id))).map(b=>b.id)));
  $('resumeBulkAdapt').checked=data.suggestions.some(s=>s.recommend_adapt);paint();detail();
}
function applyResumeSuggestions(){
  if(!isResume()||!info||busy)return;
  const adapt=$('resumeBulkAdapt').checked;
  if(adapt&&!confirm('Die ausgewählten als bearbeitbar vorgeschlagenen Beschreibungen werden für die spätere KI-Anpassung freigegeben. Hast du die Inhalte geprüft?'))return;
  let count=0;
  for(const p of info.pages)for(const b of p.blocks){
    const s=resumeSuggestions.get(b.id);if(!resumeSelected.has(b.id)||!resumeReviewEligible(b,s))continue;
    const r=rule(b);rules.set(b.id,{...r,resume_category:s.category,mode:adapt&&s.recommend_adapt&&s.editable_candidate&&b.editable&&resumeEditable.has(s.category)?'adapt':'locked',field:''});trials.delete(b.id);count++;
  }
  resumeSelected.clear();$('resumeBulkAdapt').checked=false;change();paint();detail();setStatus(count+' Zuordnungen übernommen. Bitte speichern.','success');
}
function resumeCanEdit(b,r){const suggestion=resumeSuggestions.get(b.id);return b.editable&&resumeEditable.has(r.resume_category)&&(!suggestion||suggestion.category==='unknown'||resumeEditable.has(suggestion.category))}
function resumeModeAllowed(b,r,mode){return mode==='locked'||(b.editable&&(!isResume()||(['manual','adapt'].includes(mode)&&resumeCanEdit(b,r))))}
function resumePanels(){
  $('quickFieldGroup').hidden=isResume();$('resumeQuickGroup').hidden=!isResume();$('coverLegend').hidden=isResume();$('resumeLegend').hidden=!isResume();$('resumeGroup').textContent=resumeGrouping?'Aufzählungen verbunden':'Aufzählungen verbinden';$('resumeGroup').disabled=resumeGrouping;
  const generate=quickButtons.get('generate');if(generate)generate.hidden=isResume();
}
function assignResumeCategory(b,category){
  if(!isResume()||!Object.hasOwn(resumeCategories,category))return;
  const r=rule(b);
  rules.set(b.id,{...r,resume_category:category,mode:'locked',field:''});
  trials.delete(b.id);change();select(b.id,true);
}
function resumeDetail(b,r){
  $('resumeCategoryBox').hidden=!isResume();
  for(const o of $('mode').options)o.disabled=!resumeModeAllowed(b,r,o.value);
  if(!isResume())return;
  $('resumeCategory').value=r.resume_category||'unknown';
  const s=resumeSuggestions.get(b.id);
  $('resumeSuggestion').textContent=s?(s.source==='ai'?'KI-Vorschlag: ':'Lokaler Vorschlag: ')+resumeCategories[s.category]+(s.recommend_adapt?' · KI-Anpassung empfohlen.':' · Original behalten.'):'Noch kein lokaler Vorschlag. Kategorie manuell zuordnen oder Vorschläge laden.';
  $('resumeAccept').hidden=!s||s.category==='unknown'||s.category===r.resume_category;
  if(r.mode!=='locked'&&!resumeModeAllowed(b,r,r.mode))$('resumeSuggestion').textContent+=' Bestehende Zuordnung ist nicht zulässig. Bitte sperren oder Kategorie neu bestätigen.';
}
let quickChoice=null, dragChoice=null;
const quickButtons=new Map();
let info=null, config=null, splits={}, rules=new Map(), trials=new Map(), page=0, selected=null, dirty=false,busy=false;
const setStatus=(s='',kind='')=>{$('status').textContent=s;$('status').className=kind};
function problem(d){if(typeof d==='string')return d;if(Array.isArray(d))return d.map(x=>`${x.loc?.join('.')}: ${x.msg}`).join('\n');return `${d?.message||JSON.stringify(d)}${d?.block_id?' ('+d.block_id+')':''}${d?.target_lines!==undefined?' · Ziel: '+d.target_lines+' Zeilen'+(d.actual_lines!=null?' · Ist: '+d.actual_lines+' Zeilen':''):d?.max_lines!==undefined?' · Max. '+d.max_lines+' Zeilen':''}`}
async function api(url,options={}){const r=await fetch(url,options);if(!r.ok){let d;try{d=(await r.json()).detail}catch{d=`HTTP ${r.status}`}throw Error(problem(d)+ (r.headers.get('X-Bewerbius-Request-ID')?' · Fehler-ID: '+r.headers.get('X-Bewerbius-Request-ID'):''))}return r}
const json=(method,obj)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)});
const ep=()=>`/editor/templates/${info.template_id}`;
function make(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function change(){dirty=true;$('save').textContent='Speichern *';paintRequirements()}
function clean(){dirty=false;$('save').textContent='Speichern';paintRequirements()}
function confirmLeave(){return !dirty||confirm('Nicht gespeicherte Änderungen verwerfen?')}
function rule(b){if(!rules.has(b.id))rules.set(b.id,{block_id:b.id,mode:'locked',label:'',area:null,field:'',instruction:'',manual_text:b.text,min_font_scale:1,allow_font_fallback:false});return rules.get(b.id)}
function paintRequirements(){
  const root=$('requiredFields'); if(!root||!info||!requiredPolicy)return;
  const required=requiredPolicy[$('type').value]||[];
  root.hidden=!required.length;root.replaceChildren();if(!required.length)return;
  const assigned=new Set([...rules.values()].filter(r=>r.mode==='field').map(r=>r.field));
  if(assigned.has('company_recipient')){assigned.add('company_name');assigned.add('company_address')}
  if(assigned.has('company_street')&&assigned.has('company_postal_city'))assigned.add('company_address');
  const count=required.filter(f=>assigned.has(f)).length;
  root.append(make('strong',`Dynamische Pflichtfelder · ${count}/${required.length}`),make('p',count===required.length?(dirty?'Vollständig. Änderungen noch speichern.':'Vollständig zugeordnet.'):'Ordne die fehlenden Felder einem Textbereich zu. Entwürfe können gespeichert werden, aber Erstellen bleibt gesperrt.','muted small'));
  const grid=make('div',undefined,'requirement-grid');for(const f of required){const item=make('span',`${assigned.has(f)?'✓':'○'} ${fields[f]}`,assigned.has(f)?'complete':'missing');grid.append(item)}root.append(grid);
}
function current(){return info?.pages[page].blocks.find(b=>b.id===selected)}
function payload(){return {name:$('name').value.trim(),document_type:$('type').value,splits,resume_grouping:isResume()&&resumeGrouping,rules:[...rules.values()].filter(r=>r.mode!=='locked'||r.label||(isResume()&&r.resume_category)).map(r=>{const out={...r,area:r.area?.map(Number)||null};if(!isResume())delete out.resume_category;return out})}}
function setBusy(on){busy=on;if(on)clearQuick();for(const id of ['save','render','preflight','delete','export','file'])$(id).disabled=on;$('editor').inert=on;$('templates').inert=on;document.body.style.cursor=on?'progress':''}
async function run(fn){if(busy)return;setBusy(true);try{await fn()}catch(e){setStatus(e.message,'error')}finally{setBusy(false)}}
async function library(){if(!requiredPolicy)requiredPolicy=await(await api('/editor/requirements')).json();paintRequirements();const arr=await (await api('/editor/templates')).json();$('templates').replaceChildren();for(const t of arr){const el=make('button',undefined,'template'+(t.template_id===info?.template_id?' active':''));el.append(make('span',t.name),make('small',types[t.document_type]||'Dokumenttyp auswählen'));el.onclick=()=>{if(confirmLeave())run(()=>load(t.template_id))};$('templates').append(el)}}
async function load(id,loaded=null){const c=await (await api(`/editor/templates/${id}/config`)).json();const a=loaded&&!c.resume_grouping&&!Object.keys(c.splits||{}).length?loaded:await(await api('/templates/'+id)).json();info=a;config=c;resumeSuggestions=new Map();resumeGrouping=Boolean(c.resume_grouping);splits=c.splits||{};rules=new Map(c.rules.map(r=>[r.block_id,r]));trials=new Map();page=0;selected=null;$('name').value=c.name;$('type').value=Object.hasOwn(types,c.document_type)?c.document_type:'';resumePanels();$('search').value='';$('empty').hidden=true;$('editor').hidden=false;$('warnings').hidden=!a.warnings.length;$('warnings').textContent=a.warnings.join('\n');clean();showPage();await library();setStatus(Object.hasOwn(types,c.document_type)?`${a.block_count} Textbereiche auf ${a.pages.length} Seite(n) erkannt.`:'Bitte dieser älteren Vorlage den Dokumenttyp Anschreiben oder Lebenslauf zuweisen und speichern.',Object.hasOwn(types,c.document_type)?'':'warning')}
function place(el,area,p){const [x0,y0,x1,y1]=area;Object.assign(el.style,{left:`${x0/p.width*100}%`,top:`${y0/p.height*100}%`,width:`${(x1-x0)/p.width*100}%`,height:`${(y1-y0)/p.height*100}%`})}
function showPage(){const p=info.pages[page];$('page').textContent=`${page+1} / ${info.pages.length}`;$('prev').disabled=page===0;$('next').disabled=page===info.pages.length-1;$('count').textContent=`${p.blocks.length} Bereiche auf dieser Seite`;$('sheet').style.aspectRatio=`${p.width} / ${p.height}`;$('image').src=`${ep()}/pages/${p.page}.png`;$('image').style.aspectRatio=`${p.width} / ${p.height}`;selected=p.blocks[0]?.id||null;paint();detail()}
function quickRule(r,choice){
  if(!choice||!['locked','manual','field','adapt','generate'].includes(choice.mode))return null;
  if(choice.mode==='field'&&(!Object.hasOwn(fields,choice.field)||['company_street','company_postal_city'].includes(choice.field)))return null;
  return {...r,mode:choice.mode,...(choice.mode==='field'?{field:choice.field}:{})};
}
function quickAllowed(b,choice){return !!b&&!!choice&&(choice.category?isResume():resumeModeAllowed(b,rule(b),choice.mode))}
function quickLabel(choice){return choice.category?resumeCategories[choice.category]:choice.mode==='field'?fields[choice.field]:modes[choice.mode]}
function quickModeLabel(r){const mode=r.mode==='field'&&r.field?fields[r.field]||modes.field:modes[r.mode];return isResume()&&r.resume_category?resumeCategories[r.resume_category]+' · '+mode:mode}
function quickMessage(message='Ziehe ein Werkzeug auf einen Textblock oder wähle es per Klick und klicke anschließend auf den Textblock.'){
  const hint=$('quickHint');if(hint)hint.textContent=message;
}
function clearDrag(){
  dragChoice=null;
  document.querySelectorAll('.quick-drop,.quick-forbidden').forEach(e=>e.classList.remove('quick-drop','quick-forbidden'));
}
function setQuick(choice){
  quickChoice=choice;
  for(const [key,button] of quickButtons)button.setAttribute('aria-pressed',String(!!choice&&key===choice.key));
  $('editor').classList.toggle('quick-armed',!!choice);
  quickMessage(choice?quickLabel(choice)+' ausgewählt. Textblock anklicken; Esc beendet die Schnellzuordnung.':undefined);
}
function clearQuick(){clearDrag();setQuick(null)}
function applyQuick(b,choice,scroll){
  if(busy||!info||!b||!info.pages[page].blocks.some(x=>x.id===b.id))return;
  if(!quickAllowed(b,choice)){quickMessage('Dieser Textbereich ist gesperrt oder benötigt eine geeignete Lebenslaufkategorie.');return}
  if(choice.category){assignResumeCategory(b,choice.category);quickMessage(b.id+' · '+quickLabel(choice)+' zugeordnet (gesperrt).');return}
  const before=rule(b),after=quickRule(before,choice);
  if(!after)return;
  if(before.mode===after.mode&&(after.mode!=='field'||before.field===after.field)){
    select(b.id,scroll);quickMessage('Bereits zugeordnet: '+quickLabel(choice));return;
  }
  if(after.mode==='field'){
    const existing=[...rules.values()].filter(r=>r.block_id!==b.id&&r.mode==='field'&&(r.field===after.field||
      (after.field==='company_address'&&['company_street','company_postal_city'].includes(r.field))||
      (after.field==='company_recipient'&&['company_name','company_address','company_street','company_postal_city'].includes(r.field))||
      (r.field==='company_recipient'&&['company_name','company_address','company_street','company_postal_city'].includes(after.field))));
    if(existing.length&&!confirm('Dieses dynamische Feld ist bereits '+existing.map(r=>r.block_id).join(', ')+' zugeordnet. Zusätzlich diesem Textblock zuordnen?'))return;
  }
  rules.set(b.id,after);change();select(b.id,scroll);
  quickMessage(b.id+' · '+quickLabel(choice)+' zugeordnet. Änderungen noch speichern.');
}
function attachQuickTarget(el,b,scroll){
  el.onclick=()=>quickChoice?applyQuick(b,quickChoice,scroll):select(b.id,scroll);
  el.addEventListener('dragover',e=>{
    if(!dragChoice||busy)return;
    e.preventDefault();
    const allowed=quickAllowed(b,dragChoice);
    e.dataTransfer.dropEffect=allowed?'copy':'none';
    el.classList.toggle('quick-drop',allowed);el.classList.toggle('quick-forbidden',!allowed);
  });
  el.addEventListener('dragleave',e=>{
    if(!e.relatedTarget||!el.contains(e.relatedTarget))el.classList.remove('quick-drop','quick-forbidden');
  });
  el.addEventListener('drop',e=>{
    if(!dragChoice)return;
    e.preventDefault();e.stopPropagation();
    const choice=dragChoice;clearDrag();applyQuick(b,choice,scroll);
  });
}
function initQuick(){
  const groups=[
    ['quickFields',Object.keys(fields).filter(f=>!['company_street','company_postal_city'].includes(f)).map(field=>({mode:'field',field,key:'field:'+field,label:fields[field]}))],
    ['resumeQuick',Object.entries(resumeCategories).map(([category,label])=>({category,label,mode:'locked',key:'resume:'+category}))],
    ['quickModes',[{mode:'locked',label:'Original sperren'},{mode:'adapt',label:'KI anpassen'},{mode:'generate',label:'KI neu schreiben'},{mode:'manual',label:'Manuell'}].map(t=>({...t,key:t.mode}))]
  ];
  for(const [id,choices] of groups){
    for(const choice of choices){
      const button=make('button',choice.label,'quick-tool '+choice.mode);
      button.type='button';button.draggable=true;button.setAttribute('aria-pressed','false');
      button.title=choice.label+' · ziehen oder anklicken';
      button.onclick=()=>setQuick(quickChoice?.key===choice.key?null:choice);
      button.addEventListener('dragstart',e=>{
        if(busy){e.preventDefault();return}
        dragChoice=choice;e.dataTransfer.setData('application/x-bewerbius-assignment',choice.key);e.dataTransfer.effectAllowed='copy';
        quickMessage(quickLabel(choice)+' auf einen erkannten Textblock ziehen.');
      });
      button.addEventListener('dragend',()=>{clearDrag();quickMessage(quickChoice?quickLabel(quickChoice)+' ausgewählt. Textblock anklicken; Esc beendet die Schnellzuordnung.':undefined)});
      quickButtons.set(choice.key,button);$(id).append(button);
    }
  }
  $('quickCancel').onclick=clearQuick;
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&(quickChoice||dragChoice)){clearQuick();e.preventDefault()}});
  for(const id of ['navTemplates','navProfile','navGenerate'])$(id).addEventListener('click',clearQuick);
}
function paint(){if(!info)return;$('resumeManualLegend').hidden=![...rules.values()].some(r=>r.mode==='manual');paintResumeReview();const p=info.pages[page],q=$('search').value.toLowerCase();$('overlays').replaceChildren();$('blocks').replaceChildren();for(const b of p.blocks){const r=rule(b);const title=r.label||b.text.replace(/\s+/g,' ');const el=make('button',undefined,`region ${r.mode}${b.id===selected?' active':''}`);el.dataset.id=b.id;el.title=`${b.id}: ${title} · ${quickModeLabel(r)}`;el.setAttribute('aria-label',el.title);el.setAttribute('aria-pressed',String(b.id===selected));place(el,b.bbox,p);attachQuickTarget(el,b,true);$('overlays').append(el);if(q&&!`${b.text} ${r.label} ${b.id} ${isResume()?resumeCategories[r.resume_category||'unknown']:''}`.toLowerCase().includes(q))continue;const item=make('button',undefined,`block ${r.mode}${b.id===selected?' active':''}`);item.dataset.id=b.id;const content=make('span',undefined,'snippet');content.append(make('span',title),make('small',`${b.id} · ${quickModeLabel(r)}${!b.editable?' · technisch gesperrt':''}${isResume()&&resumeSuggestions.has(b.id)?' · Vorschlag: '+resumeCategories[resumeSuggestions.get(b.id).category]:''}`));item.append(make('span',undefined,'dot'),content);attachQuickTarget(item,b,false);$('blocks').append(item)}const b=current();if(b){const r=rule(b);if(r.mode!=='locked'){const box=make('div',undefined,`area-outline ${r.mode}`);place(box,r.area||b.area,p);$('overlays').append(box)}}}
function select(id,scroll){selected=id;paint();detail();if(scroll){const e=[...$('blocks').children].find(x=>x.dataset.id===id);if(e)e.scrollIntoView({block:'nearest',inline:'nearest'})}}
function detail(){const b=current();$('detail').hidden=!b;if(!b)return;const r=rule(b);paintSplit(b);$('blockTitle').textContent=b.id;$('technical').textContent=b.editable?'Bearbeitbar':'Technisch gesperrt';$('label').value=r.label;$('original').value=b.text;$('metrics').textContent=`${b.font} · ${b.font_size.toFixed(2)} pt · ${b.line_count} Zeilen · ca. ${b.estimated_characters} Zeichen (automatische Fläche, Orientierung)`;$('mode').value=r.mode;$('mode').disabled=!b.editable&&!isResume();resumeDetail(b,r);$('fieldBox').hidden=r.mode!=='field';for(const o of $('field').options){if(['company_street','company_postal_city'].includes(o.value))o.hidden=o.value!==r.field;};$('field').value=r.field||'';$('instructionBox').hidden=!['adapt','generate'].includes(r.mode);$('instruction').value=r.instruction;$('editBox').hidden=r.mode==='locked';$('textLabel').textContent=r.mode==='manual'?'Manueller Ersatztext':'Optionaler Testtext';$('text').value=r.mode==='manual'?r.manual_text:(trials.get(b.id)||'');$('textHelp').textContent=r.mode==='manual'?'Wird in der Konfiguration gespeichert. Leerer Text entfernt den Bereich.':'Nur für diesen Test; leer lässt den Originaltext stehen. Keine KI-Anfrage.';$('scale').value=String(r.min_font_scale);$('fallback').checked=r.allow_font_fallback;$('coords').replaceChildren();(r.area||b.area).forEach((val,i)=>{const label=make('label',['Links (pt)','Oben (pt)','Rechts (pt)','Unten (pt)'][i]);const input=make('input');input.type='number';input.step='0.0001';input.value=val;input.onchange=()=>{if(input.value===''||!Number.isFinite(input.valueAsNumber)){input.value=(r.area||b.area)[i];return}r.area=[...(r.area||b.area)];r.area[i]=input.valueAsNumber;change();paint()};label.append(input);$('coords').append(label)})}
function paintSplit(b){
  const root=b.split_parent||b.id;
  const canSplit=b.editable&&b.line_count>1&&!b.resume_parts;
  $('splitControls').hidden=!canSplit&&!b.split_parent;
  $('splitChoice').hidden=!canSplit;
  $('splitBlock').hidden=!canSplit;
  $('resetSplit').hidden=!b.split_parent;
  $('splitInfo').textContent=b.split_parent?'Teil eines Originalblocks ('+(b.split_start+1)+'–'+b.split_end+' von '+b.split_total+' Zeilen).':'Textblock an einer vorhandenen Zeilengrenze trennen.';
  const select=$('splitLine');select.replaceChildren();
  if(canSplit){
    const lines=b.text.split('\n');
    for(let i=1;i<b.line_count;i++){
      const label='Nach Zeile '+i+': '+(lines[i-1]||'').slice(0,65);
      const option=make('option',label);option.value=String(i);select.append(option);
    }
  }
}
function splitFamily(root){return info.pages.flatMap(p=>p.blocks).filter(b=>b.id===root||b.split_parent===root)}
async function changeSplit(reset=false){
  const b=current();if(!b||(!reset&&(!b.editable||b.line_count<2))||(reset&&!b.split_parent))return;
  const root=b.split_parent||b.id, family=splitFamily(root);
  const position=(b.split_start||0)+Number($('splitLine').value);
  if(!reset&&(!Number.isInteger(position)||position<=(b.split_start||0)||position>=(b.split_end||b.line_count)))return;
  const configured=family.some(x=>{const r=rules.get(x.id);return r&&(r.mode!=='locked'||r.label||r.instruction||r.area||r.resume_category||trials.has(x.id))});
  if(configured&&!confirm('Die Zuordnungen und Detaileinstellungen dieses Originalblocks werden zurückgesetzt. Andere Textbereiche bleiben unverändert. Fortfahren?'))return;
  const next={...splits};
  if(reset)delete next[root];
  else next[root]=[...new Set([...(splits[root]||[]),position])].sort((a,b)=>a-b);
  await run(async()=>{
    const updated=await(await api(ep()+'/split-preview',json('POST',{splits:next,resume_grouping:isResume()&&resumeGrouping}))).json();
    for(const x of family){rules.delete(x.id);trials.delete(x.id)}
    splits=next;info=updated;resumeSuggestions=new Map();
    $('search').value='';showPage();
    const target=info.pages[page].blocks.find(x=>reset?x.id===root:x.split_parent===root&&x.split_start===(b.split_start||0));
    if(target)select(target.id,true);
    change();setStatus(reset?'Originalblock wiederhergestellt. Neue Konfiguration noch speichern.':'Textblock aufgeteilt. Teilblöcke zuordnen und anschließend speichern.','success');
  });
}
$('splitBlock').onclick=()=>changeSplit(false);
$('resetSplit').onclick=()=>changeSplit(true);
const chooseField=make('option','Bitte Feld wählen …');chooseField.value='';$('field').append(chooseField);
for(const [v,t] of Object.entries(fields)){const o=make('option',t);o.value=v;o.hidden=['company_street','company_postal_city'].includes(v);$('field').append(o)}
$('file').onchange=()=>{const f=$('file').files[0];$('file').value='';if(!f||!confirmLeave())return;run(async()=>{if(f.size>20*1024*1024)throw Error('Maximal 20 MiB.');setStatus('PDF wird analysiert …');const a=await(await api('/analyze',{method:'POST',headers:{'Content-Type':'application/pdf'},body:f})).json();await load(a.template_id,a);if(!config.rules.length&&config.name.startsWith('Vorlage ')){$('name').value=f.name.replace(/\.pdf$/i,'').slice(0,120)||'Vorlage';change();await save(false)}document.dispatchEvent(new CustomEvent('bewerbius:template-imported',{detail:{documentType:config.document_type}}))})};
$('name').oninput=change;$('type').onchange=()=>{if(resumeGrouping&&!isResume()){$('type').value='resume';setStatus('Gruppierte Lebensläufe behalten ihren Dokumenttyp.','warning');return}clearQuick();resumeSuggestions=new Map();resumePanels();change();paint();detail()};$('search').oninput=paint;
for(const [v,t] of Object.entries(resumeCategories)){const o=make('option',t);o.value=v;$('resumeCategory').append(o)}
$('resumeCategory').onchange=()=>{const b=current();if(b)assignResumeCategory(b,$('resumeCategory').value)};
$('resumeAccept').onclick=()=>{const b=current();if(b&&resumeSuggestions.has(b.id)){const s=resumeSuggestions.get(b.id);assignResumeCategory(b,s.category);if(s.recommend_adapt&&resumeCanEdit(b,rule(b))&&confirm('Empfohlene KI-Anpassung freigeben?')){rule(b).mode='adapt';change();paint();detail()}}};
async function groupResume(){
  if(!isResume()||resumeGrouping)return;
  const updated=await(await api(ep()+'/split-preview',json('POST',{splits,resume_grouping:true}))).json();
  const ids=new Set(updated.pages.flatMap(p=>p.blocks.map(b=>b.id)));
  const removed=[...rules.values()].filter(r=>!ids.has(r.block_id)&&(r.mode!=='locked'||r.label||r.resume_category));
  if(removed.length&&!confirm('Zusammengehörige Zeilen werden verbunden. '+removed.length+' bisherige Zuordnungen betroffener Blöcke werden zurückgesetzt. Alle übrigen bleiben erhalten. Fortfahren?'))return;
  for(const id of rules.keys())if(!ids.has(id)){rules.delete(id);trials.delete(id)}
  info=updated;resumeGrouping=true;resumeSuggestions=new Map();resumeSelected.clear();change();resumePanels();showPage();
  setStatus('Aufzählungen verbunden. Bitte KI-Vorschläge neu laden und speichern.','success');
}
$('resumeGroup').onclick=()=>run(groupResume);
$('resumeSuggest').onclick=()=>{if(!isResume()||!info)return;run(async()=>{await groupResume();loadResumeSuggestions(await(await api(ep()+'/resume-suggestions',json('POST',{splits,resume_grouping:resumeGrouping}))).json());setStatus('Lokale Vorschläge geladen. Bitte prüfen und gesammelt übernehmen.','success')})};
$('resumeAI').onclick=()=>{if(!isResume()||!info||busy)return;if(!confirm('Ausgewählte, lokal nicht eindeutig geschützte Textblöcke aus deinem Lebenslauf werden über n8n an OpenAI gesendet. Diese können personenbezogene Angaben enthalten. Fortfahren?'))return;run(async()=>{setStatus('KI klassifiziert Textbereiche …');await groupResume();loadResumeSuggestions(await(await api(ep()+'/resume-ai-suggestions',json('POST',{splits,resume_grouping:resumeGrouping,consent:true}))).json());setStatus('KI-Vorschläge geladen. Bitte prüfen und gesammelt übernehmen.','success')})};
$('resumeApplyAll').onclick=applyResumeSuggestions;
$('prev').onclick=()=>{if(page>0){page--;showPage()}};$('next').onclick=()=>{if(page<info.pages.length-1){page++;showPage()}};
$('label').oninput=()=>{rule(current()).label=$('label').value;change();paint()};
$('mode').onchange=()=>{const b=current(),r=rule(b);if(!resumeModeAllowed(b,r,$('mode').value)){detail();return}r.mode=$('mode').value;change();paint();detail()};
$('field').onchange=()=>{rule(current()).field=$('field').value;change();detail()};$('instruction').oninput=()=>{rule(current()).instruction=$('instruction').value;change()};
$('text').oninput=()=>{const b=current(),r=rule(b);if(r.mode==='manual'){r.manual_text=$('text').value;change()}else if($('text').value)trials.set(b.id,$('text').value);else trials.delete(b.id)};
$('scale').onchange=()=>{rule(current()).min_font_scale=Number($('scale').value);change()};$('fallback').onchange=()=>{rule(current()).allow_font_fallback=$('fallback').checked;change()};$('resetArea').onclick=()=>{rule(current()).area=null;change();paint();detail()};
async function save(notify=true){const c=payload();if(!c.name)throw Error('Bitte einen Vorlagennamen eingeben.');if(!Object.hasOwn(types,c.document_type))throw Error('Bitte Anschreiben oder Lebenslauf als Dokumenttyp wählen.');config=await(await api(`${ep()}/config`,json('PUT',c))).json();clean();await library();if(notify)setStatus('Vorlagenkonfiguration gespeichert.','success')}
function download(blob,name){const url=URL.createObjectURL(blob),a=make('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2000)}
$('save').onclick=()=>run(()=>save());$('export').onclick=()=>run(async()=>{await save(false);download(new Blob([JSON.stringify({schema_version:'1.0',template_id:info.template_id,...config},null,2)],{type:'application/json'}),'template-config.json');setStatus('JSON-Konfiguration exportiert.','success')});
$('delete').onclick=()=>{if(confirm('PDF und Konfiguration endgültig vom Server löschen?'))run(async()=>{await api('/templates/'+info.template_id,{method:'DELETE'});info=null;clean();$('editor').hidden=true;$('empty').hidden=false;await library();setStatus('Vorlage gelöscht.','success')})};
function testPayload(){return {replacements:Object.fromEntries([...trials].filter(([id])=>rules.has(id)&&!['locked','manual'].includes(rules.get(id).mode)))}}
async function test(render){await save(false);setStatus('Layout wird geprüft …');const req=testPayload(),p=await(await api(`${ep()}/preflight`,json('POST',req))).json();if(!p.ok){setStatus(problem(p.problem),'error');return}if(render){const r=await api(`${ep()}/render`,json('POST',req));download(await r.blob(),'test-bewerbung.pdf')}setStatus(`Layout passt. ${p.blocks.length} geänderte(r) Bereich(e).${p.blocks.length?'\n'+p.blocks.map(b=>`${b.block_id}: ${b.lines} Zeilen · ${b.font_size} pt · ${b.font}${b.font_fallback?' (Ersatzschrift)':''}`).join('\n'):' Keine Textänderung eingetragen.'}`,'success')}
$('preflight').onclick=()=>run(()=>test(false));$('render').onclick=()=>run(()=>test(true));window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
initQuick();resumePanels();
run(library);


// Font library is independent of the current template and requires no save.
{
  const dialog=$('fontsDialog'), search=$('fontsSearch'), input=$('fontsUpload');
  let fonts=[], working=false;
  const status=(text,kind='')=>{ $('fontsStatus').textContent=text;$('fontsStatus').className=kind; };
  const key=s=>String(s||'').replace(/^[A-Z]{6}\+/,'').replace(/[\s-]+/g,'').toLowerCase();
  function paintFonts(){
    const list=$('fontsList'),q=key(search.value);
    list.replaceChildren();
    const matches=fonts.filter(f=>!q||[f.name,f.postscript,f.family,f.style].some(v=>key(v).includes(q)));
    $('fontsCount').textContent=matches.length+' von '+fonts.length+' Schriftschnitten';
    for(const f of matches){
      const row=make('div',undefined,'font-row'),labels=make('div');
      labels.append(make('strong',f.name),make('p',f.postscript+' · '+(f.source==='uploaded'?'Hochgeladen':'Mitgeliefert / System'),'muted small'));
      row.append(labels);
      if(f.source==='uploaded'){
        const button=make('button','Entfernen','danger');button.type='button';button.disabled=working;
        button.onclick=async()=>{
          if(working||!confirm('Diese lokal hochgeladene Schrift entfernen? Bestehende Vorlagen bleiben erhalten, können sie aber künftig benötigen.'))return;
          working=true;controls();
          try{await api('/fonts/'+f.id,{method:'DELETE'});await refresh();status('Schrift entfernt.','success')}
          catch(e){status(e.message,'error')}finally{working=false;controls()}
        };
        row.append(button);
      }
      list.append(row);
    }
    if(!matches.length)list.append(make('p','Keine passende lokale Schrift gefunden. Bei Bedarf vollständige Schrift hochladen.','muted'));
  }
  function controls(){input.disabled=working;$('fontsClose').disabled=working;paintFonts()}
  async function refresh(){fonts=await(await api('/fonts')).json();paintFonts()}
  async function open(fromBlock=false){
    if(dialog.open)return;
    const b=fromBlock?current():null;
    search.value=b?.font||'';
    $('fontNeeded').textContent=b?'Originalschrift des ausgewählten Blocks: '+b.font:'';
    status('Schriftbibliothek wird geladen …');dialog.showModal();working=true;controls();
    try{await refresh();status('')}catch(e){status(e.message,'error')}finally{working=false;controls()}
  }
  $('fontsOpen').onclick=()=>open();$('fontsOpenDetail').onclick=()=>open(true);
  $('fontsClose').onclick=()=>{if(!working)dialog.close()};
  dialog.addEventListener('cancel',e=>{if(working)e.preventDefault()});
  search.oninput=paintFonts;
  input.onchange=async()=>{
    const chosen=Array.from(input.files);input.value='';
    if(!chosen.length||working)return;
    working=true;controls();let count=0;const errors=[];
    try{
      for(const f of chosen){
        try{
          if(!/\.(ttf|otf)$/i.test(f.name)||f.size>12*1024*1024)throw Error('Nur TTF/OTF bis 12 MiB.');
          await api('/fonts',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:f});count++;
        }catch(e){errors.push(f.name+': '+e.message)}
      }
      search.value='';await refresh();
      status(count+' Schriftdatei(en) bereit.'+(errors.length?'\n'+errors.join('\n'):'')+'\nDie nächste PDF-Generierung verwendet passende Schriften automatisch.',errors.length?'error':'success');
    }catch(e){status(e.message,'error')}finally{working=false;controls()}
  };
}
