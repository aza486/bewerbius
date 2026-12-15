'use strict';
const assert=require('node:assert/strict');
const w=require('../workflows/bewerbius-resume-v1.json');
const nodes=new Map(w.nodes.map(n=>[n.name,n]));
const state=new Map();
function run(name,input){
 const out=new Function('$input','$',nodes.get(name).parameters.jsCode)({first:()=>({json:input})},key=>({first:()=>({json:state.get(key)})}));
 assert.equal(out.length,1);state.set(name,out[0].json);return out[0].json;
}
const p={version:1,action:'classify_resume',blocks:[{block_id:'p1-b001',page:1,text:'Max Muster'},{block_id:'p1-b002',page:1,text:'Planung'}]};
const prepare='Lebenslaufklassifizierung vorbereiten',validate='Lebenslaufklassifizierung validieren';
const result=run(prepare,{body:p});
assert.equal(result.apiBody.model,'gpt-6-luna');
assert.equal(result.apiBody.store,false);
assert.equal(result.apiBody.text.format.strict,true);
assert.equal(w.active,false);
for(const n of w.nodes){assert(!n.credentials);if(n.parameters.jsCode)new Function('$input','$',n.parameters.jsCode)}
for(const [k,v] of Object.entries(w.connections)){assert(nodes.has(k));for(const arr of v.main)for(const edge of arr)assert(nodes.has(edge.node))}
function reply(blocks){return {status:'completed',output:[{type:'message',content:[{type:'output_text',text:JSON.stringify({blocks})}]}]}}
const good=[{block_id:'p1-b001',category:'personal',recommend_adapt:false},{block_id:'p1-b002',category:'experience',recommend_adapt:true}];
assert.deepEqual(run(validate,reply(good)).blocks,good);
for(const bad of [[],[good[0],good[0]],[good[0],{...good[1],category:'invalid'}],[good[0],{...good[1],text:'unexpected'}]])assert.throws(()=>run(validate,reply(bad)));
assert.throws(()=>run(prepare,{body:{...p,blocks:[p.blocks[0],p.blocks[0]]}}));
console.log('Resume workflow classification tests passed.');

const optimization={version:1,action:'optimize_resume',job:'Wir suchen eine Person für technische Planung, Dokumentation und Projektkoordination im Team.',notes:'',blocks:[{block_id:'p1-b002',category:'experience',text:'- Planung',max_characters:20,matched_skills:[],instruction:''}]};
const opt=run(prepare,{body:optimization});
assert.equal(opt.apiBody.model,'gpt-6-luna');
assert.equal(opt.apiBody.text.format.name,'resume_optimization');
const optGood=[{block_id:'p1-b002',text:'- Planung',short_text:'- Planung',reason:'Relevant'}];
assert.equal(run(validate,reply(optGood)).action,'optimize_resume');
assert.throws(()=>run(validate,reply([])));
assert.throws(()=>run(prepare,{body:{...optimization,blocks:[{...optimization.blocks[0],category:'employer'}]}}));
console.log('Resume optimization workflow tests passed.');

run(prepare,{body:p});
assert.throws(()=>run(validate,reply([{...good[0],recommend_adapt:true},good[1]])));
const researched=run(prepare,{body:{...optimization,url:'https://example.invalid/job'}});
assert.equal(researched.apiBody.tools[0].type,'web_search');
assert.equal(opt.apiBody.tools,undefined);
assert.throws(()=>run(prepare,{body:{...optimization,url:'file:///etc/passwd'}}));
