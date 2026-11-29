// ---------- Jira maddeleri: a fifth area beside the four apps. One card per item: key (opens Jira), title, people, a folded description,
// and what it touched, either as columns (Liste) or as a drawn chain like the other tabs (Harita: ekran -> kod -> prosedür -> tablo, via
// flow()); procedures and tables say whether the item created or changed them; the scripts run for the item are listed. Data: domains/medical/shared/jira/data/jira_items.js
const jrGo={};     // open stage / person groups in Maddeler
const jrF={q:'',off:[],soff:[],me:''},jrOpen={};     // me: Bana atanan / Yer aldığım / Tümü ('' = the person's default; jira_ekle.js jrKim)
// difficulty of the asked work per item (JIRA_ZOR, core/tools/jira_difficulty.py): [1-10, reason]; badge on the card, reason on hover
const jrZ=k=>(typeof JIRA_ZOR!=='undefined'&&JIRA_ZOR[k])||null,jrZn=k=>(jrZ(k)||[0])[0];
const jrZb=k=>{const z=jrZ(k);return z?`<span class="jr-zor" data-z="${z[0]}" data-ttw="420px" data-tth="${esc(`<b>Zorluk ${z[0]}</b><div>${esc(z[1])}</div>`)}" title="Zorluk ${z[0]}: ${esc(z[1])}">◆${z[0]}</span>`:''};
// workflow steps in order with their colour; the tick boxes hide items in that step (a step not in the list counts as its own name)
const JRST=[['Planning','#f472b6'],['In Analysis','#f472b6'],['Waiting for Development','#22d3ee'],['In Progress','#22d3ee'],['Code Review','#22d3ee'],['Unit Test','#22d3ee'],['Fail Test','#22d3ee'],['Test','#86efac'],['UAT','#16a34a'],['PRELIVE','#c4b5fd'],['Done','#8b5cf6']];
document.addEventListener('click',e=>{if(!e.target.isConnected)return;document.querySelectorAll('details.jr-dd[open]').forEach(d=>{if(!d.contains(e.target))d.open=false})});
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;document.querySelectorAll('details.jr-dd[open]').forEach(d=>{d.open=false;const s=d.querySelector('summary');if(s&&d.contains(document.activeElement))s.focus()})});
// projects: prefix and colour of each item's card; the tick boxes above the list hide a project's items
// a row belongs to a side project when its text names it
const JRX={en:/E-?Nab[ıi]z|ENABIZ/i,mm:/\bMM\b|MM_|Demo\.MM/,ad:/CM Admin|KLINIK_ADM/,cm:/AtlasPlus|KLINIK/};
const jrDb=n=>{const p=String(n).split('.');if(p.length<2||/\s/.test(n))return esc(n);
  const last=p.pop(),pk=p.length>1||/^PCK|^PACK/.test(p[0])?p.pop():'';
  return `<span class="jr-db">${p.map(x=>`<i>${esc(x)}.</i><wbr>`).join('')}${pk?`<u>${esc(pk)}</u>.`:''}${!pk&&/^(PCK|PACK)/.test(last)?`<u>${esc(last)}</u>`:`<b>${esc(last)}</b>`}</span>`};
const JRP={cm:['CM','#16bbd8'],en:['E-Nabız','#f472b6'],mm:['MM','#81c784'],ad:['CM Admin','#ffb74d']};
const JRS={yeni:'yeni',değişti:'değişti',okunur:'okunur'};
// Merkez's test runs (shared/jira/data/jira_tests.js, written by server/codemap_api.py): an item Jira has not brought yet is added, an
// item with no hand-made map takes the record's map (a hand-made map is never mixed with it), the runs go under "Testler", newest first;
// a new item's release scope is Merkez's only when Jira already has that scope, else the current one
// a newer Jira data file (canli.js dataReload) runs every onData again: what was built from the old one goes first (this runs before the others)
onData('jr',()=>{jrIx=null;jpWhoM=null});
onData('jr',()=>{if(typeof JIRA==='undefined'||typeof JIRA_TESTS==='undefined')return;
  for(const [k,r] of Object.entries(JIRA_TESTS)){let x=JIRA.items.find(i=>i.key===k);
    if(!x){x={app:r.app||'cm',key:k,title:r.title||k,status:r.status||'Test',publish:r.publish&&JIRA.items.some(i=>i.publish===r.publish)?r.publish:JIRA.scope,dev:[],test:'',screens:[],code:[],procs:[],tables:[],commits:[],scripts:[],note:'Merkez testinden eklendi.'};JIRA.items.push(x)}
    const f=r.fill||{},C=['screens','code','procs','tables'];if(!C.some(c=>(x[c]||[]).length))for(const c of C)if((f[c]||[]).length)x[c]=f[c];
    if(!x.anl&&f.anl)x.anl=f.anl;x.runs=r.runs||[];x.doc=r.doc||null}});
// where a changed file is in the interface, for the tester: {n: the screen's name there (null = not known), w: the menus and screens that
// lead to it}. The UI map names a screen and its parents (its paths carry the repo, the item map's do not: both are cut to Views/, Scripts/
// or src/app/). A script takes the screens that load it (hosts) or the view of its name, a view with no title the screens it is placed in or
// opened from (hosts), an Angular part the screen of its folder, a shared
// frame file is named as one, a view the UI map does not reach takes the title it shows (JIRA_AUTO_T). A title made from the file name
// ("Add Diagnosis") is not a name
let jrUiM=null,jrUiV=null;const jrUiC=new Map(),JRUIS='Ortak sayfa çerçevesi',JRUIF=/(^|\/)(app\.component\.ts|_Layout\.cshtml)$|\/@theme\/|^Scripts\/Base\//;
const jrUiK=p=>String(p).replace(/^.*?(?=(?:Views|Scripts|src\/app)\/)/,'').replace(/\.component\.html$/,'.component.ts'),
  jrUiB=p=>lc(String(p).split('/').pop().replace(/^_|\.(cshtml|js|component\.ts)$/g,'')).replace(/-/g,'');
const jrUiIx=()=>{if(jrUiM)return jrUiM;jrUiM={};if(typeof NV==='undefined')return jrUiM;
  for(const P of Object.values(NV.presets||{})){const g=P.app==='angular'?'en':P.app||'cm',M=jrUiM[g]=jrUiM[g]||{p:new Map(),b:new Map()},N=P.n||[];
    const way=i=>{const r=[];for(let j=N[i][2],c=0;j>=0&&c<20;j=N[j][2],c++)if(N[j][1]!=='kok'||!P.app)r.unshift(N[j][0]);return r.join(' › ')};     // CM: the role comes first
    N.forEach((a,i)=>{if(!a[4]||a[1]==='kok'||a[1]==='dis')return;
      const k=jrUiK(a[4]),b=jrUiB(k),real=lc(a[0].replace(/[\s-]/g,''))!==b||(a[3]||[]).includes(a[0]),o=M.p.get(k);
      if(!o||(!o.n&&real)){const e={n:real?a[0]:null,way:()=>way(i)};M.p.set(k,e);if(real&&!M.b.has(b))M.b.set(b,e)}})}
  return jrUiM};
const jrUi=(p,apps,hosts)=>{const k=jrUiK(p),ck=apps.join()+'|'+k;if(jrUiC.has(ck))return jrUiC.get(ck);
  const b=jrUiB(k),X=jrUiIx(),ng=/^src\/app\//.test(k),A=[...new Set([...apps,'cm','mm','en','ad'])].filter(a=>X[a]&&(ng?a==='en'||a==='ad':a==='cm'||a==='mm'));
  const find=()=>{let at=null;
    for(const a of A){const e=X[a].p.get(k);at=at||e;
      if(a==='cm'&&/^Views\/.*\.cshtml$/i.test(k)){const t=jpScrs(k).filter(n=>lc(n.replace(/[\s-]/g,''))!==b);if(t.length)return {n:t.join(', '),w:e?e.way():''}}
      if(e&&e.n)return {n:e.n,w:e.way()}}
    const v=typeof JIRA_VNA!=='undefined'?JIRA_VNA[k.replace(/\.(js|cshtml|component\.ts)$/,'')]:undefined;
    if(v)return {n:v,w:at?at.way():''};
    if(v==null&&typeof JIRA_VNA!=='undefined'){if(!jrUiV){jrUiV=new Map();for(const [f,n] of Object.entries(JIRA_VNA))if(n&&!jrUiV.has(jrUiB(f)))jrUiV.set(jrUiB(f),n)}     // a screen's view and script share the name
      const n=jrUiV.get(b);if(n)return {n,w:at?at.way():''}}
    if(v===''||JRUIF.test(k))return {n:JRUIS,w:''};
    const ft=typeof JIRA_AUTO_T!=='undefined'&&JIRA_AUTO_T[k];if(ft&&lc(ft.replace(/[\s-]/g,''))!==b)return {n:ft,w:at?at.way():''};     // the title the view itself shows
    if(hosts&&hosts.length){const H=hosts.map(h=>jrUi(h,apps)).filter(u=>u.n&&u.n!==JRUIS),T=[...new Set(H.map(u=>u.n))];
      if(T.length)return {n:T.slice(0,3).join(', ')+(T.length>3?` +${T.length-3}`:''),w:T.length===1?H[0].w:''}}
    if(/\.js$/.test(k))for(const a of A){const e=X[a].b.get(b);if(e)return {n:e.n,w:e.way()}}
    if(ng)for(let d=k.split('/'),n=d.length-1;n>=4;n--){const pre=d.slice(0,n).join('/')+'/';     // a part with no title: the screen of its folder
      for(const a of A)for(const [f,e] of X[a].p)if(e.n&&f.startsWith(pre))
        return {n:e.n+' · '+(/addorupdate|form$|(^|[^a-z])(add|edit|update)([^a-z]|$)/.test(b)?'ekleme / düzenleme':/detail/.test(b)?'detay':'alt bölüm'),w:[e.way(),e.n].filter(Boolean).join(' › ')}}
    return {n:null,w:at?at.way():''}};
  let u;try{u=find()}catch(e){u={n:null,w:''}}jrUiC.set(ck,u);return u};
// an item that still has no map takes the one read from its commits (JIRA_AUTO, core/tools/jira_map.py), and its commit list when it has none.
// A screen row is [name, state, path, way, known]: the name in the interface, or the file name with known = 0
onData('jr',()=>{if(typeof JIRA==='undefined'||typeof JIRA_AUTO==='undefined')return;
  const C=['screens','code','procs','tables'];
  for(const x of JIRA.items){const a=JIRA_AUTO[x.key];if(!a)continue;
    const ch=new Map((a.commits||[]).map(c=>[String(c[1]).slice(0,7),c[5]])),ap=[].concat(x.app);     // a hand-written commit list takes what each commit did
    if(!(x.commits||[]).length)x.commits=a.commits||[];else for(const c of x.commits)if(!c[5])c[5]=ch.get(String(c[1]).slice(0,7));
    if(!C.some(c=>(x[c]||[]).length)){for(const c of C)x[c]=a[c]||[];x.screens=x.screens.map(s=>{const u=jrUi(s[2],ap,s[3]);return [u.n||s[0],s[1],s[2],u.w,u.n?1:0]})}
    x.aff=(a.aff||[]).map(s=>{const u=jrUi(s[1],ap,s[2]);return [u.n||s[0],s[1],u.w,u.n?1:0]});x.affn=a.affn||0}});
