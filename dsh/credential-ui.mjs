// No storage, logging, or model access. Only the currently edited field has an input.
export function installResourcePage(ctx, React, ns) {
  const { createElement: h, useState, useRef, useEffect } = React
  const css = `
    .br-resources{max-width:760px;color:inherit;font:inherit;line-height:1.55;overflow-wrap:anywhere;--line:var(--dsw-alias-border-l2,color-mix(in srgb,currentColor 14%,transparent));--blue:var(--dsw-alias-link,light-dark(#305dd4,#93afff))}
    .br-resources h2{font-size:19px;margin:0 0 5px;font-weight:600}
    .br-resources h3{font-size:14px;margin:18px 0 0;font-weight:600}
    .br-resources p{font-size:13px;margin:3px 0;opacity:.78}
    .br-resources .br-row,.br-resources .br-top,.br-resources .br-edit{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
    .br-resources .br-top{justify-content:space-between}
    .br-resources .br-row{border-bottom:1px solid var(--line);padding:10px 0;font-size:14px}
    .br-resources .br-name{flex:1 1 125px}
    .br-resources small{font-size:12px;opacity:.75}
    .br-resources .br-set{color:var(--blue);opacity:1}
    .br-resources button,.br-resources input{font:inherit;font-size:13px;background:transparent;color:inherit;border:1px solid var(--line);border-radius:7px;padding:5px 12px}
    .br-resources input{flex:1 1 150px;min-width:0;padding:7px 10px}
    .br-resources button{cursor:pointer}
    .br-resources button:hover{background:color-mix(in srgb,currentColor 7%,transparent)}
    .br-resources button:disabled{opacity:.5;cursor:default}
    .br-resources button:focus-visible,.br-resources input:focus{outline:2px solid var(--blue);outline-offset:2px}
    .br-resources .br-save,.br-resources .br-save:hover{background:#305dd4;color:white;border-color:transparent}
    .br-resources .br-edit{width:100%;font-size:13px}
    .br-resources .br-message{font-size:13px;color:var(--blue);padding:6px 0}
    .br-resources .br-error{color:light-dark(#b3352d,#ff9d90)}
    .br-resources details{margin-top:17px;font-size:13px}
    .br-resources summary{cursor:pointer}
    .br-resources a{color:var(--blue);text-decoration:underline;text-underline-offset:3px}
  `
  const zh = () => !String(ctx.locale.getSnapshot().active).startsWith('en')
  function ResourcePage({ remote }) {
    const [info, setInfo] = useState(null)
    const [edit, setEdit] = useState(null)
    const [message, setMessage] = useState('')
    const [error, setError] = useState(false)
    const [busy, setBusy] = useState(false)
    const input = useRef(null)
    const active = useRef(0)
    const local = zh()
    const t = (a,b) => local ? a : b
    const btn = (label, action, props = {}) => h('button', { type:'button', disabled:busy, onClick:action, ...props }, label)
    function note(value, failed=false) { setMessage(value); setError(failed) }
    async function send(request) {
      const token = ++active.current
      setBusy(true)
      try {
        if (remote.$host?.isLoopback === false) throw Error()
        const result = await remote.bearRetrieval.change(request)
        if (active.current !== token) return
        if (!result.ok || !result.value) throw Error()
        const data = result.value
        if (data.error === 'invalid') return note(t('检查输入，每次只填一项。','Check the value. Enter one item at a time.'),true)
        if (data.error === 'conflict') {
          setEdit(null)
          setInfo(null)
          return note(t('配置已在另一窗口更改，请刷新后重试。','Changed elsewhere. Refresh and try again.'),true)
        }
        if (data.error || !Array.isArray(data.configured)) throw Error()
        setInfo(data)
        setEdit(null)
        note(request.op === 'status' ? '' : request.op === 'revoke'
          ? t('已撤销。以后首次需要付费时再询问，密钥已保留。','Revoked. Keys are unchanged. The next paid use requires confirmation.')
          : request.op === 'remove'
          ? t('已移除本页保存的值。原有环境变量或 .env 仍可能生效。','Removed here. Existing environment settings may still apply.')
          : t('已保存。可在「文献调研」用「环境体检」核对实际来源。','Saved for the next run. No network check was sent.'))
      } catch {
        if (active.current === token) {
          setInfo(null)
          setEdit(null)
          note(t('无法安全访问本机配置。请在本机 DSH 中打开，或检查个人目录权限。仍可使用公开来源。','Local configuration is unavailable. Use local DSH or check file permissions. Public search is still available.'),true)
        }
      } finally { if (active.current === token) setBusy(false) }
    }
    const refresh = () => send({op:'status'})
    useEffect(() => { refresh(); return () => { active.current++ } }, [])
    function commit(key, removing) {
      const request = {op:removing?'remove':'save',key,revision:info.revision}
      if (!removing) {
        request.value = input.current.value.trim()
        try { resourceRequest(request) } catch {
          note(key==='CROSSREF_MAILTO'?t('请填写有效联系邮箱。','Enter a valid contact email.'):t('请只填一个密钥，不含空格或逗号。','Enter a single key without spaces or commas.'),true)
          return
        }
        input.current.value = ''
      }
      return send(request)
    }
    const signup = {
      BOHR_ACCESS_KEY:'https://www.bohrium.com/settings/account',
      NCBI_API_KEY:'https://www.ncbi.nlm.nih.gov/account/settings/',
      OPENALEX_API_KEY:'https://openalex.org/settings/api',
      S2_API_KEY:'https://www.semanticscholar.org/product/api#api-key-form',
      EXA_API_KEY:'https://dashboard.exa.ai/api-keys',
      PARALLEL_API_KEY:'https://platform.parallel.ai/'
    }
    function row([key,cn,en]) {
      const name = t(cn,en), saved = info.configured.includes(key), env = info.environment.includes(key)
      const opened = edit?.key===key, removing = opened && edit.removing
      const begin = removing => { note(''); setEdit({key,removing}) }
      const status = env ? t('环境变量优先','Environment override') : saved ? t('已保存','Saved') : t('本页未设置','Not set here')
      return h('div',{key, className:'br-row','data-resource':key},
        h('span',{className:'br-name'},name),
        h('small',{className:(saved || env)?'br-set':''},status),
        !opened && btn(saved?t('更换','Replace'):t('设置','Set'),()=>begin(false),{disabled:busy||!!edit}),
        !opened && saved && btn(t('移除','Remove'),()=>begin(true),{disabled:busy||!!edit}),
        opened && h('div',{className:'br-edit'},
          removing ? h('span',null,t('移除此处的配置？','Remove the saved value?')) :
            h('input',{type:'password',autoComplete:'new-password',spellCheck:false,ref:input,autoFocus:true,
              'aria-label':name, placeholder:key==='CROSSREF_MAILTO'?t('联系邮箱','Contact email'):t('输入密钥','Enter key'),
              onKeyDown:e=>{if(e.key==='Enter'&&!busy&&!e.nativeEvent.isComposing){e.preventDefault();commit(key,false)}}}),
          btn(removing?t('确认移除','Confirm removal'):t('保存','Save'),()=>commit(key,removing),{className:'br-save'}),
          btn(t('取消','Cancel'),()=>{setEdit(null);note('')}),
          !removing && key==='CROSSREF_MAILTO' && h('p',null,t('此邮箱也可能随检索请求发给 PubMed、OpenAlex 等文献库。','This contact email may also be sent to PubMed, OpenAlex and other sources.')),
          !removing && signup[key] && h('a',{href:signup[key],target:'_blank',rel:'noopener noreferrer'},t('获取密钥 ↗','Get a key ↗'))),
        message && edit?.key===key && h('div',{className:'br-message br-error',role:'alert'},message))
    }
    function group(id,title,hint) {
      return h('section',null,h('h3',null,title),h('p',null,hint),resources.filter(r=>r[3]===id).map(row))
    }
    return h('section',{className:'br-resources'},
      h('style',null,css),
      h('div',{className:'br-top'},h('h2',null,t('检索资源与密钥','Search sources and keys')),btn(t('刷新','Refresh'),refresh,{disabled:busy||!!edit})),
      h('p',null,t('同一系统账户下的新版 Skills 可自动读取。模型密钥请在「模型」中配置。','Shared with updated Skills on this account. Configure the model separately in DSH.')),
      h('p',null,t('密钥以明文保存在本机个人文件中，保存时不联网验证。','Saved as plaintext in a personal file on this computer. Saving does not contact the provider.')),
      !edit && message && h('div',{className:'br-message'+(error?' br-error':''),role:error?'alert':'status'},message),
      info && h(React.Fragment,null,
        group('bohr',t('玻尔文献检索','Bohrium literature'),t('需要玻尔 CLI。已登录且可用时可跳过。','Skip if your Bohrium CLI is already signed in.')),
        group('open',t('公开文献库','Public sources'),t('可以直接使用公开来源。需要提高检索额度时，再填写对应的密钥或邮箱。','Start without a key. Add one only if you need more capacity.')),
        group('paid',t('付费增强','Paid enrichment'),t('追踪论文版本时按服务商套餐计费。首次确认后，DSH 和 Skills 可自动使用现在及以后配置的 Exa 和 Parallel。','Billed by the provider. One approval covers current and future Exa and Parallel keys for paper tracking in DSH and Skills.')),
        h('div',{className:'br-row',role:'status','data-consent':info.paid?.state},
          h('span',{className:'br-name'},info.paid?.state==='enabled'
            ? t('已允许自动使用','Automatic use enabled') : info.paid?.state==='ask'
              ? t('首次付费时询问一次','Ask once before first paid use') : t('无法核对授权，已暂停付费','Approval unavailable. Paid requests paused.')),
          info.paid?.state==='enabled' && btn(t('撤销授权','Revoke approval'),()=>send({op:'revoke',id:info.paid.id}),{disabled:busy||!!edit})),
        h('details',null,h('summary',null,t('保存位置与读取顺序','Storage and precedence')),
          h('p',null,t('本页只显示这里保存的值和宿主环境变量的状态，不读取原有 .env。保存位置为','Local plaintext file. Saved values are never displayed.'),' ',
            h('code',null,(info.custom?'$BEAR_STATE_DIR':'~/.bear-research')+'/retrieval-keys.json')),
          h('p',null,t('优先读取环境变量和指定的配置文件，再读取这里保存的值，最后尝试原有 .env。此页不修改 .env。用「文献调研」里的「环境体检」核对实际来源。','Environment and explicit files take precedence, then these values, then existing .env files. Check setup in Research to see effective sources.')))))
  }
  ctx.inject(['remote'], async scope => {
    await scope.remote.$mount(credentialRemote())
    scope.inject(['remote.bearRetrieval'], mount => mount.slots.register({ name:'settings.section', id:'bear-retrieval',
      label:()=>zh()?'检索资源与密钥':'Search sources and keys',order:66,locale:ns,inject:()=>({ remote:mount.remote }) },ResourcePage))
  })
}
