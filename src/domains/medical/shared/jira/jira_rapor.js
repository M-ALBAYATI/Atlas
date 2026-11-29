// ---------- Kapsam raporu (16.11.2026, user's decision): one drawing (jrrBody) in two places: Jira > Genel Bakış's first part (jrrYon,
// jira_yon.js) and the Rapor window (rpOpen, below: the header's Rapor button; also the question "kapsam raporu" in Claude'a sor). Claude's
// evaluation only on its button.
// The report is drawn at once from the page's Jira data: the scope picked on the Jira tabs (jrScope), its items without Declined; done = Test,
// UAT, PRELIVE, Done or back from Test (as Genel Bakış). Parts: calendar (PUBS, jira_pubdata.js), stage x project, tested and remaining per
// project, waiting and Blocker items (Genel Bakış colours: over 14 days yellow, over 30 red), developers and analysts (managers and directors
// are not listed, as İş yükü). Only the short evaluation comes from Claude (the server's Jira data). PDF indir: the report alone, light page.
const jrrDone=x=>/^(TEST|UAT|PRELIVE|DONE)$/i.test(x.status)||!!x.wt;
const jrrD=s=>String(s||'').split('-').reverse().join('.');
const jrrDd=(a,b)=>Math.round((new Date(b+'T12:00')-new Date(a+'T12:00'))/864e5);
const jrrApp=x=>[].concat(x.app)[0]||'cm';
const jrrPc=a=>(JRP[a]||['','var(--n1)'])[1];
function jrrKey(k){jrF.q=k;jtF.all=false;go('jira');syncHash();scrollTo(0,0);if(typeof sorSmall==='function')sorSmall(true);return false}
// Bölüm seçimi (16.11.2026, user's decision; Kapsam raporu 'k' and Yönetim raporu 'y'): chips above the report turn a part off; an off part is
// neither drawn nor printed, and with the evaluation ('deg') off Claude is not asked. The choice is kept in this browser (localStorage; without
// it, for this page only).
const JRR_SECS=[['tak','Takvim'],['asm','Aşama ve proje'],['prj','Proje bazında test edilen ve kalan'],['bek','Bekleyen ve Blocker maddeler'],['yaz','Yazılımcılar'],['ana','Analistler'],['deg','Değerlendirme']];
const JRR_SEC_K='atlas-rapor-kapali';let JRR_OFF=null;
function jrrOff(kind){if(!JRR_OFF){JRR_OFF={};try{JRR_OFF=JSON.parse(localStorage.getItem(JRR_SEC_K)||'{}')||{}}catch(e){}}return new Set(JRR_OFF[kind]||[])}
function jrrChips(kind,L,ctx){const off=jrrOff(kind);return `<div class="jrr-sc" role="group" aria-label="Rapor bölümleri">${L.map(([id,t])=>`<button type="button" class="chip${off.has(id)?'':' on'}" aria-pressed="${!off.has(id)}" onclick="jrrSecT('${kind}','${id}','${ctx||''}',this)">${esc(t)}</button>`).join('')}</div>`}
// a chip redraws where it was clicked: the Rapor window (its scroll kept) or Genel Bakış; turning the evaluation on asks nothing by itself
function jrrSecT(kind,id,ctx){const s=jrrOff(kind);s.has(id)?s.delete(id):s.add(id);JRR_OFF[kind]=[...s];try{localStorage.setItem(JRR_SEC_K,JSON.stringify(JRR_OFF))}catch(e){}
  if(ctx==='rp')return rpPaint(true);const v=$('#v-jyon');if(v&&!v.hidden)render()}
