import assert from 'node:assert/strict'

// DSH displays the first line of the skill description in its slash picker.
// Localize the distributable copy only. Keep the upstream routing cues and body.
export const descriptions = {
  'bear-research': '调研助手。根据研究问题推荐方法，规划多阶段任务或检查检索环境。',
  'bear-map': '领域版图。梳理核心概念、上下游关系和竞争路线。',
  'bear-trace': '研究脉络。回顾关键论文、方法演进和转折点。',
  'bear-onboard': '领域入门。结合研究版图与发展脉络，给出精读顺序。',
  'bear-support': '支持证据。为具体主张查找论文，区分直接、部分和间接支持。',
  'bear-counter': '反面证据。查找矛盾结果、适用边界、替代解释和复现问题。',
  'bear-review': '正反评估。比较同一主张的支持与反对证据，判断结论能否成立。',
  'bear-scoop': '选题查重。排查相同或相似的工作，以及近期预印本。',
  'bear-propose': '开题评估。综合考察创新性、前提依据和潜在风险。',
  'bear-paper-evolve': '论文追踪。核对预印本与正式版，比较修订并更新 BibTeX。'
}
export const router = 'bear-research'
export const names = Object.keys(descriptions).sort()
export const executors = names.filter(name => name !== router)
export const resources = [
  'scripts/bear_search.py', 'scripts/bear_render.py', 'scripts/bear_evolve.py',
  'references/output-system.md', 'references/search-backends.md'
]
export const files = [
  'package.json', 'LICENSE', 'README.md', 'dsh/cordis.patch.yml',
  'dsh/index.mjs', 'dsh/credentials.mjs', 'dsh/client.js', 'dsh/icon.svg', 'dsh/locale/en.json', 'dsh/locale/zh.json',
  ...names.map(name => 'skills/' + name + '/SKILL.md'),
  ...executors.flatMap(name => resources.map(file => 'skills/' + name + '/' + file))
].sort()
export function localize(name, source) {
  const header = '---\nname: ' + name + '\ndescription: >\n'
  assert(descriptions[name] && source.startsWith(header), 'Check SKILL.md metadata for ' + name)
  return header + '  ' + descriptions[name] + '\n' + source.slice(header.length)
}
// Distributed text never uses separator dots. The shared sources are owned by another
// task, so clean the packaged copy. This becomes a no-op once those sources are clean.
const dot = ' \u00b7 '
const wording = [
  ["N{nd['idx']}" + dot, "N{nd['idx']} "],
  ['BEAR RESEARCH' + dot + '{_esc(skill.upper())}' + dot, 'BEAR RESEARCH / {_esc(skill.upper())} / '],
  ['BEAR' + dot + '{_esc(skill.upper())}' + dot, 'BEAR / {_esc(skill.upper())} / '],
  ['{_esc(spec["topic"])}' + dot, '{_esc(spec["topic"])} - '],
  ...[1, 2, 3].map(n => ['Stage ' + n + dot, 'Stage ' + n + '：']),
  ['版本演变与实测差异' + dot, '版本演变与实测差异：'],
  [dot + '<strong>时间锚点隔离', '；<strong>时间锚点隔离'],
  ['A{idx}' + dot, 'A{idx} '], ['{mode_tag}' + dot, '{mode_tag}：'],
  [dot + '→ ', '  → '], ['"' + dot + '".join(f"<code>', '" ".join(f"<code>'],
  [dot, '，']
]
export function undot(source) {
  return wording.reduce((text, [from, to]) => text.replaceAll(from, to), source)
}
export function assertPackage(pkg) {
  assert.equal(pkg.name, '@insightpaper/dsh-bear-research')
  assert.equal(pkg.filename, pkg.name.slice(1).replace('/', '-') + '-' + pkg.version + '.tgz')
  assert.deepEqual(pkg.files.map(entry => entry.path).sort(), files, 'Unexpected or missing package contents')
  for (const entry of pkg.files) assert(entry.size > 0, entry.path + ' is empty')
}
