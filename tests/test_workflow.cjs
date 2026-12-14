// Execute actual n8n Code node snippets with simulated Responses API replies.
const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');
const w=JSON.parse(fs.readFileSync(path.join(__dirname,'../workflows/bewerbius-v1.json'),'utf8'));
const nodes=new Map(w.nodes.map(n=>[n.name,n]));const state=new Map();let count=0;
function run(name,input){const n=nodes.get(name);assert(n);const out=new Function('$input','$',n.parameters.jsCode)({first:()=>({json:input})},key=>({first:()=>({json:state.get(key)})}));assert.equal(out.length,1);state.set(name,out[0].json);return out[0].json;}
function reply(obj){return {status:'completed',output:[{type:'message',content:[{type:'output_text',text:JSON.stringify(obj)}]}]};}
function check(label,fn){fn();count++;console.log('PASS',label);}
const p={version:1,action:'generate',job:'Wir suchen eine kaufmännische Assistenz zur Pflege von Bestandsdaten und Unterstützung in der Organisation unseres Büros.',company:'Musterfirma GmbH',url:'',contact:'Frau Beispiel',notes:'Sachlich',job_title:'',salutation:'',profile:{skills:[{name:'Excel'}],preferences:{language:'de'}},blocks:[{block_id:'p1-b006',mode:'adapt',original_text:'Bisheriger Text',estimated_characters:100,label:'Einleitung',instruction:'Sachlich'}]};
let r={company_name:'Musterfirma GmbH',company_street:'Musterstraße 1',company_postal_city:'01234 Musterstadt',country_code:'DE',salutation:'Sehr geehrte Damen und Herren,',facts:['Büroarbeit'],sources:['https://example.org/impressum'],notes:''};
check('Verbindungen, Syntax und keine Credential-IDs',()=>{assert.equal(w.active,false);for(const n of w.nodes){assert(!n.credentials);if(n.parameters.jsCode)new Function('$input','$',n.parameters.jsCode);if(n.type.endsWith('httpRequest')){assert.equal(n.parameters.url,'https://api.openai.com/v1/responses');assert.equal(n.parameters.genericAuthType,'httpBearerAuth');}}for(const [k,v] of Object.entries(w.connections)){assert(nodes.has(k));for(const arr of v.main)for(const edge of arr)assert(nodes.has(edge.node));}});
check('Generierung, Recherche und Anrede',()=>{const v=run('Auftrag validieren',{body:p});const a=run('Recherche-Eingabe',v);const b=run('Eingabe und Rechercheauftrag',a);assert.equal(b.apiBody.model,'gpt-6-luna');assert.equal(b.apiBody.tools[0].type,'web_search');assert(!JSON.stringify(b.apiBody).includes('Excel'));const c=run('Recherche auswerten + Quellen sichern',reply(r));assert.equal(c.addressNeedsRetry,false);assert.equal(c.research.salutation,'Sehr geehrte Frau Beispiel,');const d=run('Firmendaten finalisieren',c);const e=run('Dynamischen Schreibauftrag vorbereiten',d);assert.equal(e.apiBody.store,false);assert(!e.apiBody.tools);assert.deepEqual(e.apiBody.text.format.schema.properties.blocks.required,['p1-b006']);const f=run('Generierung validieren',reply({job_title:'Büroassistenz',blocks:{'p1-b006':'Ich arbeite mit Excel.'}}));assert.equal(f.action,'generate');assert.equal(f.blocks.length,1);});
check('PLZ-Nachrecherche mit gleichem Arbeitgeber',()=>{const c=run('Recherche auswerten + Quellen sichern',reply({...r,company_postal_city:'Musterstadt'}));assert(c.addressNeedsRetry);const request=run('PLZ-Nachrecherche vorbereiten',c).apiBody;assert.equal(request.model,'gpt-6-luna');assert(request.tools);const d=run('PLZ-Nachrecherche auswerten',reply({...r,address_source:'https://example.org/impressum'}));assert.equal(run('Firmendaten finalisieren',d).research.company_postal_city,'01234 Musterstadt');});
check('PLZ-Nachrecherche mit abweichendem Arbeitgeber verworfen',()=>{const c=run('Recherche auswerten + Quellen sichern',reply({...r,company_postal_city:'Musterstadt'}));run('PLZ-Nachrecherche vorbereiten',c);const d=run('PLZ-Nachrecherche auswerten',reply({...r,company_name:'Anderes Unternehmen',address_source:'https://example.org/impressum'}));assert.equal(run('Firmendaten finalisieren',d).research.company_postal_city,'');});
check('Gesperrte/zusätzliche IDs abgelehnt',()=>{assert.throws(()=>run('Generierung validieren',reply({job_title:'Büroassistenz',blocks:{'p1-b005':'Falsch'}})));});
check('Reparaturzweig ohne Recherche',()=>{const p=run('Auftrag validieren',{body:{version:1,action:'repair',block_id:'p1-b006',text:'Zu langer Text',problem:{code:'overflow',block_id:'p1-b006'},language:'de'}});assert(!run('Gezielte Layout-Kürzung vorbereiten',p).apiBody.tools);const result=run('Kürzung validieren',reply({blocks:{[p.block_id]:'Kurz'}}));assert.equal(result.action,'repair');assert.equal(result.blocks[0].text,'Kurz');});
check('Mehrere Pflicht-IDs, fehlende IDs und sichere Fehlerantwort',()=>{const q={...p,blocks:[...p.blocks,{...p.blocks[0],block_id:'p1-b017'}]};run('Auftrag validieren',{body:q});const e=run('Dynamischen Schreibauftrag vorbereiten',{research:r});assert.deepEqual(e.apiBody.text.format.schema.properties.blocks.required,['p1-b006','p1-b017']);assert.throws(()=>run('Generierung validieren',reply({job_title:'Test',blocks:{'p1-b006':'Text'}})),/fehlend=p1-b017/);const err=run('Fehler · Generierung validieren',{error:{message:'KI_BLOCK_MISMATCH erwartet=2 erhalten=1 fehlend=p1-b017 unerwartet=-'}});assert.equal(err.error.stage,'Generierung validieren');assert.match(err.error.detail,/fehlend=p1-b017/);assert.equal(run('Generierung validieren',reply({job_title:'Test',blocks:{'p1-b017':'Zwei','p1-b006':'Eins'}})).blocks.length,2);});
check('Keine KI-Blöcke',()=>{run('Auftrag validieren',{body:{...p,blocks:[]}});const e=run('Dynamischen Schreibauftrag vorbereiten',{research:r});assert.deepEqual(e.apiBody.text.format.schema.properties.blocks.required,[]);assert.deepEqual(run('Generierung validieren',reply({job_title:'Test',blocks:{}})).blocks,[]);});
check('Beschädigte Rechercheanschrift löst Nachrecherche aus',()=>{const c=run('Recherche auswerten + Quellen sichern',reply({...r,company_postal_city:'80634 M\u0000nchen',facts:['f\u0000hrend','Gültig']}));assert(c.addressNeedsRetry);assert.equal(c.research.company_postal_city,'');assert.deepEqual(c.research.facts,['Gültig']);run('PLZ-Nachrecherche vorbereiten',c);const d=run('PLZ-Nachrecherche auswerten',reply({...r,company_postal_city:'80634 München',address_source:'https://example.org/impressum'}));assert.equal(run('Firmendaten finalisieren',d).research.company_postal_city,'80634 München');});
check('Beschädigte Nachrecherche wird verworfen',()=>{const c=run('Recherche auswerten + Quellen sichern',reply({...r,company_postal_city:'Musterstadt'}));run('PLZ-Nachrecherche vorbereiten',c);const d=run('PLZ-Nachrecherche auswerten',reply({...r,company_postal_city:'80634 M\u0000nchen',address_source:'https://example.org/impressum'}));assert.equal(run('Firmendaten finalisieren',d).research.company_postal_city,'');});

