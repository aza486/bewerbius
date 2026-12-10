'use strict';
(() => {
  const el=id=>document.getElementById(id);
  let busy=false, result=null, sequence=0, ready=false, prerequisites=false, savedProfile=null;
  let reviewBusy=false, reviewPage=1, reviewText=new Map(), reviewInputs=new Map(), reviewImageURL=null, reviewImageSeq=0;
  const status=(s='',kind='')=>{el('applicationStatus').textContent=s;el('applicationStatus').className=kind};
  const select=el('applicationTemplate');
  const feedback=(msg='',kind='')=>{el('applicationFeedback').textContent=msg;el('applicationFeedback').className=kind};
  const complete=()=>result?.layout_complete!==false;
  const resultStatus=r=>r.layout_complete===false?'Entwurf erstellt. Bitte offene Layoutprobleme im Editor beheben.':'Anschreiben erstellt. Bitte Inhalte kontrollieren und PDF herunterladen.';
  const showError=e=>{status(e.message,'error');feedback(e.message,'error')};
  const pending=()=>dirty?'Die Vorlage hat ungespeicherte Änderungen. Bitte unter Vorlagen speichern.':window.bewerbiusProfilePending?.()?'Das Profil hat ungespeicherte Änderungen oder wird noch verarbeitet. Bitte unter Mein Profil speichern.':'';
  el('applicationForm').addEventListener('invalid',e=>showError(Error('Bitte Pflichtfelder prüfen: '+e.target.validationMessage)),true);
  async function describe(){const seq=++sequence,tid=select.value;ready=false;el('applicationSubmit').disabled=true;feedback();el('applicationRequirements').hidden=true;el('applicationConfig').textContent='';if(!tid){ready=false;el('applicationSubmit').disabled=true;return;}
    try{const [c,check]=await Promise.all(['config','readiness'].map(async part=>(await api(`/editor/templates/${tid}/${part}`)).json()));if(seq!==sequence)return;
      const n=c.rules.filter(r=>r.mode==='adapt'||r.mode==='generate').length,f=c.rules.filter(r=>r.mode==='field').length;
      el('applicationConfig').textContent=`${n} KI-Abschnitte · ${f} dynamische Felder · gespeicherte Konfiguration`;
      ready=prerequisites&&Boolean(n||f)&&check.ready;
      const checklist=el('applicationRequirements');checklist.replaceChildren(make('strong',check.ready?'Pflichtfelder vollständig':'Pflichtfelder fehlen'),make('p',check.ready?'Alle erforderlichen Felder sind zugeordnet.':'Bitte unter Vorlagen zuordnen und speichern.','muted small'));
      const grid=make('div',undefined,'requirement-grid');for(const f of check.required_fields){const ok=!check.missing_fields.includes(f);grid.append(make('span',`${ok?'✓':'○'} ${fields[f]}`,ok?'complete':'missing'))}checklist.append(grid);checklist.hidden=false;
      if(!check.ready)showError(Error('Fehlende Pflichtfelder: '+check.missing_fields.map(f=>fields[f]).join(', ')+'.'));
      const p=savedProfile?.personal_information||{};const values={applicant_name:[p.first_name,p.last_name].filter(Boolean).join(' '),applicant_email:p.email||'',applicant_phone:p.phone||'',applicant_address:p.address||''};
      const missingProfile=[...new Set(c.rules.filter(r=>r.mode==='field'&&Object.hasOwn(values,r.field)&&!values[r.field].trim()).map(r=>r.field))];
      if(missingProfile.length){ready=false;showError(Error('Fehlende Profilwerte: '+missingProfile.map(f=>fields[f]).join(', ')+'. Bitte unter Mein Profil ergänzen.'));}

      if(!n&&!f){ready=false;showError(Error('Keine dynamischen Felder oder KI-Abschnitte gespeichert. Bitte Vorlage konfigurieren und speichern.'));}
      if(pending()){ready=false;showError(Error(pending()));}
      if(!busy)el('applicationSubmit').disabled=!ready;
    }catch(e){if(seq===sequence)showError(e);}}
  async function open(){
    for(const id of ['templateWorkspace','templateLibrary','profileWorkspace'])el(id).hidden=true;
    el('applicationWorkspace').hidden=false;
    for(const id of ['navTemplates','navProfile','navGenerate']){el(id).classList.toggle('nav-active',id==='navGenerate');el(id).setAttribute('aria-pressed',String(id==='navGenerate'));}
    try{const old=select.value;const [templates,config,profile]=await Promise.all(['/editor/templates','/applications/status','/profiles/current'].map(async url=>(await api(url)).json()));
      select.replaceChildren();for(const t of templates.filter(t=>t.document_type==='cover_letter')){const o=make('option',t.name);o.value=t.template_id;select.append(o);}
      if([...select.options].some(o=>o.value===old))select.value=old;
      if(!select.options.length){const o=make('option','Keine Anschreibenvorlage gespeichert');o.value='';select.append(o);}
      savedProfile=profile;prerequisites=Boolean(config.configured&&profile);
      if(!busy){el('applicationSubmit').disabled=true;
        if(!config.configured)status('n8n ist noch nicht konfiguriert. Bitte .env und Workflow gemäß README einrichten.','warning');
        else if(!profile)status('Bitte zuerst unter Mein Profil ein Kompetenzprofil speichern.','warning');
        else if(!select.value)status('Bitte zuerst eine Anschreibenvorlage importieren und konfigurieren.','warning');
        else if(!result)status('Bereit. Gespeicherte Vorlagen und Profil werden verwendet.');}
      await describe();
    }catch(e){showError(e);el('applicationSubmit').disabled=true;}}
  el('navGenerate').onclick=open;select.onchange=describe;
  function clear(){result=null;clearEmail();el('applicationReview').disabled=true;el('applicationDownload').disabled=true;el('applicationResult').replaceChildren(make('p','Noch kein Anschreiben erstellt.','muted'));}
  function addressPending(r){const root=el('applicationResult');root.replaceChildren(make('h2','Anschrift ergänzen'),make('p',r.company),make('p',r.message,'warning'));const input=make('textarea');input.rows=2;input.maxLength=401;input.placeholder='Musterstraße 1\n01234 Musterstadt';input.value=el('applicationAddress').value;const btn=make('button','Anschrift übernehmen und PDF erstellen','primary');btn.type='button';root.append(input,btn);status('Anschrift fehlt. Bitte im Ergebnis ergänzen.','warning');feedback('Anschrift fehlt. Die KI-Texte wurden bereits erstellt.','warning');btn.onclick=async()=>{if(busy)return;busy=true;btn.disabled=true;el('applicationSubmit').disabled=true;try{const out=await(await api('/applications/complete-address',json('POST',{draft_id:r.draft_id,company_address:input.value.trim()}))).json();show(out);openReview();status(resultStatus(out),out.layout_complete===false?'warning':'success');feedback(resultStatus(out),out.layout_complete===false?'warning':'success');}catch(e){showError(e);}finally{busy=false;btn.disabled=false;el('applicationSubmit').disabled=!ready;}};}
  function show(r){if(r.address_required){addressPending(r);return;}const root=el('applicationResult');root.replaceChildren();root.append(make('h2',r.company||'Anschreiben'),make('p',r.layout_complete===false?`${r.layout_issues.length} offene Layoutprobleme · Entwurf, noch nicht versandfertig`:`Layoutprüfung bestanden · ${r.repair_attempts} automatische Absatzkorrektur(en)`,'muted small'));
    if(r.language)root.append(make('p','Dokumentsprache: '+(r.language==='en'?'English':'Deutsch'),'muted small'));
    for(const w of r.warnings)root.append(make('p',w,'warning'));
    if(r.sources.length){root.append(make('h2','Recherchierte Quellen'));for(const s of r.sources){const a=make('a',s);a.href=s;a.target='_blank';a.rel='noopener noreferrer';const p=make('p');p.append(a);root.append(p);}}
    root.append(make('h2','Bearbeitete Textbereiche'));
    for(const item of r.replacements){const box=make('div',undefined,'profile-record');box.append(make('strong',`${item.label} · ${modes[item.mode]}`),make('p',item.text,'application-text'));root.append(box);}
    updateEmail(r.email);result=r;el('applicationDownload').disabled=!complete()||!filenameValid();el('applicationReview').disabled=!r.result_id;}
  el('applicationForm').onsubmit=async e=>{e.preventDefault();if(busy)return;if(pending()){showError(Error(pending()));return;}if(!ready){showError(Error('Bitte zuerst die Voraussetzungen prüfen und speichern.'));return;}busy=true;feedback('Auftrag wird verarbeitet …');clear();const btn=el('applicationSubmit');btn.disabled=true;btn.textContent='Erstelle Anschreiben …';status('n8n recherchiert und schreibt. Die PDF wird anschließend lokal geprüft. Bitte dieses Browserfenster geöffnet lassen.');
    const v=id=>el(id).value.trim();const payload={template_id:select.value,job:v('applicationJob'),url:v('applicationUrl'),company:v('applicationCompany'),contact:v('applicationContact'),job_title:v('applicationTitle'),salutation:v('applicationGreeting'),company_address:v('applicationAddress'),notes:v('applicationNotes'),language:v('applicationLanguage'),consent:el('applicationConsent').checked};
    try{const r=await(await api('/applications/generate',json('POST',payload))).json();show(r);if(!r.address_required){openReview();status(resultStatus(r),r.layout_complete===false?'warning':'success');feedback(resultStatus(r),r.layout_complete===false?'warning':'success');}}
    catch(e){showError(e);}finally{busy=false;btn.disabled=!ready;btn.textContent='Anschreiben erstellen';}};

  const defaultFilename='Bewerbius-Anschreiben';
  const filenameKey='bewerbius.download.coverLetterFilename.v1';
  const filenameIds=['applicationFilename','reviewFilename'];
  const hintIds=['applicationFilenameHint','reviewFilenameHint'];
  function normalizeFilename(value){
    const name=String(value??'').trim().replace(/(?:\.pdf)+$/i,'').trim().replace(/[. ]+$/g,'');
    if(!name)return defaultFilename;
    // Windows-compatible basename, with no path separators or control characters.
    if(name.length>160||/[<>:"/\\|?*\x00-\x1f\x7f-\x9f]/.test(name)||/^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)/i.test(name))return null;
    return name;
  }
  let filename=defaultFilename;
  let storageAvailable=true;
  try{filename=normalizeFilename(localStorage.getItem(filenameKey))||defaultFilename;}catch{storageAvailable=false;}
  function filenameHint(message,error=false){
    for(const id of hintIds){el(id).textContent=message;el(id).classList.toggle('filename-error',error);}
  }
  function filenameValid(){return normalizeFilename(filename)!==null}
  function filenameControls(){
    el('applicationDownload').disabled=!result||!complete()||!filenameValid();
    if(dialog.open)reviewControls();
  }
  function setFilename(value,finalize=false){
    filename=value;
    const valid=normalizeFilename(value);
    if(valid===null){
      filenameHint('Ungültiger Dateiname. Bitte Sonderzeichen oder reservierte Gerätenamen entfernen.',true);
    }else{
      try{localStorage.setItem(filenameKey,valid);storageAvailable=true;}catch{storageAvailable=false;}
      if(finalize)filename=valid;
      filenameHint(storageAvailable?'Dateiname für zukünftige Downloads gespeichert.':'Dateiname nur für diese Sitzung verfügbar; Browserspeicher nicht verfügbar.');
    }
    for(const id of filenameIds){const input=el(id);if(input.value!==filename)input.value=filename;input.setAttribute('aria-invalid',String(valid===null));}
    filenameControls();
  }
  function initFilename(){
    for(const id of filenameIds){
      const input=el(id);input.value=filename;
      input.addEventListener('input',()=>setFilename(input.value));
      input.addEventListener('change',()=>setFilename(input.value,true));
    }
    filenameHint(storageAvailable?'Wird in diesem Browser gespeichert.':'Browserspeicher nicht verfügbar; nur diese Sitzung.');
  }
  function downloadResult(){if(!result||!complete()||reviewBusy||!filenameValid())return;setFilename(filename,true);const raw=atob(result.pdf_base64);const bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);download(new Blob([bytes],{type:'application/pdf'}),normalizeFilename(filename)+'.pdf');}
  el('applicationDownload').onclick=downloadResult;
  const dialog=el('reviewDialog');
  let mailGenerated=null;
  const mailParts=['Subject','Body'];
  const mailPrefixes=['applicationMail','reviewMail'];
  function clearEmail(){
    mailGenerated=null;
    for(const prefix of mailPrefixes){
      el(prefix+'Panel').hidden=true;
      el(prefix+'Subject').value='';el(prefix+'Body').value='';
      el(prefix+'Status').textContent='';
    }
  }
  function updateEmail(mail){
    if(!mail||typeof mail.subject!=='string'||typeof mail.body!=='string'){clearEmail();return}
    const previous=mailGenerated;
    for(const prefix of mailPrefixes){
      el(prefix+'Panel').hidden=false;
      for(const part of mailParts){
        const key=part.toLowerCase(),input=el(prefix+part);
        // Keep manual edits if the underlying generated draft has not changed.
        if(!previous||previous[key]!==mail[key])input.value=mail[key];
      }
      el(prefix+'Status').textContent=previous&&(previous.subject!==mail.subject||previous.body!==mail.body)?'E-Mail-Entwurf an die aktualisierten Bewerbungsdaten angepasst.':'';
    }
    mailGenerated={...mail};
  }
  async function copyMail(prefix,part){
    const subject=el(prefix+'Subject'),body=el(prefix+'Body');
    const text=part==='Subject'?subject.value:part==='Body'?body.value:subject.value+'\n\n'+body.value;
    const hint=el(prefix+'Status');
    try{
      if(!navigator.clipboard?.writeText)throw Error('clipboard unavailable');
      await navigator.clipboard.writeText(text);
      hint.textContent='In die Zwischenablage kopiert.';
    }catch{
      // Clipboard API is often unavailable on plain HTTP local networks.
      const active=document.activeElement;
      const field=make('textarea');field.value=text;field.setAttribute('readonly','');
      Object.assign(field.style,{position:'fixed',left:'0',top:'0',opacity:'0',width:'1px',height:'1px'});
      (prefix==='reviewMail'?dialog:document.body).append(field);
      field.select();field.setSelectionRange(0,field.value.length);
      let ok=false;
      try{ok=document.execCommand('copy')}catch{}
      field.remove();active?.focus();
      if(ok){hint.textContent='In die Zwischenablage kopiert.';return}
      if(part==='Subject'||part==='Body'){
        const input=part==='Subject'?subject:body;input.focus();input.select();
      }
      hint.textContent='Automatisches Kopieren nicht verfügbar. Bitte Betreff und Text manuell kopieren (Strg+C).';
    }
  }
  for(const prefix of mailPrefixes){
    for(const part of mailParts){
      const input=el(prefix+part);
      input.addEventListener('input',()=>{
        for(const other of mailPrefixes)if(other!==prefix)el(other+part).value=input.value;
        for(const p of mailPrefixes)el(p+'Status').textContent='';
      });
      el(prefix+'Copy'+part).onclick=()=>copyMail(prefix,part);
    }
    el(prefix+'CopyAll').onclick=()=>copyMail(prefix,'All');
  }
  const reviewDirty=()=>reviewText.size>0;
  function reviewStatus(message='',kind=''){el('reviewStatus').textContent=message;el('reviewStatus').className=kind}
  function reviewControls(){
    el('reviewApply').disabled=reviewBusy||!reviewDirty();
    el('reviewDownload').disabled=reviewBusy||reviewDirty()||!complete()||!filenameValid();
    el('reviewFilename').disabled=reviewBusy;
    el('reviewClose').disabled=reviewBusy;
    el('reviewPrev').disabled=reviewBusy||reviewPage<=1;
    el('reviewNext').disabled=reviewBusy||reviewPage>=result.page_count;
    for(const input of reviewInputs.values())input.disabled=reviewBusy;
    for(const btn of el('reviewFields').querySelectorAll('[data-regenerate]'))btn.disabled=reviewBusy||reviewDirty();
    el('reviewPage').textContent=reviewPage+' / '+result.page_count;
  }
  async function reviewPreview(){
    const seq=++reviewImageSeq;
    if(reviewImageURL){URL.revokeObjectURL(reviewImageURL);reviewImageURL=null;}
    el('reviewImage').removeAttribute('src');el('reviewImage').hidden=true;
    try{
      const response=await api('/applications/result/'+result.result_id+'/pages/'+reviewPage+'.png?revision='+result.revision);
      const blob=await response.blob();
      if(seq!==reviewImageSeq||!dialog.open)return;
      reviewImageURL=URL.createObjectURL(blob);el('reviewImage').src=reviewImageURL;el('reviewImage').hidden=false;reviewOverflow();
    }catch(e){if(seq===reviewImageSeq&&dialog.open)reviewStatus(e.message,'error')}
  }
  function reviewOverflow(){
    const root=el('reviewOverflow');root.replaceChildren();
    const issues=(result.layout_issues||[]).filter(x=>result.replacements.find(r=>r.block_id===x.block_id)?.page===reviewPage);
    root.hidden=!issues.length;
    for(const x of issues){const item=result.replacements.find(r=>r.block_id===x.block_id);const box=make('div',undefined,'review-overflow-item');box.append(make('strong',`${item.label} · Soll ${x.target_lines} / Ist ${x.actual_lines??'nicht umbrochen'} Zeilen`),make('p',x.overflow_text||'Absatz zu kurz oder nicht vollständig darstellbar.','review-overhang-text'));root.append(box)}
  }
  function reviewFields(){
    const list=el('reviewFields');list.replaceChildren();reviewInputs=new Map();
    const issues=new Map((result.layout_issues||[]).map(x=>[x.block_id,x]));
    el('reviewDraftBanner').hidden=complete();
    for(const item of [...result.replacements].sort((a,b)=>Number(issues.has(b.block_id))-Number(issues.has(a.block_id)))){
      const issue=issues.get(item.block_id);
      const section=make('div',undefined,'review-field'+(issue?' layout-issue':''));
      const id='review-'+item.block_id;
      const label=make('label',item.label+' · '+modes[item.mode]);label.htmlFor=id;
      const meta=make('p','Seite '+item.page+' · '+item.block_id+' · '+(issue?`Soll ${issue.target_lines} / Ist ${issue.actual_lines??'unbekannt'} Zeilen`:item.target_lines+' Zeilen'),issue?'layout-issue-meta':'muted small');
      const input=make('textarea');input.id=id;input.rows=Math.max(2,Math.min(8,item.target_lines+1));input.maxLength=20000;
      input.value=reviewText.has(item.block_id)?reviewText.get(item.block_id):item.text;
      input.addEventListener('focus',()=>{if(reviewPage!==item.page&&!reviewBusy){reviewPage=item.page;reviewControls();reviewPreview()}});
      input.addEventListener('input',()=>{
        if(input.value===item.text)reviewText.delete(item.block_id);else reviewText.set(item.block_id,input.value);
        section.classList.toggle('changed',reviewText.has(item.block_id));
        reviewStatus(reviewDirty()?'Ungespeicherte Textänderungen. Die Vorschau zeigt den letzten geprüften Stand.':'');
        reviewControls();
      });
      reviewInputs.set(item.block_id,input);section.append(label,meta,input);
      if(issue){
        const retry=make('button','KI: Absatz neu generieren','review-regenerate');retry.type='button';retry.dataset.regenerate=item.block_id;
        retry.onclick=()=>regenerate(item.block_id);section.append(retry);
      }
      list.append(section);
    }
  }
  function openReview(){
    if(!result?.result_id||dialog.open)return;
    reviewText.clear();reviewPage=result.replacements.find(x=>(result.layout_issues||[]).some(i=>i.block_id===x.block_id))?.page||1;reviewStatus();reviewFields();reviewControls();dialog.showModal();reviewPreview();
  }
  function closeReview(){
    if(reviewBusy)return;
    if(reviewDirty()&&!confirm('Ungespeicherte Textänderungen verwerfen?'))return;
    dialog.close();
  }
  dialog.addEventListener('cancel',e=>{e.preventDefault();closeReview()});
  dialog.addEventListener('close',()=>{reviewImageSeq++;if(reviewImageURL)URL.revokeObjectURL(reviewImageURL);reviewImageURL=null;el('reviewImage').removeAttribute('src');reviewText.clear();reviewInputs.clear();el('reviewFields').replaceChildren()});
  el('applicationReview').onclick=openReview;
  el('reviewClose').onclick=closeReview;
  el('reviewPrev').onclick=()=>{if(reviewPage>1){reviewPage--;reviewControls();reviewPreview()}};
  el('reviewNext').onclick=()=>{if(reviewPage<result.page_count){reviewPage++;reviewControls();reviewPreview()}};
  el('reviewDownload').onclick=()=>{if(!reviewDirty())downloadResult()};
  el('reviewApply').onclick=async()=>{
    if(reviewBusy||!reviewDirty())return;
    reviewBusy=true;reviewControls();reviewStatus('Textänderungen werden lokal geprüft …');
    try{
      const out=await(await api('/applications/revise',json('POST',{result_id:result.result_id,revision:result.revision,replacements:Object.fromEntries(reviewText)}))).json();
      show(out);reviewText.clear();reviewFields();reviewStatus(complete()?'Änderungen übernommen. PDF und Vorschau sind aktuell.':'Änderungen übernommen. Noch offene Layoutprobleme bitte korrigieren.',complete()?'success':'warning');await reviewPreview();
    }catch(e){reviewStatus(e.message,'error')}
    finally{reviewBusy=false;reviewControls()}
  };
  async function regenerate(blockId){
    if(reviewBusy||reviewDirty())return;
    if(!confirm('Nur diesen Absatz neu formulieren lassen? Es entstehen weitere API-Kosten.'))return;
    reviewBusy=true;reviewControls();reviewStatus('KI erstellt neue Varianten nur für diesen Absatz …');
    try{
      const out=await(await api('/applications/regenerate-block',json('POST',{result_id:result.result_id,revision:result.revision,block_id:blockId}))).json();
      show(out);reviewFields();reviewStatus(out.layout_issues.some(x=>x.block_id===blockId)?'Neue Varianten geprüft. Dieser Absatz passt noch nicht exakt. Du kannst ihn manuell bearbeiten oder erneut versuchen.':'Absatz passt. Die übrigen Texte wurden beibehalten.',out.layout_issues.some(x=>x.block_id===blockId)?'warning':'success');await reviewPreview();
    }catch(e){reviewStatus(e.message,'error')}finally{reviewBusy=false;reviewControls()}
  }
  initFilename();
  window.addEventListener('beforeunload',e=>{if(reviewDirty()){e.preventDefault();e.returnValue=''}});

})();
