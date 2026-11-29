// ---------- Hasta güvenliği: Jira items and CM screens whose error can cost a life or directly harm the patient's health. Data: data/jira_risk.js
// (JRISK item, SRISK screen view: ["K", reason, [test checks], hash] critical | ["-", "", [], hash] not critical; SRISK_L view -> item keys),
// written by core/tools/jira_risk.py. Only H Çok kritik and K Kritik are shown: one scope at a time, filters (level, project, business unit, screen, text).
let HGR={},HGS={},HGL={};
const HGLV=[['H','Çok kritik','#ef4444'],['K','Kritik','#f97316']],HGC='#ef4444',hgLv=c=>HGLV.find(x=>x[0]===c);
const hgKi=k=>!!hgLv((HGR[k]||[])[0]),hgKs=v=>!!hgLv((HGS[v]||[])[0]),hgRk=c=>c==='H'?0:1;
const hgF={sc:'',lv:'',app:'',bu:'',scr:'',q:'',t:'m'},hgOpen={};
const hgK={};      // item -> screen views
onData('jr',()=>{HGR=typeof JRISK!=='undefined'?JRISK:{};HGS=typeof SRISK!=='undefined'?SRISK:{};HGL=typeof SRISK_L!=='undefined'?SRISK_L:{};
  for(const [v,ks] of Object.entries(HGL))for(const k of ks)(hgK[k]=hgK[k]||[]).push(v)});