check('Kurzer Absatz wird erweitert statt gekürzt',()=>{const p=run('Auftrag validieren',{body:{version:1,action:'repair',block_id:'p1-b006',text:'Kurzer Text',problem:{code:'underflow',block_id:'p1-b006',actual_lines:1,target_lines:2,paragraph_position:'after_salutation'},language:'de'}});const a=run('Gezielte Layout-Kürzung vorbereiten',p).apiBody;assert.match(a.input[0].content,/underflow/);assert.match(a.input[0].content,/ausführlicher/);assert.equal(JSON.parse(a.input[1].content).problem.target_lines,2);});
check('Absatzposition und Originalzeilen im Schreibauftrag',()=>{run('Auftrag validieren',{body:{...p,blocks:[{...p.blocks[0],target_lines:4,paragraph_position:'independent'}]}});const a=run('Dynamischen Schreibauftrag vorbereiten',{research:r}).apiBody;assert.match(a.input[0].content,/paragraph_position=independent/);assert.equal(JSON.parse(a.input[1].content).blocks[0].target_lines,4);});
check('Drei Korrekturvarianten mit verbindlichen Schlüsseln',()=>{const p=run('Auftrag validieren',{body:{version:1,action:'repair',block_id:'p1-b006',text:'Zu langer Text',problem:{code:'overflow',block_id:'p1-b006',actual_lines:5,target_lines:4},language:'de',candidate_count:3,candidate_characters:[90,100,110]}});const a=run('Gezielte Layout-Kürzung vorbereiten',p).apiBody;assert.deepEqual(a.text.format.schema.properties.blocks.properties[p.block_id].required,['v1','v2','v3']);assert.deepEqual(JSON.parse(a.input[1].content).candidate_characters,[90,100,110]);const out=run('Kürzung validieren',reply({blocks:{[p.block_id]:{v1:'Kurz',v2:'Mittellang',v3:'Längere Version'}}}));assert.deepEqual(out.candidates,['Mittellang','Längere Version']);assert.throws(()=>run('Kürzung validieren',reply({blocks:{[p.block_id]:{v1:'Kurz',v2:'Mitte'}}})));});