const JRTR={GECTI:['Geçti','#16a34a'],KALDI:['Kaldı','#dc2626'],KISMI:['Kısmi','#f59e0b'],TETKIK_EDILEMEDI:['Test edilemedi','#94a3b8']},JRTS={gecti:'✓',kaldi:'✗',kismi:'◐',edilemedi:'–'};
const jrTr=s=>{const t=JRTR[s]||[s,'var(--mute)'];return `<span class="kb jr-tr" style="--sc:${t[1]};color:${t[1]}" title="Son testin sonucu">${esc(t[0])}</span>`};
// the item's two server jobs, on the right of the open card's people row (both only after Unit Test): "Dokümantasyon" (the work written up
// with screenshots: the passed test's, else taken for it; no test needed) and "Testi başlat" (Atlas tests the item on the test patient). Each asks the API, which queues it
// for server/codemap_server.py test-queue; under the button its state while it runs, then its PDF. The API base is the server's setting
// (meta atlas-api, written at map time); a copy without it (local preview) draws no button
const JR_API=((document.querySelector('meta[name="atlas-api"]')||{}).content||'').replace(/^\/\*API\*\/$/,'');
const JR_TST=['Test','UAT','PRELIVE','Done'];     // the test is asked after Unit Test (user's decision, 15.11.2026); the API checks it too
const JRJ={test:{on:'Test ediliyor',fail:'Test yapılamadı',stop:'Test durduruldu',pdf:'Test PDF'},dok:{on:'Hazırlanıyor',fail:'Dokümantasyon yazılamadı',stop:'Dokümantasyon durduruldu',pdf:'Dokümantasyon PDF'}};
const jrDt=d=>{const m=/^(\d{4})-(\d\d)-(\d\d)[ T](\d\d:\d\d)/.exec(d||'');return m?`${m[3]}.${m[2]}.${m[1]} ${m[4]}`:(d||'')};
// a job's PDF: the attachment chip (PDF icon, name, the time it was made)
const jrPdf=(f,j,d)=>/^[\w.-]+\.pdf$/.test(f||'')?`<a class="jr-ek" style="--pc:#f87171" href="shared/jira/tests/pdf/${esc(f)}" target="_blank" rel="noopener" aria-label="${JRJ[j].pdf}" title="${JRJ[j].pdf}${d?' · '+esc(jrDt(d)):''}"><svg viewBox="0 0 24 24" aria-hidden="true">${JREK.find(([x])=>x.test('a.pdf'))[3]}</svg><span>${JRJ[j].pdf}</span>${d?`<em>${esc(jrDt(d))}</em>`:''}</a>${typeof jrJe==='function'?jrJe(f):''}`:'';
// a finished Atlas test has no PDF until it is asked for (user's decision, 21.11.2026): "PDF al" asks the API (test-pdf) and the runner prints
// it from the run's report; how it goes is the job state's pdf_is (the run's record id, hazirlaniyor / bitti / hata), brought by the live
// list. id: the run's record; s: the item's test state (JRJOBS). A page without the API draws nothing
const jrPdfB=(k,id,s)=>{if(!JR_API||!id)return '';const p=s&&s.pdf_is&&s.pdf_is.id===id?s.pdf_is:null,f=s&&s.id===id&&s.pdf||p&&p.durum==='bitti'&&p.pdf;
  if(f)return jrPdf(String(f).split('/').pop(),'test');
  if(p&&p.durum==='hazirlaniyor')return '<span class="jt-b jx-on" style="--c:#38bdf8">PDF hazırlanıyor</span>';
  return `<button type="button" class="lnk jr-act jr-pdfb" onclick="jrPdfAsk(this,'${esc(k)}','${esc(id)}')" title="Test raporu PDF olarak hazırlanır">PDF al</button>${p&&p.durum==='hata'?`<small class="jt-why">${esc(p.hata||'PDF hazırlanamadı.')}</small>`:''}`};
function jrPdfAsk(b,k,id){b.disabled=true;
  fetch(JR_API+'test-pdf/'+encodeURIComponent(k),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})}).then(r=>r.json().then(o=>[r.status,o]))
    .then(([c,o])=>{if(c!==200){b.disabled=false;toast(o.hata||'İstek alınmadı.');return}
      jrJobsStart();if(JRJOBS&&o&&o.key)jrJobsSet(Object.values({...JRJOBS,[k+'|test']:{...(JRJOBS[k+'|test']||{}),...o,is:'test'}}))})     // the state's answer now; the live list brings what follows
    .catch(()=>{b.disabled=false;toast('Sunucuya ulaşılamadı.')})}
// the documentation is out of date when a commit of the item came after it (commit days are dates only: a later day counts)
const jrStale=x=>{const d=String((x&&x.doc||{}).date||'').slice(0,10);return !!d&&(x.commits||[]).some(c=>String(c.slice(1,4).find(v=>/^\d{4}-\d\d-\d\d/.test(v))||'').slice(0,10)>d)};
const jrOld=x=>jrStale(x)?'<span class="jt-b jt-old" style="--c:#fbbf24" title="Güncel değil: dokümantasyondan sonra maddeye commit geldi" aria-label="Güncel değil"><span>Güncel değil</span></span>':'';     // the name in a <span>: Testler > Maddeler draws only a "!" sign
// the stop and retry links of a job (Maddeler card and Testler row); the API checks the state again
const jrBtn=(k,j,act)=>`<button type="button" class="lnk jr-act" onclick="jrAsk(this,'${esc(k)}','${j}','${act}')">${act==='durdur'?'Durdur':'Yeniden dene'}</button>`;
// a job's minutes (Süre): kept in the record when it ends (min), counted from its start while it runs
const jrMin=(a,b)=>{const t=d=>{const m=/^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/.exec(d||'');return m?new Date(+m[1],m[2]-1,+m[3],+m[4],+m[5]).getTime():NaN},n=Math.round(((b?t(b):Date.now())-t(a))/60000);return n>=0?n:null};
const jrDk=n=>n==null||n===''||isNaN(n)?'':n<60?`${n} dk`:`${Math.floor(n/60)} sa${n%60?' '+n%60+' dk':''}`;
const jrDkT=n=>jrDk(n)?`<small class="jr-dk" title="İşin süresi">${jrDk(n)}</small>`:'';
// what is under a button before the API answers: the last run's result and PDF, the documentation's PDF and summary
// who started the job (their Jira sign-in), small next to its PDF; Atlas's own default name is not shown
const jrWho=n=>n&&n!=='Atlas'?`<small class="jr-who" title="Başlatan">${esc(n)}</small>`:'';
const jrTs0=(x,j)=>{if(j==='dok')return x.doc?`<span>${jrPdf(x.doc.pdf,'dok',x.doc.date)}${jrWho(x.doc.by)}${jrDkT(x.doc.min)}${jrOld(x)}</span>`:'';
  const r=(x.runs||[]).at(-1);     // the last run (a test's PDF is made when asked for: the last run may have none yet)
  return r?`<span>${jrTr(r.result)}${jrEks(r)} ${jrPdf(r.pdf,'test',r.date)||`<small>${esc(jrDt(r.date))}</small>${r.source==='atlas'?jrPdfB(x.key,r.id,(JRJOBS||{})[x.key+'|test']):''}`}${r.source==='atlas'?jrWho(r.by):''}${jrDkT(r.min)}</span>`:''};
const jrTsTx=(s,j)=>{if(!s||!s.durum||s.durum==='yok')return null;
  if(s.durum==='sirada')return `<span><span class="kb">Sırada</span> <small>${esc(s.bekliyor||'istendi '+(s.istek||''))}</small> ${jrBtn(s.key,j,'durdur')}</span>`;
  if(s.durum==='calisiyor')return `<span><span class="jt-b" style="--c:#38bdf8">${JRJ[j].on}</span> <small>başladı ${esc(jrDt(s.basla))}</small>${jrClk(s)} ${typeof jxMini==='function'?jxMini(s,j):''} ${jrBtn(s.key,j,'durdur')}</span>`;
  if(s.durum==='hata'||s.durum==='durduruldu')return `<span>${s.durum==='hata'?`<span class="jt-b" style="--c:#f87171">${JRJ[j].fail}</span>`:`<span class="jt-b" style="--c:#94a3b8">${JRJ[j].stop}</span>`} <small>${esc(jrDt(s.bitis))}</small> ${jrBtn(s.key,j,'iste')}</span>${s.hata?`<small class="jt-why">${esc(s.hata)}</small>`:''}${JRTB0[s.key+j]||''}`;   // the last good result stays under it
  const f=String(s.pdf||'').split('/').pop(),x=j==='dok'&&typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===s.key);
  const rr=j==='test'&&s.id&&typeof JIRA!=='undefined'&&((JIRA.items.find(i=>i.key===s.key)||{}).runs||[]).find(r=>r.id===s.id);     // the run's record: the rules' check
  return `<span>${s.sonuc?jrTr(s.sonuc)+jrEks(rr)+' ':''}${jrPdf(f,j,s.bitis)||`<small>${esc(jrDt(s.bitis))}</small>${j==='test'?jrPdfB(s.key,s.id,s):''}`}${jrWho(s.baslatan)}${jrDkT(s.dk!=null?s.dk:jrMin(s.basla,s.bitis))}${x&&x.doc&&String(x.doc.pdf)===f?jrOld(x):''}</span>`};
const JRTB0={};
const jrTsSet=(k,j,h)=>document.querySelectorAll(`.jr-tbs[data-k="${k}"][data-j="${j}"]`).forEach(e=>e.innerHTML=h);
// ---------- live jobs (user's decision, 16.11.2026: the page is not static, no delay): one store of every job's last state (JRJOBS: key|job ->
// state), fed by the page's live stream (canli.js liveOn: the API's isler event, sent at once after a change; read every 3 s when the stream
// cannot be opened; nothing while the page is hidden). A change redraws that job's cells on the page (Maddeler card, Testler) and tells the
// open views (jrJobsOn: Testler, Ekip); a running job's time counts every second in the browser (jrClk)
let JRJOBS=null;const jrJobsOn=new Set(),jrJob={on:0,sig:''};
function jrJobsSet(L){if(!Array.isArray(L))return;const sig=JSON.stringify(L);if(sig===jrJob.sig)return;jrJob.sig=sig;
  const old=JRJOBS||{},js=o=>JSON.stringify(o);JRJOBS=Object.fromEntries(L.filter(s=>s&&s.key).map(s=>[s.key+'|'+s.is,s]));
  for(const [kj,st] of Object.entries(JRJOBS)){if(old[kj]&&js(old[kj])===js(st))continue;const [k,j]=kj.split('|'),h=jrTsTx(st,j);if(h!==null)jrTsSet(k,j,h)}
  for(const kj in old)if(!JRJOBS[kj]){const [k,j]=kj.split('|');jrTsSet(k,j,JRTB0[k+j]||'')}     // a state gone: the page's own record again
  for(const f of jrJobsOn)try{f(old)}catch(e){console.error(e)}}
function jrJobsStart(){if(!JR_API||jrJob.on)return;jrJob.on=1;liveOn('isler',jrJobsSet)}
// a running job's elapsed time, m:ss (h:mm:ss after an hour), from the second it was asked (bas_ts), else from its start minute
const jrT0=s=>s&&s.bas_ts?s.bas_ts*1000:(m=>m?new Date(+m[1],m[2]-1,+m[3],+m[4],+m[5]).getTime():NaN)(/^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/.exec(s&&(s.basla||s.istek)||''));
const jrClkF=t=>{const n=Math.max(0,Math.floor((Date.now()-t)/1000)),h=Math.floor(n/3600),m=Math.floor(n/60)%60,x=String(n%60).padStart(2,'0');return h?`${h}:${String(m).padStart(2,'0')}:${x}`:`${m}:${x}`};
const jrClk=s=>{const t=jrT0(s);return isNaN(t)?'':`<small class="jr-dk jr-clk" data-t0="${t}" title="Geçen süre">${jrClkF(t)}</small>`};
setInterval(()=>{if(!document.hidden)document.querySelectorAll('.jr-clk').forEach(e=>e.textContent=jrClkF(+e.dataset.t0))},1000);
// a job cell drawn: its state from the store (the store's first answer fills every cell on the page)
const jrTsGet=(k,j)=>{jrJobsStart();if(!JRJOBS)return;const h=jrTsTx(JRJOBS[k+'|'+j],j);if(h!==null)jrTsSet(k,j,h)};
// act: iste (start, also "Yeniden dene") or durdur; the Testler tab is asked again after it
// body: what goes with a test ask (the approved plan, the scenario; jira_plan.js); a test ask without it opens the plan window first
function jrAsk(b,k,j,act='iste',body){if(!JR_API)return;
  // the test and the documentation start only with the person's Jira login (user's decision, 16.11.2026; jira_ekle.js jrGiris): without one
  // the login window comes first, then the job
  const jl=act==='iste'&&typeof jrGiris==='function';if(jl&&!jeLogin())return jrGiris(()=>jrAsk(b,k,j,act,body));
  if(j==='test'&&act==='iste'&&!body&&typeof tpOpen==='function')return tpOn()?tpOpen(b,k):jrAsk(b,k,j,act,{});
  b.disabled=true;jrTsSet(k,j,`<small>${act==='durdur'?'Durduruluyor…':'İstek gönderiliyor…'}</small>`);const tab=()=>{if(typeof jxGet==='function'&&!$('#v-jtest').hidden)jxGet()};
  const bd=j==='test'&&act==='iste'&&body&&Object.keys(body).length?body:null;
  const hd=jl?{...jeHdr(jeLogin()),...(typeof jcHdr==='function'?jcHdr():{})}:{};     // + the person's own Claude account when chosen (jira_ekle.js jcHdr)
  fetch(JR_API+j+'-'+act+'/'+encodeURIComponent(k),bd?{method:'POST',headers:{'Content-Type':'application/json',...hd},body:JSON.stringify(bd)}:{method:'POST',headers:hd}).then(r=>r.json().then(o=>[r.status,o]))
    .then(([c,o])=>{b.disabled=false;if(c!==200){jrTsSet(k,j,`<small>${esc(o.hata||'İstek alınmadı.')}</small>`);
      if(jl&&o.giris)return jrGiris(()=>jrAsk(b,k,j,act,body),o.hata);toast(o.hata||'İstek alınmadı.');return}
      jrTsSet(k,j,jrTsTx(o,j)||'');tab();jrJobsStart()})     // the store brings what follows (event stream)
    .catch(()=>{b.disabled=false;jrTsSet(k,j,'<small>Sunucuya ulaşılamadı.</small>')})}
