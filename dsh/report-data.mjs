// This factory is shared by the DSH client bundle and the Node tests. No Node APIs
// or filesystem paths from a report are needed in the client.
export function createReportReader(files, sessionId, supported, cryptoApi = globalThis.crypto, workspace) {
  const outputs = ['report.html', 'report.md', 'references.bib']
  const pointer = '.current_release.json'
  const join = (dir, file) => dir ? dir + '/' + file : file
  const decoder = new TextDecoder('utf-8', { fatal: true })
  const check = (ok, message = 'damaged') => { if (!ok) throw new Error(message) }
  const relative = path => typeof path === 'string' && path.length < 4096 &&
    !/[\\:\x00-\x1f\x7f]/.test(path) && path.split('/').every(part => part && !['.', '..', '~'].includes(part))
  const unwrap = result => {
    check(result?.ok, 'unavailable')
    return result.value
  }
  // Older hosts use session-relative paths. Newer hosts require an explicit
  // location. Negotiate once, only for a rejected location argument.
  let located = false
  const location = path => {
    const base = workspace.path
    const sep = base.includes('\\') ? '\\' : '/'
    const absolute = path ? base.replace(/[\\/]$/, '') + sep + path.split('/').join(sep) : base
    return workspace.hostId ? { path: absolute, hostId: workspace.hostId } : { path: absolute }
  }
  async function find(query, signal) {
    const request = {
      query, includeHidden: true, respectGitignore: false,
      excludedPaths: ['node_modules', '.venv', '__pycache__', '.git', '.svn', '.hg', '.Trash']
    }
    const search = () => located ? files.search(sessionId, location(''), request, signal)
      : files.search(sessionId, request, signal)
    let response = await search()
    signal.throwIfAborted()
    if (!located && workspace?.path && response?.error?.code === 'gateway/input-invalid' &&
        /\blocation\b/i.test(response.error.message || '')) {
      located = true
      response = await search()
      signal.throwIfAborted()
    }
    const answer = unwrap(response)
    // DSH's search omits links, including linked directories. Only use returned
    // paths, never a raw path supplied by a manifest.
    return {
      names: new Set(answer.matches.filter(x => x.type === 'file' && relative(x.path)).map(x => x.path)),
      partial: Boolean(answer.incomplete || answer.truncated)
    }
  }
  async function read(path, signal, max = 32 * 1024 * 1024) {
    signal.throwIfAborted()
    check(relative(path))
    const params = max <= 2 * 1024 * 1024 ? { range: { length: max } } : {}
    const result = unwrap(await files.readBytes(sessionId, located ? location(path) : path, params, signal))
    const data = result.data
    const blob = typeof Blob !== 'undefined' && data instanceof Blob
    check(result.eof && (blob ? data.size : data.length) <= max, 'tooLarge')
    const bytes = blob ? new Uint8Array(await data.arrayBuffer()) : data
    signal.throwIfAborted()
    return bytes
  }
  const json = async (path, signal) => JSON.parse(decoder.decode(await read(path, signal, 65536)))
  async function digest(bytes) {
    const hash = await cryptoApi.subtle.digest('SHA-256', bytes)
    return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, '0')).join('')
  }
  async function validate(dir, snapshots, signal, requested) {
    const ptr = await json(join(dir, pointer), signal)
    const id = ptr.release_id
    check(typeof id === 'string')
    check(ptr.record_type === 'bear_current_release' && /^\d{8}T\d{6}Z-[a-f0-9]{8}$/.test(id))
    const root = '.releases/' + id
    check(ptr.manifest_relpath === root + '/manifest.json')
    const folder = join(dir, root)
    if (snapshots.partial && !['manifest.json', ...outputs].every(f => snapshots.names.has(join(folder, f)))) {
      snapshots = await find(folder + '/', signal)
    }
    for (const file of ['manifest.json', ...outputs]) check(snapshots.names.has(join(folder, file)))
    const manifest = await json(join(folder, 'manifest.json'), signal)
    check(manifest.record_type === 'bear_release_manifest' && manifest.release_id === id)
    check(manifest.mode === 'final', 'draft')
    check(supported.includes(manifest.skill) && typeof manifest.topic === 'string' && manifest.topic.trim())
    check(Number.isFinite(Date.parse(manifest.created_at)))
    const row = { dir, id, topic: manifest.topic, skill: manifest.skill, date: manifest.created_at }
    if (requested) check(id === requested.id && manifest.topic === requested.topic && manifest.skill === requested.skill, 'changed')
    // Hash one pair at a time so a large library never holds all HTML in memory.
    for (const file of outputs) {
      const expected = manifest.files?.[file]
      check(/^[0-9a-f]{64}$/.test(expected?.sha256) && ptr.files?.[file]?.sha256 === expected.sha256)
      check(Number.isSafeInteger(expected.bytes) && expected.bytes >= 0)
      check(expected.bytes <= 32 * 1024 * 1024, 'tooLarge')
      for (const parent of [folder, dir]) {
        const bytes = await read(join(parent, file), signal)
        check(bytes.length === expected.bytes && await digest(bytes) === expected.sha256)
        if (requested?.file === file && parent === dir) row.text = decoder.decode(bytes)
      }
    }
    signal.throwIfAborted()
    return row
  }
  const sleep = (ms, signal) => new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => { clearTimeout(timer); reject(signal.reason) }, { once: true })
  })
  async function validateWithRetry(dir, snapshots, signal, requested, refreshSnapshots) {
    try {
      return await validate(dir, snapshots, signal, requested)
    } catch (error) {
      signal.throwIfAborted()
      if (error.message !== 'damaged') throw error
      await sleep(25, signal)
      const fresh = refreshSnapshots ? await refreshSnapshots() : snapshots
      return await validate(dir, fresh, signal, requested)
    }
  }
  async function scan(signal) {
    check(cryptoApi?.subtle, 'insecure')
    const pointers = await find(pointer, signal)
    const dirs = [...pointers.names].filter(path => path === pointer || path.endsWith('/' + pointer))
      .filter(path => !path.split('/').some(part => ['.raw', '.releases'].includes(part)))
      .map(path => path.slice(0, -pointer.length).replace(/\/$/, ''))
    const rows = [], problems = []
    const snapshots = dirs.length ? await find('.releases/', signal) : null
    let next = 0
    async function worker() {
      while (next < dirs.length) {
        const dir = dirs[next++]
        try { rows.push(await validateWithRetry(dir, snapshots, signal, undefined, () => find('.releases/', signal))) }
        catch (error) {
          signal.throwIfAborted()
          problems.push({ dir, reason: ['draft', 'tooLarge', 'unavailable'].includes(error.message) ? error.message : 'damaged' })
        }
      }
    }
    await Promise.all([worker(), worker(), worker()])
    rows.sort((a, b) => Date.parse(b.date) - Date.parse(a.date) || a.dir.localeCompare(b.dir))
    return { rows, problems, partial: pointers.partial }
  }
  async function open(row, file, signal) {
    check(outputs.includes(file) || file === 'resume')
    check(!row.dir || relative(row.dir))
    const snapQuery = join(row.dir, '.releases/' + row.id + '/')
    const snapshots = await find(snapQuery, signal)
    return (await validateWithRetry(row.dir, snapshots, signal, { file, id: row.id, topic: row.topic, skill: row.skill }, () => find(snapQuery, signal))).text
  }
  async function evidence(row, signal) {
    check(!row.dir || relative(row.dir))
    const prefix = join(row.dir, '.raw/')
    const matches = await find(prefix, signal)
    const results = []
    const paths = [...matches.names].filter(path => path.startsWith(prefix) &&
      /^[^/]+\.json$/i.test(path.slice(prefix.length)) && !/(?:report_spec|run_ledger)\.json$/i.test(path))
    let partial = matches.partial || paths.length > 100
    let total = 0
    for (const path of paths.slice(0, 100).sort()) {
      try {
        const bytes = await read(path, signal)
        total += bytes.length
        if (total > 48 * 1024 * 1024) { partial = true; break }
        const data = JSON.parse(decoder.decode(bytes))
        if (!['bear_search_result', 'bear_evolve_result'].includes(data?.record_type)) continue
        check(Array.isArray(data.items))
        results.push({ file: path.slice(prefix.length), data })
      } catch {
        signal.throwIfAborted()
        partial = true
      }
    }
    return { results, partial }
  }
  return { scan, open, evidence }
}