check('Neugenerierung ohne Originaltext und unabhängige Inhaltsprüfung',()=>{
 const q={...p,blocks:[{...p.blocks[0],mode:'generate',original_text:'Alte Firma GeekWeek genucenter',section_role:'closing'}, {...p.blocks[0],block_id:'p1-b017',mode:'adapt',original_text:'Alter Stilbeispieltext'}]};
 run('Auftrag validieren',{body:q});
 const prepared=run('Dynamischen Schreibauftrag vorbereiten',{research:r});
 const input=JSON.parse(prepared.apiBody.input[1].content);
 assert.equal(prepared.apiBody.model,'gpt-6-luna');
 assert.equal(Object.hasOwn(input.blocks[0],'original_text'),false);
 assert.equal(input.blocks[1].original_text,'Alter Stilbeispieltext');
 assert(!JSON.stringify(prepared.apiBody).includes('GeekWeek'));
 const d=run('Generierung validieren',reply({job_title:'Büroassistenz',blocks:{'p1-b006':'Ich möchte an der GeekWeek teilnehmen.','p1-b017':'Ich arbeite mit Excel.'}}));
 const a=run('Inhaltliche Qualitätsprüfung vorbereiten',d).apiBody;
 const review=JSON.parse(a.input[1].content);
 assert.equal(a.model,'gpt-6-luna');
 assert.equal(review.job,q.job);
 assert.equal(review.profile.skills[0].name,'Excel');
 assert.equal(review.research.company_name,r.company_name);
 assert(review.blocks.every(b=>!Object.hasOwn(b,'original_text')));
 assert.equal(review.draft[0].text,'Ich möchte an der GeekWeek teilnehmen.');
 assert.throws(()=>run('Qualitätsprüfung validieren',reply({blocks:{'p1-b006':'Korrigiert'}})),/fehlend=p1-b017/);
 const out=run('Qualitätsprüfung validieren',reply({blocks:{'p1-b006':'Ich freue mich auf ein persönliches Gespräch.','p1-b017':'Ich arbeite mit Excel.'}}));
 assert.equal(out.job_title,d.job_title);
 assert.deepEqual(out.research,d.research);
 assert(!JSON.stringify(out.blocks).includes('GeekWeek'));
});
check('Reparatur erhält aktuellen Kontext',()=>{
 const context={job:p.job,profile:p.profile,research:r};
 const req=run('Auftrag validieren',{body:{version:1,action:'repair',block_id:'p1-b006',text:'Zu langer Text',problem:{code:'overflow',block_id:'p1-b006'},language:'de',context}});
 const a=run('Gezielte Layout-Kürzung vorbereiten',req).apiBody;
 assert.equal(a.model,'gpt-6-luna');
 assert.deepEqual(JSON.parse(a.input[1].content).context,context);
});
check('Qualitätsprüfung ist im Erfolgspfad und bei leeren Blöcken überspringbar',()=>{
 assert.equal(w.connections['Generierung validieren'].main[0][0].node,'KI-Abschnitte vorhanden?');
 assert.equal(w.connections['KI-Abschnitte vorhanden?'].main[0][0].node,'Inhaltliche Qualitätsprüfung vorbereiten');
 assert.equal(w.connections['KI-Abschnitte vorhanden?'].main[1][0].node,'JSON an Bewerbius zurückgeben');
 assert.equal(w.connections['Qualitätsprüfung validieren'].main[0][0].node,'JSON an Bewerbius zurückgeben');
});

