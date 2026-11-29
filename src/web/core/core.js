// codemap map: shared code (application registry, filters, flow, schema, arayüz tree, Ctrl+K, link, export, start).
// Never names a project: domains/medical/cm/web/cm.js, domains/medical/enabiz/web/enabiz.js, domains/medical/mm/web/mm.js register themselves (see the registry below).
const $=s=>document.querySelector(s), esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
const NS='http://www.w3.org/2000/svg';
const hub=new Set(D.hub); let showHub=false;
// action -> Map(table -> W/R); procs per action
const vis=ti=>showHub||!hub.has(ti);
const tip=$('#tip');
// the tooltip is rewritten only when its text changes; moves follow the mouse once per frame (no layout on every mousemove)
let tipH=null,tipW=0,tipXY=null,tipRaf=0;
// kept inside the window both ways: no room below the mouse -> above it
let tipHt=0;
function tipPlace(){tipRaf=0;if(!tipXY||tipH==null)return;tip.style.left=Math.max(8,Math.min(tipXY[0]+14,innerWidth-tipW-8))+'px';
  const below=tipXY[1]+14;tip.style.top=(below+tipHt>innerHeight-8?Math.max(8,tipXY[1]-14-tipHt):below)+'px'}
function tipOn(e,h){if(flowScroll.on)return;tipXY=[e.clientX,e.clientY];if(h!==tipH){tipH=h;tip.innerHTML=h;tip.style.display='block';tipW=tip.offsetWidth;tipHt=tip.offsetHeight;tipPlace();return}if(!tipRaf)tipRaf=requestAnimationFrame(tipPlace)}
function tipOff(){tipH=null;infoEl=null;tip.style.display='none'}
// a flow box's info card (opts.info): opened by a click on its ⓘ, next to it; the same ⓘ, a click elsewhere, Esc or a scroll closes it
let infoEl=null;
function flowInfo(el,html){if(infoEl===el){tipOff();return}tipOff();infoEl=el;tipH=html;tip.innerHTML=html;tip.style.display='block';
  const r=el.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight;let L=r.right+10;if(L+w>innerWidth-8)L=Math.max(8,r.left-w-10);
  tip.style.left=L+'px';tip.style.top=Math.max(8,Math.min(r.top-10,innerHeight-8-h))+'px'}
document.addEventListener('click',e=>{if(infoEl&&!(e.target.closest&&e.target.closest('.finfo')))tipOff()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&infoEl)tipOff()});
// an ⓘ that opens a card (infoI): the card's HTML is kept here by id; a click opens it in the shared dark card, as the flow boxes' ⓘ
const INFO={};
// a legend that opens on hover (gsBox): one small "Gösterge" chip in the bar; the examples and what they mean show in a card under it.
// rows: [[example badge HTML, meaning], ...]; the chip is dashed and the cursor is "help", so it reads as something to point at
// side 'l': the card opens to the right of the chip (chip on the left of its bar). gsSw = colour sample, gsLw = line-thickness sample
const gsBox=(rows,lab='Gösterge',side='')=>`<span class="gs" tabindex="0" aria-label="${lab}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>${lab}<span class="gs-c${side?' '+side:''}" role="tooltip">${rows.map(([b,t])=>`<span class="gs-b">${b}</span><span class="gs-t">${t}</span>`).join('')}</span></span>`;
const gsSw=c=>`<i class="sw" style="background:${c}"></i>`;
const gsLw='<svg class="sw" viewBox="0 0 28 14" style="background:none;color:var(--mute)"><path d="M2 4h24" stroke="currentColor" stroke-width="1.2"/><path d="M2 10h24" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/></svg>';
const infoI=(id,html,lab='Açıklama')=>{INFO[id]=html;return `<span class="jr-i finfo" role="button" tabindex="0" data-info="${id}" aria-label="${lab}">i</span>`};
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-info]');if(!b||INFO[b.dataset.info]==null)return;e.preventDefault();e.stopPropagation();
  flowInfo(b,`<div class="tpc jr-ic">${INFO[b.dataset.info]}</div>`)},true);
const fbMore={};      // filter panels with extra filters (.fb-x): view -> opened by the user
function el(tag,attrs,parent){const e=document.createElementNS(NS,tag);for(const k in attrs)e.setAttribute(k,attrs[k]);if(parent)parent.appendChild(e);return e}
function txt(parent,x,y,s,cls,anchor){const t=el('text',{x,y,'text-anchor':anchor||'start'},parent);if(cls)t.setAttribute('class',cls);t.textContent=s;return t}
const cut=(s,n)=>s.length>n?s.slice(0,n-1)+'…':s;
// search folding: Turkish lower case, then ı = i so "expiry" finds EXPIRY (tr makes it "expıry") and "ilac" finds İLAÇ / ILAC
const lc=s=>String(s).toLocaleLowerCase('tr').replace(/ı/g,'i');
// today as YYYY-MM-DD in local time (toISOString gives the UTC day: wrong between 00:00 and 03:00 here)
const dayNow=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
// search match used by every tab's box: Turkish letters folded (ş=s, ç=c, ğ=g, ü=u, ö=o, ı=i), every word must appear;
// a word of 5+ letters also matches with one typo (two from 9 letters), so "kullana" finds "Kullanilabilirlik" and "asi" finds "Aşı"
const qFold=s=>lc(s).replace(/[şçğüö]/g,c=>({ş:'s',ç:'c',ğ:'g',ü:'u',ö:'o'})[c]);
function qLev(a,b,k){if(Math.abs(a.length-b.length)>k)return k+1;let p=[...Array(b.length+1).keys()];
  for(let i=1;i<=a.length;i++){const c=[i];let m=i;for(let j=1;j<=b.length;j++){c[j]=Math.min(p[j]+1,c[j-1]+1,p[j-1]+(a[i-1]===b[j-1]?0:1));if(c[j]<m)m=c[j]}if(m>k)return k+1;p=c}return p[b.length]}
function qNear(w,t){const k=w.length>=9?2:1,n=w.length;
  for(let i=t.indexOf(w.slice(0,2));i>=0;i=t.indexOf(w.slice(0,2),i+1))for(let L=n-k;L<=n+k;L++)if(qLev(w,t.substr(i,L),k)<=k)return true;return false}
function qHit(q,s){const ws=qFold(q).split(/\s+/).filter(Boolean);if(!ws.length)return true;const t=qFold(s);return ws.every(w=>t.includes(w)||w.length>=5&&qNear(w,t))}

// ---------- application registry: the shared code never names a project. Each project file (domains/medical/enabiz/web/enabiz.js, domains/medical/mm/web/mm.js) registers itself:
//   app(g, {views:{view:[render fn, section]}, nav:'view' (its arayüz tab), sch:{view:'schema data set'}, hdr:()=>({title, sub, L, ly}),
//           preset:'screens.json app value', forms:{formId:{form:F=>'Ctrl K line', q:'Ctrl K type', qs:(F,q)=>'line'}}, ck:'Ctrl K label of its arayüz nodes', hash:{'#short':'view'}, nodata:'html for a schema tab without data', hub:[views showing "Ortak tablolar"]})
//   HOOK.ck.push(add=>...) Ctrl K entries · HOOK.state[view]=()=>({link fields}) · HOOK.load[view]=(g,n,b)=>{restore}
const HOOK={ck:[],state:{},load:{}};
const APPS={},GRP={},SECV={},PRESETG={},FORMCK={},HUBV=new Set(),SHORT={'#arayuz':'nav'};
const NAVV={nav:'cm'},SCHV={sch:'cm'};      // arayüz tab -> nav tree group, schema tab -> schema data set (SCH key)
const VIEWS={nav:nav,sch:sch};      // + the views each project file registers (domains/medical/cm/web/cm.js, domains/medical/enabiz/web/enabiz.js ...)
const grpLast={cm:'nav'};
function app(g,c){APPS[g]=c;for(const v in c.views||{}){const [fn,sec]=c.views[v];GRP[v]=g;if(fn)VIEWS[v]=fn;if(sec)SECV[v]=sec;if(!grpLast[g])grpLast[g]=v}
  if(c.nav){NAVV[c.nav]=g;grpLast[g]=c.nav}Object.assign(SCHV,c.sch||{});for(const v of c.hub||[])HUBV.add(v);Object.assign(SHORT,c.hash||{});if(c.preset)PRESETG[c.preset]=g;Object.assign(FORMCK,c.forms||{})}
const grpOf=v=>GRP[v]||'cm',navOf=g=>(APPS[g]&&APPS[g].nav)||'nav';
// header: the application's own title and layer counts
const HICO={"cm": "<path d=\"M11 2v2\"/><path d=\"M5 2v2\"/><path d=\"M5 3H4a2 2 0 0 0-2 2v4a6 6 0 0 0 12 0V5a2 2 0 0 0-2-2h-1\"/><path d=\"M8 15a6 6 0 0 0 12 0v-3\"/><circle cx=\"20\" cy=\"10\" r=\"2\"/>", "en": "<path d=\"M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z\"/><path class=\"hp\" d=\"M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27\"/>", "mm": "<path d=\"M22 8.35V20a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8.35A2 2 0 0 1 3.26 6.5l8-3.2a2 2 0 0 1 1.48 0l8 3.2A2 2 0 0 1 22 8.35Z\"/><path class=\"hd hd2\" d=\"M6 18h12\"/><path class=\"hd\" d=\"M6 14h12\"/><rect width=\"12\" height=\"12\" x=\"6\" y=\"10\"/>", "ad": "<path d=\"M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>", "jr": "<rect x=\"2.5\" y=\"3.5\" width=\"19\" height=\"13\" rx=\"1.5\"/><path d=\"M8 21h8\"/><path d=\"M12 16.5V21\"/><path class=\"hb\" d=\"M6.5 13.5v-3\"/><path class=\"hb\" d=\"M10 13.5v-6\"/><path class=\"hb\" d=\"M13.5 13.5V9\"/><path class=\"hb\" d=\"M17 13.5V6.5\"/>", "gn": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><path class=\"hr\" d=\"M12 12l3.5 2\"/><path class=\"hm\" d=\"M12 12V5.5\"/>"};     // title icon per app (Lucide shapes, inline, offline): CM stethoscope, E-Nabız heart-pulse, MM warehouse, CM Admin settings, Jira monitor with a chart, Genel clock; hp / hb / hd / hh: the parts that move on hover (style.css)
function hdr(v){const A=APPS[grpOf(v)],h=(A&&A.hdr&&A.hdr())||{title:'Kod Haritası',sub:'',L:{},ly:[]};
  $('header').hidden=!!h.hide;     // an app can go without the title block (Jira area: the tab names say enough)
  {const ic=HICO[grpOf(v)],t=$('header h1'),nv=$('nav');t.textContent=h.title;nv.querySelector(':scope>.h-ico')?.remove();      // the title stays for PDF / tab name, hidden; the icon leads the tab row (its name shows in the page's own tooltip: data-tt, no <title>, which would open the browser's)
    if(ic)nv.insertAdjacentHTML('afterbegin',`<svg class="h-ico h-${grpOf(v)}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-label="${esc(h.title)}" data-tt="${esc(h.title)}" style="--c:var(--app)"><g>${ic}</g></svg>`)}$('#sub').textContent=h.sub;
  $('#layers').innerHTML=h.ly.map(([k,l],i)=>`${i?'<span class="arrow">→</span>':''}<div class="layer"><b>${(h.L[k]||0).toLocaleString('tr')}</b><span>${l}</span></div>`).join('')}
$('#hublbl').textContent=`Ortak tabloları göster (${D.hub.length})`;
$('#hublbl').title=`Ekranların %${D.hubPct}'inden fazlasının kullandığı tablolar (log, parametre vb.)`;
$('#hub').onchange=e=>{showHub=e.target.checked;render()};
const HUBL=$('nav label');HUBL.classList.add('hubl');     // the common-tables switch lives in the open tab's filter row, so the tab row keeps the tools on the right


let view='jyon';     // the page opens on Jira > Genel Bakış (first Jira tab)
document.querySelectorAll('nav button[data-v]').forEach(b=>b.onclick=()=>go(b.dataset.v));
// application row: a click goes back to the last tab used in that application
document.querySelectorAll('.ptabs [data-g]').forEach(b=>b.onclick=()=>go(grpLast[b.dataset.g]));
// the arayüz tree, the flow and the schema views are shared: each application's tab picks its own data set (NAVV / SCHV)
// only the last three sections stay drawn: an older one is emptied when another tab opens and is drawn again on return (every tab draws
// itself from its own state), so a long session does not carry every visited tab's boxes and rows
const secSeen=[];
function secKeep(id){const i=secSeen.indexOf(id);if(i>=0)secSeen.splice(i,1);secSeen.push(id);
  while(secSeen.length>3){const s=document.getElementById(secSeen.shift());if(!s)continue;if(s.contains(HUBL))$('nav').append(HUBL);s.textContent='';if(s.dataset.ready)s.dataset.ready=''}}
// ---------- project data: each project's data tables and its part of the graph data (D) are in a file of their own beside the page
// (DATA_FILES, written by `map`), loaded when one of its tabs is first opened; the page keeps the code and a small D (names, counts).
// DATA_VDEP[view] = other groups that tab reads. DATA_BASE: the shared UI map (D.NAV), which every project file waits for (Jira names
// its items' screens with it, every project has an arayüz tab)
const DATA_OK={},DATA_Q={},DATA_VDEP={},DATA_ON={},DATA_PRE=[],DATA_BASE='nv';let DATA_BOOT=0;
// a data file starts with var DG_<group>={key: value, '+key': {sub: value}}: its part of D; '+key' fills that object of D (D.FL, D.BR,
// D.FORMS are shared by the projects), any other key is set. Run before the group's onData functions, on its first load and on a reload
function dataGraph(g){const x=window['DG_'+g];if(!x)return;for(const k in x){if(k[0]==='+'){const t=D[k.slice(1)]=D[k.slice(1)]||{};Object.assign(t,x[k])}else D[k]=x[k]}}
// a code file never reads a data table while it loads (the table is not there yet): what it keeps from one (an alias, an index) it sets in
// onData(group, f); f runs when that group's data file is in. A group with no data file (its data inside the page) runs f at boot, after every
// code file: as with a data file, f may use code that comes later in the page (jira.js's item map names screens with jira_pub.js)
// Every f is kept (DATA_ALL): when a newer data file of the group is published, the page loads it and runs them again (canli.js dataReload)
const DATA_ALL={},DATA_URL={};
function onData(g,f){if(DATA_FILES[g])(DATA_ALL[g]=DATA_ALL[g]||[]).push(f);if(DATA_FILES[g]&&!DATA_OK[g])(DATA_ON[g]=DATA_ON[g]||[]).push(f);else if(!DATA_BOOT)DATA_PRE.push(f);else f()}
const dataFor=v=>[...new Set([grpOf(v)].concat(DATA_VDEP[v]||[]))].filter(x=>DATA_FILES[x]&&!DATA_OK[x]);
function dataLoad(g){return DATA_Q[g]||(DATA_Q[g]=new Promise((res,rej)=>{const s=document.createElement('script');s.src=DATA_FILES[g];s.dataset.g=g;
  const base=g!==DATA_BASE&&DATA_FILES[DATA_BASE]?dataLoad(DATA_BASE):null;     // loaded side by side; the group's functions run once the base is in too
  const fail=e=>{delete DATA_Q[g];s.remove();rej(e)};
  s.onload=()=>Promise.resolve(base).then(()=>{DATA_OK[g]=1;DATA_URL[g]=s.getAttribute('src');dataGraph(g);for(const f of DATA_ON[g]||[])try{f()}catch(e){console.error(e)}delete DATA_ON[g];res()},fail);
  s.onerror=()=>fail(new Error('Veri dosyası yüklenemedi: '+DATA_FILES[g].replace(/\?.*$/,'')));document.head.appendChild(s)}))}
// then() once the view's data is in the page: at once (true) or after its files load (false; the tab shows "Veri yükleniyor." meanwhile)
function dataReady(v,then){const need=dataFor(v);if(!need.length){then();return true}
  goHead(v);const s=document.getElementById('v-'+(SECV[v]||v));if(s){if(s.contains(HUBL))$('nav').append(HUBL);if(s.dataset.ready)s.dataset.ready='';s.innerHTML='<p class="note vload" role="status">Veri yükleniyor.</p>'}
  Promise.all(need.map(dataLoad)).then(()=>{if(view===v)then()},e=>{if(view===v)drawFail(e)});return false}
function goHead(v){view=v;const g=grpOf(v);grpLast[g]=v;document.body.dataset.app=g;document.body.dataset.view=v;document.querySelectorAll('nav button[data-v]').forEach(b=>{b.classList.toggle('on',b.dataset.v===v||(b.dataset.also||'').split(' ').includes(v));b.hidden=b.dataset.grp!==g});
  document.querySelectorAll('.ptabs [data-g]').forEach(b=>b.classList.toggle('on',b.dataset.g===g));
  for(const s of document.querySelectorAll('main>section'))s.hidden=s.id!=='v-'+(SECV[v]||v);secKeep('v-'+(SECV[v]||v));HUBL.style.display=HUBV.has(v)?'':'none';
  if(SCHV[v])schUse(SCHV[v]);
  if(NAVV[v]&&NAVV[v]!==nvGrp){nvGrp=NAVV[v];nvPre=nvKeys()[0]||'';nvOpen=null;nvSel=0;nvFocus=null;nvQ='';nvHits=[];nvKindF='';nvCkF='';$('#v-nav').dataset.ready=''}}
function go(v){if(dataFor(v).length){dataReady(v,()=>go(v));return}goHead(v);hdr(v);render()}
// a tab that fails to draw shows a card in its own section (the error goes to the console too); the header, the other tabs and the
// address keep working, and the tab is drawn again on the next visit
function drawFail(e){console.error(e);const s=document.getElementById('v-'+(SECV[view]||view));if(!s)return;if(s.contains(HUBL))$('nav').append(HUBL);if(s.dataset.ready)s.dataset.ready='';
  s.innerHTML=`<div class="card vfail" role="alert"><b>Sekme açılamadı.</b><span>${esc(String(e&&e.message||e))}</span></div>`}
function render(){tipOff();try{VIEWS[view]()}catch(e){drawFail(e)}for(const f of [hubPlace,barFmt,famPaint,syncHash])try{f()}catch(e){console.error(e)}}
// one filter-area layout for every tab: row 1 = pickers, dropdowns, search on the right; row 2 = switches, legend / counts, then hint chips and the clear button on the right
function barFmt(){for(const bar of document.querySelectorAll('main>section:not([hidden]) :is(.bar,.nv-bar)')){if(bar.parentElement.closest('.bar,.nv-bar'))continue;
  let r1=bar.querySelector(':scope>.fb-r1'),r2=bar.querySelector(':scope>.fb-r2');const kids=[...bar.children].filter(k=>k!==r1&&k!==r2);if(!kids.length)continue;
  bar.classList.add('fb');if(!r1){r1=document.createElement('div');r1.className='fb-r1';bar.prepend(r1)}
  if(!r2){r2=document.createElement('div');r2.className='fb-r2';r2.innerHTML='<span class="fb-sw"></span><span class="fb-lg"></span><span class="fb-end"></span>';bar.append(r2)}
  const [sw,lg,end]=r2.children;
  for(const k of kids){const h=k.matches('.legend')&&k.querySelector(':scope>.lg-h');if(h)end.prepend(h);
    const cb=k.matches('label')&&k.querySelector('input[type=checkbox]');
    if(cb){if(!k.classList.contains('fm-sw')){k.classList.add('fm-sw');if(!cb.nextElementSibling?.classList.contains('tr'))cb.insertAdjacentHTML('afterend','<span class="tr"></span>')}sw.append(k)}
    else if(k.matches('.legend,.nv-cnt,.jt-prog,.jt-leg,.jb-tot,.jr-tot,.jr-pf,.fm-flt'))lg.append(k);
    else if(k.matches('button.lnk,.nv-big,.nv-x,.jg-box'))end.append(k);
    else r1.append(k)}
  const qs=[...r1.querySelectorAll(':scope>input:is([type=text],[type=search]):not([list]):not([data-dl])')],q=qs[qs.length-1];      // the last free-text box is the tab's search: it goes to the right end
  if(q&&!q.classList.contains('fb-q')){r1.querySelector(':scope>.fb-q')?.classList.remove('fb-q');q.classList.add('fb-q')}
  r1.querySelectorAll(':scope>.br-info').forEach(i=>r1.append(i));if(q)r1.append(q);
  if(!sw.childElementCount&&!lg.childElementCount)r1.append(...end.children);      // no row of its own for a lone clear button
  r2.hidden=![...r2.children].some(c=>c.childElementCount)}}
