'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../web/editor-guide.js'),'utf8');

// DOM double for behavior only. Actual positioning and keyboard focus are
// verified separately in a real browser, not claimed by these tests.
class Element {
  constructor(tag='div',text=''){
    this.tagName=tag;this.textContent=text;this.children=[];this.handlers={};
    this.attributes={};this.parent=null;this.open=false;this.hidden=false;this.inert=false;
    const classes=new Set();
    this.classList={add:(...args)=>args.forEach(x=>classes.add(x)),remove:(...args)=>args.forEach(x=>classes.delete(x)),contains:x=>classes.has(x)};
  }
  append(...els){for(const node of els){node.remove();node.parent=this;this.children.push(node)}}
  remove(){if(this.parent){this.parent.children=this.parent.children.filter(x=>x!==this);this.parent=null}}
  replaceChildren(...els){for(const node of [...this.children])node.remove();this.append(...els)}
  insertAdjacentElement(where,node){assert.equal(where,'afterend');node.remove();const parent=this.parent;parent.children.splice(parent.children.indexOf(this)+1,0,node);node.parent=parent}
  addEventListener(name,fn){(this.handlers[name]??=[]).push(fn)}
  emit(name,event={}){for(const fn of this.handlers[name]||[])fn(event)}
  setAttribute(name,value){this.attributes[name]=value}
  showModal(){this.open=true}
  close(){this.open=false}
  click(){if(!this.disabled)this.emit('click')}
  focus(){}
  scrollIntoView(){}
  getBoundingClientRect(){return {top:100}}
}
function makePage(store=new Map()){
  const body=new Element('body'),workspace=new Element(),editor=new Element(),type=new Element('select');
  workspace.id='templateWorkspace';editor.id='editor';type.id='type';type.value='cover_letter';
  editor.hidden=true;body.append(workspace);workspace.append(editor);editor.append(type);
  const anchors={};
  const add=(selector,parent=editor)=>{
    const node=new Element();
    if(selector.startsWith('#'))node.id=selector.slice(1);
    anchors[selector]=node;parent.append(node);return node;
  };
  add('.topbar');add('#save',anchors['.topbar']);add('#requiredFields');
  const quick=add('.quick-assignment');add('.quick-head',quick);
  add('#quickFields',quick);add('#quickModes',quick);
  add('#overlays');add('#blocks');add('#preflight');
  for(const id of ['navProfile','navGenerate','delete','templates'])add('#'+id,body);
  editor.querySelector=s=>anchors[s]||null;
  const walk=(e,fn)=>fn(e)?e:e.children.map(c=>walk(c,fn)).find(Boolean);
  const doc=new Element('document');
  Object.assign(doc,{
    readyState:'complete',body,
    getElementById:id=>walk(body,x=>x.id===id)||null,
    createElement:t=>new Element(t),
    querySelector:s=>s==='dialog[open]'?walk(body,x=>x.tagName==='dialog'&&x.open)||null:null
  });
  const observers=[];
  class Observer{constructor(cb){this.cb=cb;observers.push(this)}observe(){}}
  vm.runInNewContext(source,{document:doc,window:{innerHeight:900},MutationObserver:Observer,
    localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)}});
  const update=()=>observers.forEach(o=>o.cb());
  const imported=(documentType='cover_letter')=>{
    editor.hidden=false;type.value=documentType;
    doc.emit('bewerbius:template-imported',{detail:{documentType}});
    update();
  };
  return {doc,editor,type,workspace,store,anchors,update,imported,
    get:id=>doc.getElementById(id),
    find:text=>walk(body,x=>x.textContent===text)};
}
test('first successful cover-letter import waits until editor is no longer inert',()=>{
  const p=makePage();
  assert.equal(p.get('editorGuideBubble'),null);
  p.editor.inert=true;p.imported();
  assert.equal(p.get('editorGuideBubble'),null);
  p.editor.inert=false;p.update();
  assert.equal(p.get('editorGuideTitle').textContent,'Pflichtbausteine zuordnen');
  assert.equal(p.anchors['#quickFields'].classList.contains('editor-guide-highlight'),true);
  p.find('Weiter').click();
  assert.equal(p.get('editorGuideTitle').textContent,'Was soll die KI verändern?');
  assert.equal(p.anchors['#quickFields'].classList.contains('editor-guide-highlight'),false);
  assert.equal(p.anchors['#quickModes'].classList.contains('editor-guide-highlight'),true);
  p.find('Zurück').click();
  assert.equal(p.get('editorGuideTitle').textContent,'Pflichtbausteine zuordnen');
});
test('skip survives reload, help remains available and can restart tutorial',()=>{
  const store=new Map();let p=makePage(store);
  p.imported();p.find('Überspringen').click();
  assert.equal(p.get('editorGuideBubble'),null);
  assert.equal(p.anchors['#quickFields'].classList.contains('editor-guide-highlight'),false);
  p=makePage(store);p.imported();
  assert.equal(p.get('editorGuideBubble'),null);
  p.get('editorGuideHelp').click();
  assert.equal(p.get('editorGuideDialog').open,true);
  for(const label of ['Unternehmen','Anschrift','Unternehmen + Anschrift','Stellenbezeichnung','Anrede','Datum','Grußformel','Name','E-Mail','Telefon','Adresse','Original sperren','KI anpassen','KI neu schreiben','Manuell'])assert.ok(p.find(label),label);
  p.find('Editor-Tutorial starten').click();
  assert.equal(p.get('editorGuideDialog').open,false);
  assert.equal(p.get('editorGuideTitle').textContent,'Pflichtbausteine zuordnen');
  for(let i=0;i<3;i++)p.find('Weiter').click();
  assert.equal(p.get('editorGuideTitle').textContent,'Vorlage speichern und testen');
  p.find('Fertig').click();
  assert.equal(p.get('editorGuideBubble'),null);
});
test('resume import does not consume first cover-letter tour',()=>{
  const p=makePage();p.imported('resume');
  assert.equal(p.get('editorGuideBubble'),null);assert.equal(p.store.size,0);
  p.get('editorGuideHelp').click();
  assert.equal(p.find('Editor-Tutorial starten').disabled,true);
  p.find('Schließen').click();p.imported();
  assert.ok(p.get('editorGuideBubble'));
});
test('navigation removes unfinished guide without marking complete',()=>{
  const p=makePage();p.imported();
  p.get('navProfile').click();
  assert.equal(p.get('editorGuideBubble'),null);assert.equal(p.store.size,0);
  p.imported();assert.ok(p.get('editorGuideBubble'));
});
test('Escape respects existing quick-tool handler and can dismiss guide',()=>{
  const p=makePage();p.imported();
  p.doc.emit('keydown',{key:'Escape',defaultPrevented:true,preventDefault(){}});
  assert.ok(p.get('editorGuideBubble'));
  p.doc.emit('keydown',{key:'Escape',defaultPrevented:false,preventDefault(){}});
  assert.equal(p.get('editorGuideBubble'),null);
  assert.equal(p.store.size,1);
});