check('Unternehmensrecherche, persönliche Passung und globaler Absatzvergleich',()=>{
 const q={...p,profile:{...p.profile,hobbies:['Radfahren'],interests:['Technik'],values:['Verantwortungsvoller KI-Einsatz']}};
 run('Auftrag validieren',{body:q});
 const search=run('Eingabe und Rechercheauftrag',run('Recherche-Eingabe',q)).apiBody;
 assert(search.text.format.schema.properties.company_insights);
 assert.match(search.input[0].content,/ZWEITER RECHERCHEAUFTRAG/);
 assert(!JSON.stringify(search).includes('Radfahren'));
 const insights=[{topic:'KI-Verantwortung',observation:'Menschliche Prüfung bei hohen Risiken',source:r.sources[0]},{topic:'Nicht belegt',observation:'Unbekannt',source:'https://other.invalid'}];
 const researched=run('Recherche auswerten + Quellen sichern',reply({...r,company_insights:insights}));
 assert.deepEqual(researched.research.company_insights,[insights[0]]);
 const finalized=run('Firmendaten finalisieren',researched);
 const prepared=run('Dynamischen Schreibauftrag vorbereiten',finalized).apiBody;
 assert.match(prepared.input[0].content,/ZUSAMMENHÄNGENDEN TEXT/);
 assert.deepEqual(JSON.parse(prepared.input[1].content).profile.hobbies,['Radfahren']);
 const draft=run('Generierung validieren',reply({job_title:'Büroassistenz',blocks:{'p1-b006':'Ich arbeite mit Excel.'}}));
 const review=run('Inhaltliche Qualitätsprüfung vorbereiten',draft).apiBody;
 assert.match(review.input[0].content,/GLOBALER REDAKTIONELLER VERGLEICH/);
 assert.deepEqual(JSON.parse(review.input[1].content).research.company_insights,[insights[0]]);
});
check('Explizite Dokumentsprache und globale Hinweise bleiben in allen KI-Schritten erhalten',()=>{
 const q={...p,language:'en',notes:'Anschreiben in Englisch verfassen. Keine Hobbys erwähnen.'};
 run('Auftrag validieren',{body:q});
 const prepared=run('Dynamischen Schreibauftrag vorbereiten',{research:r});
 const input=JSON.parse(prepared.apiBody.input[1].content);
 assert.equal(input.language,'en');
 assert.equal(input.notes,q.notes);
 assert.equal(prepared.research.salutation,'Dear Ms Beispiel,');
 assert.match(prepared.apiBody.input[0].content,/VERBINDLICHE GESAMTVORGABEN/);
 const draft=run('Generierung validieren',reply({job_title:'Assistant',blocks:{'p1-b006':'I work with Excel.'}}));
 const review=run('Inhaltliche Qualitätsprüfung vorbereiten',draft).apiBody;
 assert.equal(JSON.parse(review.input[1].content).language,'en');
 assert.equal(JSON.parse(review.input[1].content).notes,q.notes);
 assert.match(review.input[0].content,/VERBINDLICHE GESAMTVORGABEN/);
 const repair=run('Auftrag validieren',{body:{version:1,action:'repair',language:'en',block_id:'p1-b006',text:'A long sentence',problem:{block_id:'p1-b006',code:'overflow'},context:{notes:q.notes}}});
 const request=run('Gezielte Layout-Kürzung vorbereiten',repair).apiBody;
 assert.equal(JSON.parse(request.input[1].content).language,'en');
 assert.equal(JSON.parse(request.input[1].content).context.notes,q.notes);
 assert.match(request.input[0].content,/VERBINDLICHE GESAMTVORGABEN/);
});
console.log(`${count} Workflow-Tests bestanden (simulierte OpenAI-Antworten; kein n8n-Live-Import).`);