function hubPlace(){const bar=HUBV.has(view)&&document.querySelector(`main>section:not([hidden]) .bar`);if(bar){bar.append(HUBL)}else if(HUBL.parentNode!==$('nav'))$('nav').append(HUBL)}
// column-meaning tabs: related tables share one colour instead of cycling. Family = the table's base name: schema, LOG_/SS_/TMP_ in front and
// _LOG/_DETAY/_DETAIL/_HEADER/_ALL/_MERKEZ/_TEMP/_HATA/_101 … behind are dropped, then the shortest other table name (two words at least) it
// starts with is the root (T_KALEM_PROPERTY → T_KALEM, PATIENT_REQUEST_DETAIL → PATIENT_REQUEST); E-Nabız tables of one data package share the package.
// The colour is a hue from the root's name, so it stays the same under any filter.
let colSort=null;const FAM={},FAMH=[8,38,68,98,128,158,188,218,318,348];     // family hues, clearly apart and away from the violet main colour
function famRoots(key,T){if(FAM[key])return FAM[key];
  const norm=n=>{let x=n.replace(/^[A-Z0-9_]+\./,'');for(let k=0;k<3;k++)x=x.replace(/^(LOG|SS|TMP|TEMP|HIST)_/,'').replace(/_(LOG|LOGS|HIST|HISTORY|ALL|MERKEZ|TEMP|TMP|DETAY|DETAIL|DETAILS|HEADER|HEAD|HATA|\d{3})$/,'');return x};
  const N=new Map(T.map(t=>[t[0],norm(t[0])])),base=[...new Set(N.values())].filter(m=>m.split('_').length>=2).sort((a,b)=>a.length-b.length),R={};
  for(const t of T){const n=N.get(t[0]);R[t[0]]=key==='ec'&&t[2]?'P'+t[2]:base.find(m=>n===m||n.startsWith(m+'_'))||n}
  // (only a lone table joins; two name families never merge)
  // then the schema relations of that app give a table with no name relative to the family it is most strongly tied to: a declared FK or a
  // JOIN seen in 3+ places, on a column
  // that is not a shared one (patient, branch, user, episode ...). Tables almost everything points at (more than 8 neighbours: warehouse,
  // patient, user lookups) never pull families together, and a family stops growing at 12 tables, so the colours stay meaningful.
  const SD=SCH[{cc:'cm',ec:'en',mc:'mm',ac:'ad'}[key]];
  if(SD){const S=SD.S,bare=n=>n.replace(/^[A-Z0-9_]+\./,''),byBare=new Map(T.map(t=>[bare(t[0]),t[0]]));
    const GEN=/^(SUBEKODU|HASTANO|GELISNO|PROTOKOLNO|RF_GELIS|GELIS_ID|HASTA_ID|HASTA_SAYI|FACILITY_CODE|FACILITY_ID|KURUMKODU|USER_ID|KULLANICI|KULLANICI_ADI|CREATED_BY|UPDATED_BY|SON_MODIFIED_BY|AKTIF|DURUM|DIL_ID|DIL|SERVISKODU|DOKTORKODU|DEPO_ID|DEPO_KOD|COMPANY_ID|KURUM_ID)$/;
    const edges=new Map();for(const [a,ca,b,cb,k,n] of S.r){if(a===b||GEN.test(ca)||GEN.test(cb))continue;const ta=byBare.get(bare(S.t[a])),tb=byBare.get(bare(S.t[b]));
      if(!ta||!tb||ta===tb||SD.nb[a].size>8||SD.nb[b].size>8)continue;const e=edges.get(ta+'|'+tb)||{a:ta,b:tb,w:0,fk:false};e.w+=n;e.fk=e.fk||k==='fk';edges.set(ta+'|'+tb,e)}
    const up={},size={},find=x=>up[x]===undefined||up[x]===x?x:(up[x]=find(up[x]));for(const k in R){size[R[k]]=(size[R[k]]||0)+1}
    for(const e of [...edges.values()].filter(e=>e.fk||e.w>=3).sort((x,y)=>(y.fk-x.fk)||(y.w-x.w))){const ra=find(R[e.a]),rb=find(R[e.b]);
      if(ra===rb||size[ra]>1&&size[rb]>1||size[ra]+size[rb]>12)continue;const [big,small]=size[ra]>=size[rb]?[ra,rb]:[rb,ra];up[small]=big;size[big]+=size[small]}
    for(const k in R)R[k]=find(R[k])}
  return FAM[key]=R}
function famPaint(){const sec=document.querySelector('main section:not([hidden])');if(!sec)return;
  const ds=sec.querySelectorAll('details.sm-sec[data-k]');if(!ds.length)return;
  const key=(ds[0].className.match(/\b(cc|ec|mc|ac)-t\b/)||[])[1],src={cc:'CMCOL',ec:'ENCOL',mc:'MMCOL',ac:'ADCOL'}[key];
  const data={CMCOL:typeof CMCOL!=='undefined'?CMCOL:null,ENCOL:typeof ENCOL!=='undefined'?ENCOL:null,MMCOL:typeof MMCOL!=='undefined'?MMCOL:null,ADCOL:typeof ADCOL!=='undefined'?ADCOL:null}[src];
  if(!data||!data.T)return;const R=famRoots(key,data.T);
  const size={};for(const k in R)size[R[k]]=(size[R[k]]||0)+1;
  // order: the most used table, then the rest of its family right under it, then the next most used table not shown yet and its family ...
  // (the list already comes most used first); families get the hues in the order they appear, so two neighbouring families never match
  // the "Sıra" choice (same for the four apps, remembered): aile aile (default), most used one by one (the order the tab drew), name
  if(colSort==null)colSort=['fam','use','name'].includes(lsGet('codemap.colSort'))?lsGet('codemap.colSort'):'fam';
  const bar=sec.querySelector('.bar');if(bar&&!bar.querySelector('#csort')){bar.insertAdjacentHTML('beforeend',`<select id="csort">${[['fam','Sıra: en çok kullanılan · aile aile'],['use','Sıra: en çok kullanılan · tek tek'],['name','Sıra: ada göre']].map(([v,t])=>fo(v,t,colSort)).join('')}</select>`);
    bar.querySelector('#csort').onchange=e=>{colSort=e.target.value;lsSet('codemap.colSort',colSort);render()}}
  const nm=d=>d.dataset.k.replace(/^[A-Z0-9_]+\./,'');
  const fam=d=>R[d.dataset.k]||d.dataset.k,byF=new Map();for(const d of ds){const r=fam(d);if(!byF.has(r))byF.set(r,[]);byF.get(r).push(d)}
  const list=colSort==='fam'?[...byF.values()].flat():colSort==='use'?[...ds]:[...ds].sort((a,b)=>nm(a).localeCompare(nm(b),'tr'));
  const par=ds[0].parentNode;if([...ds].every(d=>d.parentNode===par)){const tail=ds[ds.length-1].nextSibling;for(const d of list)par.insertBefore(d,tail)}
  let hi=0;const hue=new Map();
  for(const d of list){const r=fam(d);
    if(size[r]<2){d.dataset.solo='1';continue}      // a table with no relative keeps the main (violet) colour
    if(!hue.has(r))hue.set(r,FAMH[hi++%FAMH.length]);d.style.setProperty('--fh',String(hue.get(r)));d.dataset.fam=r;
    const sm=d.querySelector('summary');if(size[r]>1&&sm&&!sm.querySelector('.fam'))sm.querySelector('b')?.insertAdjacentHTML('afterend',
      `<span class="kb fam" title="Aynı ailedeki tablolar aynı renkte">aile: ${esc(r.startsWith('P')&&key==='ec'?'paket '+r.slice(1):r)} · ${size[r]}</span>`)}}
