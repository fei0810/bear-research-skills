import { bundleClient } from './client-build.mjs'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, renameSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { assertPackage, files, localize, undot } from './package-contract.mjs'

const root = fileURLToPath(new URL('../', import.meta.url))
const { version } = JSON.parse(readFileSync(join(root, 'package.json')))
const output = join(root, 'out/dsh/dist', version, 'npm')
execFileSync(process.env.PYTHON || 'python3', ['-B', 'scripts/sync_shared.py', '--check'], { cwd: root, stdio: 'inherit' })
mkdirSync(output, { recursive: true })
const staging = mkdtempSync(join(output, '.pack-'))
try {
  const source = join(staging, 'package')
  for (const file of files) {
    const target = join(source, file)
    mkdirSync(dirname(target), { recursive: true })
    let content = readFileSync(join(root, file === 'README.md' ? 'dsh/README.md' : file))
    if (file === 'dsh/client.js') content = bundleClient(content.toString())
    if (file.endsWith('/SKILL.md')) content = localize(file.split('/')[1], content.toString())
    if (file.startsWith('skills/')) content = undot(content.toString())
    if (file === 'package.json') {
      const manifest = JSON.parse(content)
      delete manifest.scripts
      delete manifest.private
      content = JSON.stringify(manifest, null, 2) + '\n'
    }
    writeFileSync(target, content)
  }
  const [pkg] = JSON.parse(execFileSync('npm', ['pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', staging],
    { cwd: source, encoding: 'utf8' }))
  assertPackage(pkg)
  const digest = createHash('sha256').update(readFileSync(join(staging, pkg.filename))).digest('hex')
  const checksum = digest + '  ' + pkg.filename + '\n'
  writeFileSync(join(staging, 'SHA256SUMS'), checksum)
  for (const file of [pkg.filename, 'SHA256SUMS']) renameSync(join(staging, file), join(output, file))
  console.log(output, pkg.files.length + ' files\n' + checksum.trim())
} finally {
  rmSync(staging, { recursive: true, force: true })
}
