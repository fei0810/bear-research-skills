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
  document.addEventListener('selectionchange', () => {
    const text = String(window.getSelection() || '').trim()
    publish({ quote: text.slice(0, 1201) })
  })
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
export function citations(markdown, excerpt) {
  const ids = new Set(excerpt.match(/\bE[1-9]\d{0,3}\b/g))
  if (!ids.size) return []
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
    if (!ids.has(value?.id)) continue
    matches.set(value.id, matches.has(value.id) ? null : value)
  }
  return [...matches.values()].filter(item => typeof item?.title === 'string').slice(0, 3)
    .map(item => [item.id, item.title.slice(0, 200), typeof item.doi === 'string' ? item.doi.slice(0, 140) : ''].filter(Boolean).join('  '))
}