// table state, shared by Kolon anlamları and Geçişler (core/tools/tablo_durum.py -> TDUR_<group> in the project's data file): the reasons a
// table may be unused. bos: no row in PREPROD. eski: the newest audit date (EKLE_TARIH, UPDATE_DATE, CREATED ...) is before the cut (two years
// before the reading), or the name marks a backup / old copy (YEDEK, YDK, BCK, BAK, BKP, BACKUP, OLD, ESKI, a date at the end). A table with
// no audit date column is judged only by its rows. ro: the code only reads the table (a lookup / definition table): its date is not used,
// a table nothing has written for years is still in use when the code reads it. "kodda yok" is each tab's own measure and is added there
// ({k:'kod'}); tdB draws the badges.
const TD_NAME=/(^|_)(OLD|ESKI|YEDEK|YDK|BAK|BCK|BKP|BACKUP)(_|$)|_\d{6,8}$/;
function tdWhy(grp,t,ro){const S=typeof window['TDUR_'+grp]==='object'?window['TDUR_'+grp]:null,r=S&&S.T?S.T[t]:null,w=[],dt=d=>d.split('-').reverse().join('.');
  if(r&&r[0]===0)w.push({k:'bos',l:'boş',t:`${S.env}'da satır yok (${S.date}).`});
  const nm=TD_NAME.test(t.replace(/^[A-Z0-9_$#]+\./,''));
  const old=!ro&&r&&r[0]&&r[2]&&r[2]<S.cut;
  if(old||nm)w.push({k:'eski',l:'eski',t:[old?`Son kayıt ${dt(r[2])} (${r[3]}); ${S.years} yıldan eski.`:'',nm?'Adında yedek / eski kopya işareti var.':''].filter(Boolean).join(' ')});
  return w}
const tdB=w=>w.map(x=>`<span class="kb td-${x.k}" title="${esc(x.t)}">${esc(x.l)}</span>`).join('');
// shared filter-bar bits: <option> with selection, write/read select, text box that re-renders after a pause and keeps the caret
const fo=(v,t,cur)=>`<option value="${esc(v)}"${String(cur)===String(v)?' selected':''}>${esc(t)}</option>`;
const modeSel=(id,cur)=>`<select id="${id}">${fo('','Yazan + okuyan',cur)}${fo('W','Yalnız yazanlar',cur)}${fo('R','Yalnız okuyanlar',cur)}</select>`;
const clrBtn=id=>`<button type="button" class="lnk" id="${id}">Filtreleri temizle</button>`;
function typed(id,set){const i=$('#'+id);if(i)i.oninput=e=>{set(e.target.value);clearTimeout(window._t);window._t=setTimeout(()=>{render();const j=$('#'+id);if(j){j.focus();j.setSelectionRange(j.value.length,j.value.length)}},250)}}
const LG_WR=[[gsSw('var(--w)'),'yazıyor (INSERT / UPDATE / DELETE / MERGE)'],[gsSw('var(--r)'),'yalnız okuyor']];
const legend=`<div class="legend">${gsBox(LG_WR,'Gösterge','l')}</div>`;
const legendH=h=>`<div class="legend">${gsBox([...LG_WR,...h.split(' · ').map(x=>{const i=x.indexOf(': ');return [`<kbd>${x.slice(0,i)}</kbd>`,x.slice(i+2)]})],'Gösterge','l')}</div>`;


// a box label measured with the real font: shortened (…) until it fits the box, so no text runs over the border.
// Measured on a canvas with the label's computed font (read once per picture): no layout per box, ~800 boxes stay fast
const fitCv=document.createElement('canvas').getContext('2d');
function fitFont(t){const cs=getComputedStyle(t);return parseFloat(cs.fontSize)?`${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`:''}
function fitTxt(t,s,max,font){if(!font){t.textContent=cut(s,Math.floor((max+14)/6.6));return}fitCv.font=font;
  let w=fitCv.measureText(s).width;if(w<=max)return;let n=s.length;
  while(n>4&&w>max){n=Math.max(4,Math.min(n-1,Math.floor(n*max/w)));w=fitCv.measureText(cut(s,n)).width}t.textContent=cut(s,n)}
// scrolling (page or any box): flows hold their hover highlight and the tooltip until the scroll has been still for 140 ms
const flowScroll={on:false,t:0,after:new Set()};
addEventListener('scroll',()=>{if(!flowScroll.on){flowScroll.on=true;tipOff()}clearTimeout(flowScroll.t);
  flowScroll.t=setTimeout(()=>{flowScroll.on=false;for(const f of flowScroll.after)f();flowScroll.after.clear()},140)},{capture:true,passive:true});
// ---------- generic 3/4 column flow
function flow(container,cols,links,opts){
  // cols: [{title, nodes:[{id,label,title,cls,onclick}]}], links: [{a,b,m}]
  const rowH=22,colW=opts.colW||250,gap=opts.gap||110,top=28,maxN=Math.max(...cols.map(c=>c.nodes.length),1);let font;
  const sepN=Math.max(0,...cols.map(c=>c.nodes.filter(n=>n.sep).length));let subFont;      // n.sep: a group caption above the box
  const CW=cols.map(c=>Math.round(colW*(c.w||1))),CX=CW.map((w,i)=>CW.slice(0,i).reduce((s,v)=>s+v+gap,0));   // c.w: column width factor (e.g. long procedure names)
  const W=CX[CX.length-1]+CW[CW.length-1]+10,H=top+maxN*rowH+sepN*18+10+(opts.focus?18:0);
  const svg=el('svg',{width:W,height:H,viewBox:`0 0 ${W} ${H}`},container);
  // gl: all links as one path per colour (few DOM nodes = no freeze); ghv/gon: only the lit links, drawn on demand
  const gl=el('g',{},svg),ghv=el('g',{},svg),gon=el('g',{},svg),gn=el('g',{},svg),pos=new Map(),nodeEls=new Map(),adj=new Map();
  const addAdj=(a,b,e)=>{if(!adj.has(a))adj.set(a,[]);adj.get(a).push([b,e])};
  cols.forEach((c,ci)=>{const x=CX[ci],cw=CW[ci],fc='fc'+(ci%6);txt(svg,x,16,c.title,'m fh '+fc);
    let off=0;c.nodes.forEach((n,i)=>{if(n.sep){off+=18;const sy=top+i*rowH+off-8;el('line',{x1:x,x2:x+cw,y1:sy-4,y2:sy-4,class:'fsepl'},svg);txt(svg,x+2,sy+6,n.sep,'fsep')}
      const y=top+i*rowH+off;pos.set(n.id,{x,y,ci,w:cw});
      const g=el('g',{class:'node '+fc},gn);el('rect',{x,y,width:cw,height:rowH-5,rx:4},g);
      if(n.mark)el('rect',{x,y,width:4,height:rowH-5,fill:n.mark},g);
      // n.tag: a short badge at the box's right end (e.g. GET / POST); the label gets the room left of it
      // n.sub: a short faint note left of the tag (e.g. where the screen calls it); it takes at most ~45% of the box
      const info=opts.info&&n.title,iw=info?18:0;   // opts.info: an ⓘ at the right end opens the card; hover only lights the chain
      const tw=(n.tag?n.tag.length*6+12:0)+iw,lt=txt(g,x+9,y+12,n.label);if(font===undefined)font=fitFont(lt);let sw=0;
      if(n.sub){const st=txt(g,x+cw-6-tw,y+12,n.sub,'fsub','end');if(subFont===undefined)subFont=fitFont(st);let sm=Math.floor((cw-14-tw)*.38);
        if(n.subLow&&font){fitCv.font=font;sm=Math.min(sm,Math.floor(cw-14-tw-fitCv.measureText(n.label).width-14))}     // n.subLow: the label goes first, the sub only gets what is left
        if(sm<28){st.remove()}else fitTxt(st,n.sub,sm,subFont);
        if(!st.isConnected)sw=0;else if(subFont){fitCv.font=subFont;sw=fitCv.measureText(st.textContent).width+10}else sw=st.textContent.length*5.5+10}
      fitTxt(lt,n.label,cw-14-tw-sw,font);
      if(n.tag)txt(g,x+cw-6-iw,y+12,n.tag,'ftag ftag-'+n.tag,'end');
      const card=()=>n._tt||(n._tt=typeof n.title==='function'?n.title():n.title||esc(n.label));     // n.title may be a function: built when first shown
      if(info){const ig=el('g',{class:'finfo'},g);el('rect',{x:x+cw-iw-2,y,width:iw+2,height:rowH-5,class:'finfo-hit'},ig);el('circle',{cx:x+cw-11,cy:y+(rowH-5)/2,r:6.5},ig);txt(ig,x+cw-11,y+12,'i','finfo-t','middle');
        ig.onclick=e=>{e.stopPropagation();flowInfo(ig,card())};ig.ondblclick=e=>e.stopPropagation();ig.onmouseenter=e=>e.stopPropagation()}
      else g.onmousemove=e=>tipOn(e,card());
      g.onmouseleave=()=>{if(!info)tipOff();hov(null)};
      g.onmouseenter=()=>hov(n.id);
      // opts.pin: a click keeps the node's chain lit (click again or on empty space: release); the node's own action moves to double-click
      // a second click on the pinned box keeps only its chain (focus); in focus a click on it brings everything back, still pinned
      if(opts.pin){g.onclick=e=>{e.stopPropagation();if(pinned!==n.id)pin(n.id);else if(opts.focus)full(n.id);else focus(n.id)};if(n.onclick)g.ondblclick=n.onclick}
      else if(n.onclick)g.onclick=n.onclick;nodeEls.set(n.id,g)})});
  let pinned=opts.pin?opts.pinned||null:null;
  if(opts.pin)svg.onclick=()=>opts.focus?full(null):pin(null);     // empty space: release (in focus: back to the whole picture)
  if(opts.focus)txt(svg,0,H-6,'Yalnız seçili zincir','m');
  const E=[],base=new Map(),seenL=new Set();
  for(const l of links){const a=pos.get(l.a),b=pos.get(l.b),k=l.a+'>'+l.b;if(!a||!b||seenL.has(k))continue;seenL.add(k);
    const x1=a.x+a.w,y1=a.y+(rowH-5)/2,x2=b.x,y2=b.y+(rowH-5)/2,mx=(x1+x2)/2,m=l.m||'',d=`M${x1},${y1}C${mx},${y1} ${mx},${y2} ${x2},${y2}`;
    // base paths are cut per colour, column gap and 25-row band: a screen tile repaints only the links that cross it (not every curve)
    const bk=m+'|'+a.ci+'|'+Math.floor(Math.min(y1,y2)/(rowH*25));
    E.push([d,m]);base.set(bk,(base.get(bk)||'')+d);addAdj(l.a,l.b,E.length-1);addAdj(l.b,l.a,E.length-1)}
  for(const [bk,d] of base){const m=bk.split('|')[0];el('path',{d,class:'lk'+(m?' '+m:'')},gl)}
  // highlight everything connected left and right of the node with class c ('on' = selected / hovered, 'hv' = hover while one is pinned)
  const litN={on:[],hv:[]};
  function lit(id,c){if(!nodeEls.has(id))return;const seen=new Set([id]),es=new Set(),mark=x=>{const g=nodeEls.get(x);g.classList.add(c);litN[c].push(g)};mark(id);
    for(const sgn of [-1,1]){let front=[id];while(front.length){const nx=[];for(const f of front)for(const [b,e] of adj.get(f)||[]){if(Math.sign(pos.get(b).ci-pos.get(f).ci)!==sgn)continue;es.add(e);if(!seen.has(b)){seen.add(b);mark(b);nx.push(b)}}front=nx}}
    const by=new Map();for(const e of es){const [d,m]=E[e];by.set(m,(by.get(m)||'')+d)}
    for(const [m,d] of by)el('path',{d,class:`lk ${m} ${c}`},c==='on'?gon:ghv)}
  function clr(c){for(const g of litN[c])g.classList.remove(c);litN[c]=[];(c==='on'?gon:ghv).replaceChildren()}
  // hover is applied once per frame: moving between nodes does not toggle the whole picture twice
  let hovId=null,shown=null,raf=0;
  // while the page scrolls the boxes slide under a still mouse: no highlight then, only once the scroll stops (flowScroll)
  const hovLater=()=>{if(!raf)raf=requestAnimationFrame(()=>{raf=0;applyHov()})};
  function hov(id){hovId=id;if(flowScroll.on){flowScroll.after.add(hovLater);return}hovLater()}
  function applyHov(){const id=hovId;if(id===shown)return;shown=id;
    if(pinned){clr('hv');if(id&&id!==pinned)lit(id,'hv');return}
    clr('on');svg.classList.toggle('dim',!!id);if(id)lit(id,'on')}
  function pin(id){pinned=id;clr('on');clr('hv');svg.classList.toggle('dim',!!id);svg.classList.toggle('pinned',!!id);if(id)lit(id,'on');shown=undefined;applyHov();if(opts.onpin)opts.onpin(id)}
  // focus: redraw with only the boxes on the node's chain; full: redraw the original columns
  function chainOf(id){const seen=new Set([id]);for(const sgn of [-1,1]){let front=[id];while(front.length){const nx=[];for(const f of front)for(const [b] of adj.get(f)||[]){if(Math.sign(pos.get(b).ci-pos.get(f).ci)!==sgn||seen.has(b))continue;seen.add(b);nx.push(b)}front=nx}}return seen}
  function swap(c,o){tipOff();const ns=flow(container,c,links,o);svg.replaceWith(ns)}
  function focus(id){const keep=chainOf(id);swap(cols.map(c=>({...c,nodes:c.nodes.filter(n=>keep.has(n.id))})),{...opts,pinned:id,focus:true,full:[cols,opts]})}
  function full(id){const [c,o]=opts.full;swap(c,{...o,pinned:id});if(!id&&o.onpin)o.onpin(null)}
  if(pinned&&nodeEls.has(pinned))pin(pinned);else pinned=null;
  return svg;
}


// ---------- schema relations (declared FKs + join predicates seen in PL/SQL)
const SCOL={KLINIK:'#2e86ab',KLINIK_ADM:'#8e5ea2',KLINIK_AMH:'#3c9d5d',ENABIZ:'#c98a0b',SNAP:'#3c9d5d',RAPOR:'#8e5ea2',MIRTH:'#d1495b','':'#888'};     // + web/*.js add their schemas
function mkSch(S){const nb=S.t.map(()=>new Map());   // table -> Map(other -> {n, fk, pairs:[[myCol, otherCol, kind, n, dir]]})
  for(const [a,ca,b,cb,k,n] of S.r){
    for(const [x,cx,y,cy,dir] of [[a,ca,b,cb,'->'],[b,cb,a,ca,'<-']]){
      const o=nb[x].get(y)||{n:0,fk:false,pairs:[]};o.n+=n;if(k==='fk')o.fk=true;o.pairs.push([cx,cy,k,n,k==='fk'?dir:'=']);nb[x].set(y,o)}}
  return {S,nb,sel:null,dep:1,min:1}}
// one schema view, two data sets: CM (D.S: DDL FKs + PL/SQL joins) and E-Nabız (D.EN.SG: EF HasOne/HasMany + HasForeignKey)
// a data set may carry: pin (a click pins instead of centring), center (table it opens on), noKind (no FK / JOIN choice), legend (gsBox rows), note (S=>html)
// a data set comes with its group's data file: schSet(k, data set) in onData (CM below, web/*.js: SCH.en, SCH.mm ...); a newer file replaces it
const SCH={};
let schK='',S={t:[],s:[],c:[],r:[]},nb=[],selS=null,schDepth=1,schMin=1,schPin=null;
function schSet(k,v){if(v)SCH[k]=v;else delete SCH[k];if(schK===k){schK='';if(v)schUse(k)}}
onData('cm',()=>schSet('cm',mkSch(D.S)));
const schF={q:'',schema:'',kind:'',cap:28,off:[]};     // off: schemas whose tables are hidden (their coloured box unticked)
function schUse(k){if(k===schK||!SCH[k])return;schPin=null;schF.schema='';schF.kind='';schF.off=[];if(SCH[schK])Object.assign(SCH[schK],{sel:selS,dep:schDepth,min:schMin});schK=k;({S,nb,sel:selS,dep:schDepth,min:schMin}=SCH[k])}
function sch(){
  // a data set with pin keeps a clicked table pinned (pm); CM centres it on a click
  const sec=$('#v-sch'),SD=SCH[schK]||{},pm=!!SD.pin;
  if(SD.center&&selS==null&&S.t.indexOf(SD.center)>=0)selS=S.t.indexOf(SD.center);    // the table the data set opens on
  {const k=SCHV[view];if(k&&k!=='cm'&&!SCH[k]){sec.innerHTML=(APPS[grpOf(view)]||{}).nodata||'';return}}     // an application tab whose data was not built
  if(selS==null){let best=0;nb.forEach((m,i)=>{if(m.size>nb[best].size)best=i});selS=best}
  const names=S.t.map((n,i)=>i).filter(i=>nb[i].size).sort((a,b)=>S.t[a].localeCompare(S.t[b]));
  // schema boxes: only the schemas the drawing around the selected table can contain (its neighbours, 2 steps when chosen)
  const near=new Set([selS,...nb[selS].keys()]);if(schDepth===2)for(const t of [...near])for(const o of nb[t].keys())near.add(o);
  const nearS=new Set([...near].map(t=>S.s[t]));
  sec.innerHTML=`<div class="bar"><input type="text" id="sin" list="sl" placeholder="Tablo seç…" value="${esc(S.t[selS])}"><datalist id="sl">${names.map(i=>`<option value="${esc(S.t[i])}">${nb[i].size} ilişki</option>`).join('')}</datalist>
   <select id="sdep"><option value="1">1 adım komşular</option><option value="2">2 adım komşular</option></select>
   <select id="smin">${[1,2,3,5,10].map(v=>`<option value="${v}">en az ${v} kullanım</option>`).join('')}</select>
   <input type="text" id="sq" placeholder="Komşu tablo ara…" value="${esc(schF.q)}">
   <select id="ssch">${fo('','Tüm şemalar',schF.schema)}${[...new Set(S.s)].filter(Boolean).sort().map(x=>fo(x,x,schF.schema)).join('')}</select>
   ${SD.noKind?'':`<select id="skind">${fo('','FK + JOIN',schF.kind)}${fo('fk','Yalnız tanımlı FK',schF.kind)}${fo('join','Yalnız JOIN',schF.kind)}</select>`}
   <select id="scap">${[14,28,60,0].map(n=>fo(n,n?`${n} komşu`:'Tüm komşular',schF.cap)).join('')}</select>${clrBtn('sclr')}
   <div class="legend">${gsBox(SD.legend||[[gsSw('var(--w)'),'tanımlı FK'],[gsSw('var(--mute)'),'JOIN (prosedürlerdeki kolon eşleşmesi)'],[gsLw,'çizgi kalınlığı: kaç prosedürde geçtiği']],'Gösterge','l')}
   ${Object.entries(SCOL).filter(([k])=>k&&nearS.has(k)).map(([k,c])=>`<label class="sch-ck" style="--c:${c}"><input type="checkbox" data-sch="${esc(k)}"${schF.off.includes(k)?'':' checked'}><i></i>${esc(k)}</label>`).join('')}</div></div>
   <div class="schwrap"><div class="card" id="sc"></div><div class="card side" id="sside"></div></div>
`;
  $('#sdep').value=schDepth;$('#smin').value=schMin;
  $('#sin').onchange=e=>{const i=S.t.indexOf(e.target.value.trim().toUpperCase());if(i>=0){selS=i;render()}};
  $('#sdep').onchange=e=>{schDepth=+e.target.value;render()};
  $('#smin').onchange=e=>{schMin=+e.target.value;render()};
  typed('sq',v=>schF.q=v);$('#ssch').onchange=e=>{schF.schema=e.target.value;render()};$('#scap').onchange=e=>{schF.cap=+e.target.value;render()};
  if($('#skind'))$('#skind').onchange=e=>{schF.kind=e.target.value;render()};
  sec.querySelectorAll('[data-sch]').forEach(c=>c.onchange=()=>{const k=c.dataset.sch;schF.off=c.checked?schF.off.filter(x=>x!==k):[...schF.off,k];render()});
  $('#sclr').onclick=()=>{Object.assign(schF,{q:'',schema:'',kind:'',cap:28,off:[]});schDepth=1;schMin=1;schPin=null;render()};
  const sq=lc(schF.q.trim());
  // neighbour filter (name, schema, relation kind); the usage minimum applies to the drawing only
  const okF=(t,o)=>!schF.off.includes(S.s[t])&&(!sq||qHit(sq,S.t[t]))&&(!schF.schema||S.s[t]===schF.schema)&&(!schF.kind||(schF.kind==='fk'?o.fk:o.pairs.some(p=>p[2]!=='fk')));
  const ok=(o,t)=>(o.fk||o.n>=schMin)&&okF(t,o);
  const ring1=[...nb[selS].entries()].filter(([t,o])=>ok(o,t)).sort((a,b)=>b[1].fk-a[1].fk||b[1].n-a[1].n).slice(0,schF.cap||Infinity).map(x=>x[0]);
  const shown=new Set([selS,...ring1]),ring2=[];
  if(schDepth===2)for(const t of ring1){[...nb[t].entries()].filter(([o,v])=>!shown.has(o)&&ok(v,o)).sort((a,b)=>b[1].n-a[1].n).slice(0,3).forEach(([o])=>{if(!shown.has(o)&&ring2.length<45){shown.add(o);ring2.push([o,t])}})}
  // column layout: neighbours alternate left / right of the centre table, 2-step neighbours in the outer columns
  const rowH=30,GAP=pm?150:56,PAD=12;     // pinned lines carry a column label in the gap: wider when tables pin
  const cols4={L1:[],R1:[],L2:[],R2:[]};
  ring1.forEach((t,i)=>cols4[i%2?'R1':'L1'].push(t));
  const side=new Map();cols4.L1.forEach(t=>side.set(t,'L'));cols4.R1.forEach(t=>side.set(t,'R'));
  ring2.forEach(([t,p])=>cols4[side.get(p)+'2'].push(t));
  const maxN=Math.max(1,...Object.values(cols4).map(c=>c.length)),H=maxN*rowH+60,cy=H/2;
  const svg=el('svg',{style:'max-width:100%;height:auto'},$('#sc'));
  // labels: neighbours in the centre table's schema drop the shared prefix (full name in the tooltip); every box is
  // measured before the layout so the columns are spaced by the real widths and boxes never overlap
  const pre=(S.t[selS].match(/^[^.]+\./)||[''])[0];
  const LB=new Map(),BW=new Map(),mg=el('g',{class:'sn',style:'visibility:hidden'},svg);
  for(const t of [selS,...ring1,...ring2.map(x=>x[0])]){const n=S.t[t],lab=cut(t!==selS&&pre&&n.startsWith(pre)?n.slice(pre.length):n,t===selS?40:30);
    const tx=txt(mg,0,0,lab,'','start');if(t===selS)tx.setAttribute('font-weight','700');
    let tw=0;try{tw=tx.getComputedTextLength()}catch(_){}if(!tw)tw=lab.length*8.4;LB.set(t,lab);BW.set(t,Math.max(70,tw+32))}
  mg.remove();
  const cw=k=>Math.max(0,...cols4[k].map(t=>BW.get(t))),w0=BW.get(selS)/2;
  const X={L1:-(w0+GAP+cw('L1')/2),R1:w0+GAP+cw('R1')/2};
  X.L2=X.L1-cw('L1')/2-GAP-cw('L2')/2;X.R2=X.R1+cw('R1')/2+GAP+cw('R2')/2;
  let lo=-w0,hi=w0;for(const k in cols4)if(cols4[k].length){lo=Math.min(lo,X[k]-cw(k)/2);hi=Math.max(hi,X[k]+cw(k)/2)}
  const W=Math.ceil(hi-lo+2*PAD),cx=PAD-lo;
  svg.setAttribute('width',W);svg.setAttribute('height',H);svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const gl=el('g',{},svg),gn=el('g',{},svg),P=new Map([[selS,[cx,cy]]]);
  for(const k in cols4){const c=cols4[k],y0=cy-(c.length-1)*rowH/2;c.forEach((t,i)=>P.set(t,[cx+X[k],y0+i*rowH]))}
  // tooltip cards: "Bağ" = every column pair between two tables (FK direction child → parent, JOIN with its count), "Tablo" = sizes
  const sn=t=>S.t[t].replace(/^[^.]+\./,''),unit=schK==='cm'?'prosedürde':'sorguda',fkL=schK==='cm'?'tanımlı FK':schK==='en'?'EF ilişkisi':'EF / FK';
  const pairRows=(a,b,o)=>o.pairs.slice(0,12).map(([x,y,k,n,d])=>`<div class="tpr"><code>${k==='fk'&&d==='<-'?`${esc(sn(b))}.${esc(y)} → ${esc(sn(a))}.${esc(x)}`:`${esc(sn(a))}.${esc(x)} ${k==='fk'?'→':'='} ${esc(sn(b))}.${esc(y)}`}</code>${k==='fk'?`<span class="tpk fk">${fkL}</span>`:`<span class="tpk jn">JOIN</span><span class="tpn">${n} ${unit}</span>`}</div>`).join('')+(o.pairs.length>12?`<div class="tpm">… ${o.pairs.length-12} eşleşme daha</div>`:'');
  const bagH=(a,b,o)=>`<div class="tph">Bağ · ${o.pairs.length} kolon eşleşmesi</div>${pairRows(a,b,o)}`;
  const pairsHtml=(a,b,o)=>`<div class="tpc"><div class="tpt"><b>${esc(sn(a))}</b>↔<b>${esc(sn(b))}</b></div>${bagH(a,b,o)}</div>`;
  const par=new Map(ring1.map(t=>[t,selS]));ring2.forEach(([t,p])=>par.set(t,p));
  const nodeHtml=t=>{const q=par.get(t),ex=pm&&schPin!=null&&schPin!==t&&schPin!==q&&nb[t].has(schPin)?schPin:null;
    return `<div class="tpc"><div class="tpt"><b>${esc(S.t[t])}</b><span class="tps" style="--c:${SCOL[S.s[t]]||'#888'}">${esc(S.s[t]||'?')}</span></div>`+
      (q!=null?`<div class="tph">Bağ · ${esc(sn(q))} ile · ${nb[t].get(q).pairs.length} kolon eşleşmesi</div>${pairRows(t,q,nb[t].get(q))}`:'')+
      (ex!=null?`<div class="tph">Bağ · ${esc(sn(ex))} ile (sabitlenen) · ${nb[t].get(ex).pairs.length} kolon eşleşmesi</div>${pairRows(t,ex,nb[t].get(ex))}`:'')+
      `<div class="tph">Tablo</div><div class="tpr">${nb[t].size} ilişkili tablo · ${S.c[t]?S.c[t].split(',').length+' kolon':'kolon bilgisi yok'}</div></div>`};
  const LN=[],NG=new Map();
  // lines run between the facing box edges (never under a name); x / y of the curve's middle is kept for the pinned label
  // the curve runs between the two column edges (the gap holds no box); a straight piece joins a narrower box to its column edge
  const colOf=new Map();for(const k in cols4)cols4[k].forEach(t=>colOf.set(t,k));const cwOf=t=>t===selS?BW.get(selS):cw(colOf.get(t));
  const line=(a,b)=>{const o=nb[a].get(b);if(!o)return;const [x1,y1]=P.get(a),[x2,y2]=P.get(b),sg=Math.sign(x2-x1)||1;
    const xa=x1+sg*BW.get(a)/2,xb=x2-sg*BW.get(b)/2,ca=x1+sg*cwOf(a)/2,cb=x2-sg*cwOf(b)/2,mx=(ca+cb)/2;
    const p=el('path',{d:`M${xa},${y1} L${ca},${y1} C${mx},${y1} ${mx},${y2} ${cb},${y2} L${xb},${y2}`,class:'sl'+(o.fk?' fk':''),'stroke-width':Math.min(8,1+Math.log2(1+o.n)),'stroke-dasharray':o.fk?'':'5 4'},gl);
    LN.push([a,b,p,cb,y2,o,sg]);
    p.onmousemove=e=>{p.classList.add('on');tipOn(e,pairsHtml(a,b,o))};p.onmouseleave=()=>{if(!pm||!p.classList.contains('pin'))p.classList.remove('on');tipOff()}};
  ring1.forEach(t=>line(selS,t));ring2.forEach(([t,p])=>line(p,t));
  for(const [t,[x,y]] of P){const g=el('g',{class:'sn'+(t===selS?' c':''),style:`--neon:${SCOL[S.s[t]]||'#888'}`},gn),lab=LB.get(t);
    // the box width was measured before the layout; the coloured dot sits left of the name
    const rc=el('rect',{y:y-12,height:24,rx:6},g),dot=el('circle',{cy:y,r:4,fill:SCOL[S.s[t]]||'#888'},g),tx=txt(g,x,y+4,lab,'','start');
    if(t===selS)tx.setAttribute('font-weight','700');
    const w=BW.get(t),x0=x-w/2;rc.setAttribute('x',x0);rc.setAttribute('width',w);dot.setAttribute('cx',x0+11);tx.setAttribute('x',x0+21);
    g.onmousemove=e=>tipOn(e,nodeHtml(t));g.onmouseleave=tipOff;
    NG.set(t,g);
    if(!pm)g.onclick=()=>{selS=t;render()}}
  // E-Nabız: a click keeps the table's lines and neighbours lit (click again / empty space: release); hovering another while one is
  // pinned lights it dimmer; double-click centres the table (as a single click does in the CM view)
  if(pm){
    const mark=(t,c)=>{NG.get(t).classList.add(c);for(const [a,b,p] of LN)if(a===t||b===t){p.classList.add(c);NG.get(a===t?b:a).classList.add(c)}};
    const clr=c=>svg.querySelectorAll('.'+c).forEach(x=>x.classList.remove(c));
    let hT=null,hShown,hRaf=0;     // hover applied once per frame (as in flow()): moving across tables does not repaint twice
    const applyH=()=>{const t=hT;if(t===hShown)return;hShown=t;
      if(schPin==null){clr('on');svg.classList.toggle('dimS',t!=null);if(t!=null)mark(t,'on')}else{clr('hv');if(t!=null&&t!==schPin)mark(t,'hv')}};
    const hov=t=>{hT=t;if(!hRaf)hRaf=requestAnimationFrame(()=>{hRaf=0;applyH()})};
    // pinned lines get a small label in the gap beside the far table, on its row (rows are 30px apart, so labels never collide):
    // the first column pair (short), +n when there are more
    const gt=el('g',{},svg),lbl=([a,b,p,ex,my,o,sg])=>{const [x,y,k,,d]=o.pairs[0],f=k==='fk'&&d==='<-'?`${y} → ${x}`:`${x} ${k==='fk'?'→':'='} ${y}`,s=(f.length<=20?f:cut(k==='fk'&&d==='<-'?y:x,20))+(o.pairs.length>1?` +${o.pairs.length-1}`:'');
      const g=el('g',{class:'slb'},gt),r=el('rect',{y:my-8,height:16,rx:4},g),tx=txt(g,0,my+4,s,'','middle');
      let w=0;try{w=tx.getComputedTextLength()}catch(_){}if(!w)w=s.length*6.4;const mx=ex-sg*(w/2+11);tx.setAttribute('x',mx);r.setAttribute('x',mx-w/2-5);r.setAttribute('width',w+10)};
    const pin=t=>{schPin=t;clr('on');clr('hv');clr('pin');gt.replaceChildren();svg.classList.toggle('dimS',t!=null);if(t!=null){mark(t,'on');svg.querySelectorAll('.sl.on').forEach(p=>p.classList.add('pin'));for(const L of LN)if(L[0]===t||L[1]===t)lbl(L)}hShown=undefined;applyH()};
    for(const [t,g] of NG){
      g.onclick=e=>{e.stopPropagation();pin(schPin===t?null:t)};
      g.ondblclick=()=>{selS=t;schPin=null;render()};
      g.onmouseenter=()=>hov(t);
      g.onmouseleave=()=>{tipOff();hov(null)}}
    svg.onclick=()=>pin(null);
    pin(schPin!=null&&NG.has(schPin)?schPin:null)}
  // side panel: relations list + columns
  const rels=[...nb[selS].entries()].filter(([t,o])=>okF(t,o)).sort((a,b)=>b[1].fk-a[1].fk||b[1].n-a[1].n);
  const jc=new Set(rels.flatMap(([,o])=>o.pairs.map(p=>p[0])));
  const cols=S.c[selS]?S.c[selS].split(','):[];
  $('#sside').innerHTML=`<h3>${esc(S.t[selS])} <span style="color:var(--mute);font-weight:400">· ${esc(S.s[selS]||'')}</span></h3>
   <div class="note" style="margin:0 0 8px">${rels.length} ilişkili tablo${rels.length>ring1.length?` (grafikte ${ring1.length})`:''}</div>
   ${rels.slice(0,60).map(([o,v])=>`<div class="rel" data-t="${o}"><b>${esc(S.t[o])}</b> ${v.fk?'<span style="color:var(--w)">FK</span>':''} <span style="color:var(--mute)">${v.n} kullanım</span><br>${v.pairs.slice(0,4).map(([x,y,k,n,d])=>`<code>${esc(x)} ${k==='fk'?(d==='->'?'→':'←'):'='} ${esc(y)}</code>`).join(' · ')}${v.pairs.length>4?' …':''}</div>`).join('')}
   <h3 style="margin-top:14px">Kolonlar (${cols.length}) <span style="color:var(--mute);font-weight:400">· turuncu = ilişkide kullanılan</span></h3>
   <div class="colgrid">${cols.map(c=>`<span class="${jc.has(c)?'j':''}">${esc(c)}</span>`).join('')||'<span>DDL bulunamadı</span>'}</div>`;
  $('#sside').querySelectorAll('.rel').forEach(d=>d.onclick=()=>{selS=+d.dataset.t;render()});
}
// ---------- Arayüz haritası: Hekim -> ana menü -> ekran -> açtığı ekran / popup / sekme (prosedür ve tablo yok)
let NV={presets:{},svc:{},kinds:{}},CK={};      // the UI map comes with its own data file (DATA_BASE)
onData(DATA_BASE,()=>{NV=D.NAV||{presets:{},svc:{},kinds:{}};CK=NV.ck||{};if(!NV.presets[nvPre])nvPre=nvKeys()[0]||''});
// two screens share the tree code: "Arayüz haritası" (CM presets) and "E-Nabız haritası" (presets with "app", Angular)
let nvGrp='cm';
// preset group: screens.json "app" -> the application that registered it (app(.., {preset})), none -> CM
const nvGrpOf=k=>{const a=(NV.presets[k]||{}).app;return PRESETG[a]||a||'cm'};      // a project file maps its screens.json "app" value (preset:)
const nvKeys=()=>Object.keys(NV.presets).filter(k=>nvGrpOf(k)===nvGrp);
// kind names: a preset may rename one (screens.json "kinds": {"dis": "... dışı"})
const nvKind=k=>((NV.presets[nvPre]||{}).kinds||{})[k]||NV.kinds[k]||k;
let nvKindF='',nvCkF='',nvPre=nvKeys()[0]||'',nvSvc='',nvOpen=null,nvSel=0,nvQ='',nvHits=[],nvHi=-1,nvFocus=null,nvZ=1;     // nvFocus: only this box's branch is drawn
// "Çıkma şartları": per-viewer convenience only (browser storage may be unavailable)
const lsGet=k=>{try{return localStorage.getItem(k)}catch(e){return null}},lsSet=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};
let nvMode=lsGet('codemap.nvMode')==='col'?'col':'tree',nvCond=true,nvOnly=lsGet('codemap.nvOnly')==='1',nvDocs=lsGet('codemap.nvDocs')!=='0';     // guide / PDF badges: on unless turned off (a new address has no saved choice)
const trl=s=>String(s||'').toLocaleLowerCase('tr');
const svcName=c=>(NV.svc||{})[c]||c;
function nvTree(){const P=NV.presets[nvPre];if(!P)return null;
  if(!P.T){const N=P.n.map((a,i)=>({i,t:a[0],k:a[1],p:a[2],l:a[3],v:a[4],f:a[5],c:a[6],svc:a[7],y:a[8],pr:a[9],r:a[10],s:a[11],d:a[12],u:a[13],o:a[14],b:a[15]||'',x:a[16]||[],
      ca:a[17]||[],cp:a[18]||[],co:a[19]||0,img:a[20]||'',doc:a[21]||'',ch:[],lv:0,refs:[]}));
    const C=P.C||[];
    for(const n of N){if(n.p>=0){N[n.p].ch.push(n.i);n.lv=N[n.p].lv+1}if(n.r>=0)N[n.r].refs.push(n.i)
      n.cq=trl(n.ca.map(j=>{const a=C[j];return [a[0],a[2],a[3],a[4],a[5],a[7],a[8].join(' '),a[9].join(' '),a[10].join(' ')].join(' ')}).join(' '))}
    P.T=N}
  return P.T}
// n.svc: the user's services it needs (any of) and '!XX' = hidden for that service
const nvPos=n=>n.svc.filter(c=>c[0]!=='!'),nvNeg=n=>n.svc.filter(c=>c[0]==='!').map(c=>c.slice(1));
const nvOk=n=>!nvSvc||(!nvPos(n).length||nvPos(n).includes(nvSvc))&&!n.svc.includes('!'+nvSvc);
// service chosen: how many screens that service reaches, how many are its own, how many are hidden for it
function nvSvcCnt(N){const M=N.filter(n=>n.k!=='kok'),on=M.filter(n=>nvShown(N,n.i)),own=on.filter(n=>nvPos(n).includes(nvSvc)).length;return `${on.length} ekran${own?` · ${own} özel`:''} · ${M.length-on.length} gizli`}
function nvShown(N,i){for(let n=N[i];n;n=n.p>=0?N[n.p]:null)if(!nvOk(n))return false;return true}
function nvPath(N,i){const a=[];for(let n=N[i];n;n=n.p>=0?N[n.p]:null)a.unshift(n.i);return a}
function nvReveal(N,i){for(const j of nvPath(N,i).slice(0,-1))nvOpen.add(j)}
// the other ways to a node: "→ yukarıda" copies of it or of any screen on its path (Konsol › Tıbbi Kart for Yeni Rapor under Ajanda › Tıbbi Kart)
function nvAlt(N,i){const own=N[i].r>=0?N[i].r:i,out=[];
  for(const j of nvPath(N,own).slice(1))for(const r of N[j].refs)if(r!==i&&N[r].p>=0&&nvShown(N,r))out.push(r);return out}
const nvC=()=>NV.presets[nvPre].C||[];
// inherited = the screens above: their own conditions and their content (page) conditions
function nvInh(N,n){const out=[],seen=new Set(n.ca);for(let a=n.p>=0?N[n.p]:null;a;a=a.p>=0?N[a.p]:null)for(const j of a.ca.concat(a.cp))if(!seen.has(j)){seen.add(j);out.push([j,a.i])}return out}
const nvLine=n=>[...new Set(n.ca.map(j=>nvC()[j][0]))].join(n.co?' / veya ':' · ');
function nav(){
  const sec=$('#v-nav'),N=nvTree();
  if(!N){sec.innerHTML='<p class="note">Arayüz haritası verisi yok.</p>';return}
  if(!nvOpen)nvOpen=new Set([0]);      // the tree comes closed: only the root's row (main menu); + / 1-4 / Tümünü aç open the rest
  if(!sec.dataset.ready){
    const byName=(a,b)=>svcName(a).localeCompare(svcName(b),'tr'),used=[...new Set(N.flatMap(n=>n.svc).map(c=>c.replace('!','')))].sort(byName),
      rest=Object.keys(NV.svc||{}).filter(c=>!used.includes(c)).sort(byName);
    const kinds=[...new Set(N.map(n=>n.k))].filter(k=>k!=='kok');
    if(!used.includes(nvSvc)&&!rest.includes(nvSvc))nvSvc='';
    sec.innerHTML=`<div class="nv-bar">
      ${nvKeys().length>1?`<label>Ön ayar <select id="nvp">${nvKeys().map(k=>`<option${k===nvPre?' selected':''}>${esc(k)}</option>`).join('')}</select></label>`:''}
      ${used.length?`<label title="Yalnız bu servisin girebildiği ekranlar">Servis <select id="nvs"><option value="">Tüm servisler</option>${[['Kendine özel ekranı olan servisler',used],['Diğer servisler (genel ekranlar)',rest]].filter(g=>g[1].length).map(([t,l])=>`<optgroup label="${t}">${l.map(c=>`<option value="${esc(c)}"${c===nvSvc?' selected':''}>${esc(svcName(c))} (${esc(c)})</option>`).join('')}</optgroup>`).join('')}</select></label>`:''}
      <span class="nv-mode" role="group" aria-label="Görünüm">${nvFlowOk()?'<button type="button" data-m="flow">Akış</button>':''}<button type="button" data-m="col">Sütunlar</button><button type="button" data-m="tree">Ağaç</button></span>
      <span class="nv-lv" role="group" aria-label="Açık seviye">${[1,2,3,4].map(l=>`<button data-l="${l}" title="${l}. seviyeye kadar aç">${l}</button>`).join('')}<button data-l="99">Tümünü aç</button><button data-l="0">Kapat</button></span>
      <label><input type="checkbox" id="nvco"${nvOnly?' checked':''}> Yalnız şartlılar</label>
      <label title="Kullanım kılavuzu ve teknik PDF bağlantıları"><input type="checkbox" id="nvdoc"${nvDocs?' checked':''}> Kılavuzlar</label>
      ${nvGrp!=='cm'?`<label>Tür <select id="nvk">${fo('','Hepsi',nvKindF)}${kinds.map(k=>fo(k,nvKind(k),nvKindF)).join('')}</select></label>`:''}
      ${nvCondF()?`<label title="Şart türü: yetki, js, veri, menü kaydı">Şart <select id="nvck">${fo('','Hepsi',nvCkF)}${[...new Set(N.flatMap(n=>n.ca.map(j=>nvC()[j][1])))].sort().map(k=>fo(k,CK[k]||k,nvCkF)).join('')}</select></label>`:''}
      <input type="text" id="nvq" placeholder="Ekran, buton, yetki kodu ya da prosedür ara…" aria-label="Arayüz haritasında ara">
      <span class="nv-cnt" id="nvc"></span>
      <button type="button" class="nv-big" id="nvbig" title="Tam ekran (Esc kapatır)">⛶ Büyüt</button>
      <button type="button" class="nv-x" id="nvx" title="Tam ekranı kapat (Esc)" aria-label="Kapat">✕</button></div>
      <div class="nv-row2"><div class="nv-crumb" id="nvb"></div>${gsBox([...kinds.map(k=>[`<i class="sw k-${k}" style="background:var(--kc)"></i>`,esc(nvKind(k))]),['<i class="sw" style="background:none;border:1.5px dashed var(--mute);box-sizing:border-box"></i>','tekrar: ekran haritada başka yerde ayrıntılı'],[NV_CICO.replace('class="nci"','class="nci" style="flex:0 0 16px;height:16px;color:#f5b84d"'),'şartlı']])}</div>
      <div class="nv-wrap"><div class="card nv-tree" id="nvt"></div><aside class="card nv-side" id="nvd"></aside></div>
      <div class="nv-pop" id="nvpop" hidden><div class="card nv-pop-box nv-side" role="dialog" aria-modal="true" aria-labelledby="nvph"><button type="button" class="nv-pop-x" id="nvpx" aria-label="Kapat" title="Kapat (Esc)">✕</button><div id="nvpc"></div></div></div>
      <div class="card" id="nvf" hidden style="margin-top:12px"></div>`;
    if($('#nvp'))$('#nvp').onchange=e=>{nvPre=e.target.value;nvOpen=null;nvSel=0;sec.dataset.ready='';nav()};
    if($('#nvs'))$('#nvs').onchange=e=>{nvSvc=e.target.value;nvSearch();nvDraw()};

    $('#nvco').onchange=e=>{nvOnly=e.target.checked;lsSet('codemap.nvOnly',nvOnly?'1':'0');nvSearch();nvDraw()};
    $('#nvdoc').onchange=e=>{nvDocs=e.target.checked;lsSet('codemap.nvDocs',nvDocs?'1':'0');nvDraw(nvSel,true)};
    if($('#nvk'))$('#nvk').onchange=e=>{nvKindF=e.target.value;nvSearch();nvDraw()};
    if($('#nvck'))$('#nvck').onchange=e=>{nvCkF=e.target.value;nvSearch();nvDraw()};
    sec.querySelectorAll('.nv-mode button').forEach(b=>b.onclick=()=>{if(nvFlowOk())lsSet('codemap.nvModeF',b.dataset.m);else if(b.dataset.m!=='flow'){nvMode=b.dataset.m;lsSet('codemap.nvMode',nvMode)}nvDraw(nvSel)});
    sec.querySelectorAll('.nv-lv button').forEach(b=>b.onclick=()=>{const l=+b.dataset.l,M=nvTree();nvOpen=new Set(M.filter(n=>n.lv<l).map(n=>n.i));nvDraw()});
    // filter on every key but keep typing in the box (select the first hit without moving focus); Enter jumps to hits
    $('#nvq').oninput=e=>{clearTimeout(nav._t);const v=e.target.value;nav._t=setTimeout(()=>{nvQ=trl(v.trim());nvSearch();nvHi=-1;
      if(nvHits.length)nvSel=nvHits[0];nvDraw(nvHits.length?nvSel:null,true);if(nvHits.length)nvFlash(nvSel)},120)};
    $('#nvq').onkeydown=e=>{if(e.key==='Enter'&&nvHits.length){nvHi=(nvHi+1)%nvHits.length;nvGo(nvHits[nvHi])}};
    const t=$('#nvt');
    // full screen: the same tree and side panel over the whole window; wheel zooms round the pointer, dragging empty space pans
    const full=on=>{sec.classList.toggle('nv-full',on);$('#nvd').classList.toggle('mini',on);document.body.classList.toggle('nv-lock',on);nvZ=1;t.style.setProperty('--nvz',1);
      if(on){nvFocus=null;nvSel=0;nvOpen=new Set([0]);nvDraw(0);t.scrollLeft=nvM()==='flow'?0:(t.scrollWidth-t.clientWidth)/2;t.scrollTop=0}};
    // full screen camera: the opened / picked box comes to the middle (horizontally) and near the top, so its new row shows below it
    const cam=i=>{const c=t.querySelector(`.nc[data-i="${i}"]`);if(!c)return;
      const r=t.getBoundingClientRect(),b=(c.closest('li')||c).getBoundingClientRect(),n=c.getBoundingClientRect();
      t.scrollBy({left:(b.left+b.width/2)-(r.left+r.width/2),top:n.top-r.top-r.height*.18,behavior:'smooth'})};
    const zoom=z=>{nvZ=Math.min(2.5,Math.max(.3,z));t.style.setProperty('--nvz',nvZ)};
    const fit=()=>{const w=t.querySelector('.nt');if(!w)return;zoom(Math.min(1,(t.clientWidth-40)/(w.scrollWidth||1)*nvZ));requestAnimationFrame(()=>{t.scrollLeft=nvM()==='flow'?0:(t.scrollWidth-t.clientWidth)/2;t.scrollTop=0})};
    $('#nvpx').onclick=()=>nvPop(false);$('#nvpop').onclick=e=>{if(e.target.id==='nvpop')nvPop(false)};
    $('#nvbig').onclick=()=>full(true);$('#nvx').onclick=()=>full(false);
    document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;if(nvPopOn()){nvPop(false);return}if(sec.classList.contains('nv-full'))full(false)});
    t.addEventListener('wheel',e=>{if(!sec.classList.contains('nv-full')&&!e.ctrlKey)return;e.preventDefault();const r=t.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top,
      x=(t.scrollLeft+mx)/nvZ,y=(t.scrollTop+my)/nvZ;nvZ=Math.min(2.5,Math.max(.3,nvZ*(e.deltaY<0?1.12:1/1.12)));t.style.setProperty('--nvz',nvZ);
      t.scrollLeft=x*nvZ-mx;t.scrollTop=y*nvZ-my},{passive:false});
    t.onpointerdown=e=>{if(nvM()==='col'||e.button!==0||e.target.closest('.nc,.tg,.nf-tg,button,a'))return;
      const sx=e.clientX,sy=e.clientY,l=t.scrollLeft,tp=t.scrollTop;t._mv=false;t.classList.add('nv-drag');
      const mv=ev=>{const dx=ev.clientX-sx,dy=ev.clientY-sy;if(Math.abs(dx)+Math.abs(dy)>4)t._mv=true;t.scrollLeft=l-dx;t.scrollTop=tp-dy};
      const up=()=>{removeEventListener('pointermove',mv);removeEventListener('pointerup',up);t.classList.remove('nv-drag')};
      addEventListener('pointermove',mv);addEventListener('pointerup',up)};
    const pv=document.body.appendChild(Object.assign(document.createElement('div'),{id:'nfPrev',className:'nf-prev'}));let pvT=0,pvG=null;
    const pvHide=()=>{clearTimeout(pvT);pvG=null;pv.classList.remove('on')};
    t.addEventListener('pointerover',e=>{const g=e.target.closest('.nf-n[data-img]');if(g===pvG)return;pvHide();if(!g||t.classList.contains('nv-drag'))return;pvG=g;
      pvT=setTimeout(()=>{const n=nvTree()[+g.dataset.i];if(!n)return;pv.innerHTML=`<img src="${esc(g.dataset.img)}" alt=""><div><b>${esc(n.t)}</b>${n.u?`<span>${esc(n.u)}</span>`:''}</div>`;
        const b=g.querySelector('rect.b').getBoundingClientRect(),PW=380,PH=270,sx=b.right+14+PW<innerWidth?b.right+14:Math.max(8,b.left-14-PW);
        pv.style.left=sx+'px';pv.style.top=Math.min(Math.max(8,b.top+b.height/2-PH/2),innerHeight-PH-8)+'px';pv.classList.add('on')},280)});
    t.addEventListener('pointerout',e=>{if(pvG&&!pvG.contains(e.relatedTarget))pvHide()});t.addEventListener('scroll',pvHide,{passive:true});t.addEventListener('pointerdown',pvHide);
    t.onclick=e=>{if(t._mv){t._mv=false;return}if(e.target.closest('a.nv-doc'))return;
      if(nvM()==='col'){const ib=e.target.closest('[data-pop]');if(ib){nvSel=+ib.dataset.pop;nvDraw(nvSel);nvPop(true);return}
        const r=e.target.closest('.nvr');if(r){const i=+r.dataset.c;nvSel=i;nvDraw(i);if(!t.querySelector(`.nvr[data-c="${i}"]`).querySelector('.nvr-n'))nvPop(true);nvColScroll(i);return}return}const g=e.target.closest('.tg,.nf-tg');if(g){const i=+g.dataset.t;nvOpen.has(i)?nvOpen.delete(i):nvOpen.add(i);nvDraw();cam(i);return}
      const c=e.target.closest('.nc');if(c){const i=+c.dataset.i,foc=i===nvSel&&nvFocus!==i;if(foc){nvFocus=i;const M=nvTree(),all=[i];for(let k=0;k<all.length;k++)for(const ch of M[all[k]].ch)if(!all.includes(ch))all.push(ch);all.forEach(j=>nvOpen.add(j))}
        nvSel=i;nvDraw(i);if(i)nvPop(true);if(foc&&sec.classList.contains('nv-full'))zoom(Math.max(nvZ,1.15));requestAnimationFrame(()=>cam(i));return}
      if(nvFocus!=null||nvSel){nvFocus=null;nvSel=0;nvOpen=new Set([0]);nvDraw(0)}if(sec.classList.contains('nv-full'))fit();else requestAnimationFrame(()=>{t.scrollLeft=nvM()==='flow'?0:(t.scrollWidth-t.clientWidth)/2;t.scrollTop=0})};
    // full screen: the detail card floats bottom right; a click on its title folds it
    $('#nvd').addEventListener('click',e=>{const d=$('#nvd');if(sec.classList.contains('nv-full')&&(d.classList.contains('mini')||e.target.closest('h3')))d.classList.toggle('mini')});     // empty space: whole tree as first opened, selection reset
    t.addEventListener('keydown',e=>{const r=e.target.closest('.nvr');if(!r)return;const i=+r.dataset.c,M=nvTree(),col=[...r.parentNode.querySelectorAll('.nvr')],x=col.indexOf(r);
      const to=j=>{nvSel=j;nvDraw(j);const el=t.querySelector(`.nvr[data-c="${j}"]`);if(el)el.focus();nvColScroll(j)};
      if(e.key==='ArrowDown'&&col[x+1]){e.preventDefault();to(+col[x+1].dataset.c)}else if(e.key==='ArrowUp'&&col[x-1]){e.preventDefault();to(+col[x-1].dataset.c)}
      else if(e.key==='ArrowRight'){e.preventDefault();if(nvSel!==i){to(i)}const nx=r.closest('.nv-col')&&t.querySelector(`.nvr[data-c="${i}"]`).closest('.nv-col').nextElementSibling,f=nx&&nx.querySelector('.nvr');if(f)to(+f.dataset.c)}
      else if(e.key==='ArrowLeft'){e.preventDefault();if(M[i].p>0)to(M[i].p)}else if(e.key==='Enter'){e.preventDefault();nvSel=i;nvPop(true)}});
    t.onkeydown=e=>{const c=e.target.closest('.nc');if(!c)return;const i=+c.dataset.i;
      if(e.key==='Enter'){nvSel=i;nvDraw(i);if(i)nvPop(true)}else if(e.key===' '||e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();e.key==='ArrowLeft'?nvOpen.delete(i):nvOpen.add(i);nvSel=i;nvDraw(i)}};
    sec.addEventListener('click',e=>{const a=e.target.closest('[data-go]');if(a){e.preventDefault();nvGo(+a.dataset.go)}});
    sec.dataset.ready='1';if(nvOnly||nvKF())nvSearch();nvDraw(nvSel);if(!nvSel)requestAnimationFrame(()=>{t.scrollLeft=nvM()==='flow'?0:(t.scrollWidth-t.clientWidth)/2;t.scrollTop=0});return;      // first open: scroll the tree to the selected (root) card
  }
  nvDraw();
}
// project arayüz tabs: node kind filter (ekran / popup / sekme-bölüm ...); app option navCond also: the kind of a node's own condition (yetki / js / veri ...)
const nvCondF=()=>!!(APPS[nvGrp]||{}).navCond;
const nvKF=()=>nvGrp!=='cm'&&(nvKindF||nvCondF()&&nvCkF);
const nvKOk=n=>nvGrp==='cm'||(!nvKindF||n.k===nvKindF)&&(!nvCondF()||!nvCkF||n.ca.some(j=>nvC()[j][1]===nvCkF));
function nvSearch(){const N=nvTree();nvHits=nvQ?N.filter(n=>n.k!=='kok'&&nvShown(N,n.i)&&(!nvOnly||n.ca.length)&&nvKOk(n)&&(trl(n.t+' '+n.l.join(' ')+' '+n.v+' '+n.u).includes(nvQ)||n.cq.includes(nvQ))).map(n=>n.i):[];
  for(const i of nvHits){nvReveal(N,i);for(const r of nvAlt(N,i))nvReveal(N,r)}     // the other ways to a hit stay open too
  const nc=nvOnly?N.filter(n=>n.ca.length&&nvShown(N,n.i)).length:0;
  const nk=nvKF()?N.filter(n=>n.k!=='kok'&&nvKOk(n)&&nvShown(N,n.i)&&(!nvOnly||n.ca.length)).length:0;
  $('#nvc').textContent=nvQ?(nvHits.length?`${nvHits.length} eşleşme`:'eşleşme yok'):nvKF()?`${nk} ${nvKindF?nvKind(nvKindF):'düğüm'}${nvCondF()&&nvCkF?' · şart: '+(CK[nvCkF]||nvCkF):''}`:nvOnly?`${nc} şartlı`:'';
  if(nvSvc&&!nvQ){const t=$('#nvc').textContent;$('#nvc').textContent=nvSvcCnt(N)+(t?' · '+t:'')}}
