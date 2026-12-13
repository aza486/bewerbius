'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {setupOwner} = require('../workflows/setup-owner.cjs');

const wait = async () => {};
const response = (body, status = 200) => ({ok: status >= 200 && status < 300, status, json: async () => body});
const settings = value => response({data:{userManagement:{showSetupOnFirstLoad:value}}});
async function sandbox(t) {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'bewerbius-owner-test-'));
  t.after(() => fs.rm(directory, {recursive:true, force:true}));
  return {directory, wait, attempts:2};
}
test('already configured owner is never changed', async t => {
  const options = await sandbox(t);
  const calls = [];
  const result = await setupOwner({...options, request:async (url, opts) => {
    calls.push([url,opts.method]); return settings(false);
  }});
  assert.equal(result,'existing');
  assert.equal(calls.length,1);
  assert.deepEqual(await fs.readdir(options.directory),[]);
});
test('fresh owner is created and protected recovery data is written', async t => {
  const options = await sandbox(t);
  let setup = false, owner;
  const result = await setupOwner({...options,request:async (url, opts) => {
    if (url.endsWith('/rest/settings')) return settings(!setup);
    assert.equal(url,'http://127.0.0.1:5678/rest/owner/setup');
    assert.equal(opts.method,'POST');
    owner = JSON.parse(opts.body);
    assert.match(owner.password,/^Aa9![a-f0-9]{48}$/);
    setup=true; return response({});
  }});
  assert.equal(result,'created');
  const file=path.join(options.directory,'bewerbius-owner.json');
  assert.deepEqual(JSON.parse(await fs.readFile(file,'utf8')),owner);
  if (process.platform !== 'win32') assert.equal((await fs.stat(file)).mode & 0o777,0o600);
});
test('unknown settings schema fails without writing credentials', async t => {
  const options = await sandbox(t);
  await assert.rejects(setupOwner({...options,request:async () => response({data:{}})}),/settings not verified/);
  assert.deepEqual(await fs.readdir(options.directory),[]);
});
test('failed POST is not retried; later setup reuses recovery credentials', async t => {
  const options = await sandbox(t);
  let posts = 0, first;
  await assert.rejects(setupOwner({...options,request:async (url,opts) => {
    if (url.endsWith('/rest/settings')) return settings(true);
    posts++; first=JSON.parse(opts.body); return response({},503);
  }}),/HTTP 503/);
  assert.equal(posts,1);
  let created=false;
  assert.equal(await setupOwner({...options,request:async (url,opts) => {
    if (url.endsWith('/rest/settings')) return settings(!created);
    assert.deepEqual(JSON.parse(opts.body),first);
    created=true; return response({});
  }}),'created');
});
test('unsafe recovery file is rejected instead of overwritten', async t => {
  const options = await sandbox(t);
  const file=path.join(options.directory,'bewerbius-owner.json');
  await fs.writeFile(file,'invalid',{mode:0o600});
  await assert.rejects(setupOwner({...options,request:async () => settings(true)}));
  assert.equal(await fs.readFile(file,'utf8'),'invalid');
});
