// Test overlay only. Runs inside a disposable local DSH Web host, never in the released bundle.
import assert from 'node:assert/strict'
import { readFileSync, realpathSync } from 'node:fs'
import { join } from 'node:path'
import { descriptions, names, resources, router } from '../package-contract.mjs'

export const inject = ['agentPresets', 'skills', 'tools', 'sessionController']
export function apply(ctx) {
  // Wait until the profile loader has finished activating the preset rows.
  setImmediate(async () => {
    try {
      const cwd = process.cwd()
      const installed = process.env.BEAR_TEST_INSTALLED === '1'
      const presets = await ctx.agentPresets.list()
      const defaultId = (await ctx.agentPresets.resolve()).id
      assert(defaultId && presets.some(p => p.id === defaultId))
      assert(![router, 'bear-discuss'].includes(defaultId))
      if (process.env.BEAR_TEST_DEFAULT) assert.equal(defaultId, process.env.BEAR_TEST_DEFAULT)
      else assert(!installed, 'Capture the clean host default before installing')
      console.log('BEAR_HOST_DEFAULT', defaultId)
      assert.equal(presets.some(p => p.id === router), installed)
      assert.equal(presets.some(p => p.id === 'bear-discuss'), installed)
      for (const id of installed ? ['standard', router, 'bear-discuss'] : ['standard']) {
        const lease = await ctx.agentPresets.acquireScope(id)
        try {
          const opts = { cwd, scope: lease.key }
          const suite = (await ctx.skills.list(opts)).filter(s => names.includes(s.name))
          if (id === 'bear-discuss') {
            assert.deepEqual(ctx.tools.getAll(lease.key).map(t => t.name), ['bear_lookup'])
            for (const tool of ['skill', 'read', 'write', 'edit', 'present', 'bash', 'pwsh', 'todo_write'])
              assert(!ctx.tools.get(tool, lease.key), 'Unexpected discussion tool ' + tool)
            assert.equal((await ctx.sessionController.create({ cwd, agentPreset: id })).agentPreset, id)
            continue
          }
          assert(!ctx.tools.get('bear_lookup', lease.key))
          if (id === 'standard') {
            assert.deepEqual(suite.map(s => s.name), [router])
            assert.equal(suite[0].source, 'user-agents')
            continue
          }
          assert.deepEqual(suite.map(s => s.name).sort(), names)
          for (const tool of ['skill', 'read', 'write', 'present', 'todo_write', process.platform === 'win32' ? 'pwsh' : 'bash']) {
            assert(ctx.tools.get(tool, lease.key), 'Missing ' + tool)
          }
          for (const name of names) {
            const skill = await ctx.skills.get(name, opts)
            assert.equal(skill.provider, router)
            assert(skill.description.startsWith(descriptions[name]))
            assert(skill.invocation.modelInvocable && skill.invocation.userInvocable)
            const base = join(process.env.DSH_HOME, 'profiles/web/node_modules/@insightpaper/dsh-bear-research/skills', name)
            assert.equal(realpathSync(skill.resourceBase.path), realpathSync(base))
            assert(readFileSync(join(base, 'SKILL.md'), 'utf8').includes(skill.content.trim()))
            if (name !== router) for (const file of resources) assert(readFileSync(join(base, file)).length)
          }
          assert.equal((await ctx.sessionController.create({ cwd, agentPreset: id })).agentPreset, id)
        } finally {
          await lease[Symbol.asyncDispose]()
        }
      }
      console.log('BEAR_DSH_OK', installed ? 'installed' : 'removed')
      process.exit(0)
    } catch (err) {
      console.error('BEAR_DSH_FAIL', err)
      process.exit(1)
    }
  })
}