function nvGo(i){const N=nvTree();if(!nvShown(N,i)){nvSvc='';if($('#nvs'))$('#nvs').value=''}nvReveal(N,i);nvSel=i;nvDraw(i);nvFlash(i)}
// the box a search / jump lands on: its frame glows on and off for a few seconds
function nvFlash(i){const el=$(`#nvt .nc[data-i="${i}"],#nvt .nvr[data-c="${i}"]`);if(!el)return;el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash');
  clearTimeout(nvFlash._t);nvFlash._t=setTimeout(()=>el.classList.remove('flash'),4200)}
// while searching only the paths to the hits stay (hits' own children can still be expanded)
// conditional box: only a small filter icon in front of the name; what the condition is, in plain words, is in the side panel
const NV_CICO='<svg class="nci" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-label="Şartlı"><title>Şartlı</title><path d="M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z"/><circle cx="16.5" cy="7.5" r=".5" fill="currentColor"/></svg>';
const NV_BOOK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>',NV_PDF='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>';
// screen guide links (guides/<key>.pdf, guides/<key>.tech.pdf); in the tree / columns only when "Kılavuzlar" is on
function nvDocs_(n,all){if(!n.doc||!(all||nvDocs))return '';const[u,t]=n.doc;return `<span class="nv-docs${all?'':' ico'}">${u?`<a class="nv-doc" href="${esc(u)}" target="_blank" rel="noopener" title="Kullanım kılavuzu (PDF)" aria-label="Kullanım kılavuzu">${NV_BOOK}${all?'Kılavuz':''}</a>`:''}${t?`<a class="nv-doc t" href="${esc(t)}" target="_blank" rel="noopener" title="Teknik doküman (PDF)" aria-label="Teknik doküman">${NV_PDF}${all?'Teknik PDF':''}</a>`:''}</span>`}
function nvLi(N,i,hit,keep,under){const n=N[i],kids=n.ch.filter(c=>nvOk(N[c])&&(!keep||under||keep.has(c))),open=nvOpen.has(i)&&kids.length;
  const lab=n.l.filter(x=>x&&x!==n.t).slice(0,2).join(' / ');
  const sp=nvPos(n),sv=sp.length?' · '+(sp.length>2?svcName(sp[0])+' +'+(sp.length-1)+' servis':sp.map(svcName).join(', ')):'';
  let h=`<li><div class="nc k-${n.k}${i===nvSel?' sel':''}${hit.has(i)?' hit':''}${n.r>=0?' ref':''}" data-i="${i}" tabindex="0" title="${esc(n.t+(lab?' ← '+lab:''))}">`+nvDocs_(n)+
    (lab?`<span class="nl">«${esc(cut(lab,42))}»</span>`:'')+`<span class="nt1">${nvCond&&n.k!=='kok'&&n.ca.length?NV_CICO:''}${esc(cut(n.t,56))}</span>`+
    `<span class="nb">${esc(nvKind(n.k))}${esc(sv)}${n.r>=0?' · → yukarıda':''}</span>`+
    (kids.length?`<button class="tg" data-t="${i}" aria-label="${open?'Daralt':'Genişlet'}" aria-expanded="${open?'true':'false'}">${(open?'−':'+')+kids.length}</button>`:'')+'</div>';
  if(open)h+=`<ul>${kids.map(c=>nvLi(N,c,hit,keep,under||hit.has(c)||c===nvFocus)).join('')}</ul>`;
  return h+'</li>'}
