'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'../web/onboarding.js'),'utf8');

// Minimal DOM double for behavior tests. Native dialog layout and keyboard
// focus still need a real browser smoke test.
class Element {
  constructor(tag,text='') {
    this.tagName=tag; this.textContent=text; this.children=[];
    this.handlers={}; this.attributes={}; this.open=false;
  }
  append(...els){this.children.push(...els)}
  replaceChildren(...els){this.children=els}
  addEventListener(name,fn){this.handlers[name]=fn}
  setAttribute(n,v){this.attributes[n]=v}
  focus(){}
  showModal(){this.open=true}
  close(){this.open=false;this.handlers.close?.()}
  click(){if(!this.disabled)return this.handlers.click?.()}
}
function makePage(store) {
  const host=new Element('header'), body=new Element('body');
  const version=new Element('span','Phase 04 / v0.4.8');
  const walk=(el,fn)=>fn(el)?el:el.children.map(c=>walk(c,fn)).find(Boolean);
  const document={
    readyState:'complete',body,
    querySelector:s=>s==='.release-brand'?host:s==='.version'?version:null,
    getElementById:id=>walk(body,x=>x.id===id)||walk(host,x=>x.id===id),
    createElement:t=>new Element(t),createTextNode:t=>new Element('#text',t)
  };
  vm.runInNewContext(source,{
    document,
    localStorage:{getItem:k=>store.get(k),setItem:(k,v)=>store.set(k,v)},
    fetch:async url=>({ok:true,json:async()=>url==='/health'?{version:'0.4.8',phase:4}:{configured:true}})
  });
  const dialog=document.getElementById('bewerbiusOnboarding');
  return {
    dialog,open:document.getElementById('bewerbiusInfoOpen'),
    find:t=>walk(dialog,x=>x.textContent===t),
    title:()=>document.getElementById('bewerbiusOnboardingTitle').textContent
  };
}
test('first visit tutorial, navigation and persistent skip',()=>{
  const store=new Map();
  let p=makePage(store);
  assert.equal(p.dialog.open,true);
  assert.equal(p.title(),'Willkommen bei Bewerbius');
  p.find('Weiter').click();
  assert.equal(p.title(),'KI-Verbindung einrichten');
  p.find('Zurück').click();
  assert.equal(p.title(),'Willkommen bei Bewerbius');
  p.find('Überspringen').click();
  assert.equal(p.dialog.open,false);
  p=makePage(store);
  assert.equal(p.dialog.open,false);
});
test('information uses live version and offers tutorial replay',async()=>{
  const store=new Map();
  let p=makePage(store);
  p.find('Überspringen').click();
  p=makePage(store);
  await p.open.click();
  assert.equal(p.title(),'Über Bewerbius');
  assert.ok(p.find('Version: v0.4.8 · Phase 04'));
  assert.equal(p.find('Daniel Podjapolski · GitHub (aza486)').href,'https://github.com/aza486');
  p.find('Tutorial wiederholen').click();
  assert.equal(p.title(),'Willkommen bei Bewerbius');
  for(let i=0;i<4;i++)p.find('Weiter').click();
  p.find('Loslegen').click();
  assert.equal(p.dialog.open,false);
});
test('Escape skips tutorial without blocking next visit',()=>{
  const store=new Map();
  const p=makePage(store);
  p.dialog.handlers.cancel({preventDefault(){}});
  assert.equal(p.dialog.open,false);
  assert.equal(makePage(store).dialog.open,false);
});