// an E-Nabız only item is not tested, only documented; a CM + E-Nabız item is tested on its CM side (user's decisions, 15.11.2026). The API checks it too
// S: the jobs' states already read (Testler's test-liste, key|job); without it each button asks the API for its own state
const jrTb=(x,S)=>{if(!JR_API)return '';const t=JR_TST.includes(x.status),A=[].concat(x.app),en=A.includes('en')&&!A.includes('cm');
  if(!t&&!x.doc)return '';const k=esc(x.key);JRTB0[x.key+'dok']=jrTs0(x,'dok');JRTB0[x.key+'test']=jrTs0(x,'test');if(!S)setTimeout(()=>{jrTsGet(x.key,'dok');if(t&&!en)jrTsGet(x.key,'test')},0);const s0=j=>{const st=(S||JRJOBS||{})[x.key+'|'+j];return st&&jrTsTx(st,j)||jrTs0(x,j)};
  // Testi başlat opens the test plan window (jira_plan.js; the scenario is written there)
  const col=(j,lab,on,tip)=>`<div class="jr-tbc"><button type="button" class="lnk" onclick="jrAsk(this,'${k}','${j}')"${on?'':' disabled'} title="${tip}">${lab}</button><div class="jr-tbs" data-k="${k}" data-j="${j}">${s0(j)}</div></div>`;
  return `<div class="jr-tb" style="--pc:${(JRP[[].concat(x.app)[0]]||['','var(--app)'])[1]}">${t?col('dok','Dokümantasyon',1,'Yapılan iş görselleriyle belgelenir'):`<div class="jr-tbc"><div class="jr-tbs">${s0('dok')}</div></div>`}${t&&!en?col('test','Testi başlat',1,'Madde test hastası üzerinde tarayıcıyla test edilir'):''}</div>`};
// Jira text (core/tools/jira.py adf): "• " / "1. " lines (two spaces per level) as lists, "## " as a heading, a short line ending in ":" as a
// subheading, [text](address) and bare addresses as links; the rest as paragraphs. The text is escaped first (the mask is already in it)
// a mention: @[Ad Soyad] from the Jira fetch, or a team member's @Ad Soyad (older data, the page's own comment), as a name badge
function jrAt(h){h=h.replace(/@\[([^\]\n]{1,60})\]/g,(m,n)=>`<span class="jr-at">@${n}</span>`);const re=typeof jeAtRe==='function'&&jeAtRe();
  return re?h.replace(re,(m,p,n)=>`${p}<span class="jr-at">@${n}</span>`):h}
function jrRich(s){const L=String(s||'').split('\n'),st=[];let h='';
  const inl=t=>jrAt(esc(t)).replace(/\[([^\]\n]{1,300})\]\((https?:\/\/[^\s)]+)\)/g,(m,a,u)=>`<a href="${u}" target="_blank" rel="noopener">${a}</a>`)
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g,(m,p,u)=>`${p}<a href="${u}" target="_blank" rel="noopener">${u}</a>`);
  const close=i=>{while(st.length&&st.at(-1)[1]>=i)h+=`</li></${st.pop()[0]}>`};
  for(const l of L){const m=/^(\s*)(?:([•*-])|(\d{1,3})[.)])\s+(.*)$/.exec(l);
    if(m){const i=Math.floor(m[1].length/2),tp=m[2]?'ul':'ol',top=st.at(-1);
      if(top&&top[1]>i)close(i+1);const t2=st.at(-1);
      if(t2&&t2[1]===i&&t2[0]===tp)h+='</li>';else{if(t2&&t2[1]===i)close(i);h+=`<${tp}${tp==='ol'&&m[3]!=='1'?` start="${+m[3]}"`:''}>`;st.push([tp,i])}
      h+=`<li>${inl(m[4])}`;continue}
    close(0);const t=l.trim();if(!t)continue;
    const g=/^##\s+(.*)$/.exec(t);h+=g?`<p class="jr-rh">${inl(g[1])}</p>`:t.length<90&&/:$/.test(t)?`<p class="jr-rh">${inl(t)}</p>`:`<p>${inl(t)}</p>`}
  close(0);return h}
// Yorumlar (16.11.2026): the Yorum ekle box first (jira_ekle.js jrYoBox), then the comments newest first, each like a Jira / Teams comment:
// a round initials badge in the person's role colour (Ekip's: Analist, Developer, Tester; the signed-in person's own one ringed), the name,
// the time (bugün HH:MM today), the text under them; a thin line between comments
const JR_YO={};                                                // key -> comments added from this page (shown until the data has them)
const jrInit=n=>{const w=String(n||'').trim().split(/\s+/).filter(Boolean);return ((w[0]||'?')[0]+(w.length>1?w.at(-1)[0]:'')).toLocaleUpperCase('tr')};
const jrRoleC=n=>{const t=typeof jtTitle==='function'?jtTitle(n):'',w=String(n).toLocaleLowerCase('tr');
  if(typeof JT_TEST!=='undefined'&&JT_TEST.some(x=>x.toLocaleLowerCase('tr')===w)||/uygulama destek/i.test(t))return 'var(--n3)';
  if(/iş analisti/i.test(t))return 'var(--n2)';if(/yazılım/i.test(t))return 'var(--n1)';return 'var(--mute)'};
const jrWhen=(d,h)=>{const n=new Date(),td=`${String(n.getDate()).padStart(2,'0')}.${String(n.getMonth()+1).padStart(2,'0')}.${n.getFullYear()}`;return (d===td?'bugün':d)+(h?' '+h:'')};
const jrMine=n=>{const L=typeof jeLogin==='function'&&jeLogin();if(!L)return false;const f=s=>(typeof jeAscii==='function'?jeAscii(s):String(s).toLowerCase()).split(/\s+/),a=f(L.ad||(typeof jeWho==='function'?jeWho(L.u):'')),b=f(n);return !!a[0]&&a[0]===b[0]&&a.at(-1)===b.at(-1)};
const jrCms=x=>{const c=[...(JR_YO[x.key]||[]),...(x.cmt||[]).slice().reverse()],box=typeof jrYoBox==='function'?jrYoBox(x):'';if(!c.length&&!box)return '';
  return `<details class="jr-d" data-s="yo"><summary>Yorumlar (${c.length})</summary>${box}<div class="jr-ycs">${c.map(([n,d,t,h])=>`<div class="jr-yc${jrMine(n)?' me':''}"><span class="jr-av" style="--c:${jrRoleC(n)}" aria-hidden="true">${esc(jrInit(n))}</span><div class="jr-ycb"><div class="jr-ych"><b>${esc(n)}</b><span>${esc(jrWhen(d,h))}</span></div><div class="jr-rt">${jrRich(t)}</div></div></div>`).join('')}</div></details>`};
// a run's screens: the item's own, then the neighbours' smoke test on its own line (atlas_is.komsu_tamamla writes them " (komşu ekran)"; 21.11.2026)
const JRKM={gecti:'Açıldı',kaldi:'Hata var',kismi:'Hata var',edilemedi:'Açılmadı'},JRKS=' (komşu ekran)';
const jrScr=r=>{const S=r.screens||[],own=S.filter(s=>!String(s[0]).endsWith(JRKS)),km=S.filter(s=>String(s[0]).endsWith(JRKS));
  return (own.length?`<div class="jr-cm"><b>Ekranlar:</b> ${own.map(([n,s,t])=>`${JRTS[s]||''} ${esc(n)}${t?` <small>(${esc(t)})</small>`:''}`).join(' · ')}</div>`:'')
    +(km.length?`<div class="jr-cm"><b>Komşu ekranlar:</b> ${km.map(([n,s,t])=>`${JRTS[s]||''} ${esc(String(n).slice(0,-JRKS.length))} <small>(${JRKM[s]||''}${t&&t!=='Denenmedi.'?': '+esc(t):''})</small>`).join(' · ')}</div>`:'')};
const jrRun=r=>`<div class="jr-cmt"><small>${esc(r.date)} · ${esc(r.env)}${r.role?' · '+esc(r.role):''} · ${esc(r.by)}</small> ${jrTr(r.result)}${r.pdf?` <a href="shared/jira/tests/pdf/${esc(r.pdf)}" target="_blank" rel="noopener" title="Testin PDF raporu">PDF rapor</a>`:''}<p class="jr-tx">${esc(r.summary)}</p>
  ${jrScr(r)}
  ${r.plan?`<div class="jr-cm"><b>Onaylanan plan:</b> <small>${(r.plan.adimlar||[]).length} adım${r.plan.onaylayan?' · '+esc(r.plan.onaylayan):''}${r.plan.onay?' · '+esc(r.plan.onay):''}</small></div>`:''}${r.scenario?`<div class="jr-cm"><b>Senaryo:</b> <small>${esc(r.scenario)}</small></div>`:''}${(r.items||[]).map(([m,s,k,d])=>`<div class="jr-cm">${JRTS[s]||''} ${d&&d.kaynak==='senaryo'?'<small>[senaryo]</small> ':d&&d.kaynak==='plan'?'<small>[plan]</small> ':''}${esc(m)}${k?` <small>${esc(k)}</small>`:''}${d&&d.neden?` <small class="jt-why">Neden: ${esc(d.neden)}${d.aciklama?'. '+esc(d.aciklama):''}</small>`:''}</div>`).join('')}
  ${(r.findings||[]).map(f=>`<div class="jr-cm"><span class="kb">${esc(f.onem)}</span> ${esc(f.baslik)}${f.adimlar||f.beklenen||f.gorulen?`<p class="jr-tx">${esc([f.adimlar,f.beklenen&&'Beklenen: '+f.beklenen,f.gorulen&&'Görülen: '+f.gorulen].filter(Boolean).join('\n'))}</p>`:''}</div>`).join('')}
  ${(r.missing||[]).length?`<div class="jr-cm jr-eks"><b>Eksik test:</b> ${r.missing.map(esc).join(' · ')}</div>`:''}
  ${(r.notes||[]).length?`<div class="jr-cm"><b>Analiste:</b> ${r.notes.map(esc).join(' · ')}</div>`:''}</div>`;
const jrEks=r=>r&&(r.missing||[]).length?`<span class="jt-b jt-old jt-eks" style="--c:#fbbf24" title="Eksik test: ${esc(r.missing.join(' · '))}" aria-label="Eksik test"><span>Eksik</span></span>`:'';     // the binding rules' check (atlas_is.denetle; 22.11.2026)
// work log: minutes -> "2 gün 10 dk" (Jira's day = 8 hours); one bar per person, longest log of all items = full width
// key colour by stage: analysis = analyst red, development = developer blue, test / UAT = tester green, PRELIVE light violet, Done violet
const jrKc=st=>(JRST.find(s=>s[0]===st)||['','#22d3ee'])[1];
const jrT=m=>{const d=Math.floor(m/480),h=Math.floor(m%480/60),n=m%60;return [d&&d+' gün',h&&h+' sa',n&&n+' dk'].filter(Boolean).join(' ')||'0 dk'};
// the item's own PDFs (made by us, attached in Jira) are buttons next to the people: "<KEY> Ozet.pdf" = summary,
// "<KEY> Test.pdf" = /cm-test report (Playwright on UAT); the other attachments stay under Ekler
const jrOz=f=>/^DEMO-\d+ (ozet|test)\.pdf$/i.test(f);
// Ekler: only the item's other PDFs are listed (images, videos and other files are left out, core/tools/jira.py no longer keeps them)
// item attachments: every file on the Jira item (jira_times.js, with size) or the stored PDF list; the item's own summary / test PDF stays in its people row
const jrEk=x=>{const t=typeof JIRA_T!=='undefined'&&JIRA_T[x.key];return (t&&t.a?t.a:(x.att||[]).map(([f,id])=>[f,id,0])).filter(([f])=>!jrOz(f))};
const jrSz=b=>!b?'':b<1024?b+' B':b<1048576?Math.round(b/1024)+' KB':(b/1048576).toFixed(1).replace('.',',')+' MB';
const JREK=[[/\.(png|jpe?g|gif|bmp|svg|webp)$/i,'görsel','#22d3ee','<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 17l-5-5-9 8"/>'],
  [/\.(mp4|mov|avi|mkv|webm)$/i,'video','#f472b6','<rect x="3" y="5" width="13" height="14" rx="2"/><path d="M16 10l5-3v10l-5-3"/>'],
  [/\.pdf$/i,'PDF','#f87171','<path d="M6 2h9l5 5v15H6z"/><path d="M15 2v5h5"/><path d="M9 13h6M9 17h4"/>'],
  [/\.(xlsx?|csv)$/i,'tablo','#4ade80','<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16M4 15h16M10 3v18"/>'],
  [/\.(docx?|rtf|odt)$/i,'belge','#60a5fa','<path d="M6 2h9l5 5v15H6z"/><path d="M15 2v5h5"/><path d="M9 12h6M9 16h6"/>'],
  [/\.(zip|rar|7z)$/i,'arşiv','#fbbf24','<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M12 3v4M12 9v2M12 13v2"/>'],
  [/\.msg$/i,'e-posta','#c4b5fd','<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'],
  [/./,'dosya','#94a3b8','<path d="M6 2h9l5 5v15H6z"/><path d="M15 2v5h5"/>']];