// column view (Miller columns): one column per level of the selected box's path; a row with children opens them in the next column
function nvCols(N,hit,keep){const path=nvPath(N,nvSel),kidsOf=i=>N[i].ch.filter(c=>nvOk(N[c])&&(!keep||keep.has(c)||hit.has(i)));
  const row=(c,on)=>{const n=N[c],k=kidsOf(c).length,lab=n.l.filter(x=>x&&x!==n.t).slice(0,1)[0]||'',sp=nvPos(n);
    return `<div class="nvr k-${n.k}${on?' on':''}${c===nvSel?' sel':''}${hit.has(c)?' hit':''}${n.r>=0?' ref':''}" data-c="${c}" tabindex="0" title="${esc(n.t+(lab?' ← '+lab:''))}">`+
      `<span class="nvr-t">${nvDocs_(n)}${nvCond&&n.ca.length?NV_CICO:''}${esc(cut(n.t,60))}<small>${esc(nvKind(n.k))}${sp.length?' · '+esc(sp.length>2?svcName(sp[0])+' +'+(sp.length-1):sp.map(svcName).join(', ')):''}${n.r>=0?' · → başka yerde ayrıntılı':''}</small></span>`+
      `<button type="button" class="nvr-i" data-pop="${c}" aria-label="Ayrıntı" title="Ayrıntı">i</button>${k?`<span class="nvr-n">${k} ›</span>`:''}</div>`};
  let h='';
  for(let d=0;d<path.length;d++){const p=path[d],ks=kidsOf(p);if(!ks.length)break;
    h+=`<div class="nv-col"><div class="nv-colh">${esc(cut(N[p].t,40))} <span>${ks.length}</span></div>${ks.map(c=>row(c,path[d+1]===c)).join('')}</div>`}
  return h||'<p class="note">Gösterilecek ekran yok.</p>'}
// flow view (project option navFlow): the same tree left to right as boxes with numbered circles and labelled arrows, like a flow chart.
// +n on a box opens its children, a click shows its card; the level buttons, search, service and kind filters work as in the tree
const NV_FV={ekran:'açar',popup:'pencere açar',bolum:'içinde',rapor:'rapor verir',dis:'dış modül',islem:'işlem yapar',menu:'menü'};   // arrow words when the button text is the screen's own name
const nvFlowOk=()=>!!(APPS[nvGrp]||{}).navFlow;
const nvM=()=>nvFlowOk()?(lsGet('codemap.nvModeF')||'flow'):nvMode==='flow'?'tree':nvMode;
// a box's example screenshot: its own, else the one of the box it points to, else a same-named child's (APACHE II history button -> its popup)
const nvImg=(N,n)=>n.img||(n.r>=0?N[n.r].img:'')||(n.ch.map(c=>N[c]).find(k=>k.img&&k.t===n.t)||{}).img||'';
const NV_CAM='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>';
function nvFlow(N,hit,keep){const W=250,H=52,GX=200,RH=68,rows=[],E=[];let row=0;
  const kidsOf=(i,under)=>N[i].ch.filter(c=>nvOk(N[c])&&(!keep||under||keep.has(c)));
  const walk=(i,d,under,no)=>{const ks=kidsOf(i,under),me={i,d,no,ks:ks.length,open:nvOpen.has(i)&&ks.length>0};rows.push(me);
    if(me.open){const cs=ks.map((c,k)=>walk(c,d+1,under||hit.has(c)||c===nvFocus,k+1));me.y=cs[0].y;cs.forEach(c=>E.push([me,c]))}
    else me.y=row++*RH;return me};
  walk(0,0,nvFocus===0,0);
  const X=d=>14+d*(W+GX),cy=r=>22+r.y+H/2,w=X(Math.max(...rows.map(r=>r.d)))+W+16,h=Math.max(row,1)*RH+30;
  const edge=([p,c])=>{const n=N[c.i],x1=X(p.d)+W,y1=cy(p),x2=X(c.d),y2=cy(c),lab=n.l.find(x=>x&&x!==n.t)||(p.i||n.k!=='menu'?NV_FV[n.k]:'')||'';   // main menu boxes under the root need no word: every arrow would say 'menü'
    const tx=x1+GX*.3,rr=Math.min(10,y2-y1);   // out of the parent, down its trunk, across to the child (rounded corner)
    return `<path fill="none" marker-end="url(#nfA)" d="M${x1},${y1} H${tx}${rr>0?` V${y2-rr} Q${tx},${y2} ${tx+rr},${y2}`:''} H${x2-3}"/>`+(lab?`<text class="nf-lb" x="${tx+12}" y="${y2-8}" text-anchor="start"><title>${esc(lab)}</title>${esc(cut(lab,19))}</text>`:'')};
  const box=r=>{const n=N[r.i],x=X(r.d),y=22+r.y,c=y+H/2,sp=nvPos(n),tx=x+(r.no?44:16),
      sub=n.k==='kok'?'':nvKind(n.k)+(sp.length?' · '+(sp.length>2?svcName(sp[0])+' +'+(sp.length-1):sp.map(svcName).join(', ')):'')+(nvCond&&n.ca.length?' · şartlı':'')+(n.r>=0?' · → başka yerde':''),
      lab=n.l.filter(x=>x&&x!==n.t).slice(0,2).join(' / '),im=n.k==='kok'?'':nvImg(N,n),cx=x+W-(r.ks?70:22)-(nvDocs&&n.doc?52:0);
    return `<g class="nc nf-n k-${n.k}${r.i===nvSel&&r.i?' sel':''}${hit.has(r.i)?' hit':''}${n.r>=0?' ref':''}${n.k==='kok'?' nf-root':''}" data-i="${r.i}"${im?` data-img="${esc(im)}"`:''} tabindex="0">${im?'':`<title>${esc(n.t+(lab?' ← '+lab:'')+(n.u?'\n'+n.u:''))}</title>`}`+
      `<rect class="b" x="${x}" y="${y}" width="${W}" height="${H}" rx="${n.k==='kok'?H/2:10}"/>`+
      (r.no?`<circle cx="${x+22}" cy="${c}" r="13"/><text class="nf-id" x="${x+22}" y="${c+4.5}" text-anchor="middle">${r.no}</text>`:'')+
      `<text class="nf-t" x="${tx}" y="${sub?c-2:c+5}">${esc(cut(n.t,r.ks?20:24))}</text>`+(sub?`<text class="nf-b" x="${tx}" y="${c+14}">${esc(cut(sub,r.ks?28:32))}</text>`:'')+
      (nvDocs&&n.doc?n.doc.map((u,k)=>u?`<a class="nv-doc nf-doc${k?' t':''}" href="${esc(u)}" target="_blank" rel="noopener"><title>${k?'Teknik doküman (PDF)':'Kullanım kılavuzu (PDF)'}</title><circle cx="${x+W-(r.ks?70:22)-(1-k)*26}" cy="${y}" r="11"/>${(k?NV_PDF:NV_BOOK).replace('<svg ',`<svg x="${x+W-(r.ks?70:22)-(1-k)*26-6}" y="${y-6}" width="12" height="12" `)}</a>`:'').join(''):'')+(im?`<g class="nf-cam" aria-label="Örnek görüntüsü var"><circle cx="${cx}" cy="${y}" r="11"/>${NV_CAM.replace('<svg ',`<svg x="${cx-6}" y="${y-6}" width="12" height="12" `)}</g>`:'')+(r.ks?`<g class="nf-tg" data-t="${r.i}" aria-label="${r.open?'Daralt':'Genişlet'}"><rect x="${x+W-44}" y="${c-12}" width="36" height="24" rx="12"/><text x="${x+W-26}" y="${c+4.5}" text-anchor="middle">${r.open?'−':'+'}${r.ks}</text></g>`:'')+'</g>'};
  return `<div class="nt nf-w"><svg class="nf-svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Ekran akışı"><defs><marker id="nfA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z"/></marker></defs>`+
    `<g class="nf-e">${E.map(edge).join('')}</g>${rows.map(box).join('')}</svg></div>`}
function nvDraw(focus,keepFocus){const N=nvTree();if(!nvShown(N,nvSel))nvSel=0;
  const kf=nvKF();
  const only=!nvQ&&(nvOnly||kf)?N.filter(n=>(!nvOnly||n.ca.length)&&(!kf||n.k!=='kok'&&nvKOk(n))&&nvShown(N,n.i)).map(n=>n.i):null;
  if(nvFocus!=null&&!nvShown(N,nvFocus))nvFocus=null;
  const keep=nvQ&&nvHits.length?new Set(nvHits.flatMap(i=>[i,...nvAlt(N,i)].flatMap(j=>nvPath(N,j)))):nvFocus!=null?new Set(nvPath(N,nvFocus)):only?new Set(only.flatMap(i=>nvPath(N,i))):null;
  const md=nvM();$('#v-nav').classList.toggle('nv-colmode',md==='col');$('#v-nav').querySelectorAll('.nv-mode button').forEach(b=>b.classList.toggle('on',b.dataset.m===md));
  $('#nvt').classList.toggle('nv-cols',md==='col');$('#nvt').classList.toggle('nv-flow',md==='flow');
  $('#nvt').innerHTML=md==='col'?nvCols(N,new Set(nvHits),keep):md==='flow'?nvFlow(N,new Set(nvHits),keep):`<ul class="nt">${nvLi(N,0,new Set(nvHits),keep,nvFocus===0)}</ul>`;
  $('#nvt').classList.toggle('nv-focus',nvFocus!=null);
  if(nvFocus!=null&&!nvQ)$('#nvc').textContent=`Yalnız «${N[nvFocus].t}» dalı`;
  $('#nvb').innerHTML=nvPath(N,nvSel).map((j,k,a)=>k===a.length-1?`<b>${esc(N[j].t)}</b>`:`<a data-go="${j}">${esc(N[j].t)}</a> <span>›</span>`).join(' ');
  $('#nvd').innerHTML=nvSide(N,N[nvSel]);fmShow(N[nvSel]);if(nvPopOn())$('#nvpc').innerHTML=nvSide(N,N[nvSel]).replace('<h3','<h3 id="nvph"');
  // full screen: the screen's detail panel comes closed after every selection; its title bar opens it
  if($('#v-nav').classList.contains('nv-full'))$('#nvd').classList.add('mini');
  const el=$(`#nvt .nc[data-i="${focus!=null?focus:nvSel}"]`);
  if(el&&focus!=null){const t=$('#nvt'),r=el.getBoundingClientRect(),q=t.getBoundingClientRect();
    t.scrollLeft+=r.left-q.left-Math.min(80,q.width/4);t.scrollTop+=r.top-q.top-q.height/2+r.height/2;if(!keepFocus)el.focus({preventScroll:true})}}
// the box's card in a popup (click / Enter on a box); the focus goes back to the box when it closes
// column view: keep the newest column in sight
function nvColScroll(i){const t=$('#nvt');requestAnimationFrame(()=>{t.scrollLeft=t.scrollWidth})}
const nvPopOn=()=>{const p=$('#nvpop');return !!p&&!p.hidden};
function nvPop(on){const p=$('#nvpop');if(!p)return;
  if(on){const N=nvTree();$('#nvpc').innerHTML=nvSide(N,N[nvSel]).replace('<h3','<h3 id="nvph"');p.hidden=false;$('#nvpx').focus({preventScroll:true})}
  else if(!p.hidden){p.hidden=true;const c=$(`#nvt .nc[data-i="${nvSel}"]`);if(c)c.focus({preventScroll:true})}}