const hgTitle=v=>{const s=typeof scrByV!=='undefined'&&scrByV.get(v);return s?s.ts[0]:v.replace(/^Views\//,'').replace(/\.cshtml$/,'')};
const hgTip=r=>`<b>Hasta güvenliği: ${hgLv(r[0])[1]}${r[4]?` · ${r[4]}/10`:''}</b><div>${esc(r[1])}</div>${(r[2]||[]).length?`<ul class="hg-tl">${r[2].map(c=>`<li>${esc(c)}</li>`).join('')}</ul>`:''}`;
// the small badge on a Jira item card, critical items only (jira.js calls it when this file is loaded)
window.jrRb=k=>{if(!hgKi(k))return '';const r=HGR[k],[,n,c]=hgLv(r[0]);
  return `<span class="hg-b" style="--hc:${c}" data-ttw="460px" data-tth="${esc(hgTip(r))}" title="${esc(n+': '+r[1])}">✚ ${n}${r[4]?` ${r[4]}`:''}</span>`};
const hgPill=c=>{const [,n,col]=hgLv(c);return `<span class="hg-p" style="--hc:${col}">${n}</span>`};
const hgSc=r=>r[4]||0,hgScB=r=>hgSc(r)?`<span class="hg-s" style="--hc:${hgLv(r[0])[2]}" title="Risk puanı (10 üzerinden)"><b>${hgSc(r)}</b>/10</span>`:'';
(()=>{const st=document.createElement('style');st.textContent=`
.hg-b{--hc:${HGC};font-size:12px;font-weight:700;color:var(--hc);border:1px solid color-mix(in srgb,var(--hc) 60%,var(--line));background:color-mix(in srgb,var(--hc) 10%,transparent);border-radius:999px;padding:1px 8px;cursor:help;white-space:nowrap}
details.jr-t>summary>.hg-b{order:2}
.hg-s{--hc:${HGC};font-size:12px;color:var(--mute);white-space:nowrap;min-width:38px}.hg-s b{font-size:15px;color:var(--hc)}
.hg-tl{margin:6px 0 0 16px;padding:0}.hg-tl li{margin:2px 0}
.hg-top{display:flex;flex-wrap:wrap;gap:10px;margin:10px 0 14px}
.hg-n{--hc:${HGC};display:inline-flex;align-items:baseline;gap:8px;border:1px solid color-mix(in srgb,var(--hc) 55%,var(--line));background:color-mix(in srgb,var(--hc) 9%,var(--panel));border-radius:10px;padding:10px 18px;cursor:pointer;color:var(--ink);font:inherit}
.hg-n.on{box-shadow:0 0 0 2px var(--hc)}.hg-n span{font-size:13px;font-weight:700;color:var(--hc)}
.hg-p{--hc:${HGC};display:inline-block;min-width:54px;text-align:center;font-size:12px;font-weight:700;color:#11161e;background:var(--hc);border-radius:6px;padding:2px 8px;white-space:nowrap}.hg-n b{font-size:30px;line-height:1.1}.hg-n i{font-style:normal;font-size:13px;color:var(--mute)}
.hg-r{--hc:${HGC};border:1px solid var(--line);border-left:4px solid var(--hc);border-radius:8px;background:var(--panel);margin:0 0 6px}
.hg-r>summary{display:flex;gap:10px;align-items:center;padding:7px 10px;cursor:pointer;list-style:none}.hg-r>summary::-webkit-details-marker{display:none}
.hg-r>summary .hg-ti{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.hg-r>summary .n{font-size:12px;color:var(--mute);white-space:nowrap}
.hg-in{padding:2px 14px 10px 24px;font-size:13px}.hg-in p{margin:4px 0}.hg-in ul{margin:4px 0 6px 18px;padding:0}.hg-in h5{margin:8px 0 2px;font-size:12px;color:var(--mute);font-weight:600}
.hg-ch{display:flex;flex-wrap:wrap;gap:6px}.hg-ch a{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:1px 9px;text-decoration:none;color:var(--ink)}.hg-ch a:hover{border-color:var(--app)}
.hg-k{font-weight:700;text-decoration:none;color:color-mix(in srgb,var(--app) 70%,#fff);white-space:nowrap}
@media (max-width:760px){.hg-in{padding-left:14px}.hg-r>summary .n{display:none}}`;document.head.appendChild(st)})();
function hgView(){
  const sec=$('#v-hg'),J=typeof JIRA!=='undefined'?JIRA:{items:[],site:''},{scopes}=jrScope(J);
  const scope=scopes.includes(hgF.sc)?hgF.sc:(scopes.includes(JIRA.scope)?JIRA.scope:scopes[scopes.length-1]||'');
  const apps=x=>[].concat(x.app||[]),q=lc(hgF.q.trim());
  const all=J.items.filter(x=>x.publish===scope&&x.status!=='Declined'&&(!hgF.app||apps(x).includes(hgF.app))&&(!hgF.bu||(x.bu||'Belirtilmemiş')===hgF.bu));
  const inSc=J.items.filter(x=>x.publish===scope&&x.status!=='Declined'&&hgKi(x.key)),base=all.filter(x=>hgKi(x.key));
  // critical screens of the scope: a critical screen any (filtered) item of the scope touches; critical items first
  const scrMap=new Map();for(const x of all)for(const v of hgK[x.key]||[])if(hgKs(v)){if(!scrMap.has(v))scrMap.set(v,[]);scrMap.get(v).push(x)}
  for(const xs of scrMap.values())xs.sort((a,b)=>hgKi(b.key)-hgKi(a.key)||a.key.localeCompare(b.key,'tr',{numeric:true}));
  const lvI=k=>HGR[k][0],lvS=v=>HGS[v][0];
  const items=base.filter(x=>(!hgF.lv||lvI(x.key)===hgF.lv)&&(!hgF.scr||(hgK[x.key]||[]).includes(hgF.scr))&&(!q||lc(x.key+' '+x.title+' '+(x.module||'')+' '+HGR[x.key][1]).includes(q)))
    .sort((a,b)=>hgRk(lvI(a.key))-hgRk(lvI(b.key))||hgSc(HGR[b.key])-hgSc(HGR[a.key])||a.key.localeCompare(b.key,'tr',{numeric:true}));
  const scrs=[...scrMap.entries()].filter(([v])=>(!hgF.lv||lvS(v)===hgF.lv)&&(!hgF.scr||v===hgF.scr)&&(!q||lc(hgTitle(v)+' '+v+' '+HGS[v][1]).includes(q))).sort((a,b)=>hgRk(lvS(a[0]))-hgRk(lvS(b[0]))||hgSc(HGS[b[0]])-hgSc(HGS[a[0]])||b[1].length-a[1].length);
  const bus=[...new Set(inSc.map(x=>x.bu||'Belirtilmemiş'))].sort((a,b)=>a.localeCompare(b,'tr'));
  const scrOpts=[...scrMap.keys()].sort((a,b)=>hgTitle(a).localeCompare(hgTitle(b),'tr'));
  const chk=r=>(r[2]||[]).length?`<h5>Test ederken</h5><ul>${r[2].map(c=>`<li>${esc(c)}</li>`).join('')}</ul>`:'';
  const itemRow=x=>{const r=HGR[x.key],sv=(hgK[x.key]||[]).filter(hgKs);
    return `<details class="hg-r" style="--hc:${hgLv(r[0])[2]}" data-hk="${esc(x.key)}"${hgOpen[x.key]?' open':''}><summary>${hgPill(r[0])}${hgScB(r)}${jrKey(x.key,` class="hg-k" title="${esc(jtTip(x.key))}"`)}<span class="hg-ti" title="${esc(x.title)}">${esc(x.title)}</span>${apps(x).map(a=>`<span class="jr-pre" style="--pc:${(JRP[a]||['',''])[1]}">${esc((JRP[a]||[a])[0])}</span>`).join('')}<span class="n">${esc(x.bu||'')} · ${esc(x.status||'')}</span></summary>
      <div class="hg-in"><p>${esc(r[1])}</p>${chk(r)}${sv.length?`<h5>Riskli ekranlar</h5><div class="hg-ch">${sv.map(v=>`<a href="#" data-hgs="${esc(v)}" title="${esc(v)}">${esc(hgTitle(v))}</a>`).join('')}</div>`:''}
      <div class="hg-ch" style="margin-top:8px"><a href="#" data-hgj="${esc(x.key)}">Maddeyi aç</a></div></div></details>`};
  const scrRow=([v,xs])=>{const r=HGS[v];
    return `<details class="hg-r" style="--hc:${hgLv(r[0])[2]}" data-hk="${esc(v)}"${hgOpen[v]?' open':''}><summary>${hgPill(r[0])}${hgScB(r)}<span class="hg-ti" title="${esc(v)}"><b>${esc(hgTitle(v))}</b></span><span class="n">${xs.length} madde${xs.some(x=>hgKi(x.key))?` · ${xs.filter(x=>hgKi(x.key)).length} riskli`:''}</span></summary>
      <div class="hg-in"><p>${esc(r[1])}</p>${chk(r)}<h5>${esc(scope)} maddeleri</h5><div class="hg-ch">${xs.map(x=>`<a href="#" data-hgj="${esc(x.key)}" title="${esc(x.title)}"${hgKi(x.key)?` style="border-color:${hgLv(HGR[x.key][0])[2]};color:${hgLv(HGR[x.key][0])[2]}"`:''}>${esc(x.key)}</a>`).join('')}</div>
      <div class="hg-ch" style="margin-top:8px">${typeof scrHasView==='function'&&scrHasView(v)?`<a href="#" data-scrv="${esc(v)}">Ekran ⇄ Tablo'da aç</a>`:''}<a href="#" data-hgf="${esc(v)}">Bu ekranın maddeleri</a></div></div></details>`};
  sec.innerHTML=`<div class="bar"><select id="hgsc">${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select>
    <span class="fm-vw" role="group" aria-label="Liste"><button type="button" data-hgt="m"${hgF.t==='m'?' class="on"':''}>Maddeler (${items.length})</button><button type="button" data-hgt="e"${hgF.t==='e'?' class="on"':''}>Ekranlar (${scrs.length})</button></span>
    <select id="hgapp">${fo('','Tüm projeler',hgF.app)}${Object.entries(JRP).map(([a,[n]])=>fo(a,n,hgF.app)).join('')}</select>
    <select id="hgbu">${fo('','Tüm iş birimleri',hgF.bu)}${bus.map(b=>fo(b,b,hgF.bu)).join('')}</select>
    <select id="hgscr">${fo('','Tüm ekranlar',hgF.scr)}${scrOpts.map(v=>fo(v,hgTitle(v),hgF.scr)).join('')}</select>
    <input type="text" id="hgq" placeholder="Madde, ekran ya da gerekçe ara…" value="${esc(hgF.q)}">${clrBtn('hgclr')}</div>
    <div class="hg-top">${HGLV.map(([c,n,col])=>`<button type="button" class="hg-n${hgF.lv===c?' on':''}" style="--hc:${col}" data-hgl="${c}"><span>${n}</span><b>${base.filter(x=>lvI(x.key)===c).length}</b><i>madde</i> · <b>${[...scrMap.keys()].filter(v=>lvS(v)===c).length}</b><i>ekran</i></button>`).join('')}</div>
    <div id="hgl">${hgF.t==='m'?(items.map(itemRow).join('')||'<p class="note">Uyan madde yok.</p>'):(scrs.map(scrRow).join('')||'<p class="note">Uyan ekran yok.</p>')}</div>`;
  $('#hgsc').onchange=e=>{hgF.sc=e.target.value;hgF.scr='';render()};
  $('#hgapp').onchange=e=>{hgF.app=e.target.value;render()};$('#hgbu').onchange=e=>{hgF.bu=e.target.value;render()};$('#hgscr').onchange=e=>{hgF.scr=e.target.value;render()};
  typed('hgq',v=>hgF.q=v);
  $('#hgclr').onclick=()=>{Object.assign(hgF,{lv:'',app:'',bu:'',scr:'',q:''});render()};
  sec.querySelectorAll('[data-hgl]').forEach(b=>b.onclick=()=>{hgF.lv=hgF.lv===b.dataset.hgl?'':b.dataset.hgl;render()});
  sec.querySelectorAll('[data-hgt]').forEach(b=>b.onclick=()=>{hgF.t=b.dataset.hgt;render()});
  sec.querySelectorAll('details.hg-r').forEach(d=>d.ontoggle=()=>{hgOpen[d.dataset.hk]=d.open});
  sec.querySelectorAll('[data-hgs]').forEach(a=>a.onclick=e=>{e.preventDefault();hgF.t='e';hgF.scr=a.dataset.hgs;hgOpen[a.dataset.hgs]=true;render()});
  sec.querySelectorAll('[data-hgf]').forEach(a=>a.onclick=e=>{e.preventDefault();hgF.t='m';hgF.scr=a.dataset.hgf;render()});
  sec.querySelectorAll('[data-hgj]').forEach(a=>a.onclick=e=>{e.preventDefault();jrF.q=a.dataset.hgj;go('jira')});
}
GRP.hg='jr';VIEWS.hg=hgView;SHORT['#hasta-guvenligi']='hg';
HOOK.state.hg=()=>({sc:hgF.sc,lv:hgF.lv,ap:hgF.app,bu:hgF.bu,sv:hgF.scr,q:hgF.q,t:hgF.t});
HOOK.load.hg=g=>Object.assign(hgF,{sc:g('sc'),lv:g('lv'),app:g('ap'),bu:g('bu'),scr:g('sv'),q:g('q'),t:g('t')||'m'});