const jrEkA=([f,id,b])=>{const [,n,c,ic]=JREK.find(([r])=>r.test(f));return `<a class="jr-ek" style="--pc:${c}" href="https://example.atlassian.net/secure/attachment/${esc(id)}/${encodeURIComponent(f)}" target="_blank" rel="noopener" title="${esc(f)} · ${n}${b?' · '+jrSz(b):''}"><svg viewBox="0 0 24 24" aria-hidden="true">${ic}</svg><span>${esc(f)}</span>${b?`<em>${jrSz(b)}</em>`:''}</a>`};
// open items that changed the same screen or procedure as x: [[item, why]], the ones that share most first. A screen or procedure that
// many open items changed (a switch list, a shared script) says nothing and is left out
let jrIx=null;
const jrTog=x=>{const key=(t,v)=>t+lc(String(v)).split(t==='s'?'/':'.').slice(-2).join('/'),
    mine=y=>[...(y.screens||[]).filter(s=>s[2]&&s[1]!=='etkilenir').map(s=>[key('s',s[2]),'aynı ekran: '+s[0]]),...(y.procs||[]).filter(p=>/^(yeni|değişti)$/.test(p[1])).map(p=>[key('p',p[0]),'aynı prosedür: '+p[0].split('.').pop()])];
  if(!jrIx){jrIx=new Map();for(const y of JIRA.items)if(!/^(Done|Declined|PRELIVE|To Do)$/i.test(y.status))for(const [k] of mine(y)){if(!jrIx.has(k))jrIx.set(k,new Set());jrIx.get(k).add(y)}}
  const R=new Map();for(const [k,w] of mine(x)){const s=jrIx.get(k);if(!s||s.size>9)continue;for(const y of s)if(y!==x){if(!R.has(y))R.set(y,[]);R.get(y).push(w)}}
  return [...R].sort((a,b)=>b[1].length-a[1].length).map(([y,w])=>[y,[...new Set(w)].slice(0,2).join(', ')])};