function nvSide(N,n){
  // screen card: header (kind / parent, name), guide buttons, preview left + how it opens / when it shows / what it opens right; code details fold into "Geliştirici için"
  const par=n.p>=0?N[n.p]:null,C=nvC();
  const kids=n.ch.filter(c=>nvOk(N[c])).map(c=>N[c]);
  const L=(j,t)=>`<span class="lnk2" data-go="${j}">${esc(t)}</span>`;
  const I=d=>`<svg class="nv-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const sec=(ic,t,b)=>`<section class="nv-sec"><h4>${I(ic)}${t}</h4>${b}</section>`;
  let h=`<header class="nv-hd k-${n.k}"><div class="nv-crumb2">${esc(nvKind(n.k))}${par&&par.k!=='kok'?' / '+esc(par.t):''}</div><h3 class="k-${n.k}">${esc(n.t)}</h3></header>`;
  if(n.doc)h+=`<div class="nv-acts">${nvDocs_(n,true)}</div>`;
  if(n.v&&window.scrHasView&&scrHasView(n.v))h+=`<p class="note"><span class="lnk2" data-scrv="${esc(n.v)}">Ekran ⇄ Tablo'da aç →</span> bu ekranın istekleri, prosedürleri ve tabloları</p>`;
  if(n.r>=0)h+=`<p class="note">Ayrıntısı haritada başka yerde: ${L(n.r,N[n.r].t+' →')}</p>`;
  const alt=n.k==='kok'?[]:nvAlt(N,n.i);
  if(alt.length)h+=`<div class="note nv-alt"><b>Buraya başka yollardan da gelinir (${alt.length})</b><ul>${alt.slice(0,20).map(j=>{const o=N[j].r,tail=o!==(n.r>=0?n.r:n.i)?' › … › '+esc(n.t):'';
    return `<li>${nvPath(N,j).slice(1,-1).map(k=>esc(N[k].t)).join(' › ')} › ${L(j,N[j].t)}${N[j].l[0]&&N[j].l[0]!==N[j].t?' <small>← '+esc(N[j].l[0])+'</small>':''}${tail}</li>`}).join('')}</ul></div>`;
  const img=nvImg(N,n);
  let b='';
  if(n.k!=='kok'){const labs=n.l.filter(Boolean);
    b+=sec('<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>','Nasıl açılır?',(par&&par.k==='kok'&&(n.k==='menu'||n.k==='dis')?`<p>Girişten hemen sonra, hasta seçmeden üstteki ana menüden «${esc(labs[0]||n.t)}»</p>`:`<p>${par?L(par.i,par.t)+(par.k==='bolum'?' bölümünde ':' ekranında '):''}${labs.length?'«'+labs.map(esc).join('», «')+'» '+(n.k==='menu'||n.k==='dis'?'menüsü':'düğmesi'):''}</p>`))}
  const fm=fmOf(n);if(fm)b+=sec('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',esc(fm[1].labels?fm[1].menu:'Form'),fm[1].labels?`<p><b>${esc(fm[1].title)}</b> · ${fm[1].forms.length} ${esc(fmL(fm[1]).form.toLocaleLowerCase('tr'))} · ${fm[1].q.length} ${esc(fmL(fm[1]).q)} <span class="lnk2" data-fm="${esc(fm[0])}">ayrıntı ↓</span></p>`
    :`<p><b>${esc(fm[1].menu)}</b> · ${fm[1].q.length} soru <span class="lnk2" data-fm="${esc(fm[0])}">${fmTabOf(fm[0])?'Ekran soruları sekmesinde aç →':'sorular ↓'}</span></p>`);
  if(n.k!=='kok'){
    const own=n.ca.map(j=>C[j]).filter(a=>!a[14]),hasSvc=own.some(a=>a[1]==='servis'||/servis/i.test(a[12]||''));
    const li=a=>`<li>${esc(a[12]||a[0])}${a[13]?` <span class="nv-from">${esc(a[13])}</span>`:''}</li>`;
    let w=own.map(li).join('');
    if(!hasSvc&&nvPos(n).length)w+=`<li>Kullanıcı şu servislerden birinde olmalı: ${esc(nvPos(n).map(svcName).join(', '))}.</li>`;
    if(nvNeg(n).length)w+=`<li>Şu servislerde görünmez: ${esc(nvNeg(n).map(svcName).join(', '))}.</li>`;
    b+=sec('<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>','Ne zaman görünür?',w?`<ul class="nv-when${n.co?' or':''}">${w}</ul>${n.co?'<div class="sm-meta">Bunlardan biri yeterli.</div>':''}`:'<p>Her zaman görünür.</p>')}
  if(kids.length)b+=sec('<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',`Açtığı ekranlar <span class="nv-cnt2">${kids.length}</span>`,
    `<ul class="nv-kids">${kids.map(k=>`<li>${I('<path d="M20 6 9 17l-5-5"/>')}${L(k.i,k.t)} <span class="sm-meta">${esc(nvKind(k.k))}</span></li>`).join('')}</ul>`);
  h+=img?`<div class="nv-body"><figure class="nv-shot"><a href="${esc(img)}" target="_blank" rel="noopener" title="Büyük aç"><img src="${esc(img)}" alt="${esc(n.t)} örnek görünüm" loading="lazy" onerror="this.closest('figure').remove()"></a><figcaption>Örnek görünüm · ${esc((APPS[nvGrp]||{}).shotCap||'UAT test hastası')}</figcaption></figure><div class="nv-info">${b}</div></div>`:`<div class="nv-info">${b}</div>`;
  let tk='';
  if(n.k!=='kok'){const c=nvCondHtml(N,n,L);if(n.ca.length||n.cp.length||nvInh(N,n).length)tk+=`<dt>Şartların kod karşılığı</dt><dd>${c}</dd>`}
  if(n.c)tk+=`<dt>Kodda yazıldığı gibi</dt><dd><code>${esc(n.c)}</code></dd>`;
  if(n.s)tk+=`<dt>Ekrandaki yeri</dt><dd>${esc(n.s)}</dd>`;
  if(n.v)tk+=`<dt>Ekran dosyası</dt><dd><code>${esc(n.v)}</code></dd>`;
  if(n.b)tk+=`<dt>Buton / bağlantı</dt><dd><code>${esc(n.b)}</code></dd>`;
  if(n.f&&n.f!==n.b)tk+=`<dt>${n.b?'Ekranı açan kod':'Açan öğe / satır'}</dt><dd><code>${esc(n.f)}</code></dd>`;
  if(n.x.length)tk+=`<dt>Aynı butonla açılan diğer view</dt><dd><code>${n.x.map(esc).join(', ')}</code></dd>`;
  if(n.u)tk+=`<dt>Adres</dt><dd><code>${esc(n.u)}</code>${n.k==='dis'?' · '+esc(NV.presets[nvPre].dis||'CM dışı modül (PAS/PAC/Core)'):''}</dd>`;
  const rf=(n.r>=0?N[n.r]:n).refs.concat(n.r>=0?[n.r]:[]).filter(j=>j!==n.i&&N[j].p>=0);
  if(rf.length)tk+=`<dt>Aynı ekran şuralardan da açılır (${rf.length})</dt><dd><ul>${rf.slice(0,30).map(j=>`<li>${L(N[j].p,N[N[j].p].t)} › ${L(j,N[j].t)}</li>`).join('')}</ul></dd>`;
  if(tk)h+=`<details class="cd-t nv-dev"><summary><svg class="nv-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/></svg>Geliştirici için teknik ayrıntılar</summary><dl>${tk}</dl></details>`;
  return h}
// one condition atom: [short, kind, sentence, variable, expr, set at, defined at, method, callees, procs, tables, web callers, need, from]
// analysts read "Ne olmalı" and "Nereden alınıyor" (cond_plain.json); the code-level trail stays folded under "Teknik ayrıntı"
function cdTech(a){const chain=[...(a[11]||[]),a[7],...a[8].slice(0,2)].filter(Boolean);
  return `<div>${esc(a[2])}</div>`+
    (a[3]?`<div class="sm-meta">değişken: <code>${esc(cut(a[3],120))}</code></div>`:'')+
    (a[5]?`<div class="sm-meta">değer burada: <code>${esc(a[5])}</code>${a[6]?` · tanım: <code>${esc(a[6])}</code>`:''}</div>`:a[6]?`<div class="sm-meta">tanım: <code>${esc(a[6])}</code></div>`:'')+
    (chain.length?`<div class="sm-meta">zincir: ${chain.map(esc).join(' → ')}</div>`:'')+
    (a[9].length?`<div class="sm-meta cd-p">prosedür: ${a[9].map(p=>`<code>${esc(p)}</code>`).join('')}</div>`:'')+
    (a[10].length?`<div class="sm-meta cd-p">tablo: ${a[10].map(t=>`<code>${esc(t)}</code>`).join('')}</div>`:'')}
function cdAtom(a,from){       // developer view of one condition (the analyst sentence is in the card's "Ne zaman görünür")
  return `<div class="cd-a k-${esc(a[1])}"><span class="ck">${esc(/^CEKIRDEK_PROFIL\.SC_MODUL\./.test(a[3])?'Menü tanımı':CK[a[1]]||a[1])}</span>${from||''}${cdTech(a)}${a[5]||a[6]?'':'<div class="sm-meta">kaynağı kodda bulunamadı</div>'}</div>`}
function nvCondHtml(N,n,L){const C=nvC(),inh=nvInh(N,n);let h='';
  if(n.ca.length)h+=(n.co?'<div class="sm-meta">Şunlardan biri (if / else dalları):</div>':'')+n.ca.map(j=>cdAtom(C[j])).join('');
  else h+='<div class="sm-meta">Kendi şartı yok: açıldığı ekranda her zaman görünür.</div>';
  if(n.cp.length)h+=`<div class="sm-meta" style="margin-top:6px">Ekranın içeriği için ortak şart (öğelerin çoğunda):</div>`+n.cp.map(j=>cdAtom(C[j])).join('');
  if(inh.length)h+=`<details style="margin-top:6px"><summary class="sm-meta">Üst ekranlardan gelen şartlar (${inh.length})</summary>${inh.map(([j,f])=>cdAtom(C[j],` · ${L(f,N[f].t)}`)).join('')}</details>`;
  return h}

// ---------- Ctrl+K: one search over the UI map, screen map, actions, procs, tables, form KEYNOs and E-Nabız
let CKX=null,ckRes=[],ckOn=0;
function ckIndex(){if(CKX)return CKX;const X=[],add=(t,l,s,f)=>X.push({t,l:String(l),s:s||'',k:lc(l+' '+(s||'')),f});
  for(const k of Object.keys(NV.presets)){const g=nvGrpOf(k);const save=nvPre;nvPre=k;const N=nvTree();nvPre=save;if(!N)continue;
    N.forEach(n=>{if(n.k==='kok'||n.r>=0)return;add((APPS[g]||{}).ck||'Arayüz haritası',n.t,`${k} · ${((NV.presets[k]||{}).kinds||{})[n.k]||NV.kinds[n.k]||n.k}${n.v?' · '+n.v.replace(/^Views\//,''):''}`,()=>{
      go(navOf(g));if(nvPre!==k){nvPre=k;nvOpen=null;nvSel=0;$('#v-nav').dataset.ready='';render()}nvGo(n.i);syncHash()})})}
  for(const id in FM){const F=FM[id];
    const fc=FORMCK[id];      // a project file's own wording for its form-style panel
    add('Form',F.menu||F.name||id,fc?fc.form(F):`FORM_ID ${id}${F.name&&F.menu?' · '+F.name:''}`,()=>openForm(id));
    (F.q||[]).forEach(q=>add(fc?fc.q:'KEYNO',`${q[0]} · ${q[1]}`,fc?fc.qs(F,q):`${F.menu||F.name||id} (FORM_ID ${id})`,()=>{const n=openForm(id);
      if(n&&F.tree){fmQ=fmLow(String(q[0]));fmDraw([id,F]);syncHash()}const b=fmBox||$('#nvf');if(b&&!b.hidden)b.scrollIntoView({block:'start'})}))}
  for(const f of HOOK.ck)f(add);       // the project files (web/*.js) add their own entries
  return CKX=X}
function ckFind(q){q=lc(q.trim());if(!q)return [];const out=[];
  for(const x of ckIndex()){const i=x.k.indexOf(q);if(i<0)continue;const L=lc(x.l),r=L===q?0:L.startsWith(q)?1:i<L.length&&(i===0||/[\s._\/·-]/.test(x.k[i-1]))?2:i<L.length?3:4;out.push([r,x])}
  out.sort((a,b)=>a[0]-b[0]||a[1].l.length-b[1].l.length);return out.slice(0,80).map(x=>x[1])}
function ckDraw(){const r=$('#ckr'),q=$('#ckq').value;ckRes=ckFind(q);ckOn=Math.min(ckOn,Math.max(0,ckRes.length-1));
  r.innerHTML=!q.trim()?'<div class="ck-empty">Ekran, buton, aksiyon, prosedür, tablo, KEYNO, E-Nabız entity\'si ya da MM tablosu / metodu.</div>'
    :ckRes.length?ckRes.map((x,i)=>`<div class="ck-it${i===ckOn?' on':''}" data-i="${i}"><span class="ck-t">${esc(x.t)}</span><span><div class="ck-l">${esc(x.l)}</div>${x.s?`<div class="ck-s">${esc(x.s)}</div>`:''}</span></div>`).join('')
    :'<div class="ck-empty">Sonuç yok.</div>';
  r.querySelectorAll('.ck-it').forEach(e=>{e.onclick=()=>ckPick(+e.dataset.i);e.onmousemove=()=>{if(ckOn!==+e.dataset.i){ckOn=+e.dataset.i;r.querySelectorAll('.ck-it').forEach(d=>d.classList.toggle('on',+d.dataset.i===ckOn))}}})}
function ckOpen(){const c=$('#ck');c.hidden=false;const i=$('#ckq');i.focus();i.select();
  const need=Object.keys(DATA_FILES).filter(g=>!DATA_OK[g]);if(!need.length){ckDraw();return}     // the search covers every project: their data is loaded first
  $('#ckr').innerHTML='<div class="ck-empty" role="status">Arama hazırlanıyor.</div>';Promise.all(need.map(dataLoad)).then(()=>{CKX=null;if(!c.hidden)ckDraw()},e=>{$('#ckr').innerHTML=`<div class="ck-empty">${esc(e.message)}</div>`})}
function ckClose(){$('#ck').hidden=true}
function ckPick(i){const x=ckRes[i];if(!x)return;ckClose();scrollTo(0,0);x.f();syncHash()}
$('#ckq').oninput=()=>{ckOn=0;clearTimeout(window._ck);window._ck=setTimeout(ckDraw,90)};
$('#ckq').onkeydown=e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();ckOn=Math.max(0,Math.min(ckRes.length-1,ckOn+(e.key==='ArrowDown'?1:-1)));
    $('#ckr').querySelectorAll('.ck-it').forEach(d=>d.classList.toggle('on',+d.dataset.i===ckOn));const on=$('#ckr .ck-it.on');if(on)on.scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'){e.preventDefault();clearTimeout(window._ck);ckDraw();ckPick(ckOn)}else if(e.key==='Escape')ckClose()};
$('#ck').onclick=e=>{if(e.target.id==='ck')ckClose()};
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();$('#ck').hidden?ckOpen():ckClose()}else if(e.key==='Escape'&&!$('#ck').hidden)ckClose()});
$('#tck').onclick=()=>{ckOpen();ckGrow($('#tck'))};


// ---------- link: the open tab with its selection and filters is kept in the address (#v=...), a copied link opens the same view
const encQ=o=>Object.entries(o).filter(([,v])=>v!==''&&v!=null&&v!==false).map(([k,v])=>k+'='+encodeURIComponent(v===true?1:v)).join('&');
function stateOf(){const s={v:view};
  if(HOOK.state[view])Object.assign(s,HOOK.state[view]());      // a project tab's own fields (web/*.js)
  else if(SCHV[view])Object.assign(s,{s:selS!=null?S.t[selS]:'',dep:schDepth,min:schMin,q:schF.q,sch:schF.schema,kind:schF.kind,cap:schF.cap,off:schF.off.join(','),pin:schPin!=null?S.t[schPin]:''});
  else if(NAVV[view])Object.assign(s,{pre:nvPre,svc:nvSvc,sel:nvSel||'',k:NAVV[view]!=='cm'?nvKindF:'',ck:(APPS[NAVV[view]]||{}).navCond?nvCkF:'',fv:fmMap()&&fmVw!=='tree'?fmVw:'',fd:fmMap()&&fmDet,fq:fmMap()?fmQ:''});   // + the form panel's view, detail switch, search
  if(showHub)s.hub=true;return '#'+encQ(s)}
function stateLoad(h){const p=new URLSearchParams(h.slice(1)),g=k=>p.get(k)||'',n=(k,d)=>p.has(k)&&!isNaN(+p.get(k))?+p.get(k):d,b=k=>p.get(k)==='1',v=g('v');
  if(b('hub')){showHub=true;$('#hub').checked=true}
  if(HOOK.load[v])HOOK.load[v](g,n,b);
  else if(SCHV[v]){schUse(SCHV[v]);const i=S.t.indexOf(g('s'));if(i>=0)selS=i;schDepth=n('dep',1);schMin=n('min',1);
    Object.assign(schF,{q:g('q'),schema:g('sch'),kind:g('kind'),cap:n('cap',28),off:g('off')?g('off').split(','):[]});const j=S.t.indexOf(g('pin'));schPin=j>=0?j:null}
  else if(NAVV[v]){if(NV.presets[g('pre')]){if(g('pre')!==nvPre||nvGrpOf(g('pre'))!==nvGrp){nvOpen=null;nvFocus=null;$('#v-nav').dataset.ready=''}nvPre=g('pre');nvGrp=nvGrpOf(nvPre)}nvSvc=g('svc');nvSel=n('sel',0);nvKindF=NAVV[v]!=='cm'?g('k'):'';nvCkF=(APPS[NAVV[v]]||{}).navCond?g('ck'):'';
    if(g('fv'))fmVw=g('fv');if(p.has('fd'))fmDet=b('fd');fmQPend=g('fq')}
  return v}
// a link pasted into the address bar of an open map (only the # part changes, the page does not reload)
addEventListener('hashchange',()=>{if(/^#v=/.test(location.hash)&&location.hash!==stateOf()){const h=location.hash,v0=new URLSearchParams(h.slice(1)).get('v');
  dataReady(VIEWS[v0]?v0:'nav',()=>{const v=stateLoad(h);go(VIEWS[v]?v:'nav');scrollTo(0,0)})}});
// the browser's Back (user's wish, 21.11.2026): a new tab or sub-tab is a new history entry, a filter only rewrites the open one. The entry keeps
// its tab in its state (sig); an entry a click made itself (pushState with no state, jira.js key links) is taken over as it is
const hashSig=h=>{const p=new URLSearchParams(String(h).slice(1));return ['v','tt','yt'].map(k=>p.get(k)||'').join('|')};
function syncHash(){if(document.body.classList.contains('fm-solo'))return;const h=stateOf(),s=hashSig(h),o=history.state;if(h===location.hash&&o&&o.sig===s)return;
  if(o&&o.sig&&o.sig!==s)history.pushState({sig:s},'',h);else history.replaceState({sig:s},'',h)}
// selections made without a render (pins, tree clicks, typing) still reach the address
document.addEventListener('click',()=>setTimeout(syncHash,0),true);document.addEventListener('change',()=>setTimeout(syncHash,0),true);   // capture: node clicks stop propagation
document.addEventListener('input',()=>{clearTimeout(window._sh);window._sh=setTimeout(syncHash,500)});
// copy text: the Clipboard API needs a secure page (https or localhost); the server page is plain http, so fall back to a hidden textarea
function copyText(t){const old=()=>{const a=document.createElement('textarea');a.value=t;a.setAttribute('readonly','');a.style.cssText='position:fixed;top:0;left:0;opacity:0';
  document.body.appendChild(a);a.select();let ok=false;try{ok=document.execCommand('copy')}catch(_){}a.remove();return ok?Promise.resolve():Promise.reject()};
  return navigator.clipboard&&window.isSecureContext?navigator.clipboard.writeText(t).catch(old):old()}
function toast(t){let e=$('#toast');if(!e){e=document.createElement('div');e.id='toast';e.setAttribute('role','status');document.body.appendChild(e)}e.textContent=t;e.classList.add('on');clearTimeout(e._t);e._t=setTimeout(()=>e.classList.remove('on'),3200)}


// ---------- export: PNG of the drawing on screen (styles copied inline, drawn on a canvas, nothing leaves the page), PDF through print
const SVGP=['fill','stroke','stroke-width','stroke-dasharray','stroke-opacity','fill-opacity','opacity','font-size','font-family','font-weight','visibility','display'];
function mainSvg(){const sec=[...document.querySelectorAll('main>section')].find(s=>!s.hidden);if(!sec)return null;let best=null,ba=0;
  for(const s of sec.querySelectorAll('svg')){if(s.closest('#nvf')||s.classList.contains('fm-ln'))continue;const a=(+s.getAttribute('width')||0)*(+s.getAttribute('height')||0);if(a>ba){ba=a;best=s}}
  return ba>20000?best:null}
const fname=ext=>`${document.title.replace(/\s+/g,'-')}_${($('nav button.on')||{}).textContent||view}_${dayNow()}.${ext}`.replace(/[\\/:*?"<>|→×]+/g,'').replace(/\s+/g,'-');
// a tab without a drawing: the open section itself becomes a PNG (its HTML + the page CSS inside an SVG foreignObject, drawn on a canvas)
function secPng(){const sec=[...document.querySelectorAll('main section')].find(x=>!x.hidden&&x.offsetHeight);if(!sec)return false;
  const css=[...document.querySelectorAll('style')].map(x=>x.textContent).join('\n').replace(/&/g,'&amp;').replace(/</g,'&lt;'),w=sec.scrollWidth,h=sec.scrollHeight,cs=getComputedStyle(document.documentElement);
  const vars=[...cs].filter(v=>v.startsWith('--')).map(v=>`${v}:${cs.getPropertyValue(v)}`).join(';');
  const sc=sec.cloneNode(true);sc.querySelectorAll('style').forEach(s=>s.remove());const html=new XMLSerializer().serializeToString(sc).replace(/ hidden=""/,'');
  const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml" id="capw"><style>#capw{${vars.replace(/&/g,'&amp;').replace(/</g,'&lt;')};background:${getComputedStyle(document.body).backgroundColor};color:${cs.color};width:${w}px;font-family:${getComputedStyle(document.body).fontFamily.replace(/</g,'')}}${css}*{animation:none!important;transition:none!important}</style>${html}</div></foreignObject></svg>`;
  const img=new Image(),k=2;img.onload=()=>{const c=document.createElement('canvas');c.width=w*k;c.height=h*k;const x=c.getContext('2d');x.scale(k,k);x.drawImage(img,0,0);
    try{const a=document.createElement('a');a.download=(document.title||'harita').replace(/\s+/g,'_')+'.png';a.href=c.toDataURL('image/png');a.click();toast('PNG indirildi: '+a.download)}
    catch(e){const a=document.createElement('a');a.download='harita.svg';a.href=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));a.click()}};
  img.onerror=()=>toast('Görüntü alınamadı.');img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);return true}
