// ---------- Publish: releases that went out, one row per pipeline, one cell per month (from the first month with a release); a cell is
// lit in the project's colour when a release reached the target that month; hover: who released it. Data copied from Azure DevOps Releases.
// CM master_2.0 commit days (local git log, first parent): a day with commits but no CM publish = only views were thrown -> dim square
// CM view days: CM master_2.0 commit days (JIRA_PD, core/tools/pub_days.py; a commit before 06:00 counts for the day before) and who put them
// there; a CM release day is drawn as a publish. Git user names (zeynep.aslan) -> the names as Jira writes them.
let jpWhoM=null;const jpWho=u=>{if(!jpWhoM){jpWhoM={};const f=n=>n.toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z]+/g,'.');
  for(const x of (typeof JIRA!=='undefined'?JIRA.items:[]))for(const n of [].concat(x.dev||[],x.analyst||[],x.test||[]))if(n&&!/^Henüz/.test(n))jpWhoM[f(n)]=n}
  return jpWhoM[String(u).toLowerCase().replace(/[^a-z]+/g,'.')]||u};
let PUBV=[];onData('jr',()=>{PUBV=typeof JIRA_PD!=='undefined'?Object.entries(JIRA_PD).map(([d,o])=>[d,[...new Set((o.u||[]).map(jpWho))].join(', ')]):[]});
// a DevOps display name -> the name as Jira writes it (the same person in another spelling or case)
const jpWhoN=n=>{jpWho('');return jpWhoM[String(n).toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').replace(/[^a-z]+/g,'.')]||n};
// releases read from DevOps (JIRA_REL, core/tools/pub_releases.py; the server reads them every morning) join the hand-kept list (PUB): a release
// written there stays as written (it only takes the deployment's hour, x[4], when DevOps has the same release on the same day). x[3]: the
// pipeline's label when a project has more than one (each pipeline numbers its own releases)
onData('jr',()=>{if(typeof JIRA_REL==='undefined')return;for(const p of PUB){const S=new Set(p.r.map(x=>(x[3]||'')+'#'+x[0]));
  for(const x of JIRA_REL[p.app]||[]){const k=(x[3]||'')+'#'+x[0];if(S.has(k)){const h=p.r.find(y=>(y[3]||'')+'#'+y[0]===k);if(h&&!h[4]&&x[4]&&h[1]===x[1])h[4]=x[4];continue}S.add(k);p.r.push([x[0],x[1],jpWhoN(x[2]),x[3]||'',x[4]||''])}
  p.r.sort((a,b)=>b[1].localeCompare(a[1])||(+b[0]||0)-(+a[0]||0))}});
// releases (PUB), release initials (PUBN) and the scope calendar (PUBS): jira_pubdata.js (hand-edited data)
// a column per project, three month calendars under it (newest at the bottom); ◀ / ▶ or the wheel move the three-month window
let pubEnd=null;
const PUBK=PUBS.map(x=>x.live),PUBKS=Object.fromEntries(PUBS.map(x=>[x.live,x.sc]));
const pubPh=ds=>{if(ds>PUBS[PUBS.length-1].live)return 'an';for(const x of PUBS){if(x.an&&ds>=x.an[0]&&ds<=x.an[1])return 'an';if(ds>=x.dev[0]&&ds<=x.dev[1])return 'dev';if(ds>=x.uat[0]&&ds<=x.live)return 'uat'}return ''};     // day -> Jira scope it went live     // months back from the newest month
// first / last day of a phase: a bar on the left / right edge of the day; test ends on the publish day, analysis starts the day after
const pubSE=ds=>{for(const x of PUBS)for(const f of ['an','dev','uat'])if(x[f]){if(ds===x[f][0])return 's';if(ds===(f==='uat'?x.live:x[f][1]))return 'e'}return ''};
// a view file's screen title as the map names it (Ekran ⇄ Tablo; a view opened from several places shows its first two), else its file name without the extension
// screens a CM publish took live: views changed in master_2.0 after the previous CM publish up to this one; only from the scope's go-live on
const jpOut=iso=>{if(typeof JIRA_PD==='undefined'||!(PUBS.some(x=>x.live===iso)||pubPh(iso)==='an'))return null;
  const P=[...new Set([...PUB.find(p=>p.app==='cm').r.map(x=>x[1]),...PUBS.map(x=>x.live)])].sort(),pv=P.filter(d=>d<iso).pop()||'';
  return {pv,V:[...new Set(Object.entries(JIRA_PD).filter(([d])=>d>pv&&d<=iso).flatMap(([,o])=>o.v).flatMap(jpScrs))].sort((a,b)=>a.localeCompare(b,'tr'))}};
// a view's screen titles (UI map), full names: one screen -> its title; a partial -> the title of every screen that places it; with no title,
// a title from any UI map preset, the Turkish name list (JIRA_VN) or the file name. jpScr joins them for one-line places.
const jpScrs=v=>{const g=x=>typeof scrByV!=='undefined'&&scrByV.get(x),bn=v.split('/').pop().replace(/^_|\.cshtml$/g,'').toLowerCase(),s=g(v)&&g(v).ts[0].replace(/\s/g,'').toLowerCase()!==bn?g(v):null;if(s)return [s.ts[0]];
  const T=[...new Set(((typeof JIRA_PDP!=='undefined'&&JIRA_PDP[v])||[]).map(g).filter(Boolean).map(x=>x.ts[0]))];
  if(T.length)return T;
  const k=v.replace(/^Views\//,'').replace(/\.cshtml$/i,''),n=jpNv().get(v)||(typeof JIRA_VN!=='undefined'&&JIRA_VN[k]);return [n||k.split('/').pop().replace(/^_/,'')]};
const jpScr=v=>jpScrs(v).join(', ');
// MM, E-Nabız, CM Admin: a changed file -> the UI map title of the first screen that holds it (JIRA_PDA lists them); none -> no screen
const jpAT=L=>{const M=jpNv();for(const x of L){const t=M.get(x);if(t)return t}
  const k=L[0].replace(/^.*?(Scripts\/Modules\/|Scripts\/|Views\/|src\/app\/)/,'$1').replace(/\.(js|cshtml|component\.ts)$/,''),n=typeof JIRA_VNA!=='undefined'?JIRA_VNA[k]:undefined;return n||null};
// what a release of one of those projects took live: commits after its previous release up to this one (keys, screen titles)
const jpOutA=(app,iso)=>{const A=typeof JIRA_PDA!=='undefined'&&JIRA_PDA[app];const p=PUB.find(x=>x.app===app);if(!A||!p)return null;
  // per pipeline (user's decision, 13.11.2026): a project's web and each of its services go live on their own, so a release brings only its own
  // commits (JIRA_RELC: the commits in its build and not in the build of the same pipeline's release before it), not everything the project
  // committed since its last release. A release with no content there (written by hand, or its commit unknown) brings nothing
  const C=typeof JIRA_RELC!=='undefined'&&JIRA_RELC[app];
  if(C){const K=new Set(),KV={},M=[];for(const x of p.r)if(x[1]===iso){const c=C[(x[3]||'')+'#'+x[0]];if(!c)continue;for(const k of c.k)K.add(k);for(const s of c.m||[])if(!M.includes(s))M.push(s);
      for(const [k,F] of Object.entries(c.f||{}))for(const L of Object.values(F)){const t=jpAT(L);if(t)(KV[k]=KV[k]||new Set()).add(t)}}
    const KS=Object.entries(KV).map(([k,S])=>[k,[...S].sort((a,b)=>a.localeCompare(b,'tr'))]);
    return {pv:'',K:[...K],KS,V:[...new Set(KS.flatMap(([,v])=>v))].sort((a,b)=>a.localeCompare(b,'tr')),M}}     // M: titles of the commits that name no item
  const pv=[...new Set(p.r.map(x=>x[1]))].sort().filter(d=>d<iso).pop()||'',D=Object.entries(A).filter(([d])=>d>pv&&d<=iso).map(([,o])=>o),KV={};
  // screens per item: only commits that name an item count (a commit with no key is a refactor, left out); a planned release: up to today
  for(const o of D)for(const [k,F] of Object.entries(o.f))if(k)for(const L of Object.values(F)){const t=jpAT(L);if(t)(KV[k]=KV[k]||new Set()).add(t)}
  const KS=Object.entries(KV).map(([k,S])=>[k,[...S].sort((a,b)=>a.localeCompare(b,'tr'))]);
  return {pv,K:[...new Set(D.flatMap(o=>o.k))],KS,V:[...new Set(KS.flatMap(([,v])=>v))].sort((a,b)=>a.localeCompare(b,'tr'))}};
// a screen list in the tooltip: every name in full, columns by count (grid, as wide as the names)
const jpVl=V=>{const c=V.length>60?4:V.length>30?3:V.length>8?2:1;return `<div class="pt-vl" style="--vc:${c};--vr:${Math.ceil(V.length/c)}">${V.map(v=>`<div>${esc(v)}</div>`).join('')}</div>`};     // filled column by column, A to Z down each column
// view -> title from every UI map preset (tabs and sections too), when the screen list has none
let jpNvM=null;const jpNv=()=>{if(jpNvM)return jpNvM;jpNvM=new Map();if(typeof NV!=='undefined')for(const P of Object.values(NV.presets||{}))for(const a of P.n||[])if(a[4]&&/\.(cshtml|ts)$/.test(a[4])&&!['kok','dis'].includes(a[1])&&!jpNvM.has(a[4])&&a[0].replace(/\s/g,'').toLowerCase()!==a[4].split('/').pop().replace(/^_|\.cshtml$/g,'').toLowerCase())jpNvM.set(a[4],a[0]);return jpNvM};
function jrPub(){const sec=$('#v-jpub'),ms=[...PUB.flatMap(p=>p.r.map(x=>x[1].slice(0,7))),dayNow().slice(0,7),...PUBS.map(x=>x.live.slice(0,7))].sort(),[y0,m0]=ms[0].split('-').map(Number),[y1,m1]=ms[ms.length-1].split('-').map(Number),all=[];
  for(let y=y0,m=m0;y<y1||y===y1&&m<=m1;m===12?(y++,m=1):m++)all.push([y,m]);
  // windows: one per release scope (its first month .. go-live month); older months in plain three-month windows; pubEnd = windows back from the newest
  const mk=([y,m])=>`${y}-${String(m).padStart(2,'0')}`,sw=PUBS.filter(x=>!x.hide).map(x=>({sc:x,cols:all.filter(c=>mk(c)>=(x.an||x.dev)[0].slice(0,7)&&mk(c)<=x.live.slice(0,7))})),old=all.filter(c=>mk(c)<(sw[0].sc.an||sw[0].sc.dev)[0].slice(0,7)),wins=[];
  wins.push(...sw);     // no windows before the first scope (August is the oldest month shown)
  if(pubEnd==null){const td=dayNow(),k=sw.findIndex(w=>w.sc.live>=td);pubEnd=k<0?0:sw.length-1-k}
  pubEnd=Math.max(0,Math.min(pubEnd,wins.length-1));const win=wins[wins.length-1-pubEnd],cols=win.cols;
  const cal=(p,c,[y,m])=>{const n=new Date(y,m,0).getDate(),off=(new Date(y,m-1,1).getDay()+6)%7,k=`${y}-${String(m).padStart(2,'0')}`;let h='<span class="e0"></span>'.repeat(off),np=0,nv=0;
    for(let d=1;d<=n;d++){const ds=`${k}-${String(d).padStart(2,'0')}`,rs=p.r.filter(x=>x[1]===ds);
      if(!rs.length&&PUBK.includes(ds)&&ds<dayNow()&&PUBS.find(x=>x.live===ds)){h+=`<span class="on" style="--c:${c}" title="${String(d).padStart(2,'0')}.${k.slice(5)}.${y}">${d}</span>`;continue}
      const vw=!rs.length&&p.app==='cm'&&PUBV.find(x=>x[0]===ds);
      const pl=rs.length&&ds>dayNow();if(pl){h+=`<span class="plan" style="--c:${c}" title="${String(d).padStart(2,'0')}.${k.slice(5)}.${y} · Çıkılacak">${d}</span>`;continue}
      if(rs.length)np++;if(vw){nv++;h+=`<span class="vw" style="--c:${c}" title="${esc(`${String(d).padStart(2,'0')}.${k.slice(5)}.${y} · yalnız view güncellemesi · `+vw[1])}">${d}</span>`;continue}
      h+=rs.length?`<span class="on" style="--c:${c}" title="${esc(`${String(d).padStart(2,'0')}.${k.slice(5)}.${y} · `+[...new Set(rs.map(x=>PUBN[x[2]]||x[2]))].join(', '))}">${d}</span>`:`<span>${d}</span>`}
    h=h.replace(/<span( class="(on|vw)")?([^>]*?)(title="([^"]*)")?>(\d+)<\/span>/g,(m,a,cl,st,t,tt,d)=>{const ds=`${k}-${String(d).padStart(2,'0')}`;if(!PUBK.includes(ds))return m;
      return `<span class="${cl||''} kd" data-sc="${esc(PUBKS[ds]||'')}"${/--c:/.test(st||'')?st:` style="--c:${c}"${st||''}`} title="${esc((tt?tt+' · ':`${String(d).padStart(2,'0')}.${k.slice(5)}.${y} · `)+'Publish')}">${d}</span>`});
    h=h.replace(/<span( class="([^"]*)")?([^>]*)>(\d+)<\/span>/g,(m,a,cl,rest,d)=>{const ph=pubPh(`${k}-${String(d).padStart(2,'0')}`);if(!ph)return m;
      const se=pubSE(`${k}-${String(d).padStart(2,'0')}`);if(se&&!/title="/.test(rest))rest+=` title="${d.padStart(2,'0')}.${k.slice(5)}.${y}"`;
      return `<span class="${(cl||'')+' ph-'+ph+(se?' ph-'+se:'')}"${rest.replace(/title="([^"]*)"/,(q,t)=>`title="${t} · ${ph==='an'?'Analiz':ph==='dev'?'Yazılım geliştirme':'UAT &amp; Bugfix'}${se?(se==='s'?' başlangıcı':' bitişi'):''}"`)}>${d}</span>`});
    const td=new Date(),tds=`${td.getFullYear()}-${String(td.getMonth()+1).padStart(2,'0')}-${String(td.getDate()).padStart(2,'0')}`;
    // past days: a small line through the number
    h=h.replace(/<span( class="([^"]*)")?([^>]*)>(\d+)<\/span>/g,(m,x,cl,rest,d)=>`${k}-${String(d).padStart(2,'0')}`<tds?`<span class="${(cl||'')+' past'}"${rest}>${d}</span>`:m);
    if(tds.startsWith(k))h=h.replace(new RegExp(`<span( class="([^"]*)")?([^>]*)>${td.getDate()}(<\/span>|$)`),(m,a,cl,rest)=>`<span class="${(cl||'')+' today'}"${rest}>${td.getDate()}</span>`);
    h=h.replace(/ title="/g,' data-tip="');
    return `<div class="pm"><b>${JRAY[m-1]} ${y}${np?` <i class="pk" style="--c:${c}">${np} publish</i>`:''}${nv?` <i class="vk" style="--c:${c}">${nv} view</i>`:''}</b><div class="pc">${['Pzt','Sal','Çar','Per','Cum','Cmt','Paz'].map(w=>`<span class="wd" style="--c:${c}">${w}</span>`).join('')}${h}</div></div>`};
  sec.innerHTML=`<div class="pub-nav"><span class="pub-now" id="pubnow"></span>
    <span class="pub-mid"><button type="button" id="pubo" title="Önceki kapsam"${pubEnd>=wins.length-1?' disabled':''}>◀</button><span class="pub-lbl">${wins.map(w=>{const c=w.cols;return `<span class="pub-scn${w===win?'':' pub-gh'}"${w===win?'':' aria-hidden="true"'}>${w.sc?`<em>${esc(w.sc.sc)} kapsamı</em>`:''}<span>${JRAY[c[0][1]-1]} ${c[0][0]} – ${JRAY[c[c.length-1][1]-1]} ${c[c.length-1][0]}</span></span>`}).join('')}</span><button type="button" id="pubn" title="Sonraki kapsam"${pubEnd?'':' disabled'}>▶</button></span>
    <span class="pub-leg">${gsBox([['<span class="pc pc1"><span class="on kd" style="--c:#a78bfa">Kapsam Publish</span></span>','kapsamın canlıya çıktığı gün'],['<span class="pc pc1"><span class="on" style="--c:#a78bfa">Publish</span></span>','canlıya çıkış günü'],['<span class="pc pc1"><span class="vw" style="--c:#a78bfa">View</span></span>','yalnız view değişikliği']])}</span></div>
    <div class="pub-sc">${(win.sc?[win.sc]:[]).map(x=>{const t=s=>new Date(s).getTime(),a=t((x.an||x.dev)[0]),z=t(x.live)+864e5,w=s=>((t(s)-a)/(z-a)*100).toFixed(2),f=s=>s.slice(8,10)+'.'+s.slice(5,7),now=Date.now();
      return `<div class="psb" data-sc="${esc(x.sc)}"><div class="psb-bar">${x.an?`<i class="an" data-ph="an" style="width:${w(x.dev[0])}%">Analiz ${f(x.an[0])}–${f(x.an[1])}</i>`:''}<i class="dev" data-ph="dev" style="width:${(w(x.uat[0])-w(x.dev[0])).toFixed(2)}%">Geliştirme ${f(x.dev[0])}–${f(x.dev[1])}</i><i class="uat" data-ph="uat" style="width:${(w(x.live)-w(x.uat[0])).toFixed(2)}%">UAT &amp; Bugfix ${f(x.uat[0])}–${f(x.uat[1])}</i><i class="live">★ ${new Date(x.live+'T12:00').toLocaleDateString('tr-TR',{weekday:'long'})} ${f(x.live)}.${x.live.slice(0,4)}</i>${now>=a&&now<z?`<u style="left:${((now-a)/(z-a)*100).toFixed(2)}%" title="Bugün"></u>`:''}</div></div>`}).join('')}</div>
    <div class="pub2" style="${(()=>{const R=cols.reduce((t,[y,m])=>t+Math.ceil(((new Date(y,m-1,1).getDay()+6)%7+new Date(y,m,0).getDate())/7)+1,0);return `--ds:clamp(14px,calc((100vh - ${300+cols.length*30}px - ${R*2}px) / ${R}),32px)`})()}">${PUB.map(p=>{const c=(JRP[p.app]||['','var(--app)'])[1];return `<div class="card pcol" data-app="${p.app}" style="--c:${c}"><h3>${esc(p.name)}</h3>${cols.map(ym=>cal(p,c,ym)).join('')}</div>`}).join('')}</div>`;
  // tooltip in the day's project colour: date on top, then each part on its own line
  let tip=document.querySelector('.pub-tip');if(!tip){tip=document.createElement('div');tip.className='pub-tip';document.body.appendChild(tip)}
  sec.querySelectorAll('.pc [data-tip]').forEach(e=>{e.onmouseenter=()=>{const [d,...rest]=e.dataset.tip.split(' · ');tip.style.setProperty('--c',getComputedStyle(e).getPropertyValue('--c')||'var(--app)');
      const iso=d.replace(/^(\d\d)\.(\d\d)\.(\d{4}).*/,'$3-$2-$1'),gl=e.classList.contains('kd')||PUBS.some(x=>x.live===iso),pd=e.classList.contains('on')||gl;if(pd){const ph=/^(Analiz|Yazılım geliştirme|UAT & Bugfix)/,kd=gl,ps=rest.filter(x=>x!=='Publish'&&!ph.test(x)),pa=e.closest('.pcol')?.dataset.app,O=iso<dayNow()?(pa==='cm'?jpOut(iso):pa?jpOutA(pa,iso):null):null,V=O?O.V:[];
        tip.innerHTML=`${kd?'<b class="pt-gl">★ Kapsam Go-Live</b><div class="pt-dt">'+esc(d)+'</div>':`<b>${esc(d)}</b>`}<div class="pt-row"><span class="pt-pub">Publish${V.length?` · ${V.length} ekran`:''}</span>${ps.map(x=>`<span>${esc(x)}</span>`).join('')}</div>${V.length?`<div class="pt-dt">${O.pv?O.pv.split('-').reverse().join('.')+' publishinden bu yana çıkan ekranlar':'Çıkan ekranlar'}</div>${jpVl(V)}`:''}`}
      else{// every other day in the same layout as a publish day: date, then one row with the badge (View / Çıkılacak) and the people; the phase is
        // left out (the calendar shows it); a view day also lists the views thrown that day (CM master_2.0, core/tools/pub_days.py)
        const ph=/^(Analiz|Yazılım geliştirme|UAT & Bugfix)/,R=rest.filter(x=>!ph.test(x)),vw=R.includes('yalnız view güncellemesi'),pl=R.includes('Çıkılacak'),ps=R.filter(x=>x!=='yalnız view güncellemesi'&&x!=='Çıkılacak'),
          V=[...new Set((vw&&typeof JIRA_PD!=='undefined'&&JIRA_PD[iso]?JIRA_PD[iso].v:[]).flatMap(jpScrs))].sort((a,b)=>a.localeCompare(b,'tr'));     // screen titles, two files of one screen count once
        tip.innerHTML=`<b>${esc(d)}</b>${vw||pl||ps.length?`<div class="pt-row">${vw?`<span class="pt-pub">View${V.length?` · ${V.length} ekran`:''}</span>`:pl?'<span class="pt-pub">Çıkılacak</span>':''}${ps.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`:''}${V.length?`${jpVl(V)}`:''}`}
      tip.classList.add('on');
      const r=e.getBoundingClientRect(),th=tip.offsetHeight;tip.style.left=Math.max(8,Math.min(innerWidth-tip.offsetWidth-8,r.left+r.width/2-tip.offsetWidth/2))+'px';
      tip.style.top=(r.top-th-10>=8?r.top-th-10:r.bottom+10+th<=innerHeight-8?r.bottom+10:Math.max(8,innerHeight-th-8))+'px'};     // above the day, else below, else as high as fits     // kept inside the window on both sides
    e.onmouseleave=()=>tip.classList.remove('on')});
  sec.querySelectorAll('.psb').forEach(e=>e.onclick=()=>{jtF.all=false;jtF.scope=e.dataset.sc;go('jira')});
  // bar segment tooltip: the people of that phase in that scope (analysts / developers / testers from its Jira items), item counts; Declined items left out
  sec.querySelectorAll('.psb-bar i[data-ph]').forEach(e=>{e.onmouseenter=()=>{const sc=e.closest('.psb').dataset.sc,ph=e.dataset.ph,f={an:'analyst',dev:'dev',uat:'test'}[ph],cnt={};
      for(const it of (typeof JIRA!=='undefined'?JIRA.items:[]))if(it.publish===sc&&it.status!=='Declined')for(const n of [].concat(it[f]||[]))if(n&&!/^Henüz/.test(n))cnt[n]=(cnt[n]||0)+1;
      const L=Object.entries(cnt).sort((a,b)=>b[1]-a[1]);tip.style.setProperty('--c',{an:'var(--n2)',dev:'var(--n1)',uat:'var(--n3)'}[ph]);
      tip.innerHTML=`<b>${{an:'Analist',dev:'Developer',uat:'Tester'}[ph]}</b>${L.length?L.map(([n,k])=>`<div class="pt-p"><span>${esc(n)}</span><em>${k} madde</em></div>`).join(''):'<div class="pt-vw">Kimse yok</div>'}`;
      tip.classList.add('on');const q=e.getBoundingClientRect();tip.style.left=Math.max(8,Math.min(innerWidth-tip.offsetWidth-8,q.left+q.width/2-tip.offsetWidth/2))+'px';tip.style.top=(q.bottom+10)+'px'};
    e.onmouseleave=()=>tip.classList.remove('on')});
  // a scope day opens Maddeler on that scope
  sec.querySelectorAll('.kd[data-sc]').forEach(e=>e.onclick=()=>{if(!e.dataset.sc)return;jtF.all=false;jtF.scope=e.dataset.sc;go('jira')});
  const clk=()=>{const e=$('#pubnow');if(!e)return clearInterval(jrPub._c);const d=new Date();e.textContent=`Bugün ${d.toLocaleDateString('tr-TR',{day:'numeric',month:'long',year:'numeric',weekday:'long'})} · ${d.toLocaleTimeString('tr-TR',{hour:'2-digit',minute:'2-digit'})}`};
  clearInterval(jrPub._c);clk();jrPub._c=setInterval(clk,30000);
  // fit: the biggest day size (max 34px) at which the page does not scroll
  const fitDs=()=>{if(sec.hidden)return;const el=sec.querySelector('.pub2');if(el){let ds=34;el.style.setProperty('--ds',ds+'px');while(ds>14&&document.documentElement.scrollHeight>innerHeight){ds--;el.style.setProperty('--ds',ds+'px')}}const d=sec.querySelector('.pub2 .pc span:not(.wd)');if(d&&d.offsetWidth<24)sec.querySelectorAll('span.wd').forEach(w=>w.textContent=w.textContent.slice(0,2))};
  requestAnimationFrame(fitDs);if(!jrPub._r){jrPub._r=1;addEventListener('resize',()=>{clearTimeout(jrPub._rt);jrPub._rt=setTimeout(()=>$('#v-jpub')&&!$('#v-jpub').hidden&&jrPub(),150)})}
  $('#pubo').onclick=()=>{pubEnd++;jrPub()};$('#pubn').onclick=()=>{pubEnd--;jrPub()};
  sec.querySelector('.pub2').onwheel=e=>{e.preventDefault();const v=pubEnd+(e.deltaY>0?1:-1);if(v>=0&&v<=wins.length-1){pubEnd=v;jrPub()}}}