// ev: the evaluation to show (null: none); pdf: no chips; ctx 'rp' (the Rapor window) or 'yon' (Genel Bakış)
function jrrBody(sc,pdf,ev,ctx){return `<div class="jrr-r">${jrrIn(sc,pdf,ev,ctx)}</div>`}
function jrrIn(sc,pdf,ev,ctx){const J=typeof JIRA!=='undefined'?JIRA:{items:[]},T=typeof JIRA_T!=='undefined'?JIRA_T:{},now=dayNow();
  const all=J.items.filter(x=>x.publish===sc),its=all.filter(x=>x.status!=='Declined'),dec=all.length-its.length;
  if(!its.length)return '<p class="sor-nt">Bu kapsamın Jira verisi yok.</p>';
  const dn=its.filter(jrrDone).length,pct=(a,n)=>Math.round(100*a/(n||1));
  const AP=Object.keys(JRP).filter(a=>its.some(x=>jrrApp(x)===a));
  // calendar
  const P=typeof PUBS!=='undefined'?PUBS.find(x=>x.sc===sc):null;let cal='<p class="sor-nt">Takvim verisi yok.</p>';
  if(P){const ph=[['Analiz',P.an],['Geliştirme',P.dev],['UAT ve hata düzeltme',P.uat]].filter(([,r])=>r),on=r=>r&&now>=r[0]&&now<=r[1];
    const left=jrrDd(now,P.live),u=P.uat||[],uN=u.length?jrrDd(u[0],u[1])+1:0,uK=u.length?Math.min(uN,Math.max(0,jrrDd(u[0],now)+1)):0;
    const uat=!u.length?'':now<u[0]?`UAT ${jrrDd(now,u[0])} gün sonra başlar.`:now>u[1]?'UAT tamamlandı.':`UAT'ın ${uK}. günü; ${uN} günün %${pct(uK,uN)}'i geçti.`;
    cal=`<div class="jrr-cal">${ph.map(([l,r])=>`<div class="jrr-ph${on(r)?' on':''}"><span>${l}</span><b>${jrrD(r[0]).slice(0,5)} – ${jrrD(r[1])}</b></div>`).join('')}<div class="jrr-ph jrr-gl${now===P.live?' on':''}"><span>Go-live</span><b>${jrrD(P.live)}</b></div></div>
      <p class="jrr-s">${left>0?`Go-live'a <b>${left}</b> gün kaldı.`:left===0?'Go-live bugün.':`Go-live ${-left} gün önceydi.`} ${uat}${u.length&&now>=u[0]?` UAT ve sonrasındaki madde: ${its.filter(x=>/^(UAT|PRELIVE|DONE)$/i.test(x.status)).length} / ${its.length}.`:''}</p>`}
  // stage x project
  const ST=[...JRST.map(s=>s[0]),...new Set(its.map(x=>x.status).filter(s=>!JRST.some(t=>t[0]===s)))].filter(s=>its.some(x=>x.status===s));
  const cnt=(s,a)=>its.filter(x=>x.status===s&&(!a||jrrApp(x)===a)).length;
  const sxp=`<table class="jy-t jy-oz jrr-t"><thead><tr><th>Aşama</th>${AP.map(a=>`<th class="jrr-pc" style="--pc:${jrrPc(a)}">${esc(JRP[a][0])}</th>`).join('')}<th>Toplam</th></tr></thead><tbody>
    ${ST.map(s=>`<tr><td><span class="jy-pr" style="--pc:${jrKc(s)}">${esc(s)}</span></td>${AP.map(a=>`<td>${cnt(s,a)||'–'}</td>`).join('')}<td><b>${cnt(s)}</b></td></tr>`).join('')}
    <tr class="jrr-tot"><td>Toplam</td>${AP.map(a=>`<td>${its.filter(x=>jrrApp(x)===a).length}</td>`).join('')}<td>${its.length}</td></tr></tbody></table>`;
  // tested and remaining per project
  const tvk=`<table class="jy-t jy-oz jrr-t"><thead><tr><th>Proje</th><th>Madde</th><th title="Test, UAT, PRELIVE, Done ya da Test'ten dönen">Test ve sonrası</th><th>Kalan</th><th>Oran</th></tr></thead><tbody>
    ${AP.map(a=>{const L=its.filter(x=>jrrApp(x)===a),d=L.filter(jrrDone).length;return `<tr><td><b class="jrr-pc" style="--pc:${jrrPc(a)}">${esc(JRP[a][0])}</b></td><td>${L.length}</td><td>${d}</td><td>${L.length-d||'–'}</td><td><span class="jy-bar jy-g"><i style="width:${pct(d,L.length)}%"></i></span><span class="jrr-pn">%${pct(d,L.length)}</span></td></tr>`}).join('')}
    <tr class="jrr-tot"><td>Toplam</td><td>${its.length}</td><td>${dn}</td><td>${its.length-dn||'–'}</td><td>%${pct(dn,its.length)}</td></tr></tbody></table>`;
  // waiting and Blocker items
  const pr=x=>(typeof JYP!=='undefined'&&JYP[(T[x.key]||{}).p])||[2,'Orta','#fbbf24'];
  const W=its.filter(x=>!jrrDone(x)).map(x=>{const t=T[x.key]||{};return {x,s:t.s||t.c?jrrDd(t.s||t.c,now):null,b:pr(x)[0]===0}}).filter(w=>w.b||w.s>14).sort((a,b)=>b.b-a.b||(b.s||0)-(a.s||0));
  const wt=W.length?`<table class="jy-t jy-oz jrr-t jrr-w"><thead><tr><th>Madde</th><th>Kimde</th><th>Statü</th><th>Öncelik</th><th title="Statünün son değiştiği günden bugüne">Gün</th></tr></thead><tbody>
    ${W.slice(0,30).map(({x,s})=>{const [,l,c]=pr(x);return `<tr><td><a href="#" class="jrr-k" style="--pc:${jrrPc(jrrApp(x))}" onclick="return jrrKey('${esc(x.key)}')">${esc(x.key)}</a><span class="jy-tt">${esc(x.title)}</span></td><td>${esc(x.assignee||'–')}</td><td><span class="jy-pr" style="--pc:${jrKc(x.status)}">${esc(x.status)}</span></td><td><span class="jy-pr" style="--pc:${c}">${l}</span></td><td${s>30?' class="jy-w3"':s>14?' class="jy-w2"':''}>${s==null?'–':s}</td></tr>`}).join('')}</tbody></table>
    ${W.length>30?`<p class="jrr-s">+${W.length-30} madde daha.</p>`:''}`:'<p class="sor-nt">14 günden uzun bekleyen ya da Blocker madde yok.</p>';
  // developers and analysts
  const ppl=f=>{const M={};for(const x of its)for(const n of [].concat(x[f]||[]).filter(Boolean)){if(typeof jtMgr==='function'&&jtMgr(n))continue;const o=M[n]=M[n]||{n:0,d:0};o.n++;if(jrrDone(x))o.d++}
    return Object.entries(M).sort((a,b)=>b[1].n-a[1].n||a[0].localeCompare(b[0],'tr'))};
  const pt=(h,L)=>L.length?`<table class="jy-t jy-oz jrr-t"><thead><tr><th>${h}</th><th>Madde</th><th title="Test, UAT, PRELIVE, Done ya da Test'ten dönen">Test ve sonrası</th><th>Açık</th></tr></thead><tbody>
    ${L.map(([n,o])=>`<tr><td>${esc(n)}${typeof jtTitle==='function'&&jtTitle(n)?`<span class="jy-tt">${esc(jtTitle(n))}</span>`:''}</td><td>${o.n}</td><td>${o.d}</td><td>${o.n-o.d||'–'}</td></tr>`).join('')}</tbody></table>`:`<p class="sor-nt">${h} verisi yok.</p>`;
  const off=jrrOff('k'),S={tak:()=>cal,asm:()=>sxp,prj:()=>tvk,bek:()=>wt,yaz:()=>pt('Yazılımcı',ppl('dev')),ana:()=>pt('Analist',ppl('analyst'))};
  return `${pdf?'':jrrChips('k',JRR_SECS,ctx)}<p class="jrr-s"><b>${its.length}</b> madde${dec?` (${dec} iptal sayılmaz)`:''}; Test ve sonrası <b>${dn}</b> (%${pct(dn,its.length)}), açık <b>${its.length-dn}</b>.</p>
    ${JRR_SECS.filter(([id])=>S[id]&&!off.has(id)).map(([id,t])=>`<section class="jrr-sec"><h4 class="jrr-h">${t}</h4>${S[id]()}</section>`).join('')}${ev&&!off.has('deg')?`<section class="jrr-sec">${jrrEval(ev)}</section>`:''}`}
const JRR_DEG={};     // scope -> {deg, sn} | {degh} | {bek}: Claude's evaluation of this page's session
function jrrAsk(sc,then){if(!SOR_API)return;JRR_DEG[sc]={bek:1};
  sorAsk(`${sc} kapsamını 2-3 cümleyle değerlendir: go-live'a kalan süre, bekleyen ve Blocker maddeler, riskler.`,[],false,undefined,
    o=>{JRR_DEG[sc]=o.hata?{degh:o.hata}:{deg:o.yanit||'',sn:o.sn};then(JRR_DEG[sc])})}
function jrrEval(m){if(m.bek)return '<h4 class="jrr-h">Değerlendirme</h4><p class="sor-nt">Değerlendirme bekleniyor.</p>';return `<h4 class="jrr-h">Değerlendirme</h4>`+(m.deg?`<div class="sor-ct">${esc(m.deg)}</div><div class="sor-src">Claude: Jira verisi${m.sn!=null?', '+Math.round(m.sn)+' sn':''}</div>`
  :m.degh?`<p class="sor-nt err">${esc(m.degh)}</p>`:SOR_API?'<p class="sor-nt">Değerlendirme bekleniyor.</p>':'<p class="sor-nt">Değerlendirme yalnız sunucudaki sayfada yazılır.</p>')}
// Genel Bakış > Kapsam raporu: the same drawing; Claude is asked only on the button (user's decision, 16.11.2026)
function jrrYon(sc){const ev=JRR_DEG[sc];
  return `<div class="jrr-yon">${jrrBody(sc,false,ev||null,'yon')}</div>`}
// its two buttons sit at the right end of Genel Bakış's filter bar (jira_yon.js), not above the report
function jrrYonBt(sc){const ev=JRR_DEG[sc];return `<span class="jrr-bt jrr-yb">${SOR_API&&!jrrOff('k').has('deg')&&!(ev&&(ev.bek||ev.deg))?'<button type="button" class="jy-mo" onclick="jrrYonAsk()">Claude değerlendirsin</button>':''}<button type="button" class="jy-mo" onclick="jrrPdfSc(jrScope(JIRA).scope)">PDF indir</button></span>`}
function jrrYonAsk(){const sc=jrScope(JIRA).scope;if(!sc)return;jrrAsk(sc,()=>{if(!$('#v-jyon').hidden)render()});render()}
// typed in Claude'a sor: the Rapor window opens with that report (no chip; user's decision, 16.11.2026)
SOR_CHIPS.push({re:/^\s*kapsam raporu(nu)?(\s+(çıkar|hazırla|ver|göster|oluştur|aç))?\s*[.!?]*\s*$/i,f:()=>rpOpen('k')});
// PDF indir: the report alone on a light A4 page (the browser's print dialog, as the page's PDF button; xLook / xUnprep, core.js)
function jrrPdfSc(sc,ev,saat){if(!sc)return;ev=ev||(JRR_DEG[sc]&&JRR_DEG[sc].deg?JRR_DEG[sc]:null);const d=new Date();
  jrrPrint(`Atlas · Jira · Kapsam raporu · ${sc} · ${saat||d.toLocaleDateString('tr-TR')+' '+d.toTimeString().slice(0,5)}`,`Kapsam raporu · ${sc}`,jrrBody(sc,true,ev),`Atlas_Kapsam-raporu_${sc.replace(/\s+/g,'-')}_${dayNow()}`)}
// a part taller than an A4 page's printable area (10 mm margins: 190 x 277 mm) is marked .jrr-long: it may break between table rows; the
// others move whole to the next page when they do not fit (style.css, the report PDF rules). Measured off screen at the page's width.
function jrrLong(p){const s=p.style.cssText;p.style.cssText='display:block;position:absolute;left:-99999px;top:0;width:190mm;visibility:hidden';
  const mm=p.getBoundingClientRect().width/190;for(const x of p.querySelectorAll('.jym-sec,.jrr-sec'))x.classList.toggle('jrr-long',x.getBoundingClientRect().height>265*mm);p.style.cssText=s}
// a report alone on a light A4 page (also the management report, jira_yonetim.js; cls: its own print rules, e.g. a page per section)
function jrrPrint(head,title,html,file,cls){let p=$('#sor-pr');if(!p){p=document.createElement('div');p.id='sor-pr';document.body.appendChild(p)}p.className=cls||'';
  p.innerHTML=`<div id="xhead" style="display:block">${esc(head)}</div><h2 class="jrr-t1">${esc(title)}</h2>${html}`;
  xLook(null,false);jrrLong(p);let ps=$('#xpage');if(!ps){ps=document.createElement('style');ps.id='xpage';document.head.appendChild(ps)}ps.textContent='@page{size:A4 portrait;margin:10mm}';
  document.body.classList.add('xprinting','sor-printing');const t=document.title;document.title=file;
  const done=()=>{document.title=t;document.body.classList.remove('sor-printing');p.remove();xUnprep()};
  setTimeout(()=>{try{print()}finally{done()}},60)}
// ---------- Rapor penceresi (16.11.2026, user's decision): the header's Rapor button (between Bildir and Claude'a sor) opens a big window:
// Kapsam raporu / Yönetim raporu and the scope (it opens on the Jira tabs' scope); the part chips, Claude's evaluation (on its button, only
// with the API) and PDF indir are inside; the body scrolls on its own. ✕, Esc or a click outside closes it. The Jira data is loaded first.
const RP={k:'k',sc:''};
const rpWait=()=>typeof DATA_OK!=='undefined'&&!DATA_OK.jr;
function rpClose(){const m=$('#rp');if(m)m.remove();document.removeEventListener('keydown',rpKey,true);$('#trp')?.focus()}
function rpKey(e){if(e.key==='Escape'&&$('#rp')&&!$('#je')){e.preventDefault();e.stopPropagation();rpClose()}}
function rpOpen(k){const s=$('#sor');if(s&&!s.hidden&&typeof sorClose==='function')sorClose();if(k)RP.k=k;RP.sc='';let m=$('#rp');
  if(!m){m=document.createElement('div');m.id='rp';m.onclick=e=>{if(e.target===m)rpClose()};document.body.appendChild(m);document.addEventListener('keydown',rpKey,true)}
  if(!rpWait())return rpPaint();
  m.innerHTML=`<div class="rp-box" role="dialog" aria-modal="true" aria-label="Rapor">${rpHead(false)}<div class="rp-bd"><p class="sor-nt" role="status">Veri yükleniyor.</p></div></div>`;
  dataLoad('jr').then(()=>{if($('#rp'))rpPaint()},e=>{const b=$('#rp .rp-bd');if(b)b.innerHTML=`<p class="sor-nt err">${esc(e.message)}</p>`})}
function rpHead(ok){const S=ok?jrScope(JIRA).scopes:[],ev=ok?(RP.k==='k'?JRR_DEG:JYM_DEG)[RP.sc]:null;
  const ask=ok&&SOR_API&&!jrrOff(RP.k).has('deg')&&!(ev&&(ev.bek||ev.deg));
  return `<div class="rp-hd">${typeof rbBoth==='function'&&rbBoth()?rbSw('rapor'):'<b class="rp-tt">Rapor</b>'}<div class="fm-vw rp-kind" role="group" aria-label="Rapor">${[['k','Kapsam raporu'],['y','Yönetim raporu']].map(([k,l])=>`<button type="button" class="${RP.k===k?'on':''}" aria-pressed="${RP.k===k}" onclick="rpKind('${k}')">${l}</button>`).join('')}</div>
    ${ok?`<label class="rp-sl">Kapsam<select id="rp-sc" onchange="rpScope(this.value)">${S.slice().reverse().map(x=>fo(x,x,RP.sc)).join('')}</select></label>`:''}<span class="rp-sp"></span>
    ${ask?'<button type="button" class="jy-mo" onclick="rpAsk()">Claude değerlendirsin</button>':''}${ok?'<button type="button" class="jy-mo" onclick="rpPdf()">PDF indir</button>':''}<button type="button" class="bd-x" aria-label="Kapat" title="Kapat" onclick="rpClose()">✕</button></div>`}
// keep: the body's scroll stays (a chip, Claude's answer)
function rpPaint(keep){const m=$('#rp');if(!m||rpWait())return;if(!RP.sc)RP.sc=jrScope(JIRA).scope;const b0=m.querySelector('.rp-bd'),y=keep&&b0?b0.scrollTop:0;
  const ev=(RP.k==='k'?JRR_DEG:JYM_DEG)[RP.sc],body=!RP.sc?'<p class="sor-nt">Jira verisi yok.</p>':RP.k==='k'?jrrBody(RP.sc,false,ev||null,'rp'):jymBody(RP.sc,false,ev,'rp');
  m.innerHTML=`<div class="rp-box" role="dialog" aria-modal="true" aria-label="Rapor">${rpHead(true)}<div class="rp-bd">${body}</div></div>`;
  m.querySelector('.rp-bd').scrollTop=y}
function rpKind(k){RP.k=k;if(!rpWait())return rpPaint();const h=$('#rp .rp-hd');if(h)h.outerHTML=rpHead(false)}
function rpScope(v){RP.sc=v;rpPaint()}
function rpAsk(){const sc=RP.sc;(RP.k==='k'?jrrAsk:jymAsk)(sc,()=>rpPaint(true));rpPaint(true)}
function rpPdf(){if(RP.sc)(RP.k==='k'?jrrPdfSc:jymPdfSc)(RP.sc)}
HOOK.rapor=()=>rpOpen();     // Bildir's Rapor | Bildir switch (bildir.js rbGo)
{const b=$('#trp');if(b)b.onclick=()=>$('#rp')?rpClose():$('#bd')?bdClose():rpOpen()}