// tool buttons: a short state on the button itself (Kopyalandı ✓ / İndirildi ✓ green, Hata red) and a thin bar along the lower edge while PNG / PDF work;
// PNG's outcome is read from the toast it already shows. Ara opens the search box growing out of the button.
function tfb(b,st,txt,ms=1500){if(!b)return;const l=b.querySelector('.tl');b.classList.remove('busy','ok','err');void b.offsetWidth;b.classList.add(st);if(l){l.dataset.t=l.dataset.t||l.textContent;l.textContent=txt}
  clearTimeout(b._tfb);b._tfb=setTimeout(()=>{b.classList.remove('ok','err');if(l&&l.dataset.t)l.textContent=l.dataset.t},ms)}
function tbusy(b){b.classList.remove('ok','err');void b.offsetWidth;b.classList.add('busy');clearTimeout(b._tbz);b._tbz=setTimeout(()=>b.classList.remove('busy'),6000)}
{const t0=toast;toast=m=>{t0(m);const b=$('#texp');if(!b||!b.classList.contains('busy'))return;if(/indirildi/i.test(m))tfb(b,'ok','İndirildi ✓');else if(/alınamadı|oluşturulamadı|yok\./.test(m))tfb(b,'err','Hata')}}
function ckGrow(b){const box=$('#ck .ck-box');if(!box||!b||matchMedia('(prefers-reduced-motion: reduce)').matches||!box.animate)return;const a=b.getBoundingClientRect(),z=box.getBoundingClientRect();if(!z.width)return;
  box.animate([{transformOrigin:'0 0',transform:`translate(${a.left-z.left}px,${a.top-z.top}px) scale(${a.width/z.width},${a.height/z.height})`,opacity:.4},{transformOrigin:'0 0',transform:'none',opacity:1}],{duration:220,easing:'cubic-bezier(.2,.8,.2,1)'})}
// ---------- export menu (PNG / PDF): the whole open tab, the visible part, or blocks the user picks; file name = project_tab_date.
// PNG: the chosen part is cloned into an SVG foreignObject inside an <html data-theme><body data-app> wrapper, so every page rule still
// matches, and drawn on a canvas (nothing leaves the page). PDF: the browser's own print (vector, selectable text, no library) with the
// page colours kept (print-color-adjust), a title line, interactive bits hidden and blocks kept whole; "visible part" prints its PNG.
const XAPP={jr:'Jira',gn:'Genel',cm:'CM',en:'E-Nabiz',mm:'MM',ad:'CM-Admin'};
const XBLK='.card,details,table,.jt-col,.jt-p,.br-row,.schwrap,.rk,.pcol,figure,.cp-k,.sm-sec,.rh-top,.pub2,.pub-sc';
const xSec=()=>[...document.querySelectorAll('main>section')].find(s=>!s.hidden);
const xTab=()=>(($('nav button.on')||{}).textContent||view).trim();
function xName(ext,n){const g=document.body.dataset.app||'';return (`${XAPP[g]||g}_${xTab()}_${dayNow()}${n?'_'+n:''}`.replace(/[⇄→×]/g,'-').replace(/[\\/:*?"<>|]+/g,'').replace(/\s+/g,'-').replace(/-{2,}/g,'-'))+'.'+ext}
function xFilters(){const sec=xSec(),fb=sec&&sec.querySelector('.fb');if(!fb)return '';const p=[];
  fb.querySelectorAll('.fm-vw button.on').forEach(b=>p.push(b.textContent.trim()));
  fb.querySelectorAll('.fx-btn').forEach(b=>p.push(b.textContent.trim()));
  fb.querySelectorAll('input[type=text],input[type=search]').forEach(i=>{if(i.value.trim())p.push('“'+i.value.trim()+'”')});
  fb.querySelectorAll('.fm-sw').forEach(l=>{const c=l.querySelector('input');if(c&&c.checked)p.push(l.textContent.trim())});
  return [...new Set(p.filter(Boolean))].join(' · ')}
function xHeadText(){const g=document.body.dataset.app||'',f=xFilters();return ['Atlas',XAPP[g]||g,xTab(),new Date().toLocaleDateString('tr-TR')].concat(f?[f]:[]).join(' · ')}
// one node -> canvas; full = its whole scroll size, else its box; th: only the slice of th px that starts y0 px down (xTiles)
function xCanvas(node,full=true,y0=0,th=0){return new Promise((res,rej)=>{
  const w=Math.max(1,Math.ceil(full?Math.max(node.scrollWidth,node.offsetWidth):node.offsetWidth)),h=th||Math.max(1,Math.ceil(full?Math.max(node.scrollHeight,node.offsetHeight):node.offsetHeight));
  const esc=t=>t.replace(/&/g,'&amp;').replace(/</g,'&lt;');
  const css=[...document.querySelectorAll('style')].map(x=>x.textContent).join('\n');
  const vv=el=>{const cs=getComputedStyle(el);return [...cs].filter(v=>v.startsWith('--')).map(v=>`${v}:${cs.getPropertyValue(v)}`).join(';')};
  const cl=node.cloneNode(true);cl.classList.remove('xpick','xhov');cl.querySelectorAll('.xpick,.xhov').forEach(e=>e.classList.remove('xpick','xhov'));cl.removeAttribute('hidden');
  cl.querySelectorAll('style').forEach(s=>s.remove());   // already in css above, in page order; a second copy after it would beat later rules (the light theme's layer)
  const sec=node.closest('main>section'),inner=node.matches('main>section')?new XMLSerializer().serializeToString(cl):`<section id="${sec?sec.id:''}" style="margin:0;padding:0">${new XMLSerializer().serializeToString(cl)}</section>`;
  const bg=getComputedStyle(document.body).backgroundColor,de=document.documentElement;
  const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject width="100%" height="100%"><html xmlns="http://www.w3.org/1999/xhtml" class="${de.className}" data-theme="${de.dataset.theme||''}" style="${esc(vv(de))}"><head><style>${esc(css)}
#xcw *{animation:none!important;transition:none!important}${full?'#xcw *{max-height:none!important}':''}</style></head><body data-app="${document.body.dataset.app||''}" data-view="${document.body.dataset.view||''}" style="${esc(vv(document.body))};margin:0;background:${bg};width:${w}px${th?`;height:${th}px;overflow:hidden`:''}"><main id="xcw" style="padding:0;margin:0;width:${w}px${th?`;transform:translateY(-${y0}px)`:''}">${inner}</main></body></html></foreignObject></svg>`;
  const k=Math.max(.2,Math.min(2,16000/Math.max(w,h),Math.sqrt(1.2e8/(w*h)))),img=new Image();
  img.onload=()=>{const c=document.createElement('canvas');c.width=Math.round(w*k);c.height=Math.round(h*k);const x=c.getContext('2d');x.fillStyle=bg;x.fillRect(0,0,c.width,c.height);x.scale(k,k);x.drawImage(img,0,0,w,h);c._k=k;res(c)};
  img.onerror=()=>rej(new Error('render'));img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)})}
// a tab taller than the canvas limit came out blank or blurred as one picture: it is drawn as slices of about XTILE px, each its own canvas
// (saved as name_1, name_2 …); a slice ends at the top of a block or table row when one is near, so a line is not cut in two
const XTILE=12000;
async function xTiles(node){const h=Math.ceil(Math.max(node.scrollHeight,node.offsetHeight));if(h<=XTILE*1.3)return [await xCanvas(node)];
  const t0=node.getBoundingClientRect().top,tops=[...new Set([...node.querySelectorAll(XBLK+',tr')].map(e=>Math.round(e.getBoundingClientRect().top-t0)))].sort((a,b)=>a-b),cs=[];
  for(let y=0;y<h;){let e=Math.min(h,y+XTILE);if(e<h){const c=tops.filter(v=>v>y+XTILE*.5&&v<=e).pop();if(c)e=c}cs.push(await xCanvas(node,true,y,e-y));y=e}
  return cs}
function xStack(cs,gap=16){const W=Math.max(...cs.map(c=>c.width)),k=cs[0]._k||1,H=cs.reduce((a,c)=>a+c.height,0)+gap*k*(cs.length-1),o=document.createElement('canvas');o.width=W;o.height=H;
  const x=o.getContext('2d');x.fillStyle=getComputedStyle(document.body).backgroundColor;x.fillRect(0,0,W,H);let y=0;for(const c of cs){x.drawImage(c,0,y);y+=c.height+gap*k}return o}
function xCrop(c,node){const r=node.getBoundingClientRect(),k=c._k||1,top=Math.max(0,-r.top),bot=Math.min(r.height,innerHeight-r.top),left=Math.max(0,-r.left),right=Math.min(r.width,innerWidth-r.left);
  const o=document.createElement('canvas');o.width=Math.max(1,Math.round((right-left)*k));o.height=Math.max(1,Math.round((bot-top)*k));o.getContext('2d').drawImage(c,left*k,top*k,o.width,o.height,0,0,o.width,o.height);o._k=k;return o}
const xSave=(c,name)=>new Promise(r=>c.toBlob(b=>{const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(b);document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);r()},'image/png'));
// export options (remembered in this browser): background Açık (yazdırma, default: the Açık theme on white, whatever the screen's theme)
// or Koyu (the dark theme), and open the groups (default on: closed <details> groups such as Jira stages are opened for the export, closed again after)
const xOpt=k=>{try{return localStorage.getItem('atlas-x'+k)}catch(e){return null}},xSetOpt=(k,v)=>{try{localStorage.setItem('atlas-x'+k,v)}catch(e){}};
const xBg=()=>xOpt('bg')==='dark'?'dark':'light',xGrp=()=>xOpt('grp')!=='0';
const XGRP='details.jr-g,details.jr-sg,details.jt-p,details.br-sec';
let xSaved=null;
function xLook(sec,grp=true){if(xSaved)return;const de=document.documentElement;xSaved={th:de.dataset.theme,acik:de.classList.contains('acik'),open:[]};
  if(xBg()==='light'){de.dataset.theme='light';de.classList.add('xlight','acik');if(!xSaved.acik&&typeof temaKatman==='function')temaKatman()}
  else if(xSaved.acik){de.dataset.theme='dark';de.classList.remove('acik')}
  if(grp&&xGrp()&&sec)sec.querySelectorAll(XGRP).forEach(d=>{if(!d.open){d.open=true;xSaved.open.push(d)}if(d._fill)d._fill()})}
function xUnlook(){if(!xSaved)return;const de=document.documentElement;if(xSaved.th==null)delete de.dataset.theme;else de.dataset.theme=xSaved.th;de.classList.remove('xlight');de.classList.toggle('acik',xSaved.acik);xSaved.open.forEach(d=>d.open=false);xSaved=null}
// print preparation: title line on top of the open tab, page orientation from the content width; undone after printing
function xPrep(){const sec=xSec();if(!sec)return;xLook(sec);let hd=$('#xhead');if(!hd){hd=document.createElement('div');hd.id='xhead'}hd.textContent=xHeadText();sec.prepend(hd);
  let ps=$('#xpage');if(!ps){ps=document.createElement('style');ps.id='xpage';document.head.appendChild(ps)}
  const wide=Math.max(sec.scrollWidth,...[...sec.querySelectorAll('svg')].map(s=>+s.getAttribute('width')||0))>1000;
  ps.textContent=`@page{size:A4 ${wide?'landscape':'portrait'};margin:8mm}`;document.body.classList.add('xprinting');
  // printable area in CSS px (A4, 8 mm margins); a drawing taller than a page is printed as page-high vector slices of itself (same SVG,
  // shifted viewBox), so nothing is cut or lost; blocks taller than a page may break, smaller ones are kept whole
  const PW=(wide?297:210)/25.4*96-61,PH=(wide?210:297)/25.4*96-61-24;
  sec.querySelectorAll('.card,details,.jt-col,.jt-p,.rk>*,.pcol,figure,.cp-k,.sm-sec').forEach(e=>{if(e.offsetHeight>PH*.9)e.classList.add('xbig')});
  for(const g of sec.querySelectorAll('svg[viewBox]')){if(!g.getClientRects().length||g.closest('.xslices'))continue;const vb=g.viewBox.baseVal;if(!vb||!vb.width)continue;
    const box=g.getBoundingClientRect(),k=Math.min(1,PW/Math.max(1,box.width||vb.width))*(box.width||vb.width)/vb.width,hPx=vb.height*k;if(hPx<=PH)continue;
    const step=PH*.96/k,wrap=document.createElement('div');wrap.className='xslices';
    for(let y=vb.y;y<vb.y+vb.height;y+=step){const c=g.cloneNode(true),hh=Math.min(step,vb.y+vb.height-y);c.setAttribute('viewBox',`${vb.x} ${y} ${vb.width} ${hh}`);c.setAttribute('width',Math.round(vb.width*k));c.setAttribute('height',Math.round(hh*k));c.removeAttribute('style');c.classList.add('xslice');wrap.appendChild(c)}
    g.before(wrap);g.classList.add('xsliced')}}
function xUnprep(){xUnlook();$('#xhead')?.remove();document.querySelectorAll('.xslices').forEach(e=>e.remove());document.querySelectorAll('.xsliced,.xbig').forEach(e=>e.classList.remove('xsliced','xbig'));document.body.classList.remove('xprinting','xprint-img','xprint-pick');document.querySelectorAll('.xkeep').forEach(e=>e.classList.remove('xkeep'));$('#xprint-img')?.remove()}
addEventListener('beforeprint',()=>{if(!document.body.classList.contains('xprinting'))xPrep()});
addEventListener('afterprint',()=>setTimeout(xUnprep,0));
function xPrint(b){const t=document.title;document.title=xName('pdf').replace(/\.pdf$/,'');setTimeout(()=>{try{print();tfb(b,'ok','Hazır ✓')}catch(e){tfb(b,'err','Hata')}document.title=t;setTimeout(xUnprep,300)},60)}
async function xRun(kind,mode,nodes,pm){const b=$('#texp'),sec=xSec();if(!sec){tfb(b,'err','Hata');return}tbusy(b);
  try{
    if(kind==='pdf'){
      if(mode==='all'){xPrep();xPrint(b);return}
      if(mode==='view'){xLook(sec,false);const c=xCrop(await xCanvas(sec),sec),d=document.createElement('div');d.id='xprint-img';d.innerHTML=`<div class="xph"></div><img alt="">`;d.querySelector('img').src=c.toDataURL('image/png');document.body.appendChild(d);xPrep();d.querySelector('.xph').textContent=xHeadText();document.body.classList.add('xprint-img');xPrint(b);return}
      xPrep();nodes.forEach(n=>{n.classList.add('xpick');for(let p=n.parentElement;p&&p!==sec;p=p.parentElement)p.classList.add('xkeep')});$('#xhead').classList.add('xkeep');document.body.classList.add('xprint-pick');xPrint(b);
      setTimeout(()=>nodes.forEach(n=>n.classList.remove('xpick')),1500);return}
    xLook(sec,mode!=='view');
    let nf=1;
    try{if(mode==='all'){const cs=await xTiles(sec);nf=cs.length;if(nf===1)await xSave(cs[0],xName('png'));else{let i=1;for(const c of cs)await xSave(c,xName('png',i++))}}
    else if(mode==='view'){await xSave(xCrop(await xCanvas(sec),sec),xName('png'))}
    else{const cs=[];for(const n of nodes)cs.push(await xCanvas(n,false));
      if(pm==='many'){let i=1;for(const c of cs)await xSave(c,xName('png',i++))}else await xSave(xStack(cs),xName('png'))}}
    finally{xUnlook()}
    tfb(b,'ok',nf>1?nf+' dosya indirildi ✓':'İndirildi ✓')}
  catch(e){console.warn(e);xUnprep();tfb(b,'err','Hata')}}
let xMenu=null;
function xClose(){if(xMenu){xMenu.remove();xMenu=null}document.removeEventListener('mousedown',xOut,true)}
function xOut(e){if(xMenu&&!xMenu.contains(e.target)&&!e.target.closest('#texp'))xClose()}
function xOpen(kind,btn,tog){const again=xMenu&&(tog||xMenu.dataset.k===kind);xClose();if(again)return;try{localStorage.setItem('atlas-xk',kind)}catch(e){}const m=document.createElement('div');m.className='xmenu';m.dataset.k=kind;m.setAttribute('role','menu');
  m.innerHTML=`<div class="xmk" role="group" aria-label="Biçim"><button type="button" data-k="png"${kind==='png'?' class="on"':''}>PNG</button><button type="button" data-k="pdf"${kind==='pdf'?' class="on"':''}>PDF</button></div><div class="xmh">${esc(xTab())}</div><button type="button" data-x="all" class="on" role="menuitem">Bu sekme (tamamı)</button><button type="button" data-x="view" role="menuitem">Görünen alan</button><button type="button" data-x="pick" role="menuitem">Alan seç…</button><div class="xopt"><span>Zemin</span><button type="button" data-bg="light">Açık (yazdırma)</button><button type="button" data-bg="dark">Koyu</button></div><label class="xchk"><input type="checkbox" data-grp>Grupları açarak aktar</label>`;
  const opts=()=>{m.querySelectorAll('[data-bg]').forEach(x=>x.classList.toggle('on',x.dataset.bg===xBg()));m.querySelector('[data-grp]').checked=xGrp()};opts();
  m.querySelector('[data-grp]').onchange=e=>xSetOpt('grp',e.target.checked?'1':'0');
  document.body.appendChild(m);const r=btn.getBoundingClientRect();m.style.top=Math.round(r.bottom+6)+'px';m.style.right=Math.round(innerWidth-r.right)+'px';m.style.setProperty('--tc',getComputedStyle(btn).getPropertyValue('--tc'));
  m.onclick=e=>{const k=e.target.closest('[data-k]');if(k){if(k.dataset.k!==kind)xOpen(k.dataset.k,btn);return}const o=e.target.closest('[data-bg]');if(o){xSetOpt('bg',o.dataset.bg);opts();return}const x=e.target.closest('button[data-x]');if(!x)return;xClose();x.dataset.x==='pick'?xPick(kind):xRun(kind,x.dataset.x)};
  m.onkeydown=e=>{if(e.key==='Escape'){xClose();btn.focus()}};xMenu=m;m.querySelector('button').focus();document.addEventListener('mousedown',xOut,true)}
let xSel=null;
function xPick(kind){const sec=xSec();if(!sec)return;if(xSel)xSel.end(true);document.body.classList.add('xpicking');const bar=document.createElement('div');bar.className='xbar';
  bar.innerHTML=`<b>${kind.toUpperCase()} · Alan seç</b><span class="xn">Bölüm seçilmedi</span>${kind==='png'?'<select class="xpm" aria-label="PNG biçimi"><option value="one">Tek resim (alt alta)</option><option value="many">Her biri ayrı dosya</option></select>':''}<button type="button" class="xgo" disabled>Dışa aktar</button><button type="button" class="xno">İptal</button>`;
  document.body.appendChild(bar);const picked=[],blk=t=>{const el=t.closest&&t.closest(XBLK);return el&&sec.contains(el)&&!el.closest('.fb,.bar,.nv-bar')?el:null};
  const pick=e=>{const el=blk(e.target);if(!el)return;e.preventDefault();e.stopPropagation();const i=picked.indexOf(el);if(i<0){picked.push(el);el.classList.add('xpick')}else{picked.splice(i,1);el.classList.remove('xpick')}
    bar.querySelector('.xn').textContent=picked.length?picked.length+' bölüm seçildi':'Bölüm seçilmedi';bar.querySelector('.xgo').disabled=!picked.length};
  const hov=e=>{sec.querySelectorAll('.xhov').forEach(x=>x.classList.remove('xhov'));const el=blk(e.target);if(el)el.classList.add('xhov')};
  const key=e=>{if(e.key==='Escape')end(true)};
  const end=clear=>{sec.removeEventListener('click',pick,true);sec.removeEventListener('mouseover',hov);document.removeEventListener('keydown',key);sec.querySelectorAll('.xhov').forEach(x=>x.classList.remove('xhov'));
    if(clear)picked.forEach(x=>x.classList.remove('xpick'));document.body.classList.remove('xpicking');bar.remove();xSel=null};
  sec.addEventListener('click',pick,true);sec.addEventListener('mouseover',hov);document.addEventListener('keydown',key);xSel={end};
  bar.querySelector('.xno').onclick=()=>end(true);
  bar.querySelector('.xgo').onclick=async()=>{const pm=bar.querySelector('.xpm')?.value,nodes=[...picked].sort((a,b)=>a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1);end(false);
    await xRun(kind,'pick',nodes,pm);if(kind==='png')nodes.forEach(n=>n.classList.remove('xpick'))}}
// one button for both (17.11.2026): the menu opens on the last kind used; PNG / PDF switch at its top
$('#texp').onclick=()=>{let k='png';try{k=localStorage.getItem('atlas-xk')==='pdf'?'pdf':'png'}catch(e){}xOpen(k,$('#texp'),true)};
// headless check: #…&xpdf=1 prepares the print view on load (title line, orientation) so a --print-to-pdf run shows what Ctrl+P shows
if(/[#&]xpdf=1/.test(location.hash)){const xb=/[#&]xbg=(light|dark)/.exec(location.hash);if(xb)xSetOpt('bg',xb[1]);setTimeout(xPrep,1500)}

// headless layout count (tests/layout.py): #…&xaudit=1 walks every tab and leaves only the counts in the page, as JSON. Per tab: cut = texts
// ending in "…", out = texts spilling out of their own box, small = texts under 11 px, half = texts with a fractional size (SVG drawings are
// not counted), page = sideways page scroll in px, fail = the tab could not be drawn
if(/[#&]xaudit=1/.test(location.hash))setTimeout(async()=>{const R={},only=(/[#&]xg=(\w+)/.exec(location.hash)||[])[1];     // xg=<group>: only that project's tabs, with only its own data loaded
  for(const v of Object.keys(VIEWS)){if(only&&grpOf(v)!==only)continue;try{await Promise.all(dataFor(v).map(dataLoad));go(v)}catch(e){R[v]={err:String(e)};continue}
    const s=document.getElementById('v-'+(SECV[v]||v));if(!s){R[v]={err:'no section'};continue}
    let cut=0,out=0,small=0,half=0;
    for(const e of s.querySelectorAll('*')){if(e.namespaceURI!=='http://www.w3.org/1999/xhtml'||!e.clientWidth)continue;const st=getComputedStyle(e),over=e.scrollWidth>e.clientWidth+1;
      const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
      if(over&&st.textOverflow==='ellipsis')cut++;else if(over&&own&&st.overflowX==='visible')out++;
      if(own){const f=parseFloat(st.fontSize);if(f<11)small++;if(f%1)half++}}
    R[v]={cut,out,small,half,page:Math.max(0,document.documentElement.scrollWidth-innerWidth),fail:s.querySelector('.vfail')?1:0,n:s.querySelectorAll('*').length}}
  document.documentElement.innerHTML='<body><pre id="xaudit">'+JSON.stringify(R)+'</pre></body>'},0);

// theme: one theme, Koyu (html[data-theme=dark], set in the page head)

// dropdowns: every <select> gets a drawn list (round corners, translucent violet hover) instead of the browser's own popup, which
// cannot be styled. The real select stays in the page, hidden, so its value and onchange keep working: a pick sets it and fires change.
function fxClose(){document.querySelectorAll('.fx-list').forEach(l=>l.remove());document.querySelectorAll('.fx-btn[aria-expanded=true]').forEach(b=>b.setAttribute('aria-expanded','false'))}
function fxSel(sel){if(sel.dataset.fx)return;sel.dataset.fx='1';
  const w=document.createElement('span');w.className='fx';sel.parentNode.insertBefore(w,sel);w.appendChild(sel);
  const b=document.createElement('button');b.type='button';b.className='fx-btn';b.title=sel.title||'';b.setAttribute('aria-haspopup','listbox');b.setAttribute('aria-expanded','false');w.insertBefore(b,sel);
  const show=()=>{b.textContent=(sel.options[sel.selectedIndex]||{}).text||'';b.disabled=sel.disabled};show();
  // a pick redraws the tab, so the focus is put back on the new button of the same select
  const pick=i=>{fxClose();b.focus();if(sel.selectedIndex===i)return;sel.selectedIndex=i;show();sel.dispatchEvent(new Event('change',{bubbles:true}));
    if(sel.id)setTimeout(()=>{const n=document.getElementById(sel.id),nb=n&&n.parentElement.querySelector('.fx-btn');if(nb&&(document.activeElement===document.body||!document.activeElement))nb.focus()},80)};
  const open=()=>{fxClose();const l=document.createElement('div');l.className='fx-list';l.setAttribute('role','listbox');
    [...sel.options].forEach((o,i)=>{const it=document.createElement('div');it.className='fx-it'+(i===sel.selectedIndex?' on':'');it.setAttribute('role','option');it.setAttribute('aria-selected',i===sel.selectedIndex);it.tabIndex=-1;it.textContent=o.text;
      if(o.dataset.c){it.classList.add('c');it.style.setProperty('--oc',o.dataset.c)}     // an option may carry its row's colour (data-c)
      it.onclick=ev=>{ev.stopPropagation();pick(i)};l.appendChild(it)});
    // keyboard: arrows, Home / End and a typed letter move; Enter / Space pick; Esc or Tab close
    l.onkeydown=ev=>{const its=[...l.children],k=its.indexOf(document.activeElement);let n=-1;
      if(ev.key==='ArrowDown')n=Math.min(its.length-1,k+1);else if(ev.key==='ArrowUp')n=Math.max(0,k-1);else if(ev.key==='Home')n=0;else if(ev.key==='End')n=its.length-1;
      else if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();ev.stopPropagation();if(k>=0)pick(k);return}
      else if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();fxClose();b.focus();return}
      else if(ev.key==='Tab'){fxClose();return}
      else if(ev.key.length===1&&!ev.ctrlKey&&!ev.metaKey&&!ev.altKey){const c=ev.key.toLocaleLowerCase('tr'),hit=x=>x.textContent.trim().toLocaleLowerCase('tr').startsWith(c);n=its.findIndex((x,j)=>j>k&&hit(x));if(n<0)n=its.findIndex(hit)}
      if(n>=0){ev.preventDefault();its[n].focus()}};
    w.appendChild(l);b.setAttribute('aria-expanded','true');return l};
  const into=l=>{const t=l.querySelector('.on')||l.firstElementChild;if(t)t.focus()};
  b.onclick=e=>{e.stopPropagation();if(w.querySelector('.fx-list')){fxClose();return}const l=open();if(!e.detail)into(l)};     // opened from the keyboard: the focus goes into the list
  b.onkeydown=e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();into(w.querySelector('.fx-list')||open())}};
  sel.addEventListener('change',show)}
