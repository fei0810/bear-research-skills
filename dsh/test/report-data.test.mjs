import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { createReportReader } from '../report-data.mjs'
import { registerReportCenter } from '../report-center.mjs'
import { executors } from '../package-contract.mjs'

const signal = new AbortController().signal
const id = '20261218T002247Z-1234abcd'
const root = '.releases/' + id + '/'
const sha = text => createHash('sha256').update(text)

function release(prefix = '', topic = 'Trees', date = '2026-12-18T00:22:47Z') {
  const data = {}, files = {}
  for (const file of ['report.html', 'report.md', 'references.bib']) {
    const text = '测试 ' + topic + file
    data[prefix + file] = data[prefix + root + file] = text
    files[file] = { sha256: sha(text).digest('hex'), bytes: Buffer.byteLength(text) }
  }
  data[prefix + '.current_release.json'] = JSON.stringify({
    record_type: 'bear_current_release', release_id: id, manifest_relpath: root + 'manifest.json', files
  })
  data[prefix + root + 'manifest.json'] = JSON.stringify({
    record_type: 'bear_release_manifest', release_id: id, mode: 'final', skill: 'bear-support', topic, created_at: date, files
  })
  return data
}

function mock(data, options = {}) {
  const reads = []
  const files = {
    async search(sid, params) {
      assert.equal(sid, 'sample')
      assert(params.includeHidden && !params.respectGitignore)
      if (options.denied) return { ok: false }
      const matches = Object.keys(data).filter(p => p.includes(params.query) && p !== options.link)
        .map(path => ({ path, type: 'file' }))
      return { ok: true, value: { matches, truncated: false, incomplete: !!options.partial } }
    },
    async readBytes(sid, path) {
      assert.equal(sid, 'sample')
      reads.push(path)
      if (!Object.hasOwn(data, path)) return { ok: false }
      return { ok: true, value: { data: new TextEncoder().encode(data[path]), eof: true } }
    }
  }
  return { reader: createReportReader(files, 'sample', executors), reads }
}

test('root and nested releases, date order, no duplicate snapshots, select a file', async () => {
  const data = { ...release('实验 A/一期/'), ...release('', 'Earlier', '2026-12-01T12:00:00Z'),
    ...release('.releases/ignore/'), ...release('.raw/ignore/'), 'other/report.html': 'unrelated' }
  const { reader } = mock(data, { partial: true })
  const result = await reader.scan(signal)
  assert.deepEqual(result.rows.map(r => r.dir), ['实验 A/一期', ''])
  assert(result.partial)
  assert.deepEqual(result.problems, [])
  assert.equal(await reader.open(result.rows[1], 'report.md', signal), data['report.md'])
  await assert.rejects(reader.open(result.rows[0], '../secret', signal))
})

test('untrusted manifest paths, links, drafts, missing and changed files are excluded', async () => {
  const data = { ...release('escape/'), ...release('snapshot/'), ...release('draft/'), ...release('missing/'),
    ...release('link/'), ...release('wrong/'), ...release('top/'), ...release('../invalid/'), ...release('good/') }
  data['escape/.current_release.json'] = data['escape/.current_release.json'].replace(root, '../')
  data['snapshot/' + root + 'report.md'] += 'modified'
  data['draft/' + root + 'manifest.json'] = data['draft/' + root + 'manifest.json'].replace('final', 'draft')
  delete data['missing/references.bib']
  data['wrong/' + root + 'manifest.json'] = data['wrong/' + root + 'manifest.json'].replace(id, 'wrong')
  data['top/report.html'] = data['top/report.html'].replace('测试', '伪造')
  const { reader, reads } = mock(data, { link: 'link/' + root + 'manifest.json' })
  const result = await reader.scan(signal)
  assert.deepEqual(result.rows.map(r => r.dir), ['good'])
  assert.equal(result.problems.length, 7)
  assert.equal(result.problems.find(x => x.dir === 'draft').reason, 'draft')
  assert(!reads.some(path => path.includes('..') || path === 'link/' + root + 'manifest.json'))
  data['good/report.html'] += 'changed after scan'
  await assert.rejects(reader.open(result.rows[0], 'resume', signal))
  await assert.rejects(reader.open(result.rows[0], 'report.html', signal))
})

