// Settings use an authenticated DSH Remote, never a tool or a chat message.
// The browser may submit one change, but can never request a saved secret.
import fs from 'node:fs'
import { homedir } from 'node:os'
import { isAbsolute, join } from 'node:path'
import { randomUUID } from 'node:crypto'

export const resources = [
  ['BOHR_ACCESS_KEY', '玻尔 AccessKey', 'Bohrium AccessKey', 'bohr'],
  ['NCBI_API_KEY', 'PubMed', 'PubMed', 'open'],
  ['OPENALEX_API_KEY', 'OpenAlex', 'OpenAlex', 'open'],
  ['S2_API_KEY', 'Semantic Scholar', 'Semantic Scholar', 'open'],
  ['CROSSREF_MAILTO', 'Crossref 联系邮箱', 'Crossref contact email', 'open'],
  ['EXA_API_KEY', 'Exa', 'Exa', 'paid'],
  ['PARALLEL_API_KEY', 'Parallel', 'Parallel', 'paid']
]

// Also bundled in the client. Validation errors never interpolate input.
export function resourceRequest(request) {
  if (!request || typeof request !== 'object' || Array.isArray(request)) throw Error('Invalid request')
  if (request.op === 'status' && Object.keys(request).length === 1) return request
  if (request.op === 'revoke' && Object.keys(request).length === 2 &&
      typeof request.id === 'string' && /^[0-9a-f]{32}$/.test(request.id)) return request
  const { op, key, value, revision } = request
  if (!['save', 'remove'].includes(op) || !resources.some(item => item[0] === key)
      || typeof revision !== 'string' || !/^(?:new|[a-f0-9-]{36})$/.test(revision)
      || Object.keys(request).length !== (op === 'save' ? 4 : 3)) throw Error('Invalid change')
  if (op === 'save' && (typeof value !== 'string' || !/^[!-~]{1,1024}$/.test(value) || value.includes(',')
      || (key === 'CROSSREF_MAILTO' && (!/^[^@]+@[^@]+\.[^@]+$/.test(value) || /(?:example\.com|localhost)$/i.test(value)))))
    throw Error('Invalid value')
  return request
}

export function credentialRemote() {
  const name = 'bearRetrieval'
  const codec = { mode: 'strict', typeSymbol: '@insightpaper/dsh-bear-research#CredentialRequest', create: () => ({ parse: resourceRequest }) }
  return { package: '@insightpaper/dsh-bear-research', descriptors: [{
    id: '@insightpaper/dsh-bear-research#bearRetrieval/change', namespace: name, service: name, method: 'change',
    invocation: { kind: 'direct' }, parameters: [{ name: 'request', wire: 'request', source: 'json', codec }],
    result: { mode: 'src-json' }
  }] }
}

function owned(stat, file) {
  if (file ? !stat.isFile() || stat.nlink !== 1 : !stat.isDirectory()) throw Error('Unsafe path')
  if (typeof process.getuid === 'function' &&
      (stat.uid !== process.getuid() || (stat.mode & (file ? 0o077 : 0o022)))) throw Error('Unsafe permissions')
}

function readPrivate(path) {
  let info
  try { info = fs.lstatSync(path) } catch (err) {
    if (err.code === 'ENOENT') return undefined
    throw err
  }
  owned(info, true)
  if (info.size > 16384) throw Error('Too large')
  const fd = fs.openSync(path, fs.constants.O_RDONLY | (fs.constants.O_NOFOLLOW || 0) | (fs.constants.O_NONBLOCK || 0))
  try {
    const opened = fs.fstatSync(fd)
    owned(opened, true)
    if (opened.size > 16384 || opened.ino !== info.ino || opened.dev !== info.dev) throw Error('File changed')
    return JSON.parse(fs.readFileSync(fd, 'utf8'))
  } finally { fs.closeSync(fd) }
}