document.addEventListener('click',fxClose);
document.addEventListener('keydown',e=>{if(e.key==='Escape')fxClose()});
{let q=0;const run=()=>{q=0;document.querySelectorAll('select:not([data-fx])').forEach(fxSel)};
  new MutationObserver(()=>{if(!q)q=setTimeout(run,0)}).observe(document.body,{childList:true,subtree:true});run()}
// ---------- keyboard reach: an element with a click handler that is not a native control (flow boxes, cards, rows) gets a tab stop and
// answers Enter / Space as a click. Containers that only listen for their children's clicks (many elements inside) are left alone.
const KB_NATIVE='a[href],button,input,select,textarea,summary,label,option',KB_SEL='[data-scrv],[data-pop],[data-go],[data-cub],[data-bg],[data-jty],.nf-n[data-img],.nc[data-i],.fl-r[data-li],.br-info';
function kbMark(root){if(!root.querySelectorAll)return;
  for(const e of [root,...root.querySelectorAll('*')]){if(e.hasAttribute('tabindex')&&!e.matches('.br-info'))continue;
    if(!(e.onclick||e.matches(KB_SEL))||e.matches(KB_NATIVE)||e.tagName==='svg'||e.matches('.nv-pop,.card')||e.closest('.fx-list,button,a[href],label'))continue;
    if(e.onclick&&!e.matches(KB_SEL)&&e.getElementsByTagName('*').length>60)continue;
    e.setAttribute('tabindex','0');e.dataset.kb='1';if(!e.hasAttribute('role')&&!/^(TR|TD|TH|LI|TBODY|TABLE)$/.test(e.tagName))e.setAttribute('role','button')}}
{let q=0;const add=new Set(),run=()=>{q=0;for(const n of add)if(n.isConnected)kbMark(n);add.clear()};
  new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes)if(n.nodeType===1)add.add(n);if(add.size&&!q)q=setTimeout(run,0)}).observe(document.querySelector('main'),{childList:true,subtree:true});kbMark(document.querySelector('main'))}
document.addEventListener('keydown',e=>{if(e.key!=='Enter'&&e.key!==' ')return;const t=e.target;if(!t||!t.matches||!t.matches('[data-kb],[role=button][tabindex]')||t.matches(KB_NATIVE))return;
  e.preventDefault();t.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window}))});
// a filter panel's ⓘ: its text opens as a card on a click (or Enter / Space), not only on hover
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.br-info');if(!b)return;const t=b.dataset.tt||b.getAttribute('title');if(!t)return;
  e.stopPropagation();flowInfo(b,`<div class="tpc jr-ic">${esc(t)}</div>`)},true);
// ---------- start: old short addresses, #form= (form panel, phone screenshots), #v= (a copied link), else the first tab
function boot(){DATA_BOOT=1;for(const k of Object.keys(window))if(/^DG_\w+$/.test(k)&&!DATA_FILES[k.slice(3)])dataGraph(k.slice(3));     // a copy with the data inside the page (tests/layout.py)
  for(const f of DATA_PRE.splice(0))try{f()}catch(e){console.error(e)}
  const h=location.hash,v0=SHORT[h]||(/^#form=/.test(h)?'nav':/^#v=/.test(h)?new URLSearchParams(h.slice(1)).get('v'):view);
  dataReady(VIEWS[v0]?v0:'nav',boot1)}       // the opened tab's data first, then the address is read
function boot1(){
if(SHORT[location.hash])go(SHORT[location.hash]);      // old short addresses: #arayuz, #ekran + the ones the project files register
else if(/^#form=/.test(location.hash)){   // #form=<id>[&vw=grp][&det=1]: open the UI map with that form's panel (links, phone screenshots)
  const p=new URLSearchParams(location.hash.slice(1)),id=p.get('form');fmVw=p.get('vw')||'tree';fmDet=p.get('det')==='1';Object.assign(fmF,{req:true,cond:true,opt:true,rules:true});
  if(p.get('open')==='all'&&FM[id]&&FM[id].tree){fmOpen[id]={};FM[id].tree.forEach(s=>{if(s.sec!=null)fmOpen[id][s.sec]=true})}
  const n=openForm(id);
  if(n){const b=fmBox||$('#nvf');
    if(p.get('solo')==='1'&&b){document.body.classList.add('fm-solo');document.body.appendChild(b)}   // only the form panel (phone screenshots)
    else if(b)b.scrollIntoView()}}
else if(/^#v=/.test(location.hash)){const v=stateLoad(location.hash);go(VIEWS[v]?v:'nav');if(NAVV[view]&&nvSel){const N=nvTree();if(N&&N[nvSel])nvGo(nvSel)}}
else go(view);}
// header edge: the line between the violet band and the dark page (see .pedge in style.css), redrawn when the open tab, the window or the
// fonts change. Path: the band's lower edge from the left, round the open tab's left ear (18 px), up its side, over its rounded top
// (16 px), down, round the right ear and on to the right end. Colour: the open tab's own (Jira: a light lavender, clear on the violet band).
(function(){const top=document.querySelector('.ptop');if(!top)return;const NS='http://www.w3.org/2000/svg',sv=document.createElementNS(NS,'svg');
  sv.setAttribute('class','pedge');sv.setAttribute('aria-hidden','true');top.appendChild(sv);
  function draw(){const on=document.querySelector('.ptabs.l1 button.on');if(!on||!on.offsetParent||innerWidth<=700){sv.innerHTML='';return}
    const R=top.getBoundingClientRect(),r=on.getBoundingClientRect(),E=18,K=16,y=r.bottom-R.top-1,t=r.top-R.top+1,L=r.left-R.left,Rt=r.right-R.left,W=R.width;
    const col=on.dataset.g==='jr'?'#ddd6fe':getComputedStyle(on).color;sv.style.setProperty('--neo',col);
    // the open tab's top is bright and its sides darken going down, to black at the ears; past the ears the lower edge turns the colour
    // again (strongest next to the ears, dimmer towards the ends)
    const st=(o,x)=>`<stop offset="${Math.max(0,Math.min(1,x))}" stop-color="${col}" stop-opacity="${o}"/>`,DIM=1,NEAR=1,RAMP=60;
    sv.innerHTML=`<defs><linearGradient id="pedv" gradientUnits="userSpaceOnUse" x1="0" y1="${t}" x2="0" y2="${y-E}">${st(1,0)}${st(.75,.35)}${st(0,1)}</linearGradient>`
      +`<linearGradient id="pedh" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="${W}" y2="0">${st(DIM,0)}${st(DIM,(L-E-RAMP*2)/W)}${st(NEAR,(L-E-8)/W)}${st(0,L/W)}${st(0,Rt/W)}${st(NEAR,(Rt+E+8)/W)}${st(DIM,(Rt+E+RAMP*2)/W)}${st(DIM,1)}</linearGradient></defs>`
      +`<path style="stroke:url(#pedv)" d="M${L} ${y-E}V${t+K}A${K} ${K} 0 0 1 ${L+K} ${t}H${Rt-K}A${K} ${K} 0 0 1 ${Rt} ${t+K}V${y-E}"/>`
      +`<path class="ph" style="stroke:url(#pedh)" d="M0 ${y}H${L-E}A${E} ${E} 0 0 0 ${L} ${y-E}M${Rt} ${y-E}A${E} ${E} 0 0 0 ${Rt+E} ${y}H${W}"/>`}
  let q=0;const soon=()=>{clearTimeout(q);q=setTimeout(draw,30)};
  const mo=new MutationObserver(soon);document.querySelectorAll('.ptabs.l1 button[data-g]').forEach(b=>mo.observe(b,{attributes:true,attributeFilter:['class']}));
  addEventListener('resize',soon);if(document.fonts&&document.fonts.ready)document.fonts.ready.then(draw);draw();setTimeout(draw,300)})();
// every native title tooltip becomes the styled one (same as Publish): coloured by the element's own colour (--pc / --c / --kc / --neon), app violet otherwise
(function(){let tip=null,cur=null;const get=()=>tip||(tip=document.querySelector('.pub-tip'))||(tip=Object.assign(document.createElement('div'),{className:'pub-tip'}),document.body.appendChild(tip),tip);
  const hide=()=>{if(cur){cur=null;get().classList.remove('on')}};
  const over=e=>{const el=e.target.closest&&e.target.closest('[title],[data-tt]');if(!el||el===cur)return;
    if(el.matches('[data-tip],.pc span,.jt-cnt,.psb-bar i'))return;
    if(el.hasAttribute('title')){el.dataset.tt=el.getAttribute('title');el.removeAttribute('title')}
    const t=el.dataset.tt;if(!t)return;cur=el;const T=get(),cs=getComputedStyle(el);
    const c=['--pc','--c','--kc','--neon'].map(v=>cs.getPropertyValue(v).trim()).find(Boolean)||'#a78bfa';
    T.style.setProperty('--c',c);T.style.maxWidth=el.dataset.ttw||'';T.innerHTML=el.dataset.tth||t.split('\n').map((l,i)=>i?`<div>${esc(l)}</div>`:`<div class="pt-one">${esc(l)}</div>`).join('');T.classList.add('on');     // data-ttw: a wider tooltip; data-tth: page-built (already escaped) HTML in place of the plain title text
    const q=el.getBoundingClientRect();let top=q.top-T.offsetHeight-8;if(top<6)top=q.bottom+8;
    T.style.left=Math.max(8,Math.min(innerWidth-T.offsetWidth-8,q.left+q.width/2-T.offsetWidth/2))+'px';T.style.top=top+'px'};
  document.addEventListener('mouseover',over);
  // no hover on the keyboard or on a touch screen: the same tooltip opens on focus and on a tap
  document.addEventListener('focusin',e=>{if(e.target.matches&&e.target.matches(':focus-visible'))over(e)});document.addEventListener('focusout',hide);
  document.addEventListener('pointerdown',e=>{if(e.pointerType!=='touch')return;const c=cur;hide();if(!c||!c.contains(e.target))over(e)},true);
  document.addEventListener('mouseout',e=>{if(cur&&!cur.contains(e.relatedTarget))hide()});
  addEventListener('scroll',hide,true)})();


// Own dropdown for every <input list=…>: the browser's datalist popup cannot be placed or coloured, so it is replaced by
// a panel that opens right under the input in the project colour (--app). Picking an item sets the value and fires
// input + change, so the existing handlers keep working.
(()=>{
  let box=null,inp=null,items=[],hi=-1,picking=false;
  const close=()=>{if(box){box.remove();box=null}inp=null;hi=-1};
  // The input event of a pick must not reopen the list (the change handler often re-renders the input, leaving it orphaned).
  const pick=v=>{const i=inp;close();if(!i)return;i.value=v;picking=true;try{i.dispatchEvent(new Event('input',{bubbles:true}));i.dispatchEvent(new Event('change',{bubbles:true}))}finally{picking=false}};
  const mark=n=>{if(!box)return;const els=box.children;if(hi>=0&&els[hi])els[hi].classList.remove('on');hi=n;if(els[hi]){els[hi].classList.add('on');els[hi].scrollIntoView({block:'nearest'})}};
  const show=(i,typed)=>{
    const dl=document.getElementById(i.dataset.dl||'');if(!dl){close();return}
    const q=typed?i.value.trim().toLocaleUpperCase('tr'):'';
    items=[...dl.options].map(o=>({v:o.value,l:o.label!==o.value?o.label:(o.textContent||'')})).filter(o=>!q||o.v.toLocaleUpperCase('tr').includes(q)||o.l.toLocaleUpperCase('tr').includes(q)).slice(0,300);
    if(!box){box=document.createElement('div');box.className='dd-pop';document.body.appendChild(box);
      box.addEventListener('mousedown',e=>{const r=e.target.closest('.dd-it');e.preventDefault();if(r)pick(items[+r.dataset.i].v)})}
    inp=i;hi=-1;
    box.innerHTML=items.length?items.map((o,k)=>`<div class="dd-it" data-i="${k}"><b>${esc(o.v)}</b>${o.l&&o.l!==o.v?`<span>${esc(o.l)}</span>`:''}</div>`).join(''):'<div class="dd-no">eşleşme yok</div>';
    place();
  };
  // Same width as the input (at least 220px), left edges aligned; if that runs past the viewport, align the right
  // edges instead, and never leave the viewport. Called again on scroll/resize so the panel follows the input.
  const place=()=>{if(!box||!inp)return;if(!inp.isConnected){close();return}
    const r=inp.getBoundingClientRect(),vw=document.documentElement.clientWidth,vh=document.documentElement.clientHeight;
    if(r.bottom<0||r.top>vh){close();return}
    const wd=Math.min(Math.max(220,r.width),vw-16);let x=r.left;if(x+wd>vw-8)x=r.right-wd;x=Math.max(8,Math.min(x,vw-8-wd));
    box.style.left=x+'px';box.style.width=wd+'px';box.style.top=(r.bottom+4)+'px';
    box.style.maxHeight=Math.max(160,Math.min(420,vh-r.bottom-16))+'px'};
  const own=i=>{if(i.hasAttribute('list')){i.dataset.dl=i.getAttribute('list');i.removeAttribute('list');i.setAttribute('autocomplete','off')}return !!i.dataset.dl};
  document.addEventListener('focusin',e=>{const i=e.target;if(i.tagName==='INPUT'&&own(i))show(i)});
  document.addEventListener('mousedown',e=>{const i=e.target;if(i.tagName==='INPUT'&&own(i)){if(!box||inp!==i)show(i)}else if(box&&!box.contains(i))close()},true);
  document.addEventListener('input',e=>{const i=e.target;if(i.tagName==='INPUT'&&!picking&&i===document.activeElement&&own(i))show(i,true)});
  document.addEventListener('focusout',e=>{if(e.target===inp)setTimeout(()=>{if(inp&&document.activeElement!==inp)close()},0)});
  document.addEventListener('keydown',e=>{if(!box||e.target!==inp)return;const n=items.length;
    if(e.key==='ArrowDown'){e.preventDefault();mark(Math.min(n-1,hi+1))}else if(e.key==='ArrowUp'){e.preventDefault();mark(Math.max(0,hi-1))}
    else if(e.key==='Enter'){if(hi>=0&&items[hi]){e.preventDefault();pick(items[hi].v)}else close()}else if(e.key==='Escape')close()},true);
  addEventListener('resize',place);document.addEventListener('scroll',e=>{if(box&&!box.contains(e.target))place()},true);
})();
