// Development preview of the real FastAPI app, without Docker or external n8n.
// No dependency installs, no .env loading, no access to production data.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {spawn, spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const python = process.platform === 'win32'
  ? path.join(root,'.venv','Scripts','python.exe')
  : path.join(root,'.venv','bin','python');
if (!fs.existsSync(python)) {
  console.error('Create .venv and install requirements.txt first.');
  console.error(process.platform === 'win32'
    ? 'py -3.13 -m venv .venv; .\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt'
    : 'python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt');
  process.exit(1);
}
const env = {...process.env,
  TEMPLATE_DIR:path.join(root,'data','editor-preview','templates'),
  BEWERBIUS_N8N_URL:'',
  BEWERBIUS_RESUME_N8N_URL:'',
  BEWERBIUS_WEBHOOK_TOKEN:'',
  PYTHONDONTWRITEBYTECODE:'1'
};
const check = spawnSync(python,['-c','import pymupdf, fastapi, pydantic, uvicorn, fontTools; from server import app'],{
  cwd:root,env,stdio:'inherit'
});
if(check.error || check.status!==0){
  console.error('Python dependencies unavailable. Install requirements.txt in .venv.');
  process.exit(1);
}
const poppler = spawnSync('pdftotext',['-v'],{stdio:'ignore',timeout:5000});
if(poppler.error || poppler.status!==0){
  console.warn('Poppler/pdftotext not found. UI preview is available; PDF operations requiring the second text extractor will fail.');
}
console.log('Bewerbius preview: http://127.0.0.1:18100');
console.log('Local preview data: data/editor-preview. n8n generation is disabled.');
console.log('Refresh the browser after editing frontend assets.');
const child=spawn(python,['-m','uvicorn','server:app','--host','127.0.0.1','--port','18100'],{
  cwd:root,env,stdio:'inherit'
});
child.once('error',()=>{console.error('Preview server could not start.');process.exitCode=1});
child.once('exit',(code,signal)=>{process.exitCode=code??(signal==='SIGINT'?0:1)});
for(const signal of ['SIGINT','SIGTERM']){
  process.once(signal,()=>{if(child.exitCode===null&&!child.killed)child.kill(signal)});
}
