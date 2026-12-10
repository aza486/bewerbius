'use strict';
// Isolated from template state: switching workspaces retains both unsaved drafts.
(() => {
  const LIMIT=512*1024;
  let loaded=false, changed=false, profileBusy=false;
  window.bewerbiusProfilePending=()=>changed||profileBusy;
  const el=id=>document.getElementById(id);
  const txt=el('profileJson');
  const levels={beginner:'Grundkenntnisse',intermediate:'Fortgeschrittene Grundlagen',advanced:'Fortgeschritten',expert:'Experte',unspecified:'Nicht eingestuft',native:'Muttersprache'};
  const states={planned:'Geplant',ongoing:'In Arbeit',completed:'Abgeschlossen',unspecified:'Nicht angegeben'};
  const status=(msg='',kind='')=>{el('profileStatus').textContent=msg;el('profileStatus').className=kind};
  const mark=flag=>{changed=flag;el('profileSave').textContent=flag?'Speichern *':'Speichern'};
  const setDraft=value=>{txt.value=JSON.stringify(value,null,2);};
  function stale(){el('profileSummaryState').textContent='Entwurf geändert – bitte erneut prüfen.';}
  function show(value, state){
    const root=el('profileSummary');root.replaceChildren();el('profileSummaryState').textContent=state;
    if(!value){root.append(make('p','Importiere ein JSON-Profil oder starte mit der leeren Vorlage.','muted'));return;}
    const p=value.personal_information||{};
    root.append(make('h1',[p.first_name,p.last_name].filter(Boolean).join(' ')||'Ohne Namen'));
    if(p.profession)root.append(make('p',p.profession,'muted'));
    const contact=[p.email,p.phone,p.address,p.website].filter(Boolean).join('\n');
    if(contact){const n=make('p',contact,'muted small');n.style.whiteSpace='pre-wrap';root.append(n);}
    if(value.summary)root.append(make('p',value.summary));
    const sections=[['skills','Skills'],['work_experience','Berufserfahrung'],['education','Ausbildung'],['projects','Projekte'],['certifications','Zertifikate'],['languages','Sprachen']];
    const counts=make('div',undefined,'profile-counts');
    for(const [key,label] of sections){const card=make('div',undefined,'profile-count');card.append(make('strong',String(value[key].length)),make('span',label,'muted small'));counts.append(card);}
    root.append(counts);
    function group(title, records, format){if(!records.length)return;const box=make('section',undefined,'profile-group');box.append(make('h2',title));for(const entry of records){const r=make('div',undefined,'profile-record');const [heading,meta,desc,tags]=format(entry);r.append(make('strong',heading));if(meta)r.append(make('p',meta,'muted small'));if(desc)r.append(make('p',desc,'small'));for(const t of tags||[])r.append(make('span',t,'profile-tag'));box.append(r);}root.append(box);}
    const dates=x=>[x.start,x.current===true?'Heute':x.end].filter(Boolean).join(' – ');
    const desc=x=>[x.description,...(x.achievements||[])].filter(Boolean).join('\n');
    group('Skills',value.skills,x=>[x.name,[x.category,levels[x.level]||x.level,x.experience_years!=null?`${x.experience_years} Jahre`:null].filter(Boolean).join(' · '),x.description]);
    group('Berufserfahrung',value.work_experience,x=>[x.role,[x.employer,dates(x)].filter(Boolean).join(' · '),desc(x)]);
    group('Ausbildung',value.education,x=>[x.qualification,[x.institution,dates(x)].filter(Boolean).join(' · '),x.description]);
    group('Projekte',value.projects,x=>[x.name,[x.role,states[x.status],x.url].filter(Boolean).join(' · '),desc(x),x.technologies]);
    group('Zertifikate',value.certifications,x=>[x.name,[x.issuer,x.date].filter(Boolean).join(' · ')]);
    group('Sprachen',value.languages,x=>[x.name,levels[x.level]||x.level]);
    group('Hobbys',value.hobbies||[],x=>[x]);
    group('Interessen',value.interests||[],x=>[x]);
    group('Werte und Arbeitsüberzeugungen',value.values||[],x=>[x]);
    group('Schreibpräferenzen',[value.preferences],x=>[x.language==='de'?'Deutsch':'Englisch','Keine erfundene Erfahrung',x.writing_style]);
  }
  async function runProfile(fn){if(profileBusy)return;profileBusy=true;for(const id of ['profileSave','profileValidate','profileDelete','profileExport','profileFile','profileEmpty','profileExample','profileSchema','profilePrompt'])el(id).disabled=true;txt.readOnly=true;try{await fn();}catch(e){status(e.message,'error');}finally{profileBusy=false;txt.readOnly=false;for(const id of ['profileSave','profileValidate','profileDelete','profileExport','profileFile','profileEmpty','profileExample','profileSchema','profilePrompt'])el(id).disabled=false;}}
  function go(toProfile){el('applicationWorkspace').hidden=true;el('navGenerate').classList.remove('nav-active');el('navGenerate').setAttribute('aria-pressed','false');el('templateWorkspace').hidden=toProfile;el('templateLibrary').hidden=toProfile;el('profileWorkspace').hidden=!toProfile;for(const [id,active] of [['navTemplates',!toProfile],['navProfile',toProfile]]){el(id).classList.toggle('nav-active',active);el(id).setAttribute('aria-pressed',String(active));}if(toProfile&&!loaded)runProfile(async()=>{const p=await(await api('/profiles/current')).json();if(p)setDraft(p);show(p,p?'Gespeichertes Profil':'Noch kein Profil gespeichert.');mark(false);loaded=true;});}
  function ready(){if(!loaded)throw Error('Profil konnte noch nicht geladen werden. Bitte Arbeitsbereich erneut öffnen.');}
  function confirmReplace(){return !changed||confirm('Nicht gespeicherten Profilentwurf ersetzen?');}
  async function validateText(method,path){ready();if(!txt.value.trim())throw Error('Bitte zuerst JSON eingeben.');if(new TextEncoder().encode(txt.value).length>LIMIT)throw Error('Maximal 512 KiB.');return (await api(path,{method,headers:{'Content-Type':'application/json'},body:txt.value})).json();}
  async function previewDraft(){const p=await validateText('POST','/profiles/validate');setDraft(p);show(p,'Validierter Entwurf · noch nicht gespeichert');mark(true);status('JSON-Struktur gültig. Zum Übernehmen speichern.','success');return p;}
  async function assetDraft(name){ready();if(!confirmReplace())return;const p=await(await api('/assets/'+name)).json();setDraft(p);mark(true);show(p,'Entwurf · noch nicht gespeichert');status('Vorlage geladen. Bitte alle Beispielangaben ersetzen bzw. entfernen.');}
  el('navTemplates').onclick=()=>go(false);el('navProfile').onclick=()=>go(true);
  txt.oninput=()=>{mark(true);stale();};
  el('profileEmpty').onclick=()=>runProfile(()=>assetDraft('profile.template.json'));
  el('profileExample').onclick=()=>runProfile(()=>assetDraft('profile.example.json'));
  el('profileFile').onchange=()=>{const f=el('profileFile').files[0];el('profileFile').value='';if(!f||!confirmReplace())return;runProfile(async()=>{ready();if(f.size>LIMIT)throw Error('Maximal 512 KiB.');txt.value=await f.text();mark(true);stale();await previewDraft();});};
  el('profileValidate').onclick=()=>runProfile(previewDraft);
  el('profileSave').onclick=()=>runProfile(async()=>{const p=await validateText('PUT','/profiles/current');setDraft(p);show(p,'Gespeichertes Profil');mark(false);status('Profil lokal gespeichert.','success');});
  el('profileExport').onclick=()=>runProfile(async()=>{const p=await validateText('POST','/profiles/validate');download(new Blob([JSON.stringify(p,null,2)+'\n'],{type:'application/json'}),'bewerbius-profil.json');status('Validiertes Profil exportiert. Der Entwurf wurde dabei nicht gespeichert.','success');});
  el('profileDelete').onclick=()=>{if(confirm('Gespeichertes Profil und aktuellen Entwurf löschen? Vorlagen und frühere Exporte bleiben erhalten.'))runProfile(async()=>{ready();await api('/profiles/current',{method:'DELETE'});txt.value='';mark(false);show(null,'Noch kein Profil gespeichert.');status('Profil gelöscht.','success');});};
  el('profileSchema').onclick=()=>runProfile(async()=>{const r=await api('/profiles/schema');download(new Blob([JSON.stringify(await r.json(),null,2)],{type:'application/json'}),'profile.schema.json');});
  el('profilePrompt').onclick=()=>runProfile(async()=>{const r=await api('/assets/profile-prompt.txt');download(await r.blob(),'bewerbius-profil-prompt.txt');});
  window.addEventListener('beforeunload',e=>{if(changed){e.preventDefault();e.returnValue='';}});
})();
