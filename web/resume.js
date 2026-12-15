'use strict';
(() => {
  const el=id=>document.getElementById(id);
  let busy=false, result=null, page=1, imageURL=null, checked=false;
  const inputs=new Map();
  const status=(s='',kind='')=>{el('resumeStatus').textContent=s;el('resumeStatus').className=kind};
  function showTab(cv){
    el('coverCreatePanel').hidden=cv;el('resumeCreatePanel').hidden=!cv;
    for(const [id,on] of [['createCover',!cv],['createResume',cv]]){
      el(id).classList.toggle('primary',on);el(id).setAttribute('aria-pressed',String(on));
    }
    if(cv)loadTemplates();
  }
  // One shared vacancy draft, mirrored between the existing two forms.
  for(const [a,b] of [['applicationJob','resumeJob'],['applicationUrl','resumeUrl']]){
    for(const [from,to] of [[a,b],[b,a]])for(const event of ['input','change'])el(from).addEventListener(event,()=>{el(to).value=el(from).value});
  }
  el('createCover').onclick=()=>showTab(false);
  el('createResume').onclick=()=>showTab(true);
  el('navGenerate').addEventListener('click',()=>{if(!el('resumeCreatePanel').hidden)loadTemplates()});
  function pending(){return dirty||window.bewerbiusProfilePending?.()}
  async function loadTemplates(){
    if(busy)return;
    try{
      const select=el('resumeTemplate'),old=select.value;
      const [templates,cfg,profile]=await Promise.all(['/editor/templates','/resumes/status','/profiles/current'].map(async url=>(await api(url)).json()));
      select.replaceChildren();
      for(const t of templates.filter(t=>t.document_type==='resume')){const o=make('option',t.name);o.value=t.template_id;select.append(o)}
      if([...select.options].some(o=>o.value===old))select.value=old;
      if(!select.options.length){const o=make('option','Keine Lebenslaufvorlage gespeichert');o.value='';select.append(o)}
      el('resumeSubmit').disabled=!cfg.configured||!profile||!select.value;
      status(!cfg.configured?'Lebenslauf-Webhook noch nicht konfiguriert.':!profile?'Bitte Kompetenzprofil speichern.':!select.value?'Bitte Lebenslauf importieren und konfigurieren.':'Bereit. Gespeicherte Vorlage und Profil werden verwendet.',!cfg.configured||!profile||!select.value?'warning':'');
      await describe();
    }catch(e){status(e.message,'error');el('resumeSubmit').disabled=true}
  }
  async function describe(){
    const tid=el('resumeTemplate').value;
    if(!tid){el('resumeConfig').textContent='';return}
    try{const c=await(await api('/editor/templates/'+tid+'/config')).json();
      if(tid!==el('resumeTemplate').value)return;
      const count=c.rules.filter(r=>r.mode==='adapt').length;
      el('resumeConfig').textContent=count+' gespeicherte KI-Bereiche. Andere Bereiche bleiben im Original erhalten.';
    }catch(e){status(e.message,'error')}
  }
  function invalidate(){
    checked=false;el('resumeConfirm').checked=false;el('resumeDownload').disabled=true;
    el('resumePreviewImage').hidden=true;el('resumePrev').disabled=true;el('resumeNext').disabled=true;el('resumePage').textContent='';
    if(imageURL){URL.revokeObjectURL(imageURL);imageURL=null}
  }
  function clear(){
    result=null;inputs.clear();page=1;invalidate();el('resumeExportPanel').hidden=true;
    el('resumeResults').replaceChildren(make('p','Noch kein Lebenslauf optimiert.','muted'));
  }
  el('resumeTemplate').onchange=()=>{clear();describe()};
  function controls(on){
    busy=on;
    for(const id of ['resumeTemplate','resumeJob','resumeUrl','resumeNotes','resumeConsent','resumeSubmit','resumePreview','resumeConfirm'])el(id).disabled=on;
    for(const input of inputs.values())input.disabled=on;
    el('resumePrev').disabled=on||!checked||page<=1;
    el('resumeNext').disabled=on||!checked||page>=(result?.page_count||1);
    el('resumeDownload').disabled=on||!checked||!el('resumeConfirm').checked;
  }
  function show(r){
    result=r;page=1;inputs.clear();invalidate();el('resumeResults').replaceChildren();
    for(const b of r.blocks){
      const box=make('div',undefined,'profile-record'),original=make('details');
      original.append(make('summary','Originaltext anzeigen'),make('p',b.original,'application-text'));
      const input=make('textarea');input.rows=Math.max(2,Math.min(8,b.text.split('\n').length+1));input.maxLength=20000;input.value=b.text;
      input.setAttribute('aria-label','Bearbeiten: '+b.label);
      input.oninput=invalidate;inputs.set(b.block_id,input);
      const reset=make('button','Original übernehmen');reset.type='button';reset.onclick=()=>{if(busy)return;input.value=b.original;invalidate()};
      box.append(make('strong',b.label+' · Seite '+b.page),original,input,reset);
      if(b.matched_skills.length)box.append(make('p','Im Profil belegt und im Original vorhanden: '+b.matched_skills.join(', '),'muted small'));
      if(b.reason)box.append(make('p','KI-Vorschlag: '+b.reason,'muted small'));
      if(b.warning)box.append(make('p',b.warning,'warning'));
      el('resumeResults').append(box);
    }
    el('resumeExportPanel').hidden=false;
  }
  function payload(confirmed=false){
    return {template_id:result.template_id,fingerprint:result.fingerprint,replacements:Object.fromEntries([...inputs].map(([bid,input])=>[bid,input.value])),page,confirmed};
  }
  async function preview(next=1){
    if(!result||busy)return;
    const wasConfirmed=checked&&el('resumeConfirm').checked;
    page=next;invalidate();controls(true);status('PDF-Layout wird geprüft …');
    try{
      const r=await(await api('/resumes/preview',json('POST',payload()))).json();
      const bytes=Uint8Array.from(atob(r.image_base64),c=>c.charCodeAt(0));
      imageURL=URL.createObjectURL(new Blob([bytes],{type:'image/png'}));
      el('resumePreviewImage').src=imageURL;el('resumePreviewImage').hidden=false;
      result.page_count=r.page_count;el('resumePage').textContent=r.page+' / '+r.page_count;checked=true;
      el('resumeConfirm').checked=wasConfirmed;
      status('Layoutprüfung bestanden. Bitte Inhalt prüfen und bestätigen.','success');
    }catch(e){status(e.message,'error')}finally{controls(false)}
  }
  el('resumeForm').onsubmit=async e=>{
    e.preventDefault();if(busy)return;
    if(pending()){status('Bitte zuerst Vorlagen- und Profiländerungen speichern.','error');return}
    clear();controls(true);status('Luna optimiert die freigegebenen Beschreibungen …');
    try{
      const r=await(await api('/resumes/optimize',json('POST',{template_id:el('resumeTemplate').value,job:el('resumeJob').value.trim(),url:el('resumeUrl').value.trim(),notes:el('resumeNotes').value.trim(),consent:el('resumeConsent').checked}))).json();
      show(r);status('Vorschläge erstellt. Bitte Inhalte kontrollieren.','success');
    }catch(e){status(e.message,'error')}finally{controls(false)}
    if(result)await preview(1);
  };
  el('resumePreview').onclick=()=>preview(1);
  el('resumePrev').onclick=()=>preview(page-1);
  el('resumeNext').onclick=()=>preview(page+1);
  el('resumeConfirm').onchange=()=>{el('resumeDownload').disabled=busy||!checked||!el('resumeConfirm').checked};
  el('resumeDownload').onclick=async()=>{
    if(!result||busy||!checked||!el('resumeConfirm').checked)return;
    controls(true);
    try{const r=await api('/resumes/export',json('POST',payload(true)));download(await r.blob(),'Bewerbius-Lebenslauf.pdf');status('Lebenslauf exportiert.','success')}
    catch(e){status(e.message,'error')}finally{controls(false)}
  };
})();
