import { createReportReader } from './report-data.mjs'
import { registerReportCenter } from './report-center.mjs'
import { frameReader, readEvent, shortContext, citations } from './reading.mjs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'

// The DSH browser module loader consumes a single script. Inline these two
// self-contained functions without installing a JS toolchain or bundling React.
export function bundleClient(source) {
  const marker = '/* report center */'
  assert.equal(source.split(marker).length, 2)
  const code = '(' + frameReader.toString() + ')()'
  const hash = createHash('sha256').update(code).digest('base64')
  const support = 'const readingCode = ' + JSON.stringify(code) + ', readingHash = ' + JSON.stringify(hash)
  return source.replace(marker, () => [support, readEvent, shortContext, citations, createReportReader, registerReportCenter].join('\n'))
}