const jrSum=x=>(x.log||[]).reduce((a,l)=>a+l[1],0);
// an item's search text (all its fields) is folded once and kept, not rebuilt for every item on every keystroke
const jrTx=new WeakMap(),jrTxt=x=>{let t=jrTx.get(x);if(t==null){t=qFold(JSON.stringify(x));jrTx.set(x,t)}return t},jrHit=(ws,t)=>ws.every(w=>t.includes(w)||w.length>=5&&qNear(w,t));
function jira(){const sec=$('#v-jira'),q=lc(jrF.q.trim()),ws=qFold(q).split(/\s+/).filter(Boolean),J0=typeof JIRA!=='undefined'?JIRA:{items:[]},{scopes,scope}=jrScope(J0),kq=/^demo-\d+$/.test(q),J={...J0,items:kq||jrF.ks?J0.items:J0.items.filter(x=>(jtF.all||x.publish===scope)&&(typeof jrKimOk!=='function'||jrKimOk(x)))};     // kq: a bare key is searched in every scope (and whoever has it); jrKimOk: the person picker
  const apps=x=>[].concat(x.app),its=J.items.filter(x=>jrF.ks?jrF.ks.includes(x.key):kq?lc(x.key)===q:apps(x).some(a=>!jrF.off.includes(a))&&!jrF.soff.includes(x.status)&&(!ws.length||jrHit(ws,jrTxt(x)))),cnt=k=>J.items.filter(x=>apps(x).includes(k)).length,scnt=s=>J.items.filter(x=>x.status===s).length,jrMax=Math.max(1,...J.items.flatMap(x=>(x.log||[]).map(l=>l[1])));
  const sti=x=>{const k=JRST.findIndex(s=>s[0]===x.status);return k<0?99:k},kn=x=>+String(x.key).replace(/\D/g,'');
  if(!kq&&!jrF.ks)for(let k=its.length-1;k>=0;k--)if(/^(To Do|Declined)$/i.test(its[k].status))its.splice(k,1);     // a key clicked elsewhere shows even a Declined item
  its.sort((a,b)=>sti(a)-sti(b)||kn(b)-kn(a));
  // the Aşama list: the stages the items really have in Jira (JRST gives their order and colour; a stage Jira adds comes after them)
  const STL=[...JRST.map(s=>s[0]),...new Set(J.items.map(x=>x.status))].filter((s,i,L)=>L.indexOf(s)===i&&!/^(To Do|Declined)$/i.test(s)&&J.items.some(x=>x.status===s));
  const ppl=(l,v,c)=>`<span class="jr-p" style="--neon:${c}"><i>${l}</i>${v&&v.length?[].concat(v).map(n=>`<b>${esc(n)}</b>`).join(''):'<em>Jira\'da yok</em>'}</span>`;
  const st=s=>s?`<span class="jr-s jr-s${s==='yeni'?'n':s==='değişti'?'c':'r'}">${JRS[s]||esc(s)}</span>`:'';     // small tag in front of the name
  const side=(x,txt)=>apps(x).slice(1).find(a=>(JRX[a]||/$^/).test(txt));
  const col=(t,c,rows,x)=>`<div class="jr-c" style="--neon:${c}"><h4>${t} <span>${rows.length}</span></h4>${rows.map(r=>{const a=x&&side(x,r);const t=a?`<span class="jr-sdt" style="--pc:${JRP[a][1]}">${esc(JRP[a][0])}</span>`:'';
    return a?`<div class="jr-r jr-sd" style="--pc:${JRP[a][1]}">${r.includes('<div class="jr-l">')?r.replace('<div class="jr-l">','<div class="jr-l">'+t):r.replace('<b>','<b>'+t)}</div>`:`<div class="jr-r">${r}</div>`}).join('')||'<div class="jr-r none">yok</div>'}</div>`;
  // the item's test card: one layout for every item (the Harita / Liste / Açıklama views are gone). What an analyst needs comes first: the
  // screens to test, the open items that touch the same screen or procedure, the other screens that call the changed code and what changed
  // in the database; the code-level detail (kod, prosedür, tablo, commit'ler with what each one did) is folded under it
  const card=x=>{const a=x.anl||{},S=x.screens||[],P=x.procs||[],T=x.tables||[],C=x.code||[],cm=apps(x)[0]==='cm';
    const q=(c,t,n,b,k)=>b?`<div class="jr-an-s${k?' '+k:''}" style="--neon:${c}"><h4>${t}${n!=null?` <span>${n}</span>`:''}</h4>${b}</div>`:'';
    const ul=(L,o)=>L&&L.length?`<${o?'ol':'ul'}>${L.map(t=>`<li>${esc(t)}</li>`).join('')}</${o?'ol':'ul'}>`:'';
    const ne=a.ne||(x.note&&!/^Haritası henüz/.test(x.note)?x.note:'');
    // one row per screen name (a screen's view and script are one screen); a file with no place in the interface goes to the last row, as a file
    const U=new Map(),un=[];for(const s of S){if(s[4]===0&&!s[3]){un.push(s);continue}const o=U.get(s[0]);if(!o)U.set(s[0],s.slice());else if(o[1]!==s[1])o[1]='değişti'}
    const scr=[...U.values()].map(s=>`<div class="jr-qr">${s[4]===0?`<code>${esc(s[0])}</code>`:`<b>${esc(s[0])}</b>`}${/^(yeni|değişti|silindi|etkilenir)$/.test(s[1])?st(s[1]):s[1]?`<small>${esc(s[1])}</small>`:''}${s[3]?`<small>${esc(s[3])}</small>`:''}</div>`).join('')
      +(un.length?`<div class="jr-qr"><small>Arayüzdeki adı bulunamadı:</small>${[...new Set(un.map(s=>s[0]))].map(n=>`<code>${esc(n)}</code>`).join(' ')}</div>`:'');
    const tg=jrTog(x),tog=tg.slice(0,8).map(([y,w])=>`<div class="jr-qr">${jrKey(y.key,` class="jr-k" style="--kc:${jrKc(y.status)}"`)}<span>${esc(y.title)}</span><small>${esc(w)}</small><span class="kb jr-st" style="--sc:${(JRST.find(s=>s[0]===y.status)||['','var(--mute)'])[1]}">${esc(y.status)}</span></div>`).join('')+(tg.length>8?`<div class="jr-qr"><small>+${tg.length-8} madde</small></div>`:'');
    // the screens that call the changed code, by name: named ones first, a name once, the item's own screens left out
    const A0=x.aff||[],A=[...new Map(A0.filter(s=>!U.has(s[0])).map(s=>[s[0],s])).values()].sort((a,b)=>(b[3]||0)-(a[3]||0)||a[0].localeCompare(b[0],'tr')),
      n=A.length+Math.max(0,(x.affn||0)-A0.length),tag=l=>l.map(s=>`<span${s[3]===0?' class="u"':''}>${esc(s[0])}</span>`).join('');
    const aff=A.length?`<div class="jr-tg">${tag(A.slice(0,12))}</div>${n>12?`<details class="jr-more"><summary>+${n-12} ekran</summary><div class="jr-tg">${tag(A.slice(12))}</div>${n>A.length?`<p>ve ${n-A.length} ekran daha</p>`:''}</details>`:''}`:'';
    const cnt=(L,s)=>L.filter(r=>r[1]===s).length,dbl=[[cnt(P,'yeni'),'yeni prosedür'],[cnt(P,'değişti'),'prosedür değişti'],[cnt(P,'çağrılır'),'prosedür yeni çağrılıyor'],[cnt(T,'yeni'),'yeni tablo'],[cnt(T,'değişti'),'tablo değişti']].filter(r=>r[0]).map(r=>r[0]+' '+r[1]);
    const wr=T.filter(t=>t[1]==='yazılır'||/yaz/.test(t[2]||'')).map(t=>t[0]),sc=(x.scripts||[]).length,ek=jrEk(x).filter(e=>/script|\.sql$/i.test(e[0])).length;
    const db=(dbl.length?`<div class="jr-qr"><span>${dbl.join(' · ')}</span></div>`:'')+(wr.length?`<div class="jr-qr"><small>Yazılan tablo</small>${wr.map(jrDb).join(' ')}</div>`:'')+(sc?`<div class="jr-qr"><small>Basılan script</small><b>${sc}</b></div>`:'')+(ek?`<div class="jr-qr"><small>Jira'daki script eki</small><b>${ek}</b></div>`:'')
      ||(cm&&x.commits.length?'<div class="jr-qr"><small>Veritabanı değişikliği yok.</small></div>':'');     // only CM's database repo is read: for the others nothing can be said
    const G=cm?[['Kod','var(--n4)',C]]:[['Servis','var(--n4)',C.filter(c=>!/^(DAL|Model|Resources|Metin)$/.test(c[0]))],['Veri erişimi','var(--n1)',C.filter(c=>c[0]==='DAL')],['Model','var(--n2)',C.filter(c=>/^(Model|Resources|Metin)$/.test(c[0]))]];
    const cr=c=>{const i=c[1].indexOf(': ');return i>0?`<b>${esc(c[1].slice(0,i))}</b><small>${esc(c[1].slice(i+2))}</small>`:`<b>${esc(c[1])}</b>`};
    const cols=[...G.filter(g=>g[2].length).map(([t,c,L])=>col(t,c,L.map(c=>cm?`<b>${esc(c[0])}</b><small>${esc(c[1])}</small>`:cr(c)),x)),
      P.length?col('Prosedür','var(--n5)',P.map(p=>`<div class="jr-l">${st(p[1])}${jrDb(p[0])}</div><small>${esc(p[2]||'')}</small>`),x):'',
      T.length?col('Tablo','var(--n3)',T.map(t=>`<div class="jr-l">${st(t[1])}${jrDb(t[0])}</div><small>${esc(t[2]||'')}</small>`),x):''].join('');
    const com=x.commits.map(c=>`<div class="jr-cm"><span class="kb">${esc(c[0])}</span><code>${esc(c[1])}</code> ${esc(c[2])} · ${esc(c[3])} · ${esc(c[4])}</div>${(c[5]||[]).length?`<div class="jr-ch">${c[5].map(r=>`${r[0]?st(r[0]):'<span></span>'}<i>${esc(r[1])}</i><span>${esc(r[2])}</span>`).join('')}</div>`:''}`).join('');
    const top=q('#c4b5fd','Kısaca',null,ne?`<p>${esc(ne)}</p>`:'','jr-qk')+q('#4dd0e1','Test edilecek ekranlar',U.size||null,scr)+q('#f06292','Birlikte test edilmeli',tg.length,tog)
      +q('#ffb74d','Etkilenebilecek diğer ekranlar',n,aff)+q('#81c784','Veritabanı',null,db+ul(a.veri))+q('#64b5f6','Nasıl çalışır',null,ul(a.akis,1))+q('#4db6ac','Test için',null,ul(a.test));
    const tk=cols||com||sc?`<details class="jr-d" data-s="tk"><summary>Teknik ayrıntı <span class="n">${[[C.length,'kod'],[P.length,'prosedür'],[T.length,'tablo'],[x.commits.length,'commit']].filter(r=>r[0]).map(r=>r[0]+' '+r[1]).join(' · ')}</span></summary>${cols?`<div class="jr-map">${cols}</div>`:''}${sc?`<h5>Basılan scriptler</h5>${x.scripts.map(s=>`<div class="jr-cm"><span class="kb">${esc(s[0])}</span> ${esc(s[1])}</div>`).join('')}`:''}${com?`<h5>Commit'ler</h5>${com}`:''}</details>`:'';
    return (top?`<div class="jr-an">${top}</div>`:'<div class="jr-an"><p class="jr-an-n">Commit verisi yok.</p></div>')+tk};
  // an item's row is its summary line; the rest (people, work log, texts, the test card) is drawn when the item is opened
  const body=x=>`
      <div class="jr-top">${jrTb(x)}${typeof jrMv==='function'?jrMv(x):''}<div class="jr-ppl">${ppl('Developer',x.dev,'var(--n1)')}${x.analyst?ppl('Analist',x.analyst,'var(--n2)'):''}${ppl('Tester',x.test,'var(--n3)')}${(x.att||[]).filter(([f])=>jrOz(f)).sort((a,b)=>/test/i.test(a[0])-/test/i.test(b[0])).map(([f,id])=>{const t=/test\.pdf$/i.test(f);return `<span class="jr-pdf${t?' jr-tpdf':''}"><a href="shared/jira/attachments/${esc(id)}.pdf" target="_blank" rel="noopener" title="${t?'Test raporu (PDF)':'Madde özeti (PDF)'}"><svg viewBox="0 0 24 24" aria-hidden="true">${t?'<path d="M12 2l8 3.5v6c0 5-3.4 8.8-8 10.5-4.6-1.7-8-5.5-8-10.5v-6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>':'<path d="M6 2h9l5 5v15H6z"/><path d="M15 2v5h5"/><path d="M9 13h6M9 17h4"/>'}</svg><b>${esc(x.key)}</b> ${t?'Test':'Özet'}<i>PDF</i></a><a class="dl" href="https://example.atlassian.net/secure/attachment/${esc(id)}/${encodeURIComponent(f)}" target="_blank" rel="noopener" title="Jira'dan indirir"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg></a></span>`}).join('')}</div></div>
      ${(x.log||[]).length?`<div class="jr-log">${x.log.map(([n,m])=>`<div class="jr-lr"><span>${esc(n)}</span><i><b style="width:${Math.max(3,Math.round(100*m/jrMax))}%"></b></i><em>${jrT(m)}</em></div>`).join('')}</div>`:''}
      ${x.desc?`<details class="jr-d" data-s="ac"><summary>Açıklama</summary><div class="jr-desc jr-rt">${jrRich(x.desc)}</div></details>`:''}
      ${jrCms(x)}
      ${jrEk(x).length?`<details class="jr-d" data-s="ek"><summary>Ekler (${jrEk(x).length})</summary><div class="jr-att jr-eks">${jrEk(x).map(jrEkA).join('')}</div></details>`:''}
      ${(x.runs||[]).length?`<details class="jr-d" data-s="ts"><summary>Testler (${x.runs.length})</summary>${x.runs.slice().reverse().map(jrRun).join('')}</details>`:''}
      ${card(x)}`;
  const row=x=>`<details class="sm-sec jr-t" style="--pc:${(JRP[apps(x)[0]]||['',''])[1]};--kc:${jrKc(x.status)}" data-k="${esc(x.key)}"${jrOpen[x.key]?' open':''}><summary>${apps(x).map((a,i)=>`<span class="jr-pre${i?' jr-side':''}" style="--pc:${(JRP[a]||['',''])[1]}" title="${i?'Bu maddenin dokunduğu diğer proje':'Maddenin ana projesi'}">${i?'+ ':''}${esc((JRP[a]||['?'])[0])}</span>`).join('')}${jrKey(x.key,` class="jr-k" style="--kc:${jrKc(x.status)}" title="${esc(jtTip(x.key))}"`)}${typeof jyTb==='function'?jyTb(x.key):''}<b class="jr-ti">${esc(x.title)}</b>${x.assignee?`<span class="jr-as" title="Şu an atanan kişi"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/></svg>${esc(x.assignee)}</span>`:''}<span class="kb jr-st" style="--sc:${(JRST.find(s=>s[0]===x.status)||['','var(--mute)'])[1]}">${esc(x.status)}</span>${jrZb(x.key)}${typeof jrRb==='function'?jrRb(x.key):''}${(x.runs||[]).length?jrTr(x.runs[x.runs.length-1].result):''}<span class="jr-time" title="Jira'ya girilen toplam süre">⏱ ${jrT(jrSum(x))}</span><span class="n">${esc(x.module||'')} · ${esc(x.publish||'')}</span></summary>${jrOpen[x.key]?body(x):''}</details>`;
  sec.innerHTML=`<div class="bar"><span class="fm-vw" role="group" aria-label="Dönem"><button type="button" data-jt="0"${jtF.all?'':' class="on"'}>Kapsam</button><button type="button" data-jt="1"${jtF.all?' class="on"':''}>Tümü</button></span>
    <select id="jrscope"${jtF.all?' disabled':''}>${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select>
    <input type="text" id="jrq" placeholder="Madde, ekran, prosedür, tablo ya da kişi ara…" value="${esc(jrF.q)}">
    ${typeof jrKimSel==='function'?jrKimSel():''}${clrBtn('jrclr')}<span class="jr-tot"><b>${its.length}</b>${its.length!==J.items.length?` / ${J.items.length}`:''} madde</span>
    <details class="jr-dd"${jrF.ddo?' open':''}><summary>Aşama: <b>${STL.some(s=>jrF.soff.includes(s))?STL.filter(s=>!jrF.soff.includes(s)).length+' / '+STL.length:'Tümü'}</b></summary><div class="jr-ddp"><label class="sch-ck" style="--c:#a78bfa"><input type="checkbox" data-jsall${STL.some(s=>jrF.soff.includes(s))?'':' checked'}><i></i>Tümü</label><span class="jr-pf jr-sf">${STL.map(s=>[s,jrKc(s)]).map(([s,c])=>`<label class="sch-ck" style="--c:${c}"><input type="checkbox" data-js="${s}"${jrF.soff.includes(s)?'':' checked'}><i></i>${s} <span class="n">${scnt(s)}</span></label>`).join('')}</span></div></details>
    <span class="jr-pf">${Object.entries(JRP).map(([k,[n,c]])=>`<label class="sch-ck" style="--c:${c}"><input type="checkbox" data-jp="${k}"${jrF.off.includes(k)?'':' checked'}><i></i>${esc(n)} <span class="n">${cnt(k)}</span></label>`).join('')}</span></div>
    ${its.length?'<div class="jr-gs"></div>':'<p class="note">Eşleşen madde yok.</p>'}`;
  typed('jrq',v=>{jrF.q=v;jrF.ks=null});$('#jrclr').onclick=()=>{if(jrF.from){history.back();return}jrF.q='';jrF.ks=null;jrF.me='';render()};
  // stage groups (folded at first), inside each a folded group per main project, the project with the fewest items first; the row shows
  // who the item is assigned to now. A group's rows are drawn when it is opened (Tümü holds over a thousand items) and an item's body
  // when the item is opened, so the tab opens with a handful of group lines
  {const G=new Map(),few=!!q&&its.length>0&&its.length<=3,box=sec.querySelector('.jr-gs');     // few: a search with up to three hits shows them open
    if(few)for(const x of its)jrOpen[x.key]=true;
    for(const x of its){const who=apps(x)[0];if(!G.has(x.status))G.set(x.status,new Map());const P=G.get(x.status);if(!P.has(who))P.set(who,[]);P.get(who).push(x)}
    const bind=d=>{d.ontoggle=()=>{const k=d.dataset.k,x=its.find(i=>i.key===k);jrOpen[k]=d.open;if(d.open&&x&&!d.querySelector(':scope>.jr-top')){d.insertAdjacentHTML('beforeend',body(x))}}};
    const fill=(g,sg,l)=>{if(sg.dataset.f)return;sg.dataset.f='1';sg.insertAdjacentHTML('beforeend',l.map(row).join(''));sg.querySelectorAll(':scope>details.jr-t').forEach(bind);
      if(few)sg.querySelectorAll('details.jr-d[data-s=ac],details.jr-d[data-s=yo],details.jr-d[data-s=ek]').forEach(d=>d.open=true);
      if(!g.dataset.w){const ae=g.querySelector('.jr-as'),cx=ae&&(jira._cv=jira._cv||document.createElement('canvas').getContext('2d'));     // assignee chips as wide as the longest name in this stage, so the work-log chips line up; measured in the chip's own font
        if(cx){cx.font=getComputedStyle(ae).font;g.dataset.w='1';g.style.setProperty('--asw',Math.ceil(Math.max(0,...[...G.get(g.dataset.st).values()].flat().map(x=>cx.measureText(String(x.assignee||'')).width)))+'px')}}};
    if(box)for(const [st,P] of G){const g=document.createElement('details');g.className='jr-g';g.dataset.st=st;g.style.setProperty('--kc',jrKc(st));g.style.setProperty('--asw','0px');g.open=!!jrGo[st]||its.length===1||few;     // a single item (a key clicked elsewhere) shows open
      g.innerHTML=`<summary>${esc(st)} <span>${[...P.values()].reduce((a,l)=>a+l.length,0)}</span></summary>`;const subs=[];
      for(const [who,l] of [...P].sort((a,b)=>a[1].length-b[1].length||String(a[0]).localeCompare(b[0]))){const sg=document.createElement('details');sg.className='jr-sg';const id=st+'|'+who;sg.open=jrGo[id]!==false||few;     // project groups come open once the stage is opened
        sg.style.setProperty('--kc',(JRP[who]||['','var(--mute)'])[1]);sg.innerHTML=`<summary>${esc((JRP[who]||[who])[0])} <span>${l.length}</span></summary>`;
        sg._fill=()=>{if(g.open&&sg.open)fill(g,sg,l)};sg.ontoggle=()=>{jrGo[id]=sg.open;sg._fill()};subs.push(sg);g.appendChild(sg)}
      g._fill=()=>subs.forEach(x=>x._fill());g.ontoggle=()=>{jrGo[st]=g.open;g._fill()};box.appendChild(g);g._fill()}}
  sec.querySelectorAll('[data-jt]').forEach(b=>b.onclick=()=>{jtF.all=b.dataset.jt==='1';render()});$('#jrscope').onchange=e=>{jtF.scope=e.target.value;render()};
  const dd=sec.querySelector('.jr-dd');if(dd)dd.ontoggle=()=>{jrF.ddo=dd.open};
  if(sec.querySelector('[data-jsall]'))sec.querySelector('[data-jsall]').onchange=e=>{jrF.soff=e.target.checked?[]:STL.slice();render()};
  sec.querySelectorAll('[data-js]').forEach(c=>c.onchange=()=>{const k=c.dataset.js;jrF.soff=c.checked?jrF.soff.filter(x=>x!==k):[...jrF.soff,k];render()});
  sec.querySelectorAll('[data-jp]').forEach(c=>c.onchange=()=>{const k=c.dataset.jp;jrF.off=c.checked?jrF.off.filter(x=>x!==k):[...jrF.off,k];render()});
}
// ---------- Ekip: who works on which project, from the items' people fields. An item counts only for its main project (its first app).
// Default: the current release scope (JIRA.scope, e.g. "Aralık 2026": items planned for that publish); "Tümü" = every item since the
// project began, numbers only, sortable by who did most.
const jtF={all:false,sort:'n',scope:''};     // Ekip opens on "Sıra: madde sayısına göre" (most items first)
// release scopes in month order; the chosen one (default newest) is shared by Maddeler and Ekip
const JRAY=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
function jrScope(J){const skey=x=>{const [m,y]=String(x).split(' ');return (+y||0)*12+JRAY.indexOf(m)},scopes=[...new Set(J.items.map(x=>x.publish).filter(Boolean))].sort((a,b)=>skey(a)-skey(b));     // every pulled scope (2026: Şubat .. Aralık)
  return {scopes,scope:scopes.includes(jtF.scope)?jtF.scope:scopes[scopes.length-1]||''}}