function readKeys(path) {
  const data = readPrivate(path)
  if (data === undefined) return { revision:'new', keys:{} }
  if (data?.version !== 1 || typeof data.revision !== 'string' || !/^[a-f0-9-]{36}$/.test(data.revision)
      || !data.keys || typeof data.keys !== 'object' || Array.isArray(data.keys)
      || Object.keys(data).length !== 3) throw Error('Unknown format')
  for (const [key, value] of Object.entries(data.keys))
    resourceRequest({ op: 'save', key, value, revision: data.revision })
  return data
}

export function changeResource(request, env = process.env, home = homedir()) {
  try { resourceRequest(request) } catch { return { error: 'invalid' } }
  const alternatives = {
    EXA_API_KEY:['BEAR_EXA_API_KEYS'], PARALLEL_API_KEY:['BEAR_PARALLEL_API_KEYS','PARALLEL_API_KEYS'],
    S2_API_KEY:['SEMANTIC_SCHOLAR_API_KEY'], CROSSREF_MAILTO:['NCBI_EMAIL','USER_EMAIL']
  }
  const override = env.BEAR_STATE_DIR?.trim()
  const dir = override || join(home, '.bear-research')
  if (!isAbsolute(dir)) return { error: 'unavailable' }
  const path = join(dir, 'retrieval-keys.json')
  const consent = join(dir, 'paid-consent.json')
  function approval() {
    try {
      const record = readPrivate(consent)
      if (record === undefined) return { state:'ask' }
      if (record?.version !== 1 || record.scope !== 'bear-paper-evolve:exa+parallel'
          || typeof record.id !== 'string' || !/^[a-f0-9]{32}$/.test(record.id)
          || Object.keys(record).length !== 3) return { state:'unavailable' }
      return { state:'enabled', id:record.id }
    } catch { return { state:'unavailable' } }
  }
  function status(data) {
    return { paid:approval(), revision: data.revision, configured: Object.keys(data.keys), custom: Boolean(override),
      environment: resources.map(r => r[0]).filter(key => [key, ...(alternatives[key] || [])].some(k => env[k]?.trim())) }
  }
  try {
    if (request.op === 'save') fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
    try { owned(fs.lstatSync(dir), false) } catch (err) {
      if (err.code === 'ENOENT' && request.op === 'status') return status({ revision: 'new', keys: {} })
      throw err
    }
    if (request.op === 'status') return status(readKeys(path))
    if (request.op === 'revoke') {
      if (approval().id !== request.id) return { error:'conflict' }
      fs.unlinkSync(consent)
      return status(readKeys(path))
    }
    // Serialize writers from different DSH profiles, reject stale edits, and
    // never truncate an existing file on error. No secret is passed in argv.
    const lock = path + '.lock'
    const fd = fs.openSync(lock, 'wx', 0o600)
    const tmp = path + '.' + randomUUID()
    try {
      const current = readKeys(path)
      if (current.revision !== request.revision) return { error: 'conflict' }
      if (request.op === 'remove') delete current.keys[request.key]
      else current.keys[request.key] = request.value
      const data = { version: 1, revision: randomUUID(), keys: current.keys }
      fs.writeFileSync(tmp, JSON.stringify(data) + '\n', { flag: 'wx', mode: 0o600, flush: true })
      fs.renameSync(tmp, path)
      return status(data)
    } finally {
      fs.closeSync(fd)
      fs.rmSync(lock, { force: true })
      fs.rmSync(tmp, { force: true })
    }
  } catch { return { error: 'unavailable' } }
}

export function registerCredentials(ctx) {
  const { package: pkg, descriptors } = credentialRemote()
  const service = { change: request => changeResource(request) }
  service.typertRemote = { service, serviceKey: 'bearRetrieval', namespace: 'bearRetrieval' }
  ctx.provide('bearRetrieval', service)
  ctx.typert.register({ package: pkg, face: 'host', schemas: [],
    model: { services: [], events: [], objects: [] }, invocations: descriptors })
}