test('raw evidence stays scoped, includes empty searches and version tracking, tolerates missing records', async () => {
  const raw = type => JSON.stringify({ record_type: type, items: [] })
  const data = { ...release('a/'), 'a/.raw/empty.json': raw('bear_search_result'),
    'a/.raw/version.json': raw('bear_evolve_result'), 'a/.raw/ignored.json': raw('other'),
    'a/.raw/report_spec.json': '{}', 'a/.raw/bad.json': '{', 'a/.raw/dir/x.json': raw('bear_search_result'),
    'aa/.raw/q.json': raw('bear_search_result'), 'a/.raw/linked.json': raw('bear_search_result') }
  const { reader, reads } = mock(data, { link: 'a/.raw/linked.json' })
  const [row] = (await reader.scan(signal)).rows
  const evidence = await reader.evidence(row, signal)
  assert.deepEqual(evidence.results.map(r => r.file), ['empty.json', 'version.json'])
  assert(evidence.partial)
  assert(!reads.some(p => /report_spec|linked|dir\/x|^aa\//.test(p)))
  const none = await mock(release('a/')).reader.evidence(row, signal)
  assert.deepEqual(none, { results: [], partial: false })
})

test('aborting a workspace scan is distinct from permissions and no results', async () => {
  await assert.rejects(mock({}).reader.scan(AbortSignal.abort()), { name: 'AbortError' })
  await assert.rejects(mock({}, { denied: true }).reader.scan(signal), /unavailable/)
  assert.deepEqual((await mock({}).reader.scan(signal)).rows, [])
})

test('preview pins both the previous and the bundled renderer, with no wildcard scripts', () => {
  const code = readFileSync(new URL('../../shared/scripts/bear_render.py', import.meta.url), 'utf8')
  const script = code.match(/INTERACTIVE_JS = r"""([\s\S]*?)"""/)[1]
  const policy = registerReportCenter.toString().split("script-src ")[1].split("; base-uri")[0]
  assert.deepEqual(policy.match(/'sha256-[A-Za-z0-9+/=]{44}'/g), [
    "'sha256-Q+DDPNPqxxT2Z68FLQTG8EUM5J8H+Vg0HStbOq0bRi8='", "'sha256-2scAEapGzQk9+Fs542K8fGQMMQpRu+rljElT6w0+PXI='", "'sha256-" + sha(script).digest('base64') + "'"
  ])
  assert(!/unsafe-inline|unsafe-eval|https?:|\*/.test(policy))
})

test('workspace locations stay inside the selected session and never retry permission failures', async () => {
  const data = release('报告/')
  const requests = []
  const files = {
    async search(sid, location, req, abort) {
      requests.push(location)
      if (!abort) return { ok:false, error:{ code:'gateway/input-invalid', message:'wire field "location" failed' } }
      assert.equal(sid, 'sample')
      assert.equal(abort, signal)
      assert.deepEqual(location, { path:'/work', hostId:'selected' })
      return {ok:true,value:{matches:Object.keys(data).filter(p=>p.includes(req.query)).map(path=>({type:'file',path}))}}
    },
    async readBytes(sid, location) {
      assert.equal(sid, 'sample')
      assert.equal(location.hostId, 'selected')
      assert(location.path.startsWith('/work/报告/'))
      const path = location.path.slice(6)
      assert(Object.hasOwn(data, path))
      return {ok:true, value:{eof:true,data:new Blob([data[path]])}}
    }
  }
  const reader = createReportReader(files, 'sample', executors, undefined, {path:'/work', hostId:'selected'})
  const { rows } = await reader.scan(signal)
  assert.equal(rows.length, 1)
  assert.equal(await reader.open(rows[0],'report.md', signal), data['报告/report.md'])
  assert.equal(requests.filter(r=>!r.path).length, 1)
  let denied = 0
  const blocked = createReportReader({search: async () => {
    denied++
    return {ok:false,error:{code:'gateway/permission-denied',message:'location denied'}}
  }}, 'sample', executors, undefined, {path:'/work'})
  await assert.rejects(blocked.scan(signal), /unavailable/)
  assert.equal(denied, 1)
})