// has the item moved past this person's step? analyst: out of analysis, developer: in test or later, tester: PRELIVE / Done
const jtSt=k=>((typeof JIRA!=='undefined'?JIRA.items:[]).find(x=>x.key===k)||{}).status||'';
// analyst does analysis and the Test check, so their item is finished once it reaches UAT; jtAn = only out of analysis
// the stages of each role (whose desk the item is on) and the queues among them (waiting there is nobody's active work);
// Ekip's "analizi biten" and İş yükü's open work, warnings and late list all read this one table
const JT_STG={an:['To Do','Planning','In Analysis','Analiz','Fail Analysis'],dev:['Waiting for Development','In Progress','Development','Code Review','Unit Test','Fail Test'],test:['Test','UAT']},JT_Q=['To Do','Planning','Waiting for Development'];
const jtAn=k=>!JT_STG.an.includes(jtSt(k));
// a person's item keys grouped by project, the project with the fewest items first; newest key first inside
// key tile hover: stage - item title (same in Ekip and Genel Bakış)
// a Jira key everywhere: the key filters Atlas' Maddeler tab to the item (hash follows), the small ↗ opens it in Jira.
// a: the anchor's other attributes (class, style, title), h: inner HTML (default the key)
const jrKey=(k,a='',h)=>`<span class="jr-kw"><a href="#v=jira&q=${encodeURIComponent(k)}" data-jk="${esc(k)}"${a}>${h??esc(k)}</a><a class="jr-kx" href="${esc(((typeof JIRA!=='undefined'&&JIRA.site)||'https://example.atlassian.net/browse/')+k)}" target="_blank" rel="noopener" title="Jira'da aç" onclick="event.stopPropagation()">↗</a></span>`;
document.addEventListener('click',e=>{const a=e.target.closest&&e.target.closest('a[data-jk]');if(!a||e.ctrlKey||e.metaKey)return;e.preventDefault();e.stopPropagation();
  history.pushState(null,'',location.hash);jrF.from=view!=='jira'||jrF.from;jrF.q=a.dataset.jk;jrOpen[a.dataset.jk]=true;go('jira');scrollTo(0,0)},true);
addEventListener('hashchange',()=>{if(jrF.from&&!/[#&]v=jira(&|$)/.test(location.hash)){jrF.from=false;jrF.q='';jrF.ks=null}});     // back from a key click: the Maddeler search is cleared again
// a computed figure's ⓘ: a click opens how it is computed in the shared dark card (flowInfo, as the flow boxes' ⓘ); the same ⓘ, a click
// elsewhere or Esc closes it. JR_INFO[id] builds the card from the data on screen at that moment
const JR_INFO={},jrInfo=id=>`<span class="jr-i finfo" role="button" tabindex="0" data-ji="${id}" aria-label="Nasıl hesaplanır">i</span>`;     // a span: page button styles do not stretch it; no title, so no big tooltip box
const jrCard=(t,S)=>`<div class="tpt"><b>${t}</b></div>${S.filter(Boolean).map(([h,b])=>`<div class="tph">${h}</div>${b}`).join('')}`,jrIr=(a,b)=>`<div class="jr-icr"><span>${a}</span><b>${b}</b></div>`;
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-ji]');if(!b)return;e.preventDefault();e.stopPropagation();const f=JR_INFO[b.dataset.ji];
  if(f&&typeof flowInfo==='function')flowInfo(b,`<div class="tpc jr-ic" style="--app:${getComputedStyle(b).getPropertyValue('--neon').trim()||'#a78bfa'}">${f()}</div>`)},true);
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.closest&&e.target.closest('[data-ji]'))e.target.click()});
const jtTip=k=>{const x=(typeof JIRA!=='undefined'?JIRA.items:[]).find(x=>x.key===k)||{};const z=jrZ(k);return (x.status==='Done'?'★ ':'')+[x.status,x.title].filter(Boolean).join(' - ')+(z?` · Zorluk ${z[0]}`:'')};
// key tile look: Done = star frame, Declined = struck through
const jtCls=k=>{const st=jtSt(k);return st==='Done'?' class="jt-kd"':st==='Declined'?' class="jt-dec"':''};
// Declined (iptal) items: kept out of every count and progress bar, listed in their own box
const jtDecBox=(L,site)=>L.length?`<div class="jt-bug jt-decw"><details class="jt-bc jt-decb"><summary><div class="jt-bh"><b><i class="jt-dc">⊘</i> İptal edilenler (Declined)</b><span class="jt-n" style="--pc:#dc2626">${L.length} madde</span></div></summary><div class="jt-keys">${L.map(x=>`<a href="#" data-jk="${esc(x.key)}" style="--pc:${(JRP[[].concat(x.app)[0]]||['','var(--n1)'])[1]}" class="jt-dec" title="${esc(jtTip(x.key))}">${esc(x.key)}</a>`).join('')}</div></details></div>`:'';
// a card's items: by project (the one with fewer items first), inside a project by stage as in Jira (Planning … PRELIVE, Done last; 18.11.2026),
// then the newest key first
const jtStI=k=>{const i=JRST.findIndex(([s])=>s===jtSt(k));return i<0?JRST.length-1.5:i};
const jtOrd=L=>{const n={};L.forEach(([k,a])=>n[a]=(n[a]||0)+1);const kn=k=>+String(k).replace(/\D/g,'');return L.slice().sort((x,y)=>n[x[1]]-n[y[1]]||String(x[1]).localeCompare(y[1])||jtStI(x[0])-jtStI(y[0])||kn(y[0])-kn(x[0]))};
// wt: the item reached Test once and came back (Fail Test, In Progress ...): its development counts as done (core/tools/jira.py --was-test)
const jtWt=k=>!!((typeof JIRA!=='undefined'?JIRA.items:[]).find(x=>x.key===k)||{}).wt;
const jtFwd=(k,r)=>{const st=jtSt(k);if(r==='dev'&&jtWt(k))return true;
  return r==='an'?/^(UAT|PRELIVE|Done)$/.test(st):r==='dev'?/^(Test|UAT|PRELIVE|Done)$/.test(st):/^(PRELIVE|Done)$/.test(st)};
// test team, outsiders, job titles and title factors: jira_team.js (hand-edited data)
const jtTitle=n=>{const w=String(n).toLocaleLowerCase('tr').split(/\s+/);return JT_TITLES[w.join(' ')]||JT_TITLES[w[0]+' '+w[w.length-1]]||JT_TITLES[w.slice(0,2).join(' ')]||''};
// ranked: a developer title that is listed (not a manager / director, not an unknown title)
const jtRanked=n=>{const k=jtRk(n);return k>1&&k<99};
const jtRk=n=>{const t=jtTitle(n).toLocaleLowerCase('tr'),i=JT_RANK.findIndex(r=>r[0].test(t));return i<0?99:i},jtKf=n=>(JT_RANK[jtRk(n)]||[0,1])[1],jtMgr=n=>(t=>/müdür|direktör/.test(t)?(/direktör/.test(t)?'Direktör':'Müdür'):'')(jtTitle(n).toLocaleLowerCase('tr')),jtSc=(n,o)=>Math.round((o.z||0)*jtKf(n));
// only developers are ranked (no analysts, testers, managers or directors)
// the same text laid out for the styled tooltip (data-tth): title, sections, rows
const jtTr2=(a,b)=>`<div class="pt-p"><span>${a}</span><em>${b}</em></div>`,jtN=v=>String(v).replace('.',',');
// "Sıra: performans": the same numbers written on the right of the card (done row, open row) instead of a tooltip
const jtZr=(n,o)=>{const k=jtKf(n),z=o.z||0,a=z+(o.zp||0);
  return `<span class="jt-zr"><i>Tamamlanan</i><span><b>${o.zn||0}</b> madde</span><span>ort. <b>${o.zn?jtN((z/o.zn).toFixed(1)):'-'}</b></span><span>${z} × ${jtN(k)} =</span><b class="jt-zv">${jtSc(n,o)}</b>`
    +(o.zp?`<i class="jt-zw">Bekleyen</i><span class="jt-zw"><b>${o.zpn}</b> madde</span><span class="jt-zw">zorluk <b>${o.zp}</b></span><span class="jt-zw">yapılırsa ${a} × ${jtN(k)} =</span><b class="jt-zv jt-zw">${jtSc(n,{z:a})}</b>`:'')+'</span>'};
// a person card's difficulty tooltip: done part, performance, open part and what it would come to
const jtZt=(n,o)=>{const k=jtKf(n),z=o.z||0,a=z+(o.zp||0),perf=jtF.sort==='z';
  return `<b>${esc(n)}</b>${perf&&jtTitle(n)?`<div class="pt-one">${esc(jtTitle(n))} · katsayı ${jtN(k)}</div>`:''}<div class="pt-role">Tamamlanan</div>`
    +jtTr2('Madde',o.zn||0)+jtTr2('Ortalama zorluk',o.zn?jtN((z/o.zn).toFixed(1)):'-')+jtTr2('Zorluk toplamı',z)+(perf?jtTr2('Performans',`${z} × ${jtN(k)} = <b>${jtSc(n,o)}</b>`):'')
    +(o.zp?`<div class="pt-role">Bekleyen</div>`+jtTr2('Madde',o.zpn)+jtTr2('Zorluk toplamı',o.zp)+jtTr2('Hepsi yapılırsa',perf?`${a} × ${jtN(k)} = <b>${jtSc(n,{z:a})}</b>`:`<b>${a}</b>`):'')};
const JT_ZHOWH='<b>Performans sırası</b><div>Yalnız yazılımcılar. Puan bitirilen maddelerden hesaplanır; Test\'e geçen madde bitmiş sayılır.</div>'
  +'<div class="pt-role">Zorluk: 1 2 3 5 8 13</div><div>Kapsam, iş kuralı ve entegrasyon, belirsizliğe göre; story point ölçeği (Fibonacci).</div>'
  +[['1','Metin, tek alan'],['2','Parametre, yetki, tek veri'],['3','Tek ekranda değişiklik'],['5','Yeni alan, form, rapor, pencere'],['8','Çok ekran ya da dış sistem'],['13','Yeni modül, süreç']].map(([a,b])=>jtTr2(b,a)).join('')
  +'<div class="pt-role">Performans</div><div>Zorluk toplamı × unvan katsayısı.</div>'
  +[['Analist Yazılımcı','1,3'],['Yazılım Uzmanı','1,2'],['Uzman Yardımcısı','1,0'],['Stajyer','0,9']].map(([a,b])=>jtTr2(a,b)).join('')
  +'<div class="pt-role">Bekleyen maddeler</div><div>Kartın ikinci satırı: bekleyenler de biterse ulaşılacak puan.</div>';
// sources behind the method (opened by clicking the "?"; the hover tooltip cannot hold clickable links)
const JT_ZSRC=[['Asana: Story point ile tahmin','https://asana.com/resources/story-points'],['UX Planet: Story point nasıl çalışır','https://uxplanet.org/story-points-how-does-it-work-f50c3303066e'],
  ['Space307: Story point ile iş değerlendirme','https://medium.com/space307/how-we-solved-task-assessment-issues-with-story-points-2df1769f31b2'],['Arc: Yazılımcı verimliliği nasıl ölçülür','https://arc.dev/employer-blog/how-to-measure-developer-productivity/'],
  ['Scrums.com: SPACE ve DORA','https://www.scrums.com/blog/space-vs-dora-framework'],['Kinetic Dev: DORA ve SPACE birlikte','https://kineticdev.substack.com/p/dora-really-needs-some-space']];
const JT_ZSRCH='<div class="pt-role">Kaynaklar</div>'+JT_ZSRC.map(([a,u])=>`<div><a href="${u}" target="_blank" rel="noopener">${a}</a></div>`).join('');
JR_INFO.perf=()=>{const L=Object.entries((jtLast||{}).dev||{}).filter(([n,o])=>jtRanked(n)&&!jtMgr(n)&&o.z).sort((a,b)=>jtSc(b[0],b[1])-jtSc(a[0],a[1])),t=L[0];
  return jrCard('Performans sırası',[
    ['Ne sayılıyor','<div>Yazılımcıların bitirdiği maddeler: Test, UAT, PRELIVE, Done; Test\'e gidip geri dönenler de. Müdür ve direktör sıralanmaz.</div><div>Birden çok yazılımcısı olan maddede puan her yazılımcıya tam yazılır.</div><div>Zorluk puanı henüz verilmemiş madde puana girmez; kartta "N madde puansız" yazar.</div>'],
    ['Zorluk puanı',[['Metin, tek alan',1],['Parametre, yetki, tek veri',2],['Tek ekranda değişiklik',3],['Yeni alan, form, rapor, pencere',5],['Çok ekran ya da dış sistem',8],['Yeni modül, süreç',13]].map(([a,b])=>jrIr(a,b)).join('')],
    ['Formül','<div>Performans = zorluk toplamı × unvan katsayısı</div>'+[['Analist Yazılımcı','1,3'],['Yazılım Uzmanı','1,2'],['Uzman Yardımcısı','1,0'],['Stajyer','0,9']].map(([a,b])=>jrIr(a,b)).join('')],
    t&&['Örnek',`<div>${esc(t[0])}: ${t[1].zn} madde, zorluk ${t[1].z} × ${jtN(jtKf(t[0]))} = <b>${jtSc(t[0],t[1])}</b>${t[1].zp?`; bekleyenler biterse ${jtSc(t[0],{z:t[1].z+t[1].zp})}`:''}</div>`],
    ['Kaynaklar',JT_ZSRC.map(([a,u])=>`<div><a href="${u}" target="_blank" rel="noopener">${a}</a></div>`).join('')]])};
