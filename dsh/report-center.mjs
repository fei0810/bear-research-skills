// Kept self contained by client-build.mjs. All reads use the host's authorised
// Session identity. Nothing here runs a shell command or submits a message.
export function registerReportCenter(ctx, React, makeReader, locales, tasks, discussionStyles) {
  const { createElement: h, useState, useEffect, useMemo, useRef } = React
  const id = 'bear-reports'
  const locale = 'bearResearch'
  const skills = Object.keys(tasks).filter(k => k !== 'check' && k !== 'bear-research')
  const strings = {
    center: ['报告中心', 'Research reports'], workspace: ['工作区', 'Workspace'],
    workspaceDefault: ['默认工作区', 'Default workspace'], refresh: ['刷新', 'Refresh'],
    newTask: ['新调研', 'New research'], resume: ['追问报告', 'Ask about report'],
    unavailableVersion: ['原报告已更新或不可用，请从列表重新选择。', 'The original report changed or is unavailable. Select a report from the list.'],
    chooseAgain: ['重新选择', 'Choose again'],
    askQuote: ['追问选段', 'Ask about selection'], cancelQuote: ['清除选段', 'Clear selection'],
    quoteHelp: ['选中正文即可追问，未选中时带入报告开头。', 'Select text to ask about it. Otherwise use the opening excerpt.'],
    clipped: ['仅带入前 1200 字', 'First 1,200 characters only'],
    quoteLabel: ['选段', 'Selection'], opening: ['报告开头节选', 'Opening excerpt'],
    rawLabel: ['检索记录，未核验', 'Search records, unverified'],
    returnReport: ['回到报告', 'Back to report'], branch: ['另开调研', 'New research'],
    discussHelp: ['仅讨论，可补查 Europe PMC', 'Discuss with Europe PMC lookup'],
    branchHelp: ['在新会话里填写调研问题，发送后才会开始。', 'Write a research question in the new chat. Send it to start.'],
    library: ['历史报告', 'History'], search: ['搜索标题或目录', 'Search titles or folders'],
    types: ['全部类型', 'All types'], loading: ['正在核对报告文件…', 'Checking report files…'],
    missing: ['这个工作区还没有正式报告', 'No published reports in this workspace'],
    missingHelp: ['在这里完成一次 Bear Research 调研，再刷新列表。', 'Complete a Bear Research task here, then refresh.'],
    noWorkspace: ['请先在 DSH 中打开一个工作区。', 'Open a DSH workspace first.'],
    noSession: ['请先在此工作区打开一个会话，再查看报告。', 'Open a session in this workspace to view its reports.'],
    noMatch: ['没有匹配的报告', 'No matching reports'], clear: ['清除筛选', 'Clear filters'],
    reviewFiles: ['待检查', 'Needs attention'], draft: ['非正式版本', 'Unpublished'],
    damaged: ['版本清单或文件校验不一致', 'Missing or mismatched release files'],
    tooLarge: ['超出文件读取上限', 'File exceeds the read limit'],
    unavailable: ['文件不可读或搜索服务不可用，请检查工作区权限。', 'Check file access and workspace search availability.'],
    insecure: ['当前连接不支持安全校验，请使用本机 DSH 或 HTTPS。', 'Integrity checks require local DSH or HTTPS.'],
    changed: ['文件已变动或不可读取，请刷新列表重新核对。', 'Files changed or are unavailable. Refresh to verify again.'],
    partial: ['搜索范围受限，部分结果可能缺失。', 'Some results could be missing due to search limits.'],
    view: ['阅读报告', 'Report'], evidence: ['原始证据', 'Evidence'], download: ['保存文件', 'Save file'],
    full: ['展开阅读', 'Expand'], collapse: ['返回列表', 'Show list'], valid: ['报告文件已核验', 'Report files verified'],
    emptyRaw: ['没有可读取的原始检索记录。请确认报告目录中的 .raw 已保留。', 'No saved evidence found. Check the .raw directory.'],
    rawHelp: ['以下为目录中的原始检索记录，包括未被报告引用的题录。文件核验仅覆盖三份报告输出。', 'Raw searches may include uncited records. Integrity checks cover only the three report files.'],
    json: ['查看原始 JSON', 'View source JSON'], noHits: ['此轮未返回题录', 'No records returned'],
    abstractMissing: ['原记录没有摘要', 'Abstract unavailable'], truncated: ['摘要已截断', 'Partial abstract'],
    resumeLead: ['【追问报告】', '[Ask about a report]'],
    resumeBody: ['资料（只供讨论）', 'Source material only:'],
    resumeTail: ['。请在对话中简短回答，不重新生成报告。', '. Answer briefly in this chat without regenerating the report.'],
    resumeAsk: ['我的问题：', 'My question: '],
    evidenceExcerptLabel: ['报告卡片及可用摘要节选（非全文，卡片解读需与原文核对）：', 'Report cards and available excerpts (not full text). Check interpretations against the source:'],
    resumeError: ['暂时无法准备续做草稿，请检查会话或刷新后重试。', 'Could not prepare a draft. Check the session or refresh.'],
    occupied: ['已有未发送的 Bear Research 草稿，请先处理该草稿。', 'There is an unsent Bear Research draft. Finish or clear it first.'],
    root: ['工作区根目录', 'Workspace root'], back: ['返回会话', 'Back to chat']
  }
  for (const [key, [zh, en]] of Object.entries(strings)) {
    locales.zh[key] = zh
    locales.en[key] = en
  }

  // Ephemeral view state, scoped by workspace and immutable release. No excerpts on disk.
  const browsing = new Map()
  const discussions = new Map()
  let returning = null
  const css = `
    .br-center{--br-edge:var(--dsw-alias-border-l2,color-mix(in srgb,currentColor 13%,transparent));--br-soft:var(--dsw-alias-interactive-bg-hover,color-mix(in srgb,currentColor 4%,transparent));--br-picked:var(--dsw-alias-interactive-bg-active,color-mix(in srgb,currentColor 9%,transparent));--br-muted:var(--dsw-alias-label-secondary,color-mix(in srgb,currentColor 72%,transparent));--br-focus:var(--dsw-alias-link,light-dark(#4176e6,#7aaaff));--br-primary:color-mix(in srgb,var(--dsw-alias-brand-primary-new-colorprimary-new-color,#4176e6) 82%,#000);--br-on-primary:var(--dsw-alias-label-on-color,#fff);font:inherit;font-size:14px;line-height:1.55;display:flex;flex-direction:column;flex:1;min-height:0;height:100%;width:100%;overflow:hidden;container-type:inline-size;text-align:start}
    .br-center *{box-sizing:border-box}
    .br-center :is(button,select,input){color:inherit;font:inherit;min-width:0;background:transparent;border:1px solid var(--br-edge);border-radius:9px;padding:6px 11px;font-size:13px}
    .br-center :is(button,select,summary){cursor:pointer}
    .br-center button{white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;gap:6px}
    .br-center :is(button,select):hover{background:var(--br-soft)}
    .br-center select{appearance:auto;max-width:100%;padding-inline:7px}
    .br-center option{background:Canvas;color:CanvasText}
    .br-center :is(button,input,select,summary,a):focus-visible{outline:2px solid var(--br-focus);outline-offset:1px}
    .br-center .br-primary{color:var(--br-on-primary);background:var(--br-primary);border-color:var(--br-primary);font-weight:550}
    .br-center .br-primary:hover{background:color-mix(in srgb,var(--br-primary) 88%,#000)}
    .br-center :disabled{opacity:.55;cursor:wait}
    .br-head,.br-actions,.br-tabs,.br-filters,.br-between{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
    .br-between{justify-content:space-between}
    .br-head{padding:21px 24px 17px;flex:none;border-bottom:1px solid var(--br-edge);-webkit-app-region:no-drag}
    .br-head h1{font-weight:620;font-size:21px;letter-spacing:-.4px;margin:0;margin-inline-end:6px}
    .br-head select{max-width:min(36%,310px)}
    .br-head .br-actions{margin-inline-start:auto}
    .br-mark{display:grid;place-items:center;background:var(--br-picked);color:inherit;flex:none;width:34px;height:34px;border-radius:11px}
    .br-main{display:grid;grid-template-columns:clamp(254px,28%,352px) minmax(0,1fr);flex:1;min-height:0}
    .br-list{overflow:auto;overscroll-behavior:contain;padding:18px 14px;border-right:1px solid var(--br-edge)}
    .br-list h2{font-weight:600;font-size:15px;margin:0}
    .br-list .br-between{padding:0 5px}
    .br-filter-count,.br-muted{font-size:12px;opacity:.7}
    .br-filters{margin:13px 0 16px;gap:5px}
    .br-filters input{flex:1;min-width:70px;padding:6px 8px}
    .br-filters select{max-width:48%}
    .br-center .br-item{display:flex;flex-direction:column;align-items:stretch;gap:7px;white-space:normal;text-align:start;overflow-wrap:anywhere;padding:12px 13px;width:100%;border:1px solid transparent;border-radius:12px;margin-bottom:4px}
    .br-item .br-kind{color:var(--br-muted);font-size:12px;font-weight:550}
    .br-center .br-item[aria-pressed=true]{background:var(--br-picked)}
    .br-item strong{font-size:14px;font-weight:570;line-height:1.5;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
    .br-item small{font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;opacity:.65}
    .br-center .br-item .br-between{padding:0}
    .br-warn{font-size:13px;overflow-wrap:anywhere;line-height:1.6;background:var(--dsw-alias-state-warn-tertiary,rgba(203,145,48,.10));border-radius:9px;padding:11px 13px;margin:12px 0}
    .br-warn p{margin:6px 0}
    .br-reader{display:flex;flex-direction:column;min-height:0;min-width:0;overflow:hidden}
    .br-controls-report{padding:11px 16px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--br-edge);gap:8px;flex-wrap:wrap}
    .br-tabs{gap:3px}
    .br-center .br-tabs button{border-color:transparent;border-radius:8px;padding:6px 9px}
    .br-tabs button[aria-pressed=true]{background:var(--br-picked);font-weight:600}
    .br-center .br-reader iframe{flex:1;display:block;width:100%;min-height:0;border:0;background:#fff}
    .br-center .br-path{font-size:12px;opacity:.79;display:flex;align-items:center;gap:8px;padding:7px 16px;flex:none;border-top:1px solid var(--br-edge)}
    .br-path span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .br-path b{flex:none;color:var(--br-muted);font-weight:500}
    .br-copy,.br-source{padding:20px 24px;overflow:auto;overscroll-behavior:contain;flex:1;line-height:1.7;overflow-wrap:anywhere}
    .br-reader pre{font:13px/1.7 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:0;user-select:text}
    .br-source{user-select:text}
    .br-source article{margin-top:17px;padding-top:12px;border-top:1px solid var(--br-edge)}
    .br-source h3{font-size:16px;font-weight:600;margin:8px 0}
    .br-source details{padding:11px 12px;background:var(--br-soft);border-radius:9px;margin:8px 0}
    .br-source a{color:var(--br-focus);text-decoration:underline}
    .br-source summary{font-weight:540}
    .br-source p{margin:8px 0;white-space:pre-wrap}
    .br-source pre{max-height:48vh;overflow:auto;padding-top:10px}
    .br-placeholder{padding:26px;flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:9px;text-align:center;overflow:auto;min-height:0}
    .br-placeholder strong{font-weight:560;font-size:15px}
    .br-placeholder p{max-width:380px;margin:0;opacity:.75}
    .br-main.br-wide{grid-template-columns:minmax(0,1fr)}
    .br-selection{display:flex;align-items:center;gap:10px;min-width:0;padding:8px 16px;background:var(--br-picked);border-bottom:1px solid var(--br-edge);font-size:13px}
    .br-selection q{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;border-inline-start:3px solid var(--br-focus);padding-inline-start:9px}
    .br-selection small{flex:none}
    .br-center .br-selection button{border:0;padding:3px 7px}
    .br-reader .br-hint{color:var(--br-muted);font-size:12px;margin-inline-start:auto}
    .br-wide .br-list,.br-center .br-mobile,.br-center .br-compact-only{display:none}
    .br-item strong{text-wrap:pretty}
    .br-center .br-head select{min-width:0}
    .br-center .br-head button span{line-height:1}
    .br-center .br-wide .br-reader{min-width:0}
    @container (max-width:790px){
      .br-head{padding:11px 12px;gap:6px}.br-head h1{font-size:18px}
      .br-head .br-actions{gap:6px}.br-head select{max-width:42%}
      .br-main{grid-template-columns:minmax(0,1fr)}
      .br-main:not(.br-narrow-detail) .br-reader,.br-narrow-detail .br-list,.br-center .br-desktop{display:none}
      .br-center .br-mobile{display:inline-flex}.br-center .br-compact-only{display:flex}.br-controls-report{padding:8px}.br-tabs{flex-wrap:nowrap;overflow-x:auto}
      .br-list{border:0}.br-center .br-tabs button{padding-inline:6px}.br-center .br-item strong{-webkit-line-clamp:2}
      .br-head .br-mark,.br-hint{display:none}
    }
  `
  const iconPaths = {
    book: 'M12 6C8 3 5 3 2 4v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-3-1-6-1-10 2Zm0 0v14',
    refresh: 'M20 11a8 8 0 1 0-2 6M20 4v7h-7',
    plus: 'M12 4v16M4 12h16', back: 'M20 12H4m7-7-7 7 7 7',
    expand: 'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
    shrink: 'M10 4v6H4m16 0h-6V4m0 16v-6h6M4 14h6v6',
    download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5'
  }
  const icon = (name, size = 16) => h('svg', { width: size, height: size, viewBox: '0 0 24 24', fill: 'none',
    stroke: 'currentColor', strokeWidth: 1.75, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true },
  h('path', { d: iconPaths[name] }))
  const button = (label, onClick, props = {}, child = label) => h('button',
    { type: 'button', title: label, 'aria-label': label, onClick, ...props }, child)
  const placeholder = (title, subtitle, action) => h('div', { className: 'br-placeholder', role: 'status' },
    icon('book', 26), h('strong', null, title), subtitle && h('p', null, subtitle), action)
  const date = value => new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: '2-digit', day: '2-digit' })
  const str = value => ['string', 'number'].includes(typeof value) ? String(value) : ''
  const tabs = { 'report.html': 'view', raw: 'evidence', 'report.md': 'Markdown', 'references.bib': 'BibTeX' }

  function Evidence({ data, t, panel }) {
    return h('div', { className: 'br-source', ref: panel },
      h('div', { className: 'br-muted' }, t('rawHelp')),
      data.partial && h('p', { className: 'br-warn' }, t('partial')),
      !data.results.length && h('p', null, t('emptyRaw')),
      data.results.map(({ data: d, file }) => h('article', { key: file },
        h('div', { className: 'br-muted' }, [d.query_id, d.backend_used, d.status, file].map(str).filter(Boolean).join(', ')),
        h('h3', null, str(d.query) || file, ' (', d.items.length, ')'),
        !d.items.length && h('p', null, t('noHits')),
        d.items.map((item, i) => {
          const doi = str(item?.doi)
          const link = /^10\.\d{4,9}\/[-a-zA-Z0-9._;()/:]+$/.test(doi) ? 'https://doi.org/' + doi : ''
          return h('details', { key: i }, h('summary', null, (i + 1) + '. ' + (str(item?.title) || str(item?.item_id) || '…')),
            h('p', { className: 'br-muted' }, [item?.authors, item?.year, item?.venue, item?.source].map(str).filter(Boolean).join(', ')),
            link && h('a', { href: link, target: '_blank', rel: 'noreferrer noopener' }, doi),
            h('p', null, str(item?.abstract) || t('abstractMissing')),
            item?.abstract_truncated && h('span', { className: 'br-muted' }, t('truncated')))
        }),
        h('details', { onToggle: e => {
          const node = e.currentTarget.lastElementChild
          node.textContent = e.currentTarget.open ? JSON.stringify(d, null, 2) : ''
        } }, h('summary', null, t('json')), h('pre')))))
  }

  // A valid local manifest is not an authenticity guarantee. Keep the document
  // in an opaque-origin sandbox. Pin the 0.4.1 and multi-label renderers plus the selection bridge.
  function preview(source) {
    const policy = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; script-src 'sha256-Q+DDPNPqxxT2Z68FLQTG8EUM5J8H+Vg0HStbOq0bRi8=' 'sha256-2scAEapGzQk9+Fs542K8fGQMMQpRu+rljElT6w0+PXI=' 'sha256-+P0ssHd17bl70aV0HciLF1fpI7IJkEaw7MqtqX4dZmc=' 'sha256-" + readingHash + "'; base-uri 'none'; form-action 'none'"
    const template = document.createElement('template')
    template.innerHTML = source
    const root = template.content
    root.querySelectorAll('base,link,meta,iframe,object,embed,form,script[src]').forEach(node => node.remove())
    // Restyle older reports in memory only. Their verified files and stable E IDs stay intact.
    if (!root.querySelector('.citation')) {
      const css = document.createElement('style')
      css.textContent = '.sheet .eref,.sheet .tok,.sheet .eid-chip{display:inline;padding:0;border:0;background:none;color:inherit;font:inherit;box-shadow:none}.sheet .tbars{display:none}.sheet .pill{padding:0;border:0;background:none;color:inherit;box-shadow:none}.sheet .tok b{font-weight:400}.sheet .eref:hover,.sheet .tok:hover{text-decoration:underline}'
      root.append(css)
      for (const row of root.querySelectorAll('.theme-refs')) {
        const card = row.closest('article')
        if (!card) continue
        const used = new Set(Array.from(card.querySelectorAll('a.eref'), a => a.getAttribute('href')))
        for (const tag of row.querySelectorAll('a.tok')) {
          if (used.has(tag.getAttribute('href'))) tag.remove()
        }
        if (!row.textContent.trim()) row.remove()
      }
      for (const el of root.querySelectorAll('a.eref, a.tok, .eid-chip')) {
        const label = el.querySelector('b') || el
        if (/^E[1-9]\d*$/.test(label.textContent)) label.textContent = '[' + label.textContent + ']'
      }
    }
    for (const anchor of root.querySelectorAll('a')) {
      const url = anchor.getAttribute('href') || ''
      if (/^https:\/\//i.test(url)) {
        anchor.target = '_blank'
        anchor.rel = 'noopener noreferrer'
      } else if (!url.startsWith('#')) anchor.removeAttribute('href')
    }
    return '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="' + policy + '">' + '<script>' + readingCode + '</script>' + template.innerHTML
  }

  function Reader({ row, reader, t, wide, expand, back, resume, memory }) {
    const frame = useRef(null)
    const panel = useRef(null)
    const [quote, selectQuote] = useState('')
    const position = useMemo(() => {
      const key = JSON.stringify([row.dir, row.id])
      if (!memory.views.has(key)) memory.views.set(key, { y: 0, opened: [] })
      return memory.views.get(key)
    }, [row, memory])
    useEffect(() => {
      function receive(event) {
        const text = readEvent(event, frame.current, position)
        if (text !== undefined) selectQuote(text)
      }
      window.addEventListener('message', receive)
      return () => window.removeEventListener('message', receive)
    }, [position])
    const [tab, choose] = useState('report.html')
    const [state, set] = useState({})
    const [notice, warn] = useState('')
    useEffect(() => {
      if (tab === 'report.html') return
      function pick() {
        const selected = document.getSelection()
        const within = node => panel.current?.contains(node)
        if (!selected || selected.isCollapsed) return
        const ok = within(selected.anchorNode) && within(selected.focusNode)
        selectQuote(ok ? selected.toString().trim().slice(0, 1201) : '')
      }
      document.addEventListener('selectionchange', pick)
      return () => document.removeEventListener('selectionchange', pick)
    }, [tab])
    const busy = useRef(null)
    useEffect(() => () => busy.current?.abort(), [])
    useEffect(() => {
      const ctrl = new AbortController()
      const signal = ctrl.signal
      set({})
      selectQuote('')
      warn('')
      const load = async () => {
        if (tab === 'raw') {
          await reader.open(row, 'resume', signal)
          return { data: await reader.evidence(row, signal) }
        }
        const text = await reader.open(row, tab, signal)
        return { text, html: tab === 'report.html' ? preview(text) : undefined }
      }
      load().then(result => { if (!signal.aborted) set({ tab, ...result }) },
        () => { if (!signal.aborted) set({ tab, error: true }) })
      return () => ctrl.abort()
    }, [row, reader, tab])
    async function continueTask() {
      if (busy.current) return
      const ctrl = busy.current = new AbortController()
      try {
        const text = await reader.open(row, 'report.md', ctrl.signal)
        ctrl.signal.throwIfAborted()
        const excerpt = quote ? quote.slice(0, 1200) : shortContext(text)
        const from = !quote ? 'opening' : tab === 'raw' ? 'rawLabel' : 'quoteLabel'
        const refs = quote && ['raw', 'references.bib'].includes(tab) ? [] : citations(text, excerpt, Boolean(quote) && tab === 'report.html')
        const evCards = quote && ['raw', 'references.bib'].includes(tab) ? [] : evidenceContext(text, excerpt, Boolean(quote) && tab === 'report.html')
        await resume(row, excerpt, from, ctrl.signal, refs, evCards)
      } catch (err) {
        if (!ctrl.signal.aborted) warn(t(err.message === 'occupied' ? 'occupied' : 'resumeError'))
      } finally { busy.current = null }
    }
    function download() {
      const url = URL.createObjectURL(new Blob([state.text], { type: 'application/octet-stream' }))
      const link = document.createElement('a')
      link.download = tab
      link.href = url
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
    }
    return h('section', { className: 'br-reader', 'aria-label': row.topic },
      h('div', { className: 'br-controls-report' },
        h('div', { className: 'br-tabs' }, Object.entries(tabs).map(([file, key]) =>
          button(key === 'view' || key === 'evidence' ? t(key) : key, () => choose(file), { key: file, 'aria-pressed': tab === file }))),
        h('div', { className: 'br-actions' },
          button(t('collapse'), back, { className: 'br-mobile' }, icon('back')),
          button(t(wide ? 'collapse' : 'full'), expand, { className: 'br-desktop' }, icon(wide ? 'shrink' : 'expand')),
          state.tab === tab && state.text !== undefined && button(t('download'), download, {}, icon('download')),
          button(t(quote ? 'askQuote' : 'resume'), continueTask, { className: 'br-primary', title: quote ? t('askQuote') : t('quoteHelp'), disabled: state.tab !== tab || Boolean(state.error) }))),
      quote && h('div', { className: 'br-selection' },
        h('q', { title: quote.slice(0, 1200) }, quote.slice(0, 1200)),
        quote.length > 1200 && h('small', null, t('clipped')),
        button(t('cancelQuote'), () => selectQuote(''), {}, '×')),
      notice && h('div', { className: 'br-warn', role: 'alert' }, notice),
      state.tab !== tab ? placeholder(t('loading')) : state.error ? placeholder(t('changed')) :
      tab === 'raw' ? h(Evidence, { data: state.data, t, panel }) :
      tab === 'report.html' ? h('iframe', { ref: frame, title: row.topic,
        onLoad: e => e.currentTarget.contentWindow.postMessage({ channel: 'bear:reading:1', ...position }, '*'), srcDoc: state.html, referrerPolicy: 'no-referrer',
        sandbox: 'allow-scripts allow-downloads allow-popups' }) :
      h('pre', { className: 'br-copy', ref: panel }, state.text),
      h('footer', { className: 'br-path' }, state.tab === tab && !state.error && h('b', null, tab === 'raw' ? t('rawLabel') : '✓ ' + t('valid')),
        h('span', { title: row.dir }, row.dir || t('root')), h('span', null, date(row.date)),
        tab === 'report.html' && h('span', { className: 'br-hint' }, t('quoteHelp'))))
  }

  function Library({ reader, t, resume, retry, start, memory }) {
    const [status, update] = useState(null)
    const [expected, expectVersion] = useState(memory.expected || null)
    function releaseTarget() { memory.expected = null; expectVersion(null) }
    const [chosen, choose] = useState(memory.chosen ?? null)
    const [filter, filterBy] = useState(memory.filter || '')
    const [query, search] = useState(memory.query || '')
    const [wide, expand] = useState(memory.wide || false)
    const [detail, show] = useState(memory.detail || false)
    useEffect(() => {
      Object.assign(memory, { chosen, filter, query, wide, detail })
    }, [memory, chosen, filter, query, wide, detail])
    useEffect(() => {
      const ctrl = new AbortController()
      reader.scan(ctrl.signal).then(data => { if (!ctrl.signal.aborted) update(data) },
        err => { if (!ctrl.signal.aborted) update({ error: err.message === 'insecure' ? 'insecure' : 'unavailable' }) })
      return () => ctrl.abort()
    }, [reader])
    if (!status) return placeholder(t('loading'))
    if (status.error) return placeholder(t(status.error), '', button(t('refresh'), retry))
    const { rows, problems, partial } = status
    const results = rows.filter(row => (!filter || row.skill === filter) &&
      [row.topic, row.dir, row.skill, t(row.skill)].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
    const row = expected ? results.find(x => x.dir === expected.dir) :
      results.find(x => x.dir === chosen) || results[0]
    if (expected && !row) return placeholder(t('unavailableVersion'), '', button(t('chooseAgain'), () => {
      releaseTarget(); choose(null); search(''); filterBy(''); show(false); expand(false)
    }))
    const empty = rows.length ? placeholder(t('noMatch'), '', button(t('clear'), () => { search(''); filterBy('') })) :
      placeholder(t('missing'), t('missingHelp'), button(t('newTask'), start))
    const wideView = wide && row
    return h('div', { className: 'br-main' + (wideView ? ' br-wide' : '') + (detail && row ? ' br-narrow-detail' : '') },
      h('aside', { className: 'br-list' },
        h('div', { className: 'br-between' }, h('h2', null, t('library')),
          h('span', { className: 'br-filter-count' }, results.length, ' / ', rows.length)),
        h('div', { className: 'br-filters' },
          h('input', { type: 'search', placeholder: t('search'), 'aria-label': t('search'), value: query, onChange: e => { releaseTarget(); search(e.target.value) } }),
          h('select', { 'aria-label': t('types'), value: filter, onChange: e => { releaseTarget(); filterBy(e.target.value) } },
            h('option', { value: '' }, t('types')),
            skills.filter(k => rows.some(r => r.skill === k)).map(k => h('option', { key: k, value: k }, t(k))))),
        partial && h('p', { className: 'br-warn' }, t('partial')),
        !row && h('div', { className: 'br-compact-only' }, empty),
        results.map(item => button(item.topic, () => { releaseTarget(); choose(item.dir); show(true) }, {
          key: item.dir, className: 'br-item', 'aria-pressed': row.dir === item.dir
        }, [
          h('span', { className: 'br-between', key: 'type' }, h('span', { className: 'br-kind' }, t(item.skill)),
            h('span', { className: 'br-muted' }, date(item.date))),
          h('strong', { key: 'topic' }, item.topic),
          h('small', { key: 'dir', title: item.dir }, item.dir || t('root'))
        ])),
        problems.length > 0 && h('details', { className: 'br-warn' },
          h('summary', null, t('reviewFiles'), ' (', problems.length, ')'),
          problems.map(x => h('p', { key: x.dir }, x.dir || t('root'), ': ', t(x.reason))))),
      row ? h(Reader, { key: JSON.stringify([row.dir, row.id]), row, reader, t, wide, memory, expand: () => { expand(!wide); show(true) },
        back: () => { expand(false); show(false) }, resume }) :
        h('section', { className: 'br-reader' }, empty))
  }

  function Center({ t, useWorkspaces, useSessions, files, start, goBack, resume }) {
    const workspaces = useWorkspaces(state => state.items)
    const sessions = useSessions(state => state)
    const [selected, select] = useState(returning?.id || '')
    useEffect(() => { returning = null }, [])
    const [rev, refresh] = useState(0)
    const active = sessions.ids.find(sid => sessions.byId[sid]?.retainedBy?.mainView)
    const ws = workspaces.find(w => w.workspaceId === selected) ||
      workspaces.find(w => w.sessionIds.includes(active)) || workspaces[0]
    const sid = ws && [...(ws.sessionIds.includes(active) ? [active] : []), ...ws.sessionIds].find(sid => {
      const info = sessions.byId[sid]
      const cwd = sessions.projectionsBySession?.[sid]?.values?.workingDirectory ??
        info?.projectionValues?.workingDirectory ?? info?.cwd
      return info && cwd === ws.path
    })
    const memory = useMemo(() => {
      const key = JSON.stringify([ws?.workspaceId, ws?.path])
      if (!browsing.has(key)) browsing.set(key, { views: new Map() })
      return browsing.get(key)
    }, [ws?.workspaceId, ws?.path])
    const hostId = sessions.projectionsBySession?.[sid]?.values?.workingDirectoryHost ??
      sessions.byId[sid]?.projectionValues?.workingDirectoryHost ?? undefined
    const reader = useMemo(() => sid && makeReader(files, sid, skills, undefined, { path: ws.path, hostId }),
      [sid, files, ws?.path, hostId])
    const retry = () => refresh(n => n + 1)
    const newTask = () => start(ws.workspaceId)
    return h('main', { className: 'br-center' }, h('style', null, css),
      h('header', { className: 'br-head' },
        h('span', { className: 'br-mark' }, icon('book', 20)), h('h1', null, t('center')),
        ws && h('select', { 'aria-label': t('workspace'), title: ws.path, value: ws.workspaceId,
          onChange: e => select(e.target.value) },
        workspaces.map(w => h('option', { value: w.workspaceId, key: w.workspaceId, title: w.path },
          w.title === 'default-workspace' ? t('workspaceDefault') : w.title))),
        h('div', { className: 'br-actions' }, button(t('back'), goBack, {}, icon('back')),
          ws && button(t('refresh'), retry, {}, icon('refresh')),
          ws && button(t('newTask'), newTask, {}, [h('span', { key: 'plus' }, '+'), t('newTask')]))),
      !ws ? placeholder(t('noWorkspace')) : !sid ? placeholder(t('noSession'), '', button(t('newTask'), newTask)) :
        h(Library, { key: ws.workspaceId + '/' + sid + '/' + rev, reader, t, retry, start: newTask,
          memory, resume: (row, excerpt, from, signal, refs, evCards) => resume(ws.workspaceId, row, t, excerpt, from, signal, memory, refs, evCards) }))
  }

  ctx.inject(['slots', 'locale', 'remote', 'remote.workspaceFiles', 'uiWorkspace', 'layout', 'sessions', 'conversation'], scope => {
    const actions = {
      files: scope.remote.workspaceFiles,
      goBack: () => scope.layout.selectPanel(null),
      start: workspaceId => scope.uiWorkspace.startSession(workspaceId, { agentPreset: 'bear-research', whenDraftExists: 'keep' }),
      resume: async (workspaceId, row, t, excerpt, from, signal, memory, refs, evCards = []) => {
        const prompt = t('resumeLead') + ' ' + t('resumeBody') + ' ' + JSON.stringify(row.topic.slice(0, 220)) +
          '\n' + t(from) + ' ' + JSON.stringify(excerpt) +
          refs.map(ref => '\n' + JSON.stringify(ref)).join('') +
          (evCards.length ? '\n' + t('evidenceExcerptLabel') + '\n' + evCards.join('\n\n') : '') +
          '\n' + t('resumeAsk')
        await scope.uiWorkspace.openWorkspace(workspaceId, sid => {
          signal.throwIfAborted()
          const binding = scope.sessions.binding(sid)
          if (!binding) throw new Error('unavailable')
          const result = scope.conversation.input.requestDraftInitialization(binding, { prompt, whenDraftExists: 'keep' })
          if (result !== 'applied') throw new Error(result === 'preserved' ? 'occupied' : 'unavailable')
          discussions.set(sid, { workspaceId, dir: row.dir, release: row.id, memory, saved: { query: memory.query, filter: memory.filter, wide: memory.wide } })
        }, { agentPreset: 'bear-discuss' })
      }
    }
    function Discussion({ t, sessionId, useSessions }) {
      const preset = useSessions(s => s.byId[sessionId]?.projectionValues?.agentPreset)
      const link = discussions.get(sessionId)
      if (preset !== 'bear-discuss') return null
      function returnToReport() {
        if (link) {
          returning = { id: link.workspaceId }
          Object.assign(link.memory, link.saved, { chosen: link.dir, detail: true, expected: { dir: link.dir, id: link.release } })
        }
        scope.layout.selectPanel(id)
      }
      return h('section', { className: 'br-dsh br-bar' },
        h('style', null, discussionStyles),
        h('div', { className: 'br-controls' },
          button(link ? t('returnReport') : t('center'), returnToReport),
          h('span', { className: 'br-note' }, t('discussHelp')),
          link && button(t('branch'), () => actions.start(link.workspaceId), { title: t('branchHelp'), style: { marginInlineStart: 'auto' } })))
    }
    scope.slots.inject('conversation.input.dock', () => scope.slots.register({
      name: 'conversation.input.dock', id: 'bear-discuss', order: 13, locale, inject: () => ({})
    }, Discussion))
    scope.slots.inject('main', () => scope.slots.register({ name: 'main', key: id, locale, inject: () => actions }, Center))
    scope.slots.inject('sidebar.panellist', () => scope.slots.register({
      name: 'sidebar.panellist', id, order: 22, locale, label: () => scope.locale.bind(locale)('center')
    }, ({ size }) => icon('book', size)))
  })
}
