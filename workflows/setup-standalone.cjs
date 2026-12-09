// Bootstrap ONLY the dedicated Bewerbius n8n instance, after owner setup.
// Input: JSON on stdin. Never put secrets in command arguments or repository files.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const ids = {
  workflow: 'BewerbiusFlow001',
  header: 'BewerbiusHead001',
  bearer: 'BewerbiusOpen001',
};
const header = { id: ids.header, name: 'Bewerbius Webhook Auth' };
const bearer = { id: ids.bearer, name: 'Bewerbius OpenAI' };
let stage = 'input';

function cli(...args) {
  // Do not echo CLI output: failed credential imports might include secret data.
  execFileSync('n8n', args, { stdio: ['ignore', 'pipe', 'pipe'], timeout: 180000 });
}

async function main() {
  const input = JSON.parse(fs.readFileSync(0, 'utf8').replace(/^\uFEFF/, ''));
  const apiKey = input.apiKey;
  const token = input.webhookToken;
  if (typeof apiKey !== 'string' || !/^sk-[!-~]+$/.test(apiKey) ||
      typeof token !== 'string' || !/^[a-f0-9]{64}$/.test(token)) {
    throw new Error('Invalid input');
  }

  stage = 'OpenAI model access';
  // This checks authentication and model visibility, not billing or web search.
  const response = await fetch('https://api.openai.com/v1/models/gpt-4.1-mini', {
    headers: { Authorization: 'Bearer ' + apiKey },
    signal: AbortSignal.timeout(20000),
    redirect: 'error',
  });
  if (!response.ok) {
    console.error('OpenAI model check HTTP ' + response.status);
    throw new Error('OpenAI model check failed');
  }
  console.log('OpenAI model access: OK');

  stage = 'workflow validation';
  const w = JSON.parse(fs.readFileSync(path.join(__dirname, 'bewerbius-v1.json'), 'utf8'));
  w.id = ids.workflow;
  w.active = false;
  w.pinData = {};
  let webhooks = 0, requests = 0;
  for (const n of w.nodes) {
    if (n.type === 'n8n-nodes-base.webhook') {
      if (n.parameters.path !== 'bewerbius-v1' || n.parameters.authentication !== 'headerAuth')
        throw new Error('Unexpected webhook');
      n.credentials = { httpHeaderAuth: header };
      webhooks++;
    }
    if (n.type === 'n8n-nodes-base.httpRequest') {
      if (n.parameters.authentication !== 'genericCredentialType' ||
          n.parameters.genericAuthType !== 'httpBearerAuth' ||
          n.parameters.url !== 'https://api.openai.com/v1/responses')
        throw new Error('Unexpected HTTP request');
      n.credentials = { httpBearerAuth: bearer };
      requests++;
    }
  }
  if (webhooks !== 1 || requests !== 4) throw new Error('Unexpected node count');

  // Use container shared memory, not a bind mount or persistent volume.
  // The decrypted credential file is transient and mode 0600.
  stage = 'temporary import files';
  const dir = fs.mkdtempSync('/dev/shm/bewerbius-');
  try {
    fs.chmodSync(dir, 0o700);
    const credentialsPath = path.join(dir, 'credentials.json');
    const workflowPath = path.join(dir, 'workflow.json');
    fs.writeFileSync(credentialsPath, JSON.stringify([
      { ...header, type: 'httpHeaderAuth', data: { name: 'X-Bewerbius-Token', value: token } },
      { ...bearer, type: 'httpBearerAuth', data: { token: apiKey } },
    ]), { mode: 0o600 });
    fs.writeFileSync(workflowPath, JSON.stringify([w]), { mode: 0o600 });

    stage = 'credential import';
    cli('import:credentials', '--input=' + credentialsPath);
    fs.unlinkSync(credentialsPath);
    console.log('Credential import: OK');

    stage = 'workflow import';
    cli('import:workflow', '--input=' + workflowPath);
    console.log('Workflow import: OK');

    stage = 'workflow publication';
    cli('publish:workflow', '--id=' + ids.workflow);
    console.log('Workflow publication: OK');
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}
main().catch(() => {
  console.error('Bewerbius setup failed at: ' + stage + '. No credentials printed.');
  process.exitCode = 1;
});