const JT_ZHOW='Performans = bitirilen maddelerin zorluk toplamı (1, 2, 3, 5, 8, 13) × unvan katsayısı.';
// clicking the "?" opens the explanation as a panel that stays open, with clickable sources; outside click or Esc closes it
function jtZpop(){const q=document.querySelector('.jt-zhow');if(!q)return;
  q.onclick=e=>{e.stopPropagation();let P=document.querySelector('.jt-zpop');if(P){P.remove();return}
    document.querySelector('.pub-tip')?.classList.remove('on');
    P=Object.assign(document.createElement('div'),{className:'pub-tip jt-zpop on',innerHTML:JT_ZHOWH.replace(/<div class="jt-zhint">.*?<\/div>/,'')+JT_ZSRCH});
    P.style.maxWidth='460px';P.style.setProperty('--c','#a78bfa');document.body.appendChild(P);const r=q.getBoundingClientRect();
    P.style.left=Math.max(8,Math.min(innerWidth-P.offsetWidth-8,r.left+r.width/2-P.offsetWidth/2))+'px';P.style.top=Math.max(8,Math.min(r.bottom+8,innerHeight-P.offsetHeight-8))+'px';
    const off=ev=>{if(ev.type==='keydown'&&ev.key!=='Escape'||P.contains(ev.target))return;P.remove();document.removeEventListener('click',off);document.removeEventListener('keydown',off)};
    document.addEventListener('click',off);document.addEventListener('keydown',off)}}
