import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { changeResource, resources } from '../credentials.mjs'

function sandbox(t) {
  const home = fs.mkdtempSync(join(tmpdir(), 'bear-credentials-'))
  t.after(() => fs.rmSync(home, { recursive: true, force: true }))
  const dir = join(home, '.bear-research')
  const path = join(dir, 'retrieval-keys.json')
  const call = (request, env = {}) => changeResource(request, env, home)
  return { call, dir, path, home }
}
const status = { op: 'status' }
const save = { op: 'save', key: 'EXA_API_KEY', value: 'PrivateFixture', revision: 'new' }

test('only accept one known value and never return its contents', t => {
  const { call, dir, path } = sandbox(t)
  assert.equal(call(status).revision, 'new')
  assert.equal(fs.existsSync(dir), false)
  for (const bad of [{ ...save, op:'read' }, { ...save, key:'DEEPSEEK_API_KEY' },
    { ...save, path }, { ...save, key:'CROSSREF_MAILTO' }, { ...save, value:'a\nb' },
    { ...save, value:'a,b' }, { ...save, value:' ' }, { ...save, value:'x'.repeat(1025) }]) {
    assert.deepEqual(call(bad), { error:'invalid' })
  }
  assert.equal(fs.existsSync(dir), false)
  let info = call(save)
  assert.deepEqual(info.configured, ['EXA_API_KEY'])
  assert.equal(JSON.stringify(info).includes(save.value), false)
  assert.equal(JSON.stringify(call(status)).includes(save.value), false)
  if (process.getuid) assert.equal(fs.statSync(path).mode & 0o777, 0o600)
  assert.equal(resources.length, 7)
  assert.deepEqual(call(status,{BEAR_EXA_API_KEYS:save.value}).environment,['EXA_API_KEY'])
  const removed = call({ op:'remove', key:save.key, revision:info.revision })
  assert.deepEqual(removed.configured, [])
  assert.equal(fs.readFileSync(path,'utf8').includes(save.value), false)
})

test('concurrent or stale edits preserve other values and original dotenv', t => {
  const { call, dir, path } = sandbox(t)
  fs.mkdirSync(dir, { mode:0o700 })
  const legacy = join(dir, '.env')
  fs.writeFileSync(legacy, '# old\nEXA_API_KEY=legacy\n')
  const first = call(save)
  assert.deepEqual(call({ ...save, key:'S2_API_KEY' }), { error:'conflict' })
  const second = call({ ...save, key:'S2_API_KEY', revision:first.revision })
  assert.equal(second.configured.length, 2)
  const before = fs.readFileSync(path)
  fs.writeFileSync(path + '.lock','busy')
  assert.deepEqual(call({ ...save, revision:second.revision }), { error:'unavailable' })
  assert.deepEqual(fs.readFileSync(path), before)
  assert.equal(fs.readFileSync(legacy,'utf8'), '# old\nEXA_API_KEY=legacy\n')
})

test('refuse broken or unsafe private files without replacing them', t => {
  const { call, dir, path, home } = sandbox(t)
  fs.mkdirSync(dir, { mode:0o700 })
  for (const data of ['{','x'.repeat(16385),JSON.stringify({ keys:{}, version:2, revision:'new' })]) {
    fs.writeFileSync(path, data, { mode:0o600 })
    assert.deepEqual(call(status), { error:'unavailable' })
    assert.deepEqual(call(save), { error:'unavailable' })
    assert.equal(fs.readFileSync(path, 'utf8'), data)
  }
  fs.unlinkSync(path)
  const other = join(home, 'other')
  assert.deepEqual(call(save, {BEAR_STATE_DIR:'relative'}), {error:'unavailable'})
  assert.equal(call(save, {BEAR_STATE_DIR:other}).custom, true)
  assert.equal(fs.existsSync(path), false)
  if (process.getuid) {
    const otherPath = join(other, 'retrieval-keys.json')
    fs.symlinkSync(otherPath, path)
    assert.deepEqual(call(status), { error:'unavailable' })
    assert.deepEqual(call(save), { error:'unavailable' })
    assert.equal(fs.lstatSync(path).isSymbolicLink(),true)
    fs.unlinkSync(path)
    fs.linkSync(otherPath, path)
    assert.deepEqual(call(status), {error:'unavailable'})
    fs.unlinkSync(path)
    fs.chmodSync(otherPath, 0o644)
    assert.deepEqual(call(status,{BEAR_STATE_DIR:other}), {error:'unavailable'})
    fs.chmodSync(dir,0o777)
    assert.deepEqual(call(save), {error:'unavailable'})
  }
})

test('read and revoke a local decision without exposing keys or accepting grants from chat', t => {
  const {dir,call}=sandbox(t)
  call(save)
  const file=join(dir,'paid-consent.json')
  assert.equal(call(status).paid.state,'ask')
  assert.deepEqual(call({op:'approve'}),{error:'invalid'})
  fs.writeFileSync(file,'{}',{mode:0o600})
  assert.equal(call(status).paid.state,'unavailable')
  const id='a'.repeat(32)
  fs.writeFileSync(file,JSON.stringify({version:1,scope:'bear-paper-evolve:exa+parallel',id}))
  assert.deepEqual(call(status).paid,{state:'enabled',id})
  assert.deepEqual(call({op:'revoke',id:'b'.repeat(32)}),{error:'conflict'})
  assert.equal(call({op:'revoke',id}).paid.state,'ask')
  assert.deepEqual(call(status).configured,['EXA_API_KEY'])
})
