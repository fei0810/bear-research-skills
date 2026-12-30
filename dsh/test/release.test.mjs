import { bundleClient } from '../client-build.mjs'
import assert from 'node:assert/strict'
import { execFileSync, spawnSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { executors, files, localize, names, undot } from '../package-contract.mjs'

const root = fileURLToPath(new URL('../../', import.meta.url))
const manifest = JSON.parse(readFileSync(join(root, 'package.json')))
const archive = manifest.name.slice(1).replace('/', '-') + '-' + manifest.version + '.tgz'
const dist = join(root, 'out/dsh/dist', manifest.version, 'npm')
const tgz = join(dist, archive)
const python = process.env.PYTHON || 'python3'
const separatorDots = /[\u00b7\u2022\u2027\u2219\u30fb]/
const hasDshCli = !spawnSync('dsh', ['--version'], { stdio: 'ignore', timeout: 5000 }).error
const skipDshCli = !hasDshCli && process.env.REQUIRE_DSH_CLI !== '1'
  ? 'dsh CLI not installed on runner (set REQUIRE_DSH_CLI=1 to enforce)'
  : false

function sandbox(t) {
  const cwd = mkdtempSync(join(root, 'out/dsh/Bear 测试 '))
  t.after(() => rmSync(cwd, { recursive: true, force: true }))
  return cwd
}

test('release contains only expected resources and preserves upstream instructions', t => {
  assert.equal(readFileSync(join(dist, 'SHA256SUMS'), 'utf8').trim(),
    createHash('sha256').update(readFileSync(tgz)).digest('hex') + '  ' + archive)
  const cwd = sandbox(t)
  const entries = execFileSync('tar', ['-tzf', tgz], { encoding: 'utf8' }).trim().split('\n').sort()
  assert.deepEqual(entries, files.map(file => 'package/' + file))
  execFileSync('tar', ['-xzf', tgz, '-C', cwd])
  for (const file of files) {
    const actual = readFileSync(join(cwd, 'package', file), 'utf8')
    assert(!separatorDots.test(actual), file + ' contains a separator dot')
    if (file === 'package.json') {
      const pkg = JSON.parse(actual)
      assert.equal(pkg.name, '@insightpaper/dsh-bear-research')
      assert.equal(pkg.publishConfig.access, 'public')
      assert.equal(pkg.private, undefined)
      assert.equal(pkg.scripts, undefined)
      assert.equal(pkg.dsh.bundle.patch, './dsh/cordis.patch.yml')
      assert.equal(pkg.version, manifest.version)
      assert.equal(pkg.exports['./client'], './dsh/client.js')
      assert.equal(pkg.dsh.client.platform, 'web')
      continue
    }
    let source = readFileSync(join(root, file === 'README.md' ? 'dsh/README.md' : file), 'utf8')
    if (file === 'dsh/client.js') source = bundleClient(source)
    if (file.startsWith('skills/')) source = undot(source)
    assert.equal(actual, file.endsWith('/SKILL.md') ? localize(file.split('/')[1], source) : source, file)
  }
  assert.equal(names.length, 10)
  assert.throws(() => localize('bear-map', 'invalid metadata'))
})

test('offline DSH install, isolated session, nine strict reports and removal', { timeout: 120000, skip: skipDshCli }, t => {
  assert(hasDshCli, 'REQUIRE_DSH_CLI=1 is set, but dsh CLI was not found on PATH')
  const cwd = sandbox(t)
  const env = {
    PATH: process.env.PATH, HOME: cwd, LANG: 'en_US.UTF-8',
    DSH_HOME: join(cwd, 'host'), DSH_AGENTS_HOME: join(cwd, 'agents'),
    PYTHONDONTWRITEBYTECODE: '1'
  }
  const run = (cmd, args, extra = {}) => {
    try {
      return execFileSync(cmd, args, { cwd, env: { ...env, ...extra }, encoding: 'utf8', timeout: 30000, stdio: 'pipe' })
    } catch (err) {
      throw new Error((err.stdout + '\n' + err.stderr).replace(/https?:\/\/\S+/g, '[URL]').slice(-2000))
    }
  }
  const local = join(env.DSH_AGENTS_HOME, 'skills/bear-research')
  mkdirSync(local, { recursive: true })
  writeFileSync(join(local, 'SKILL.md'), '---\nname: bear-research\ndescription: local version\n---\nLocal test only.')
  const patch = join(cwd, 'inspect.yml')
  writeFileSync(patch, JSON.stringify([{ insert: [{ id: 'bear-test', name: join(root, 'dsh/test/inspect.mjs') }] }]))
  const inspect = (installed, expected = '') => run('dsh', ['web', '--patch', patch, '--no-open', '--port', '0'],
    { BEAR_TEST_INSTALLED: installed ? '1' : '0', BEAR_TEST_DEFAULT: expected })
  const clean = inspect(false)
  assert.match(clean, /BEAR_DSH_OK removed/)
  const baseline = clean.match(/BEAR_HOST_DEFAULT ([\w.-]+)/)?.[1]
  assert(baseline, 'Missing clean host preset')
  run('dsh', ['plugin', '--profile', 'web', 'add', '--offline', tgz])
  assert.match(inspect(true, baseline), /BEAR_DSH_OK installed/)
  const fixtures = join(root, 'tests/fixtures')
  const specs = JSON.parse(readFileSync(join(fixtures, 'all_skill_specs.json')))
  assert.deepEqual(Object.keys(specs).sort(), executors)
  for (const name of executors) {
    const output = join(cwd, name)
    const raw = join(output, '.raw')
    mkdirSync(raw, { recursive: true })
    const input = name === 'bear-paper-evolve' ? 'evolve_raw.json' : 'common_raw.json'
    copyFileSync(join(fixtures, input), join(raw, input))
    const spec = join(raw, 'report_spec.json')
    writeFileSync(spec, JSON.stringify(specs[name]))
    const script = join(env.DSH_HOME, 'profiles/web/node_modules', manifest.name, 'skills', name, 'scripts/bear_render.py')
    const render = (...args) => run(python, ['-B', script, ...args])
    assert.equal(JSON.parse(render('--spec', spec, '--lint')).ok, true, name)
    render('--spec', spec, '--out-dir', output)
    const verification = JSON.parse(render('--verify-output', output))
    assert.equal(verification.ok, true, name)
    assert.deepEqual(verification.mismatches, [])
    for (const file of ['report.md', 'report.html', 'references.bib']) {
      const rendered = readFileSync(join(output, file), 'utf8')
      assert(rendered.length, name + ' is missing ' + file)
      // Only fixed fixtures here. Never rewrite titles or names in the user's references.
      assert(!separatorDots.test(rendered), name + '/' + file + ' contains a separator dot')
    }
  }
  run('dsh', ['plugin', '--profile', 'web', 'remove', manifest.name])
  assert.match(inspect(false, baseline), /BEAR_DSH_OK removed/)
})
