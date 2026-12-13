// Only for the dedicated local standalone n8n instance, never an external n8n.
'use strict';
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

const base = 'http://127.0.0.1:5678';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function setupOwner({request = fetch, directory = path.join(os.homedir(), '.n8n'),
                           wait = sleep, attempts = 60} = {}) {
  async function settings() {
    const r = await request(base + '/rest/settings', {
      redirect: 'error', signal: AbortSignal.timeout(4000)
    });
    if (!r.ok) throw Error('settings unavailable');
    const body = await r.json();
    const flag = body?.data?.userManagement?.showSetupOnFirstLoad;
    // Do not guess whether an owner exists on an unknown API version.
    if (typeof flag !== 'boolean') throw Error('unknown settings response');
    return flag;
  }
  let needsSetup;
  for (let i = 0; i < attempts; i++) {
    try { needsSetup = await settings(); break; }
    catch { if (i + 1 < attempts) await wait(1000); }
  }
  if (needsSetup === undefined) throw Error('n8n settings not verified');
  if (!needsSetup) return 'existing';

  const file = path.join(directory, 'bewerbius-owner.json');
  const generated = {
    email: 'owner@bewerbius.invalid', firstName: 'Bewerbius', lastName: 'Local',
    password: 'Aa9!' + crypto.randomBytes(24).toString('hex')
  };
  // Persist recovery credentials BEFORE creating the account. Never overwrite.
  // This is a private file in the existing n8n Docker volume, not in Git.
  let owner = generated;
  try {
    await fs.writeFile(file, JSON.stringify(owner) + '\n', {mode: 0o600, flag: 'wx'});
  } catch (e) {
    if (e.code !== 'EEXIST') throw e;
    const stat = await fs.lstat(file);
    if (!stat.isFile() || (stat.mode & 0o077)) throw Error('unsafe recovery file');
    owner = JSON.parse(await fs.readFile(file, 'utf8'));
    if (owner.email !== generated.email || owner.firstName !== generated.firstName ||
        owner.lastName !== generated.lastName || !/^Aa9![a-f0-9]{48}$/.test(owner.password))
      throw Error('invalid recovery file');
  }

  const r = await request(base + '/rest/owner/setup', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(owner), redirect: 'error', signal: AbortSignal.timeout(20000)
  });
  // No automatic POST retry; inspect state on the next launch.
  if (!r.ok) throw Error('owner setup HTTP ' + r.status);
  for (let i = 0; i < 10; i++) {
    if (!(await settings())) return 'created';
    await wait(500);
  }
  throw Error('owner setup not confirmed');
}

module.exports = {setupOwner};
if (require.main === module) {
  setupOwner().then(result => {
    console.log(result === 'existing' ? 'n8n owner: already configured (unchanged).' : 'n8n owner: created.');
  }).catch(() => {
    // No HTTP body, recovery data or credentials in logs.
    console.error('n8n owner setup failed. Existing accounts are not reset. Check local n8n and version.');
    process.exitCode = 1;
  });
}
