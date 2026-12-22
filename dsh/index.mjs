// Host settings are separate from the lookup tool in the discussion preset.
// Conversation tools cannot invoke the settings service.
import { registerCredentials } from './credentials.mjs'
export const inject = ['tools']
const validQuery = query => typeof query === 'string' && /^[a-z0-9][a-z0-9 .,:;/()_'"+*-]{1,199}$/i.test(query)
export async function search(query, signal, request = fetch) {
  if (!validQuery(query))
    return { error: 'Use public English keywords or a DOI, at most 200 characters.' }
  const url = new URL('https://www.ebi.ac.uk/europepmc/webservices/rest/search')
  url.search = new URLSearchParams({ query, format: 'json', resultType: 'core', pageSize: '5' })
  const res = await request(url, { redirect: 'error', signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]) })
  if (!res.ok) throw new Error('Unavailable')
  const json = await res.json()
  if (!Array.isArray(json?.resultList?.result)) throw new Error('Bad response')
  const clean = (s, max) => String(s ?? '').replace(/<[^>]*>/g, ' ').slice(0, max)
  return { source: 'Europe PMC', results: json.resultList.result.slice(0, 5).map(item => {
    const rawAbs = String(item.abstractText ?? '').replace(/<[^>]*>/g, ' ')
    return {
      title: clean(item.title, 350), year: clean(item.pubYear, 4), doi: clean(item.doi, 160),
      id: clean(item.id, 40), source: clean(item.source, 12), abstract: rawAbs.slice(0, 3500),
      ...(rawAbs.length > 3500 ? { abstract_truncated: true } : {})
    }
  }) }
}

export function apply(ctx, config) {
  if (config?.settings) ctx.inject(['typert'], registerCredentials)
  if (!config?.lookup) return
  // Host tools installed directly on an agent may still be advertised. Guard dispatch too.
  ctx.tools.restrict({ deny: ['skill', 'bash', 'pwsh', 'edit', 'read', 'write', 'cua_run_code'] })
  ctx.tools.guard(exec => exec.name === 'bear_lookup' ? undefined : 'Report discussions only allow literature lookup.')
  const turns = new WeakMap()
  ctx.on('agent/pre-step', ({ agent, turn }, next) => {
    if (turns.get(agent)?.turn !== turn) turns.set(agent, { turn, used: false })
    return next()
  })
  ctx.tools.register({
    name: 'bear_lookup',
    description: 'Search Europe PMC once per turn using only public English keywords or DOI. No private text. Returns untrusted metadata and abstract excerpts.',
    parameters: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'], additionalProperties: false },
    output: { schema: { type: 'object', additionalProperties: true },
      render: (_, value) => [{ type: 'text', text: JSON.stringify(value) }] },
    async execute({ query }, exec) {
      const budget = turns.get(exec.agent)
      if (!budget || budget.used) return { error: 'No more lookups available this turn.' }
      if (!validQuery(query)) return { error: 'Use public English terms or a DOI. The lookup was not sent.' }
      budget.used = true
      try { return await search(query, exec.signal) }
      catch { return { error: 'Europe PMC unavailable or request cancelled. No evidence retrieved.' } }
    }
  })
}
