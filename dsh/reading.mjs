// Serialize only this constant module function into the opaque report frame.
// It cannot ask the host to send a message, open a file, or launch a session.
export function frameReader() {
  const channel = 'bear:reading:1'
  const details = () => Array.from(document.querySelectorAll('details')).slice(0, 250)
  const publish = data => parent.postMessage({ channel, ...data }, '*')
  let raf
  function remember() {
    if (raf) return
    raf = requestAnimationFrame(() => {
      raf = 0
      publish({ y: window.scrollY, opened: details().flatMap((d, i) => d.open ? [i] : []) })
    })
  }
  addEventListener('scroll', remember, { passive: true })
  document.addEventListener('toggle', remember, true)
  // Selection.toString() joins inline links to adjacent numbers and words.
  // Restore brackets only for complete evidence labels in the selected range.
  function selectedQuote() {
    const selected = window.getSelection()
    if (!selected || selected.isCollapsed || !selected.rangeCount) return ''
    const text = selected.toString().trim().slice(0, 1201)
    if (!text.includes('E')) return text
    const range = selected.getRangeAt(0)
    const root = range.commonAncestorContainer
    const scope = root.nodeType === Node.TEXT_NODE ? root.parentElement : root
    const selector = 'a.eref, a.tok, .eid-chip'
    const parentRef = scope.closest?.(selector)
    const refs = parentRef ? [parentRef] : scope.querySelectorAll(selector)
    // Rendered selections may insert line breaks and collapse whitespace.
    // Match the DOM prefix before adding brackets. Skip any ambiguous offset.
    const offsets = Array.from(text.matchAll(/\S/g), m => m.index)
    const compact = text.replace(/\s/g, '')
    const prefix = range.cloneRange()
    let quote = '', cursor = 0
    for (const ref of refs) {
      if (!range.intersectsNode(ref)) continue
      const label = ref.querySelector('b') || ref
      const node = label.firstChild
      if (node?.nodeType !== Node.TEXT_NODE || label.childNodes.length !== 1) continue
      const id = node.data
      if (!/^E[1-9]\d{0,3}$/.test(id) || !ref.getClientRects().length) continue
      if (ref.matches('a') && ref.getAttribute('href') !== '#' + id) continue
      if (range.comparePoint(node, 0) || range.comparePoint(node, id.length)) continue
      prefix.setEnd(node, 0)
      const before = prefix.toString().replace(/\s/g, '')
      if (before.length >= compact.length) break
      const at = offsets[before.length]
      if (!compact.startsWith(before) || !text.startsWith(id, at)) continue
      quote += text.slice(cursor, at) + '[' + id + ']'
      cursor = at + id.length
    }
    return (quote + text.slice(cursor)).slice(0, 1201)
  }
  document.addEventListener('selectionchange', () => publish({ quote: selectedQuote() }))
  addEventListener('message', event => {
    if (event.source !== parent || event.data?.channel !== channel) return
    const { y, opened } = event.data
    if (!Number.isFinite(y) || !Array.isArray(opened)) return
    details().forEach((item, index) => { item.open = opened.includes(index) })
    window.scrollTo({ top: y, behavior: 'instant' })
  })
}

// Only accept messages from the specific mounted sandbox. Preserve no text
// beyond the current draft. Stored view state contains only layout data.
export function readEvent(event, frame, view) {
  if (!frame || frame.contentWindow !== event.source || event.origin !== 'null') return
  const data = event.data
  if (data?.channel !== 'bear:reading:1') return
  if (typeof data.quote === 'string') return data.quote.slice(0, 1201)
  if (!Number.isFinite(data.y) || !Array.isArray(data.opened)) return
  view.y = Math.max(0, data.y)
  view.opened = data.opened.slice(0, 250).filter(n => Number.isInteger(n) && n >= 0 && n < 250)
}

export function shortContext(text) {
  return text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '').trim().slice(0, 700)
}

// Match only explicit report identifiers in the embedded, verified index.
// Never infer them from the ordering of searches, BibTeX, or unrelated raw hits.
export function citations(markdown, excerpt, htmlSelection = false) {
  const ids = new Set(htmlSelection
    ? Array.from(excerpt.matchAll(/\[(E[1-9]\d{0,3})\]/g), m => m[1])
    : excerpt.match(/\bE[1-9]\d{0,3}\b/g))
  const numbers = new Set()
  for (const match of excerpt.matchAll(/\[([1-9]\d{0,3}(?:,\s*[1-9]\d{0,3})*)\](?!\()/g)) {
    for (const n of match[1].split(',')) numbers.add(Number(n))
  }
  if (!ids.size && !numbers.size) return []
  const marker = '\n```json\n'
  const start = markdown.lastIndexOf(marker)
  if (start < 0) return []
  const end = markdown.indexOf('\n```', start + marker.length)
  if (end < 0 || end - start > 1024 * 1024) return []
  let data
  try { data = JSON.parse(markdown.slice(start + marker.length, end)).evidence } catch { return [] }
  if (!Array.isArray(data)) return []
  const matches = new Map()
  for (const value of data) {
    if (typeof value?.id !== 'string') continue
    const label = numbers.has(value.citation_number) ? '[' + value.citation_number + ']' : ids.has(value.id) ? value.id : ''
    if (!label) continue
    matches.set(label, matches.has(label) ? null : value)
  }
  return [...matches].filter(([,item]) => typeof item?.title === 'string').slice(0, 3)
    .map(([label,item]) => [label, item.title.slice(0, 200), typeof item.doi === 'string' ? item.doi.slice(0, 140) : ''].filter(Boolean).join('  '))
}
