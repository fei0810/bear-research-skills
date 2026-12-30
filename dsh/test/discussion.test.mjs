import { apply, search } from '../index.mjs'
import { readEvent, shortContext, citations, evidenceContext } from '../reading.mjs'
import assert from 'node:assert/strict'
import test from 'node:test'

test('discussion is opt-in, per-agent, once per turn and blocks other host tools', async t => {
  let step, guard, tool
  const ctx = {
    tools: { register: value => { tool = value }, restrict() {}, guard: value => { guard = value } },
    on: (name, fn) => { assert.equal(name, 'agent/pre-step'); step = fn }
  }
  apply(ctx, {})
  assert.equal(tool, undefined)
  apply(ctx, { lookup: true })
  assert.equal(tool.name, 'bear_lookup')
  for (const name of ['write', 'bash', 'cua_run_code', 'skill', 'read', 'unknown']) assert(guard({ name }))
  assert.equal(guard({ name: 'bear_lookup' }), undefined)
  let calls = 0
  t.mock.method(globalThis, 'fetch', async (url, opts) => {
    assert.equal(url.origin, 'https://www.ebi.ac.uk')
    assert.equal(opts.redirect, 'error')
    calls++
    return Response.json({ resultList: { result: [{ title: 'Article', doi: '10.1234/test' }] } })
  })
  const a = {}, b = {}
  const run = (agent, query = 'colon cancer') => tool.execute({ query }, { agent, signal: AbortSignal.timeout(10000) })
  const enter = (agent, turn) => assert.equal(step({ agent, turn }, () => 'continue'), 'continue')
  enter(a, 1)
  assert((await run(a, '中文')).error)
  assert.equal(calls, 0)
  const result = await Promise.all([run(a), run(a)])
  assert.equal(result.filter(x => x.results).length, 1)
  enter(a, 1)
  assert((await run(a)).error)
  enter(b, 1)
  assert((await run(b)).results)
  enter(a, 2)
  assert((await run(a)).results)
  assert.equal(calls, 3)
  assert((await search('https://example.com?a=b', new AbortController().signal)).error)
})

test('reading messages require the exact sandbox and cannot request host actions', () => {
  const frame = { contentWindow: {} }, pos = {}
  const event = { source: frame.contentWindow, origin: 'null', data: { channel: 'bear:reading:1', quote: 'x'.repeat(8000) } }
  assert.equal(readEvent({ ...event, source: {} }, frame, pos), undefined)
  assert.equal(readEvent({ ...event, origin: 'https://a.example' }, frame, pos), undefined)
  assert.equal(readEvent(event, frame, pos).length, 1201)
  delete event.data.quote
  Object.assign(event.data, { y: 230, opened: [1, 2, -1, 'x', 400], execute: 'delete' })
  readEvent(event, frame, pos)
  assert.deepEqual(pos, { y: 230, opened: [1, 2] })
  assert.equal(shortContext('---\ntopic: title\n---\n\n' + 'a'.repeat(900)), 'a'.repeat(700))
})

test('citations match exact IDs, exclude duplicates and tolerate old reports', () => {
  const ref = (id, title) => ({ id, title, doi: '10.1234/' + id })
  const md = 'Title\n```json\n' + JSON.stringify({ evidence: [ref('E3', 'Third'), ref('E1','First'), ref('E2', 'Second'), ref('E2', 'Other')] }) + '\n```'
  assert.deepEqual(citations(md, '[E1] 与 E2，E30'), ['E1  First  10.1234/E1'])
  assert.deepEqual(citations(md, 'E3支持'), ['E3  Third  10.1234/E3'])
  assert.deepEqual(citations('text', 'E1'), [])
  assert.deepEqual(citations(md, 'RFSE1，HR10.62E2，1E3', true), [])
  assert.deepEqual(citations(md, 'RFS[E1]，HR10.62[E2][E3]', true),
    ['E3  Third  10.1234/E3', 'E1  First  10.1234/E1'])
  assert.deepEqual(citations(md, 'E1 和截断的 [E3', true), [])
  assert.deepEqual(citations(md, 'E1 和 E3'), ['E3  Third  10.1234/E3', 'E1  First  10.1234/E1'])
})

test('numeric references require a complete label and an explicit, unique index match', () => {
  const evidence = [{id:'sc-2',citation_number:1,title:'First'}, {id:'sp-1',citation_number:2,title:'Second'},
    {id:'E4',citation_number:3,title:'Bad'}, {id:'E5',citation_number:3,title:'Duplicate'}, {id:'E6',title:'Old'}]
  const md = '\n```json\n'+JSON.stringify({evidence})+'\n```'
  assert.deepEqual(citations(md,'2年RFS[1, 2] [1] [3] [6]',true),['[1]  First','[2]  Second'])
  assert.deepEqual(citations(md,'HR1.0 1E3 [2, [1](url)',true),[])
})

test('preserve comparisons and reserve original abstracts across three long cards', () => {
  const evidence = [1,2,3,4].map(n => ({ id: 'E'+n, citation_number:n, title:'Paper '+n }))
  const card = n => '\n### ['+n+']. Paper\nP<0.001, BMI<=40, 0.2 < x > 0.1\n' +
    'analysis '.repeat(440) + '\n<details>\n<summary>Original Abstract</summary>\n\n' +
    '**中文要点补充**：这是解读。\n\n**Original Abstract**：Result '+n+' P<0.02 and n>10. ' +
    'a'.repeat(3500) + '\n</details>\n'
  const md = '\n## 6. Papers\n' + [1,2,3,4].map(card).join('') + '\n## 7. Queries\n\n```json\n' +
    JSON.stringify({evidence}) + '\n```'
  const cards = evidenceContext(md, '[1, 2, 3, 4]', true)
  assert.equal(cards.length, 3)
  assert(cards.join('\n\n').length <= 5500)
  cards.forEach((s,i) => {
    assert(s.length <= 2200)
    assert(s.includes('P<0.001, BMI<=40, 0.2 < x > 0.1'))
    assert(s.includes('**Original Abstract**：Result '+(i+1)+' P<0.02 and n>10.'))
    assert(!s.includes('<details>'))
  })
  const ai = evidenceContext(md.replace('**Original Abstract**', '**[AI TLDR]**'), '[1]', true)[0]
  assert(ai.includes('未提供原文摘要') && ai.includes('AI TLDR'))
  assert(!ai.includes('**Original Abstract**'))
  assert(evidenceContext(md.replace(/<details>[\s\S]*?<\/details>/,''), '[1]', true)[0].includes('未提供原文摘要'))
  assert.deepEqual(evidenceContext(md, '[12]', true), [])
})

test('lookup keeps numeric comparisons before markup', async () => {
  const data = await search('Trial', AbortSignal.timeout(1000), async () => Response.json({
    resultList:{result:[{abstractText:'<p>P<0.001 and BMI<=40</p><p>n>10</p>'}]}
  }))
  assert.match(data.results[0].abstract, /P<0\.001 and BMI<=40\s+n>10/)
})