let jtLast=null;     // the roles of the last Ekip render, for the ⓘ cards
// Ekip listens to the job store: a finished job changes the counters at once
jrJobsOn.add(old=>{if($('#v-jekip').hidden)return;if(Object.entries(JRJOBS||{}).some(([kj,st])=>st.durum==='bitti'&&(old[kj]||{}).durum!=='bitti'))render()});
function jrTeam(){jrJobsStart();const sec=$('#v-jekip'),J=typeof JIRA!=='undefined'?JIRA:{items:[]},{scopes,scope}=jrScope(J),roles={an:{},dev:{},test:{}};
  const its0=J.items.filter(x=>jtF.all||!scope||x.publish===scope),its=its0.filter(x=>x.status!=='Declined'),dec=its0.filter(x=>x.status==='Declined');
  const add=(r,n,x)=>{n=String(n||'').trim();if(!n)return;const o=roles[r][n]=roles[r][n]||{items:[],apps:{},min:0},a=[].concat(x.app)[0];if(o.items.some(i=>i[0]===x.key))return;o.items.push([x.key,a]);o.apps[a]=(o.apps[a]||0)+1;
    // difficulty counts the person's completed items; the open ones (scored from the item text and any code so far) are the "if done" part
    const z=jtMgr(n)?0:jrZn(x.key);if(z&&jtFwd(x.key,r)){o.z=(o.z||0)+z;o.zn=(o.zn||0)+1}else if(z){o.zp=(o.zp||0)+z;o.zpn=(o.zpn||0)+1}else if(!jtMgr(n))o.zu=(o.zu||0)+1;     // zu: items with no difficulty score yet: no points, counted on the card
    const m=(x.log||[]).filter(l=>l[0]===n).reduce((s,l)=>s+l[1],0);o.min+=m};
  for(const x of its){(x.analyst||[]).forEach(n=>add('an',n,x));(x.dev||[]).forEach(n=>add('dev',n,x));
    const t=String(x.test||'');if(t&&!/^Henüz/.test(t))add('test',t.replace(/\s*\(.*$/,''),x);
    // the tester is known only once the item passed (PRELIVE / Done: who moved it); an item in UAT or later still on the test team counts for
    // the tester it is assigned to (17.11.2026, user's decision: UAT and after only; the testers showed 0 with 30 items on them)
    else if(/^(UAT|PRELIVE|Done)$/i.test(x.status)&&x.assignee&&JT_TEST.includes(String(x.assignee).trim()))add('test',x.assignee,x)}
  // the whole test team is listed even before any item reaches them; outsiders stay at the bottom and are not counted
  for(const n of JT_TEST)roles.test[n]=roles.test[n]||{items:[],apps:{},min:0};
  // fixed team = the people of the current scope (JIRA.scope, e.g. Aralık 2026) per role; other scopes and Tümü show only them (0 when idle)
  const team={an:new Set(),dev:new Set(),test:new Set(JT_TEST)};
  for(const x of J.items.filter(x=>x.publish===J.scope&&x.status!=='Declined')){(x.analyst||[]).forEach(n=>team.an.add(String(n).trim()));(x.dev||[]).forEach(n=>team.dev.add(String(n).trim()));
    const t=String(x.test||'');if(t&&!/^Henüz/.test(t))team.test.add(t.replace(/\s*\(.*$/,''))}
  for(const r in roles){for(const n in roles[r])if(!team[r].has(n))delete roles[r][n];for(const n of team[r])if(n)roles[r][n]=roles[r][n]||{items:[],apps:{},min:0}}
  jtLast=roles;
  const ordIn=e=>{const L=ord(e);return [...L.filter(([n])=>!JT_OUT.includes(n)),...L.filter(([n])=>JT_OUT.includes(n))]};
  const ord=e=>e.sort(jtF.sort==='a'?(a,b)=>a[0].localeCompare(b[0],'tr'):jtF.sort==='z'?(a,b)=>jtSc(b[0],b[1])-jtSc(a[0],a[1])||jtRk(a[0])-jtRk(b[0])||a[0].localeCompare(b[0],'tr'):jtF.sort==='t'?(a,b)=>b[1].min-a[1].min||b[1].items.length-a[1].items.length:(a,b)=>b[1].items.length-a[1].items.length||b[1].min-a[1].min||a[0].localeCompare(b[0],'tr'));
  // a developer's card: name and item count on the first line, points and logged time on the second. The time is shown as entered; it is not a measure of performance (the logs are not kept the same way by everyone)
  // and nothing is marked on it: the "Claude ile tahmin" badge and the "uyuşmuyor" mark were removed (user's decision, 13.11.2026)
  // team lead: a badge next to the name
  // Atlas tests and documentation a person started: the test record's "by" and "doc.by" (the name from the Jira login); records without it
  // count for no one; an item tested many times counts once (user's decision, 16.11.2026: shown only as the card's counters, no marks on the item keys)
  const JB=Object.fromEntries(J.items.map(x=>[x.key,x])),jtFo=v=>String(v||'').toLocaleLowerCase('tr').replace(/\s+/g,' ').trim(),
    jtAt=x=>(x&&x.runs||[]).filter(r=>/^atlas$/i.test(r.source||'')),
    jtLv=(k,j,f)=>{const s=JRJOBS&&JRJOBS[k+'|'+j];return !!s&&s.durum==='bitti'&&jtFo(s.baslatan)===f},
    // every item of the selected scope counts (a developer tests other people's items too); the people who use Atlas (JT_ATLAS_TEST and the
    // full-permission list JT_ATLAS_TAM, jira_team.js) show both counters even at 0, the others only above 0
    jtAu=new Set([...(typeof JT_ATLAS_TEST!=='undefined'?JT_ATLAS_TEST:[]),...(typeof JT_ATLAS_TAM!=='undefined'?JT_ATLAS_TAM:[])].map(jtFo)),
    jtAi=(n,o)=>{const f=jtFo(n);let t=0,d=0;for(const x of its){const k=x.key;if(jtAt(x).some(r=>jtFo(r.by)===f)||jtLv(k,'test',f))t++;if(x.doc&&jtFo(x.doc.by)===f||jtLv(k,'dok',f))d++}
      const all=jtAu.has(f);return (t||all?`<span class="jt-ai" title="Bu kişinin Atlas ile test ettiği madde">Atlas testi <b>${t}</b></span>`:'')+(d||all?`<span class="jt-ai jt-ad" title="Bu kişinin hazırlattığı dokümantasyon">Dokümantasyon <b>${d}</b></span>`:'')};
  const JTK={},jtKt=n=>JTK[n]||(JTK[n]=(()=>{const T=typeof JIRA_T!=='undefined'?JIRA_T:{},a=[],k=[];
    for(const x of its){const t=T[x.key]||{},ap=[].concat(x.app)[0],nm=v=>String(v||'').replace(/\s*\(.*$/,'').trim()===n;if(nm(t.r)){a.push([x.key,ap]);continue}
      if(![...(x.analyst||[]),...(x.dev||[]),x.test,x.assignee,...(t.h||[])].some(nm)&&(x.cmt||[]).some(m=>nm(m[0])&&String(m[2]||'').trim()))k.push([x.key,ap])}
    return {a,k}})()),
    jtKc=n=>{const {a,k}=jtKt(n);return (a.length?`<span class="jt-ai jt-ar" title="Jira'da açtığı madde (Reporter)">Açtığı <b>${a.length}</b></span>`:'')+(k.length?`<span class="jt-ai jt-ak" title="Kendi maddesi olmadığı halde yorumla katkı sağladığı madde">Katkı <b>${k.length}</b></span>`:'')},
    jtKk=n=>{const {a,k}=jtKt(n),g=(L,l,c)=>L.length?`<div class="jt-kx"><span class="jt-ai ${c}">${l}</span></div><div class="jt-keys">${jtOrd(L).map(([x,ap])=>jrKey(x,` style="--pc:${(JRP[ap]||['','var(--n1)'])[1]}"${jtCls(x)} title="${esc(jtTip(x))}"`,`${jtSt(x)==='Done'?'<i class="jt-star">★</i>':jtSt(x)==='PRELIVE'?JT_PLS:''}${esc(x)}`)).join('')}</div>`:'';return g(a,'Açtığı','jt-ar')+g(k,'Katkı','jt-ak')};
  const card=(n,o,i,r)=>`<details class="jt-p${o.items.length?'':' jt-zero'}"><summary><b>${jtF.all&&jtF.sort!=='a'?`<span class="jt-rk">${i+1}</span>`:''}<span class="jt-nm"${jtTitle(n)?` title="${esc(jtTitle(n))}"`:''}>${esc(n)}</span></b>${jtMgr(n)?`<span class="jt-mgr" title="${esc(jtTitle(n))}">★ ${jtMgr(n)}</span>`:''}${(()=>{const dn=o.items.filter(([k])=>jtSt(k)==='Done').length,all=o.items.length>0&&dn===o.items.length;return `<span class="jt-n${all?' jt-full':''}" style="--pc:#a78bfa" title="${dn} / ${o.items.length} madde Done${all?' (hepsi canlıda)':''}${(c=>c?`, ${c} madde PRELIVE`:'')(o.items.filter(([k])=>jtSt(k)==='PRELIVE').length)}${(c=>c?`, ${c} madde Declined`:'')(o.items.filter(([k])=>jtSt(k)==='Declined').length)}">${o.items.length?`<b>${o.items.filter(([k])=>jtFwd(k,r)).length}</b>/`:''}${o.items.length} madde${jbSD(dn,o.items.filter(([k])=>jtSt(k)==='Declined').length,o.items.filter(([k])=>jtSt(k)==='PRELIVE').length)}</span>`})()}${jtAi(n,o)}${jtKc(n)}${r==='dev'&&(o.z||o.zp||o.zu||o.min)?'<br>':''}${r!=='dev'?'':jtF.sort==='z'&&(o.z||o.zp)?jtZr(n,o):o.z||o.zp?`<span class="jr-zor jt-zs" data-ttw="380px" data-tth="${esc(jtZt(n,o))}" title="Ortalama zorluk ${o.zn?(o.z/o.zn).toFixed(1).replace('.',','):'-'} (${o.zn||0} tamamlanan madde)">◆${jtF.sort==='z'?jtSc(n,o):o.z||0}</span>${o.zp?`<span class="jt-zp" title="Bekleyen ${o.zpn} madde de yapılırsa">→ ${jtF.sort==='z'?jtSc(n,{z:(o.z||0)+o.zp}):(o.z||0)+o.zp}</span>`:''}`:''}${r==='dev'&&o.zu?`<wbr><span class="jt-zu">${o.zu} madde puansız</span>`:''}${jtF.sort==='z'&&jtTitle(n)?`<span class="jt-ut">${esc(jtTitle(n))}</span>`:''}${r==='dev'&&o.min?'<wbr>':''}${o.min?`<span class="jr-time" title="Bu maddelere girdiği toplam süre">⏱ ${jrT(o.min)}</span>`:''}
      <div class="jt-apps">${Object.entries(o.apps).sort((a,b)=>b[1]-a[1]).map(([a,c])=>{const L=o.items.filter(([k,b])=>b===a),d=L.filter(([k])=>jtFwd(k,r)).length,an=r==='an'?L.filter(([k])=>jtAn(k)).length:d,dn=L.filter(([k])=>jtSt(k)==='Done').length;
        return `<span class="jr-pre jt-pg${d===c?' jt-full':''}" style="--pc:${(JRP[a]||['',''])[1]};--pg:${Math.round(100*d/c)}%;--pa:${Math.round(100*an/c)}%" title="${r==='an'?`Analizi biten ${an}, Test kontrolü de biten ${d}, `:`${d} madde bir sonraki aşamaya geçti, `}${c-d} bekliyor${dn?`, ${dn} madde Done`:''}">${esc((JRP[a]||[a])[0])} · <b>${d}</b>/${c}</span>`}).join('')}</div></summary>
      ${jtF.all?'':`<div class="jt-keys">${jtOrd(o.items).map(([k,a])=>`${jrKey(k,` style="--pc:${(JRP[a]||['','var(--n1)'])[1]}"${jtCls(k)} title="${esc(jtTip(k))}"`,`${jtSt(k)==='Done'?'<i class="jt-star">★</i>':jtSt(k)==='PRELIVE'?JT_PLS:''}${esc(k)}`)}`).join('')}</div>${jtKk(n)}`}</details>`;
  const JTI={an:'<path d="M9 3h6v3H9z"/><path d="M8 5H6v15h12V5h-2"/><path d="M9 11h6M9 15h4"/>',
    dev:'<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 5l-4 14"/>',
    test:'<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>'};     // clipboard, </>, shield with a tick
  const col=(t,c,r)=>`<div class="jt-col" style="--neon:${c}"><h3><svg class="jt-ic" viewBox="0 0 24 24" aria-hidden="true">${JTI[r]}</svg>${t} <span class="jt-cnt" data-r="${r}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/></svg>${Object.keys(roles[r]).filter(n=>!JT_OUT.includes(n)&&(jtF.sort!=='z'||jtRanked(n)&&!jtMgr(n))).length}</span>${jtRoleTot(roles[r])}</h3>${ordIn(Object.entries(roles[r]).filter(([n])=>jtF.sort!=='z'||jtRanked(n)&&!jtMgr(n))).map(([n,o],i)=>card(n,o,i,r)).join('')||'<p class="jt-note">Kimse yok</p>'}${r==='dev'&&jtF.sort==='z'?(u=>u.length?`<p class="jt-note">Unvanı tanımlı olmadığı için sıralanmayan: ${u.map(esc).join(', ')}</p>`:'')(Object.keys(roles[r]).filter(n=>!JT_OUT.includes(n)&&!jtMgr(n)&&jtRk(n)===99)):''}</div>`;
  sec.innerHTML=`<div class="bar"><select id="jtscope"${jtF.all?' disabled':''}>${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select>
      <span class="fm-vw" role="group" aria-label="Dönem"><button type="button" data-jt="0"${jtF.all?'':' class="on"'}>Kapsam</button><button type="button" data-jt="1"${jtF.all?' class="on"':''}>Tümü</button></span>
      <select id="jtsort">${fo('n','Sıra: madde sayısına göre',jtF.sort)}${fo('a','Sıra: ada göre',jtF.sort)}${fo('z','Sıra: performansa göre',jtF.sort)}</select>${jtF.sort==='z'?jrInfo('perf'):''}${(()=>{const G=[['Analiz',/^(Planning|In Analysis|Analiz|To Do)$/,'#f472b6'],['Geliştirme',/^(Waiting for Development|In Progress|Development|Code Review|Unit Test|Fail Test)$/,'#22d3ee'],['Test',/^Test$/,'#86efac'],['UAT',/^UAT$/,'#16a34a'],['PRELIVE',/^PRELIVE$/,'#c4b5fd'],['Done',/^Done$/,'#8b5cf6'],['Declined',/^Declined$/,'#dc2626']].map(([n,re,c])=>[n,its.filter(x=>re.test(x.status)).length,c]).filter(g=>g[1]),T=its.length||1,dn=its.filter(x=>x.status==='Done').length,dc=its.filter(x=>x.status==='Declined').length;
        return `<span class="jt-prog" title="${dn} madde canlıda, ${dc} madde Declined, ${its.length-dn-dc} madde devam ediyor"><span class="jt-pbar">${G.map(([n,k,c])=>`<i style="flex:${k} 1 0;--c:${c}" title="${n}: ${k}">${n==='Done'?'★'+k:n==='Declined'?'⊘'+k:k/T>.06?`${n} ${k}`:k}</i>`).join('')}</span><span class="jb-tot"><span class="jt-n" style="--neon:#a78bfa"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h4"/></svg>${its.length} madde</span></span></span>`})()}
      <span class="jt-leg">${gsBox([['<span class="jr-pre jt-pg" style="--pc:#a78bfa;--pg:60%;--pa:60%">CM · <b>6</b>/10</span>','tamamlanan / toplam'],['<span class="jr-pre jt-pg jt-full" style="--pc:#a78bfa;--pg:100%;--pa:100%">CM · <b>4</b>/4</span>','hepsi bitti'],[`<a class="jt-lk jt-lpl">${JT_PLS}PRELIVE</a>`,'canlıya hazır'],['<a class="jt-kd jt-lk" style="--pc:#a78bfa"><i class="jt-star">★</i>Done</a>','canlıda']])}${infoI('jtai','<div><b>Atlas testi N</b>: seçili kapsamdaki maddelerden, Atlas testini o kişinin başlattığı madde sayısı (kişinin kendi maddesi olması gerekmez). Başlatan, test kaydına Jira girişindeki adla yazılır; bir madde birden çok kez test edildiyse bir kez sayılır.</div><div><b>Dokümantasyon N</b>: aynı maddelerden, dokümantasyonunu o kişinin hazırlattığı madde sayısı.</div><div>Jira girişi öncesindeki kayıtlarda başlatan yazılı değildir; bu kayıtlar kimseye sayılmaz. Atlas\'ı kullanan kişilerde sayaçlar 0 olsa da yazılır, diğer kişilerde yalnız 0\'dan büyükse.</div><div><b>Açtığı N</b>: seçili kapsamda Jira\'da o kişinin açtığı (Reporter) madde sayısı.</div><div><b>Katkı N</b>: kişinin analisti, yazılımcısı, testçisi ya da atananı olmadığı (hiç atanmadığı) ve açmadığı halde yorum yazdığı madde sayısı. Kart açılınca bu maddeler ayrı listelenir. İkisi de madde sayısına ve puana girmez.</div>')}</span></div>
    ${jtDecBox(dec)}${typeof jtWork==='function'?jtWork(roles):''}<div class="jt-grid">${jtF.sort==='z'?col('Developer','var(--n1)','dev'):col('Analist','var(--n2)','an')+col('Developer','var(--n1)','dev')+col('Tester','var(--n3)','test')}</div>`;
  sec.querySelectorAll('.jt-decb [data-jk]').forEach(a=>a.onclick=e=>{e.preventDefault();jrF.q=a.dataset.jk;go('jira')});
  sec.querySelectorAll('[data-jt]').forEach(b=>b.onclick=()=>{jtF.all=b.dataset.jt==='1';render()});$('#jtscope').onchange=e=>{jtF.scope=e.target.value;render()};
  // person count chip: hover lists the people of that column with their item counts, in the column colour (same tooltip as Publish)
  let tip=document.querySelector('.pub-tip');if(!tip){tip=document.createElement('div');tip.className='pub-tip';document.body.appendChild(tip)}
  sec.querySelectorAll('.jt-cnt[data-r]').forEach(e=>{e.onmouseenter=()=>{const rr=e.dataset.r,L=Object.entries(roles[rr]).filter(([n])=>!JT_OUT.includes(n)).sort((a,b)=>b[1].items.length-a[1].items.length);
      tip.style.setProperty('--c',getComputedStyle(e.closest('.jt-col')).getPropertyValue('--neon').trim()||'var(--app)');tip.innerHTML=`<b>${{an:'Analist',dev:'Developer',test:'Tester'}[rr]||''}</b>${L.map(([n,o])=>{const d=o.items.filter(([k])=>jtFwd(k,rr)).length,dn=o.items.filter(([k])=>jtSt(k)==='Done').length;return `<div class="pt-p"><span>${esc(n)}</span><em><b>${d}</b>/${o.items.length}${dn?` <i class="jt-star">★</i>${dn}`:''}</em></div>`}).join('')}`;
      tip.classList.add('on');const q=e.getBoundingClientRect();tip.style.left=Math.max(8,Math.min(innerWidth-tip.offsetWidth-8,q.left+q.width/2-tip.offsetWidth/2))+'px';tip.style.top=(q.bottom+10)+'px'};
    e.onmouseleave=()=>tip.classList.remove('on')});$('#jtsort').onchange=e=>{jtF.sort=e.target.value;render()};jtZpop();if(typeof jtWorkOn==='function')jtWorkOn(sec)}
// a role's total in its column title (18.11.2026): the role's items once each (a shared item is not counted twice), how many are PRELIVE (☆) and Done (★)
const jtRoleTot=R=>{const K=new Set();for(const [n,o] of Object.entries(R))if(!JT_OUT.includes(n))o.items.forEach(([k])=>K.add(k));if(!K.size)return '';
  const L=[...K],pl=L.filter(k=>jtSt(k)==='PRELIVE').length,dn=L.filter(k=>jtSt(k)==='Done').length;
  return `<span class="jt-n jt-rt" style="--pc:#a78bfa" title="Ekibin maddeleri: ${L.length} madde${pl?`, ${pl} PRELIVE`:''}${dn?`, ${dn} Done`:''} (birden çok kişide olan madde bir kez sayılır)">${L.length} madde${jbSD(dn,0,pl)}</span>`};
// PRELIVE's star: drawn hollow (the ☆ character looked filled at chip size, 18.11.2026)
const JT_PLS='<i class="jt-star jt-pl" aria-label="PRELIVE"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.2l2.6 5.6 6.1.7-4.5 4.2 1.2 6-5.4-3-5.4 3 1.2-6-4.5-4.2 6.1-.7z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg></i>';
// count chip tail: ☆ PRELIVE (hollow star, 18.11.2026), ★ Done, ⊘ Declined
const jbSD=(dn,dc,pl)=>`${pl?` ${JT_PLS}${pl}`:''}${dn?` <i class="jt-star">★</i>${dn}`:''}${dc?` <i class="jt-dc">⊘</i><span class="jt-dcn">${dc}</span>`:''}`,jbTi=(dn,dc)=>[dn&&dn+' madde Done',dc&&dc+' madde Declined'].filter(Boolean).join(', ')||'Done ya da Declined madde yok';
app('jr',{views:{jyon:[()=>jrYon()],jekip:[jrTeam],jira:[jira],jpub:[()=>jrPub()]},hash:{'#jira':'jira','#ekip':'jekip','#direktorluk':'jyon','#is-birimi':'jyon','#yonetim':'jyon','#genel-bakis':'jyon'},
  hdr:()=>({hide:true,title:'Jira',sub:'',L:{},ly:[]})});
HOOK.ck.push(add=>{if(typeof JIRA==='undefined')return;for(const x of JIRA.items)add('Jira maddesi',x.key,x.title,()=>{jrF.q=x.key;go('jira')})});
HOOK.state.jekip=()=>({all:jtF.all,s:jtF.sort,sc:jtF.scope});HOOK.load.jekip=(g,n,b)=>Object.assign(jtF,{all:b('all'),sort:(g('s')==='t'?'':g('s')==='u'?'z':g('s'))||'n',scope:g('sc')});
HOOK.state.jira=()=>({q:jrF.q,me:jrF.me,off:jrF.off.join(','),soff:jrF.soff.join(','),all:jtF.all,sc:jtF.scope});HOOK.load.jira=(g,n,b)=>{Object.assign(jrF,{q:g('q'),me:g('me'),off:g('off')?g('off').split(','):[],soff:g('soff')?g('soff').split(','):[]});Object.assign(jtF,{all:b('all'),scope:g('sc')})};
