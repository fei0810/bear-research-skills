// DSH supplies React and mounts these slots. No network calls, model requests or DOM patching.
window.__ModuleLoader__.load({
  id: '@insightpaper/dsh-bear-research',
  factory(require) {
    const { createElement: h, useState, useSyncExternalStore } = require('react')
    /* report center */
    const ns = 'bearResearch'
    const key = 'dsh-bear-research.preferences.v1'
    const tasks = {
      'bear-research': ['自动选型', 'Choose for me', '根据具体问题推荐并使用合适的调研方法。', 'Choose an appropriate research method for my question.'],
      'bear-onboard': ['领域入门', 'Get started', '梳理领域背景、关键论文和入门阅读顺序。', 'Explain the field and recommend a reading order.'],
      'bear-map': ['领域版图', 'Map a field', '比较主要研究路线，解释它们的关系和分歧。', 'Map the major approaches and how they differ.'],
      'bear-trace': ['研究脉络', 'Trace a field', '按时间梳理关键论文和方法转折。', 'Trace key papers and turning points over time.'],
      'bear-support': ['支持证据', 'Find support', '寻找支持该主张的证据，区分直接和间接支持。', 'Distinguish direct from indirect support for the claim.'],
      'bear-counter': ['反面证据', 'Find counterevidence', '寻找反例、适用边界和复现问题。', 'Find counterexamples, limitations and replication issues.'],
      'bear-review': ['正反评估', 'Weigh both sides', '比较正反证据，判断该主张在哪些条件下成立。', 'Weigh both sides and identify when the claim holds.'],
      'bear-scoop': ['选题查重', 'Check novelty', '检索最相似的已发表论文和预印本，判断选题的新意。', 'Check novelty against similar papers and preprints.'],
      'bear-propose': ['开题评估', 'Assess a proposal', '评估选题的新意、前提依据与主要风险。', 'Assess novelty, supporting evidence and risks.'],
      'bear-paper-evolve': ['论文追踪', 'Track versions', '核对预印本与发表版本，保留原引用键。', 'Check preprints against published papers and preserve citation keys.'],
      check: ['环境体检', 'Check setup', '请用 bear-research 只执行检索环境体检（--check --digest）。仅报告可用渠道和各配置项的实际来源，不展示密钥，不发起文献检索，不创建文件。', 'Use bear-research only for a read-only setup check (--check --digest). List available channels and effective configuration sources. Do not show keys, search for papers or create files.']
    }
    const options = { source: ['auto', 'open'], depth: ['standard', 'quick'], language: ['zh', 'en'] }
    const copy = {
      title: ['调研工具栏', 'Research toolbar'], task: ['调研任务', 'Research task'],
      source: ['检索来源', 'Search sources'], depth: ['调研范围', 'Scope'], language: ['报告语言', 'Report language'],
      auto: ['自动选源', 'Automatic'], open: ['仅公开来源', 'Public only'],
      standard: ['常规调研', 'Standard'], quick: ['一轮初查', 'One pass'],
      zh: ['中文', 'Chinese'], en: ['英文', 'English'],
      fill: ['填入草稿', 'Fill draft'], append: ['追加要求', 'Append options'],
      followUp: ['写下问题后发送。默认在对话中快速回答，不重新生成报告。', 'Add your question and send. Answers stay in the chat and do not regenerate the report.'],
      ready: ['调研要求已填入，可直接编辑。删除这段要求后可以重选。', 'Edit the instructions in your draft, or remove them to choose again.'],
      checkReady: ['体检请求已填入，发送后只检查环境。', 'Setup check ready. Send it to check the environment.'],
      blocked: ['草稿暂不可编辑，请稍后再试。', 'Draft is busy. Try again.'],
      existing: ['草稿中已有调研要求，请直接编辑或移除后重选。', 'Edit or remove the existing research instructions first.'],
      newCheck: ['请先保存或清空草稿，再单独体检。', 'Save or clear your draft before checking setup.'],
      lead: ['调研要求', 'Research instructions'], ask: ['研究问题或论文信息', 'Research question or paper'],
      setup: ['调研默认选项', 'Research defaults'],
      intro: ['在 Bear Research 会话中，点击“填入草稿”或“追加要求”才会把选项写入消息。你可以检查、编辑后再发送。', 'In a Bear Research session, use Fill draft or Append options to insert these preferences. Review and edit before sending.'],
      sourceHint: ['自动选源优先使用可用的玻尔或 sci。仅公开来源会要求跳过这些渠道及付费增强。', 'Automatic prefers available Bohrium or sci tools. Public only requests public indexes without paid enrichment.'],
      depthHint: ['一轮初查只做一次检索或版本核对，并说明证据缺口。常规调研遵循所选技能的预算。', 'One pass requests a single search or version check with evidence gaps noted. Standard follows the skill budget.'],
      languageHint: ['保留论文原题、原始摘要与引用标识。', 'Keep original titles, abstracts and citation identifiers.'],
      local: ['本页只保存三项偏好。检索密钥请到「检索资源与密钥」设置。直接发送普通消息不会自动附加偏好。', 'This page saves only these preferences. Manage keys in Search sources and keys. Ordinary messages are unchanged.'],
      reset: ['恢复默认', 'Restore defaults'], volatile: ['本地存储不可用，设置仅本次生效。', 'Storage unavailable. Changes apply until reload.'],
      openRule: ['仅用公开来源，不调用玻尔、sci 或付费增强。', 'Use public indexes only. Skip Bohrium, sci and paid enrichment.'],
      quickRule: ['只做一轮初查，至多一次检索或版本核对，不追加查询，明确证据缺口。', 'Make at most one search or version check, with no follow-up queries. State evidence gaps.'],
      zhRule: ['用中文撰写报告。', 'Write the report in Chinese.'],
      enRule: ['用英文撰写报告。', 'Write the report in English.']
    }
    function dictionary(i) {
      const result = Object.fromEntries(Object.entries(copy).map(([name, pair]) => [name, pair[i]]))
      for (const [id, row] of Object.entries(tasks)) {
        result[id] = row[i]
        result[id + 'Hint'] = row[i + 2]
      }
      return result
    }
    const locales = { zh: dictionary(0), en: dictionary(1) }

    function normalize(value) {
      return Object.fromEntries(Object.entries(options).map(([k, allowed]) =>
        [k, allowed.includes(value?.[k]) ? value[k] : allowed[0]]))
    }
    function preferences() {
      const listeners = new Set()
      let state
      function refresh() {
        let raw
        try { raw = window.localStorage.getItem(key) } catch { return publish({}, true) }
        try { publish(JSON.parse(raw)) } catch { publish({}) }
      }
      function publish(value, volatile = false) {
        state = { ...normalize(value), volatile }
        for (const notify of listeners) notify()
      }
      refresh()
      return {
        read: () => state,
        subscribe(notify) { listeners.add(notify); return () => listeners.delete(notify) },
        save(value) {
          const next = normalize(value)
          try { window.localStorage.setItem(key, JSON.stringify(next)) } catch { return publish(next, true) }
          publish(next)
        },
        listen() {
          const onStorage = e => { if (e.key === key || e.key === null) refresh() }
          window.addEventListener('storage', onStorage)
          return () => window.removeEventListener('storage', onStorage)
        }
      }
    }

    function staged(draft) {
      for (const labels of Object.values(locales)) {
        if (draft.includes(labels.resumeLead)) return 'followUp'
        if (draft.includes(labels.checkHint)) return 'checkReady'
        if (draft.includes('【' + labels.lead + '】')) return 'ready'
      }
    }

    // No raw draft content is copied into plugin state. Append with the session's editor API,
    // which preserves existing references, attachments and text.
    function stage(ctx, binding, choice, t) {
      if (!binding || ctx.sessions.binding(binding.sessionId) !== binding) return 'blocked'
      const row = ctx.sessions.list.getSnapshot().byId[binding.sessionId]
      if (row?.projectionValues?.agentPreset !== 'bear-research' || !row.retainedBy?.mainView) return 'blocked'
      const resolver = ctx.conversation.input
      const editor = resolver.for(binding.ctx)
      const current = editor.state.getSnapshot()
      const id = choice.task
      if (current.phase !== 'plain' || !Object.hasOwn(tasks, id)) return 'blocked'
      const hasInput = Boolean(current.draft.trim() || current.occurrences?.length || current.attachmentIds?.length)
      if (staged(current.draft)) return 'existing'
      if (id === 'check' && hasInput) return 'newCheck'
      const colon = t('ask') === locales.zh.ask ? '：' : ': '
      const text = id === 'check' ? t('checkHint') : [
        '【' + t('lead') + '】' + id + colon + t(id + 'Hint'),
        choice.source === 'open' && t('openRule'), choice.depth === 'quick' && t('quickRule'),
        t(choice.language + 'Rule')
      ].filter(Boolean).join(' ')
      const result = resolver.requestDraftInitialization(binding, {
        prompt: hasInput || id === 'check' ? text : text + '\n' + t('ask') + colon,
        whenDraftExists: hasInput ? 'append' : 'keep'
      })
      if (result !== 'applied') return 'blocked'
      editor.focus?.()
      return 'ready'
    }

    const styles = `
      .br-dsh{font:inherit;color:inherit;line-height:1.55;--br-line:var(--dsw-alias-border-l2,color-mix(in srgb,currentColor 14%,transparent));--br-shade:var(--dsw-alias-interactive-bg-hover,color-mix(in srgb,currentColor 5%,transparent));--br-focus:var(--dsw-alias-link,light-dark(#4176e6,#7aaaff))}
      .br-dsh :is(select,button){color:inherit;background:transparent;border:1px solid var(--br-line);border-radius:9px;padding:5px 10px;cursor:pointer;font:inherit;line-height:1.45;min-height:32px;max-width:100%}
      .br-dsh select{appearance:auto;padding:4px 6px}
      .br-dsh option{background:Canvas;color:CanvasText}
      .br-dsh :is(select,button):hover{background:var(--br-shade)}
      .br-dsh :is(select,button):focus-visible{outline:2px solid var(--br-focus);outline-offset:2px}
      .br-dsh :disabled{opacity:.5;cursor:default}
      .br-dsh .br-go{font-weight:600;padding-inline:14px}
      .br-bar{width:calc(100% - 32px);max-width:var(--dsh-composer-card-max-width,760px);margin:0 auto;box-sizing:border-box;padding:6px 4px 8px;font-size:13px;background:var(--dsw-alias-bg-base,Canvas)}
      .br-controls{display:flex;gap:7px;flex-wrap:wrap;align-items:center}
      .br-controls .br-go{margin-inline-start:auto}
      @media(max-width:400px){.br-controls>*{flex:1 1 42%}.br-controls select{min-width:0}}
      .br-note{font-size:12px;opacity:.78;margin:5px 1px 0;overflow-wrap:anywhere}
      .br-settings{padding:0 2px 14px;font-size:14px}
      .br-settings h2{margin:0 0 8px;font-size:18px;font-weight:600}
      .br-settings p{font-size:13px;margin:3px 0;opacity:.74}
      .br-option{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap;padding:18px 0;border-bottom:1px solid var(--br-line)}
      .br-option>div{flex:1 1 220px}
      .br-settings footer{display:flex;gap:12px;justify-content:space-between;align-items:center;flex-wrap:wrap;margin-top:16px}
      .br-settings footer p{flex:1 1 220px}
    `
    function select(t, name, value, set, disabled = false) {
      return h('select', { 'aria-label': t(name), value, disabled, onChange: e => set(e.target.value) },
        (name === 'task' ? Object.keys(tasks) : options[name]).map(k => h('option', { value: k, key: k }, t(k))))
    }
    function Settings({ t, prefs }) {
      const data = useSyncExternalStore(prefs.subscribe, prefs.read)
      return h('section', { className: 'br-dsh br-settings' }, h('style', null, styles),
        h('h2', null, t('setup')), h('p', null, t('intro')),
        Object.keys(options).map(name => h('div', { className: 'br-option', key: name },
          h('div', null, h('strong', null, t(name)), h('p', null, t(name + 'Hint'))),
          select(t, name, data[name], v => prefs.save({ ...data, [name]: v })))),
        h('footer', null, h('p', { role: 'status' }, t(data.volatile ? 'volatile' : 'local')),
          h('button', { type: 'button', onClick: () => prefs.save({}) }, t('reset'))))
    }
    function Toolbar({ t, prefs, picks, sessionId, input, fill }) {
      const defaults = useSyncExternalStore(prefs.subscribe, prefs.read)
      const [override, set] = useState(() => picks.get(sessionId) || {})
      const [notice, notify] = useState(null)
      const choice = { task: 'bear-research', ...defaults, ...override }
      const active = staged(input.draft)
      if (active) return h('section', { className: 'br-dsh br-bar', 'aria-label': t('title') },
        h('style', null, styles), h('div', { className: 'br-note', role: 'status' }, t(active)))
      const check = choice.task === 'check'
      const hasInput = Boolean(input.draft.trim() || input.occurrences?.length || input.attachmentIds?.length)
      function control(name) {
        return select(t, name, choice[name], v => {
          const next = { ...override, [name]: v }
          picks.set(sessionId, next)
          set(next)
          notify(null)
        })
      }
      return h('section', { className: 'br-dsh br-bar', 'aria-label': t('title') }, h('style', null, styles),
        h('div', { className: 'br-controls' }, control('task'), !check && control('source'), !check && control('depth'),
          h('button', { className: 'br-go', type: 'button', disabled: input.phase !== 'plain',
            onClick: () => notify({ rev: input.draftRev, message: fill(choice, t) }) }, t(hasInput && !check ? 'append' : 'fill'))),
        h('div', { className: 'br-note', role: 'status' },
          notice?.rev === input.draftRev && notice?.message ? t(notice.message) :
          check ? t('checkHint') : t(choice.task + 'Hint') + ' ' + t(choice.language + 'Rule')))
    }
    function Dock(props) {
      const { useSessions, session, sessionId } = props
      const preset = useSessions(state => state.byId[sessionId]?.projectionValues?.agentPreset)
      if (preset !== 'bear-research' || session.subagent || session.removed || session.running) return null
      return h(Toolbar, { ...props, key: sessionId })
    }
    return {
      inject: ['slots', 'locale', 'sessions', 'conversation'],
      apply(ctx) {
        const prefs = preferences()
        // Unsent choices per session. The toolbar unmounts when another panel opens.
        const picks = new Map()
        registerReportCenter(ctx, require('react'), createReportReader, locales, tasks, styles)
        ctx.effect(() => prefs.listen())
        ctx.effect(() => ctx.locale.register(ns, locales))
        ctx.slots.inject('settings.section', () => installResourcePage(ctx, require('react'), ns))
        ctx.slots.inject('settings.section', () => ctx.slots.register({
          name: 'settings.section', id: 'bear-research', label: () => 'Bear Research',
          order: 65, locale: ns, inject: () => ({ prefs })
        }, Settings))
        ctx.slots.inject('conversation.input.dock', () => ctx.slots.register({
          name: 'conversation.input.dock', id: 'bear-research', order: 12, locale: ns,
          inject: sessionId => {
            const binding = ctx.sessions.binding(sessionId)
            return { prefs, picks, fill: (choice, t) => stage(ctx, binding, choice, t) }
          }
        }, Dock))
      }
    }
  }
})
