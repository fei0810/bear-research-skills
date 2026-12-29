'use strict';
document.addEventListener('DOMContentLoaded',()=>{
 const doc=document, one=s=>doc.querySelector(s),all=s=>[...doc.querySelectorAll(s)];
 const inline=one('#toggle-word-inline');if(inline)inline.disabled=false;
 function markGroup(btn,group){group.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)))}
 async function copy(btn,node){
   const text=node.innerText.trim();let ok=false;
   try{await navigator.clipboard.writeText(text);ok=true}
   catch{let r=doc.createRange();r.selectNodeContents(node);const sel=getSelection();sel.removeAllRanges();sel.addRange(r)}
   let status=btn.nextElementSibling;
   if(!status?.classList.contains('kb-copy-feedback')){status=doc.createElement('span');status.className='kb-copy-feedback';status.setAttribute('role','status');btn.after(status)}
   status.textContent=ok?'已复制':'已选中，请手动复制';clearTimeout(btn._kbTimer);btn._kbTimer=setTimeout(()=>status.textContent='',2400)
 }
 window.kbCopy=copy;
});
document.addEventListener('DOMContentLoaded',()=>{
 const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 if(location.protocol==='file:')all('a.kb-sign[href="./"]').forEach(a=>a.addEventListener("click",e=>{e.preventDefault();scrollTo(0,0)}));
 function group(nodes,action){nodes.forEach((btn,i)=>btn.onclick=()=>{nodes.forEach(b=>b.setAttribute('aria-pressed',String(btn===b)));action(btn,i)})}
 if(one('#edit1')){
  const texts=['#original','#revised','#why'].map(s=>one(s));
  const a=texts.map(n=>n.textContent),b=['关于初稿反馈事宜，还请各位同事在本周五下午三点前将意见以批注形式写在文档中，以便后续进行汇总。','请大家在周五下午三点前把意见批注在初稿上，方便我汇总。','先说截止时间，再说在哪里写意见。收件人读完就知道下一步做什么。'];
  group(all('.edits button'),(_,i)=>texts.forEach((n,j)=>n.textContent=[a,b][i][j]));
  group([one('#shortBtn'),one('#fullBtn')],(_,i)=>{one('#panelShort').hidden=i===1;one('#panelLong').hidden=i===0});
  one('#panelLong').hidden=true;
  for(let k of ['Long','Short'])one('#copy'+k).onclick=e=>window.kbCopy(e.target,one('#'+k.toLowerCase()));
 }
 group(all('[data-profile]'),b=>{
   all('#dsh .cmd-box').forEach(n=>{let c=n.querySelector('code'),btn=n.querySelector('button');c.textContent=c.textContent.replace(/--profile (desktop|web)/g,'--profile '+b.dataset.profile);btn.dataset.copy=c.textContent;if(btn.dataset.origLabel)btn.textContent=btn.dataset.origLabel})
 })
});
document.addEventListener('loadedmetadata',e=>{
 const v=e.target;
 if(v.tagName!=='VIDEO'||!v.currentSrc.includes('/clips/')||location.protocol==='file:')return;
 v.querySelectorAll('track[data-kb]').forEach(t=>t.remove());let t=document.createElement('track');
 t.dataset.kb='1';t.kind='captions';t.label='简体中文';t.srclang='zh';t.src=v.currentSrc.split('?')[0].replace(/\.mp4$/,'.vtt');v.appendChild(t)
},true);
