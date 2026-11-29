// ---------- live page (user's decision, 16.11.2026: the page is never static). One event stream from the API (GET olaylar, Server-Sent Events)
// brings what changed on the server at once: each message is JSON {name: data} (isler: the jobs' states, surum: the published version,
// surum.json). liveOn(name, f) runs f(data) on each. When the stream cannot be opened (no EventSource, a proxy that holds it, the API refuses it)
// the same answer is read every 3 s (olaylar?tek=1); a page without the API reads surum.json beside it every 30 s. While the page is hidden
// nothing is open; when it is seen again the stream opens and the server sends the present state first.
const LIVE={api:((document.querySelector('meta[name="atlas-api"]')||{}).content||'').replace(/^\/\*API\*\/$/,''),on:{},last:{},es:null,t:0,noEs:0};
const PAGE_VER=((document.querySelector('meta[name="atlas-ver"]')||{}).content||'').replace(/^\/\*VER\*\/$/,'');
// a late listener gets the last message at once (the server sends a state only when it changes)
function liveOn(ev,f){(LIVE.on[ev]=LIVE.on[ev]||[]).push(f);
  if(ev in LIVE.last)try{f(LIVE.last[ev])}catch(e){console.error(e)}liveStart()}
function liveFire(ev,d){LIVE.last[ev]=d;for(const f of LIVE.on[ev]||[])try{f(d)}catch(e){console.error(e)}}
function liveMsg(e){let o;try{o=JSON.parse(e.data)}catch(_){return}LIVE.got=1;if(o&&typeof o==='object')for(const [ev,d] of Object.entries(o))liveFire(ev,d)}
function liveStop(){if(LIVE.es){LIVE.es.close();LIVE.es=null}clearTimeout(LIVE.t);LIVE.t=0}
function livePoll(){clearTimeout(LIVE.t);LIVE.t=setTimeout(()=>{LIVE.t=0;liveStart()},LIVE.api?3000:30000);
  (LIVE.api?fetch(LIVE.api+'olaylar?tek=1',{cache:'no-store'}).then(r=>r.ok?r.json():null):fetch('surum.json',{cache:'no-store'}).then(r=>r.ok?r.json().then(v=>({surum:v})):null))
    .then(o=>{if(o&&!document.hidden)for(const [ev,d] of Object.entries(o))liveFire(ev,d)}).catch(()=>{})}
function liveStart(){if(document.hidden||LIVE.es||LIVE.t||location.protocol==='file:')return;
  if(!LIVE.api||!window.EventSource||LIVE.noEs)return livePoll();
  const es=LIVE.es=new EventSource(LIVE.api+'olaylar');LIVE.got=0;es.onmessage=liveMsg;
  const off=()=>{if(LIVE.es!==es)return;liveStop();LIVE.noEs=1;livePoll()};
  setTimeout(()=>{if(LIVE.es===es&&!LIVE.got)off()},6000);     // nothing in 6 s (a proxy that holds the stream): read it every 3 s instead
  es.onerror=()=>{if(es.readyState===2)off()}}                 // closed for good (refused, or not a stream): the same
document.addEventListener('visibilitychange',()=>{if(document.hidden)liveStop();else liveStart()});

// a newer published version: a group's newer data file is loaded into the open page (the code stays); a new page (its code changed) is offered
// with the "Yeni sürüm" button, since its data may not fit this page's code
const DATA_RL={};
function dataReload(g,u){DATA_FILES[g]=u;if(!DATA_OK[g]){delete DATA_Q[g];return}     // not loaded yet: its first load takes the new file
  if(DATA_RL[g])return;DATA_RL[g]=1;const s=document.createElement('script');s.src=u;s.dataset.g=g;
  s.onload=()=>{DATA_RL[g]=0;DATA_URL[g]=u;document.querySelectorAll(`script[data-g="${g}"]`).forEach(x=>{if(x!==s)x.remove()});
    dataGraph(g);for(const f of DATA_ALL[g]||[])try{f()}catch(e){console.error(e)}
    dataRedraw(g);if(DATA_FILES[g]!==u)dataReload(g,DATA_FILES[g])};
  s.onerror=()=>{DATA_RL[g]=0;s.remove()};document.head.appendChild(s)}
// the tabs that read the group: the open one is drawn again (after its input is left, so typing is not cut), the others when they are opened
function dataRedraw(g){const vs=Object.keys(VIEWS).filter(v=>grpOf(v)===g||(DATA_VDEP[v]||[]).includes(g));
  for(const v of vs){const s=document.getElementById('v-'+(SECV[v]||v));if(s&&s.dataset.ready)s.dataset.ready=''}
  if(!vs.includes(view))return;const a=document.activeElement;
  if(a&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)&&a.closest('main')){if(!a.dataset.rd){a.dataset.rd=1;a.addEventListener('blur',()=>{delete a.dataset.rd;if(vs.includes(view))render()},{once:true})}return}
  render()}
function verNew(){if($('#tver'))return;const b=document.createElement('button');b.type='button';b.id='tver';b.title='Açık sekme ve filtreler korunur';
  b.innerHTML='<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/></svg>Sayfanın yeni sürümü yayınlandı · <b>Yenile</b>';
  b.onclick=()=>location.reload();document.body.append(b)}
liveOn('surum',v=>{if(!v||typeof v!=='object')return;
  if(v.kod&&PAGE_VER&&v.kod!==PAGE_VER){verNew();return}
  for(const [g,u] of Object.entries(v.veri||{}))if(DATA_FILES[g]&&(DATA_URL[g]||DATA_FILES[g])!==u)dataReload(g,u)});
