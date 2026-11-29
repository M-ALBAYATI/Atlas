// ---------- Testler: three sub-tabs (as Genel Bakış). "Akış" (jira_akis.js, 21.11.2026): the jobs as cards, the running ones live (phases,
// steps, last actions, evidence pictures). "Maddeler": the items of the selected scope assigned to the people who test with Atlas
// (JT_ATLAS_TEST, jira_team.js; user's decision, 15.11.2026), one row per item with only "Testi başlat" and the test's state (jxTc; user's
// choice A, 28.11.2026: the documentation, the PDF and the Jira moves are in Akış and Sonuçlar), the projects as groups that fold.
// "Sonuçlar": every finished and running test and documentation job, one row each. Running jobs come first: they come from the API
// (jira.js JRJOBS: the API's event stream), the tab is drawn again at each change. A copy of the page without the API (local preview) draws no buttons
// a person's name in the role's colour (user's wish, 21.11.2026; the colours of Ekip and Pano): Analist pink, Developer cyan, Tester green.
// From the title (jira_team.js; lower-cased the Turkish way; "Analist Yazılımcı" is a developer, only "İş Analisti" an analyst), else from the role the person holds on most items
let JX_RC=null;
const jrRoleOf=n=>{const t=(typeof jtTitle==='function'?jtTitle(n):'').toLocaleLowerCase('tr');
  if(typeof JT_TEST!=='undefined'&&JT_TEST.includes(n)||/uygulama destek|test/.test(t))return 2;if(/yazılım|developer/.test(t))return 1;if(/iş analisti/.test(t))return 0;
  if(typeof JIRA==='undefined')return -1;if(!JX_RC||JX_RC.n!==JIRA.items.length){const rc={};for(const x of JIRA.items){const ad=(m,r)=>{m=String(m||'').trim();if(m)(rc[m]=rc[m]||[0,0,0])[r]++},tt=String(x.test||'');
      [].concat(x.analyst||[]).forEach(m=>ad(m,0));[].concat(x.dev||[]).forEach(m=>ad(m,1));if(tt&&!/^Henüz/.test(tt))ad(tt.replace(/\s*\(.*$/,''),2)}JX_RC={n:JIRA.items.length,rc}}
  const c=JX_RC.rc[n];return c?c.indexOf(Math.max(...c)):-1};
const jrRoleN=n=>{const r=n?jrRoleOf(String(n).trim()):-1;return r<0?esc(n||''):`<span class="jx-rn" style="color:var(--n${[2,1,3][r]})" title="${['Analist','Developer','Tester'][r]}">${esc(n)}</span>`};
// Maddeler's stages (user's decision, 28.11.2026: only Test at first; the others are opened from the Aşama filter)
const JX_ST=['Unit Test','Test','UAT','PRELIVE','Done'];
const jxF={who:'',me:'',q:'',t:'m',is:'',res:'',app:'',so:'y',mr:'',st:['Test']};let jxLive=null,jxTm=0,jxDdo=false;const jxGo=new Set();     // jxGo: the folded project groups
// the projects' order in Maddeler's groups
const JX_GRP=['cm','mm','ad','en'];
// when the item came to its assignee (jira --times: at, the Jira time of the last assignee change; else the day it came to its stage, else created)
const jxAt=x=>{const t=typeof JIRA_T!=='undefined'&&JIRA_T[x.key];return t&&(t.at||t.s||t.c)||''};
// Maddeler's job cell: Testi başlat and the test's state (s: the API's state, r: the last Atlas test's result); the state's cell is jira.js's
// (.jr-tbs, data-k / data-j) so a press shows its answer there at once; the tab is drawn again as the state changes
function jxTc(x,s,r){const A=[].concat(x.app);if(!JR_API||!JR_TST.includes(x.status)||A.includes('en')&&!A.includes('cm'))return '<small class="jt-src">–</small>';const k=esc(x.key),d=s&&s.durum;
  const st=d==='sirada'?`<span class="jt-b" style="--c:#94a3b8">Sırada</span>${jrBtn(x.key,'test','durdur')}`
    :d==='calisiyor'?`<span class="jt-b jx-on" style="--c:#38bdf8">${JRJ.test.on}</span>${typeof jxMini==='function'?jxMini(s,'test'):''}${jrBtn(x.key,'test','durdur')}`
    :d==='hata'||d==='durduruldu'?`<span class="jt-b" style="--c:${d==='hata'?'#f87171':'#94a3b8'}">${d==='hata'?JRJ.test.fail:JRJ.test.stop}</span>${s.hata?`<small class="jt-why">${esc(s.hata)}</small>`:''}`
    :r?jrTr(r):'';
  return `<div class="jt-tcb"><button type="button" class="lnk jt-go" onclick="jrAsk(this,'${k}','test')" title="Madde test hastası üzerinde tarayıcıyla test edilir">Testi başlat</button><div class="jr-tbs jt-ts" data-k="${k}" data-j="test">${st}</div></div>`}
// the Kişi filter (user's decision, 16.11.2026): with a Jira login it starts with Bana atanan / Yer aldığım / Tümü (as Maddeler: jira_ekle.js jrKim,
// the person's own default; jxF.me), then the people who test with Atlas (jxF.who: one of them). Without a login: Tümü and the people
function jrTestTab(){if(JR_API){jrJobsStart();jxLive=JRJOBS?Object.values(JRJOBS):null}else jxLive=[];const sec=$('#v-jtest'),J=typeof JIRA!=='undefined'?JIRA:{items:[]},{scopes,scope}=jrScope(J),TS=typeof JT_ATLAS_TEST!=='undefined'?JT_ATLAS_TEST:[];
  const run=new Set((jxLive||[]).filter(s=>/^(sirada|calisiyor)$/.test(s.durum)).map(s=>s.key)),kn=x=>+String(x.key).replace(/\D/g,''),S=Object.fromEntries((jxLive||[]).map(s=>[s.key+'|'+s.is,s]));
  // search: item key, title, assignee, the item's people, stage and screens (both sub-tabs)
  const lc=v=>String(v||'').toLocaleLowerCase('tr'),qs=lc(jxF.q).trim().split(/\s+/).filter(Boolean),hay=x=>lc([x.key,x.title,x.assignee,x.analyst,x.test,x.status,...[].concat(x.dev||[]),...(x.screens||[]).map(s=>s[0])].join(' ')),
    hit=x=>!qs.length||(h=>qs.every(q=>h.includes(q)))(hay(x));
  const pc=x=>(JRP[[].concat(x.app)[0]]||['','var(--app)'])[1],inApp=(x,a)=>[].concat(x&&x.app).includes(a);
  // the project filter (as Pano's): the projects that have items here, with their counts
  const appSel=xs=>{const n=a=>xs.filter(x=>inApp(x,a)).length;return `<select id="jtapp" aria-label="Proje">${fo('','Proje: Tümü',jxF.app)}${Object.entries(JRP).filter(([k])=>n(k)||k===jxF.app).map(([k,[l]])=>fo(k,`${l} (${n(k)})`,jxF.app)).join('')}</select>`};
  // the item's screens by their names in the interface (as in the item's test card), at most three
  const scr=x=>{const n=[...new Set((x.screens||[]).filter(s=>s[4]).map(s=>s[0]))];return n.length?n.slice(0,3).map(s=>`<span class="jt-sc">${esc(s)}</span>`).join('')+(n.length>3?`<small class="jt-src">+${n.length-3}</small>`:''):'<small class="jt-src">–</small>'};
  const tabs=`<span class="fm-vw jy-tabs" role="tablist" aria-label="Bölüm">${[['m','Maddeler'],['a','Akış'],['s','Sonuçlar']].map(([k,l])=>`<button type="button" role="tab" data-jxt="${k}"${jxF.t===k?' class="on" aria-selected="true"':''}>${l}</button>`).join('')}</span>`;
  // Sıra (user's decision, 21.11.2026: on the table's head, not in the bar): newest first (default) or oldest first, by a click on the dated
  // column's head (Maddeler: Madde, Sonuçlar: Saat); running jobs stay on top, an item without a job last
  // the stage first (user's decision, 22.11.2026): Test, UAT, PRELIVE, then Unit Test (its jobs start from Test), Done last; inside a stage
  // running jobs on top, then the date (Maddeler: when the item came to its assignee, jxAt; 28.11.2026)
  const JX_STG=['Test','UAT','PRELIVE','Unit Test','Done'],jxStg=x=>{const i=JX_STG.indexOf(x.status);return i<0?JX_STG.length:i};
  const so=l=>`<th class="jt-so" onclick="jxF.so=jxF.so==='e'?'y':'e';render()" aria-sort="${jxF.so==='e'?'ascending':'descending'}" title="${jxF.so==='e'?'Eski → yeni':'Yeni → eski'}">${l} <span aria-hidden="true">${jxF.so==='e'?'↑':'↓'}</span></th>`,cmpT=(a,b)=>!a!==!b?!a-!b:jxF.so==='e'?a.localeCompare(b):b.localeCompare(a);
  // the result picker of both sub-tabs: options in the result's colour (data-c), with counts when given; none: "Yapılmadı" (Maddeler)
  const optC=(v,l,cur,c)=>`<option value="${esc(v)}"${c?` data-c="${c}"`:''}${v===cur?' selected':''}>${esc(l)}</option>`,
    resSel=(id,cur,n,none)=>`<select id="${id}" aria-label="Sonuç">${fo('','Sonuç: Tümü',cur)}${Object.entries(JRTR).map(([k,[l,c]])=>optC(k,n?`${l} · ${n[k]||0}`:l,cur,c)).join('')}${none?optC('yok',`Yapılmadı · ${n.yok||0}`,cur,''):''}</select>`;
  const q=`<input type="text" id="jtq" placeholder="Madde, başlık, kişi ya da ekran ara…" value="${esc(jxF.q)}">`;
  if(jxF.t!=='m'){sec.innerHTML=jxResults(J,{S,hit,pc,tabs,q,inApp,appSel,so,cmpT,resSel});if(jxF.t==='a')jxAkisOn(sec)}
  else{// Maddeler: the items from Unit Test on (user's decision, 19.11.2026); a Unit Test item is listed, its test and documentation start from Test (JR_TST)
    const all=J.items.filter(x=>x.publish===scope&&(x.status==='Unit Test'||JR_TST.includes(x.status))),alls=all.filter(x=>jxF.st.includes(x.status)),wa={},wn={};
    for(const x of all)wa[x.assignee]=1;for(const x of alls)wn[x.assignee]=(wn[x.assignee]||0)+1;
    if(jxF.who&&!wa[jxF.who])jxF.who='';
    const kim=typeof jrKimOk==='function',mine=x=>jxF.who?x.assignee===jxF.who:!kim||jrKimOk(x,jxF.me),km=m=>kim?alls.filter(x=>jrKimOk(x,m)).length:0;
    // the last Atlas test's result: the API's newer state first, else the item's runs
    const res=x=>{const s=S[x.key+'|test'];if(s&&s.durum==='bitti'&&s.sonuc)return s.sonuc;const r=(x.runs||[]).filter(r=>/^atlas$/i.test(r.source||'')).sort((a,b)=>String(a.date).localeCompare(String(b.date))).at(-1);return r&&r.result};
    // Aşama and Sonuç (the last Atlas test, "yok": none yet) filters; their counts are of the items the other filters leave
    const base=all.filter(x=>mine(x)&&(!jxF.app||inApp(x,jxF.app))&&hit(x)),bs=base.filter(x=>jxF.st.includes(x.status)),nS={},nR={};
    for(const x of base)nS[x.status]=(nS[x.status]||0)+1;for(const x of bs){const r=res(x)||'yok';nR[r]=(nR[r]||0)+1}
    // the item last given to its assignee first (user's wish, 28.11.2026); the stage before it, running jobs on top of their stage
    const L=bs.filter(x=>!jxF.mr||(res(x)||'yok')===jxF.mr).map(x=>[x,jxAt(x)]).sort(([a,ta],[b,tb])=>jxStg(a)-jxStg(b)||run.has(b.key)-run.has(a.key)||cmpT(ta,tb)||kn(b)-kn(a)).map(([x])=>x);
    const st2=jxF.st.length>1,nc=st2?5:4,ap=x=>JRP[[].concat(x.app)[0]]?[].concat(x.app)[0]:'';
    const row=x=>`<tr style="--hv:${pc(x)}"><td>${jrKey(x.key,` class="jr-k" style="--kc:${pc(x)}" title="Maddeler sekmesinde açılır"`)}<span class="jt-tt">${esc(x.title)}</span></td><td class="jt-ce">${scr(x)}</td>
      ${st2?`<td><span class="jt-b" style="--c:${jrKc(x.status)}">${esc(x.status)}</span></td>`:''}<td class="jt-as">${jrRoleN(x.assignee)}</td><td class="jt-tc">${jxTc(x,S[x.key+'|test'],res(x))}</td></tr>`;
    // Proje: Tümü groups the rows by the item's main project (user's wish, 28.11.2026); a group's heading folds it
    const grp=(a,l)=>{const [n,c]=JRP[a]||['Diğer','var(--app)'],off=jxGo.has(a);
      return `<tr class="jt-gr" style="--hv:${c};--kc:${c}"><td colspan="${nc}"><button type="button" class="jt-gb" data-jxg="${a}" aria-expanded="${!off}">${esc(n)} <span>${l.length}</span></button></td></tr>${off?'':l.map(row).join('')}`};
    const rows=jxF.app?L.map(row).join(''):[...JX_GRP,...Object.keys(JRP).filter(a=>!JX_GRP.includes(a)),''].map(a=>[a,L.filter(x=>ap(x)===a)]).filter(([,l])=>l.length).map(([a,l])=>grp(a,l)).join('');
    const stSel=`<details class="jr-dd jt-dd"${jxDdo?' open':''}><summary>Aşama: <b>${jxF.st.length===JX_ST.length?'Tümü':jxF.st.length===1?esc(jxF.st[0]):`${jxF.st.length} / ${JX_ST.length}`}</b></summary><div class="jr-ddp"><label class="sch-ck" style="--c:#a78bfa"><input type="checkbox" data-jxsall${jxF.st.length===JX_ST.length?' checked':''}><i></i>Tümü</label><span class="jr-pf jr-sf">${JX_ST.map(s=>`<label class="sch-ck" style="--c:${jrKc(s)}"><input type="checkbox" data-jxs="${s}"${jxF.st.includes(s)?' checked':''}><i></i>${s} <span class="n">${nS[s]||0}</span></label>`).join('')}</span></div></details>`;
    sec.innerHTML=`<div class="bar">${tabs}${q}<select id="jtscope" aria-label="Kapsam">${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select>
      <select id="jtwho" aria-label="Kişi">${(()=>{const L=kim&&jeLogin(),cur=jxF.who||(L?'@'+jrKim(jxF.me):'');
        return (L?JR_KIM.map(([v,l])=>fo(v==='tum'?'@tum':'@'+v,`${v==='tum'?'Kişi: Tümü':l} · ${km(v)}`,cur)).join(''):fo('','Kişi: Tümü',cur))+TS.filter(w=>wa[w]).map(w=>fo(w,`${w} · ${wn[w]||0}`,cur)).join('')})()}</select>${stSel}${appSel(alls.filter(mine))}${resSel('jtmres',jxF.mr,nR,1)}
      ${typeof tpSw==='function'?tpSw():''}<span class="jt-cnt"><b>${L.filter(x=>run.has(x.key)).length}</b> çalışıyor · <b>${L.length}</b> madde</span>${jrInfo('test')}</div>
      ${L.length?`<table class="jy-t jy-i jt-t0"><thead><tr>${so('Madde').replace('class="jt-so"','class="jt-so jt-cm"')}<th class="jt-ce">Ekran</th>${st2?'<th class="jt-ca">Aşama</th>':''}<th class="jt-cp">Atanan</th><th>Test</th></tr></thead><tbody>${rows}</tbody></table>`
        :`<p class="note">${all.length?'Seçime uyan madde yok.':'Bu kapsamda madde yok.'}</p>`}`;
    $('#jtscope').onchange=e=>{jtF.scope=e.target.value;render()};$('#jtwho').onchange=e=>{const v=e.target.value;if(v[0]==='@'){jxF.who='';jxF.me=v.slice(1);if(typeof jeSet==='function')jeSet(JE_KIM,jxF.me)}else jxF.who=v;render()};
    const dd=sec.querySelector('.jt-dd');if(dd)dd.ontoggle=()=>{jxDdo=dd.open};
    if(sec.querySelector('[data-jxsall]'))sec.querySelector('[data-jxsall]').onchange=e=>{jxF.st=e.target.checked?JX_ST.slice():[];render()};
    sec.querySelectorAll('[data-jxs]').forEach(c=>c.onchange=()=>{const k=c.dataset.jxs;jxF.st=JX_ST.filter(s=>s===k?c.checked:jxF.st.includes(s));render()});
    sec.querySelectorAll('[data-jxg]').forEach(b=>b.onclick=()=>{const a=b.dataset.jxg;if(jxGo.has(a))jxGo.delete(a);else jxGo.add(a);jxDraw()})}
  sec.querySelectorAll('[data-jxt]').forEach(b=>b.onclick=()=>{jxF.t=b.dataset.jxt;render()});     // render, not jrTestTab: the shared bar layout (barFmt)
  if($('#jtapp'))$('#jtapp').onchange=e=>{jxF.app=e.target.value;render()};if($('#jtis'))$('#jtis').onchange=e=>{jxF.is=e.target.value;render()};if($('#jtres'))$('#jtres').onchange=e=>{jxF.res=e.target.value;render()};if($('#jtmres'))$('#jtmres').onchange=e=>{jxF.mr=e.target.value;render()};
  typed('jtq',v=>{jxF.q=v});
  sec.querySelectorAll('[data-jk]').forEach(a=>a.onclick=e=>{e.preventDefault();jrF.q=a.dataset.jk;jrF.ks=null;go('jira')});
  if(jxLive===null)jxGet()}
// Sonuçlar: the finished jobs come from the page's data (jira_tests.js: every run with its PDF and the item's documentation), the running and
// the newly finished ones from the API (test-liste); running first, then newest first
function jxResults(J,{S,hit,pc,tabs,q,inApp,appSel,so,cmpT,resSel}){const by=Object.fromEntries(J.items.map(x=>[x.key,x])),pdfOf=s=>String(s||'').split('/').pop(),rows=[];
  for(const x of J.items){for(const r of x.runs||[])rows.push({key:x.key,is:'test',durum:'bitti',t:r.date,sonuc:r.result,pdf:r.pdf||'',rid:r.id||'',src:r.source||r.by||'',who:/^atlas$/i.test(r.source||'')&&!/^atlas$/i.test(r.by||'')?r.by:'',dk:r.min,rec:r});
    if(x.doc)rows.push({key:x.key,is:'dok',durum:'bitti',t:x.doc.date,pdf:x.doc.pdf||'',who:x.doc.by&&!/^atlas$/i.test(x.doc.by)?x.doc.by:'',dk:x.doc.min,doc:x.doc})}
  // a finished job the page's data already has is not listed twice: a test by its record (a test's PDF comes later, when asked for), else by its PDF
  const have=new Set(rows.map(r=>r.pdf).filter(Boolean)),haveId=new Set(rows.filter(r=>r.rid).map(r=>r.key+'|'+r.rid));
  for(const s of jxLive||[]){const f=pdfOf(s.pdf),tid=s.is==='test'&&s.durum==='bitti'&&s.id||'';
    if(s.durum==='bitti'&&(tid?haveId.has(s.key+'|'+tid)||!!f&&have.has(f):!f||have.has(f)))continue;if(!/^(calisiyor|bitti|hata|durduruldu)$/.test(s.durum))continue;
    rows.push({key:s.key,is:s.is,durum:s.durum,rid:tid,t:s.durum==='calisiyor'?s.basla||s.istek:s.bitis,sonuc:s.sonuc||'',pdf:f,hata:s.hata||'',who:s.baslatan||'',s0:s,dk:s.durum==='calisiyor'?jrMin(s.basla||s.istek):s.dk!=null?s.dk:jrMin(s.basla,s.bitis)})}
  // a row's id (its card in Akış stays open by it): the test's record, else the job's PDF (both the same in the API's state and in the page's data), else its time
  for(const r of rows)r.id=r.key+'|'+r.is+'|'+(r.rid||r.pdf||r.t||'');
  // the PDF cell: the job's PDF; a finished Atlas test without one has "PDF al" (jira.js jrPdfB)
  const pdfC=r=>jrPdf(r.pdf,r.is)||(r.is==='test'&&r.durum==='bitti'&&(!r.src||/^atlas$/i.test(r.src))?jrPdfB(r.key,r.rid,S[r.key+'|test']):'');
  const pass=(r,noRes)=>(!jxF.is||r.is===jxF.is)&&(noRes||!jxF.res||r.is==='test'&&r.sonuc===jxF.res)&&(!jxF.app||inApp(by[r.key],jxF.app))&&(by[r.key]?hit(by[r.key]):!jxF.q);
  const L=rows.filter(r=>pass(r))
    .sort((a,b)=>(b.durum==='calisiyor')-(a.durum==='calisiyor')||cmpT(String(a.t||''),String(b.t||'')));
  const on=L.filter(r=>r.durum==='calisiyor').length,pk=k=>by[k]?pc(by[k]):'var(--app)';
  // a passed (or partly passed) test's newest row asks for the documentation as the card does; off while the item's documentation runs
  const dokAt=new Map();for(const r of L)if(r.is==='test'&&/^(GECTI|KISMI)$/.test(r.sonuc)&&!dokAt.has(r.key))dokAt.set(r.key,r);
  const busy=k=>/^(sirada|calisiyor)$/.test((S[k+'|dok']||{}).durum||'');
  const dokB=(r,x)=>JR_API&&x&&dokAt.get(r.key)===r&&JR_TST.includes(x.status)?` <button type="button" class="lnk jr-act jx-dokb" onclick="jrAsk(this,'${esc(r.key)}','dok','iste')"${busy(r.key)?' disabled title="Dokümantasyon hazırlanıyor"':' title="Yapılan iş görselleriyle belgelenir"'}>Dokümantasyon</button>`:'';
  // the item's newest ended job of each kind (its kept progress, the Jira moves and "Tekrar test et" belong to it), whatever the sort and the filters
  const newest=new Map();for(const r of rows)if(r.durum!=='calisiyor'){const k=r.key+'|'+r.is,o=newest.get(k);if(!o||String(r.t||'')>String(o.t||''))newest.set(k,r)}
  // "Tekrar test et" (user's wish, 28.11.2026): the item's newest ended test, whatever its result, starts a new test; not while one runs
  const again=(r,x)=>{const A=x?[].concat(x.app):[];return JR_API&&x&&r.is==='test'&&newest.get(r.key+'|test')===r&&JR_TST.includes(x.status)&&!(A.includes('en')&&!A.includes('cm'))&&!/^(sirada|calisiyor)$/.test((S[r.key+'|test']||{}).durum||'')
    ?`<button type="button" class="lnk jr-act jx-dokb jx-tek" onclick="jrAsk(this,'${esc(r.key)}','test')" title="Madde yeniden test edilir">Tekrar test et</button>`:''};
  // the state is a badge in its colour: running blue, done green, failed red (the reason under it), stopped grey; a test is asked again from its newest row
  const st=r=>r.durum==='calisiyor'?`<span class="jt-b" style="--c:#38bdf8">${JRJ[r.is].on}</span> ${r.s0?jxMini(r.s0,r.is):''} ${jrBtn(r.key,r.is,'durdur')}`
    :r.durum==='hata'||r.durum==='durduruldu'?`<span class="jt-b" style="--c:${r.durum==='hata'?'#f87171':'#94a3b8'}">${r.durum==='hata'?JRJ[r.is]?.fail||'Hata':'Durduruldu'}</span> ${r.is==='dok'?jrBtn(r.key,r.is,'iste'):''}${r.hata?`<small class="jt-why">${esc(r.hata)}</small>`:''}`
    :'<span class="jt-b" style="--c:#4ade80">Bitti</span>';
  const row=r=>{const x=by[r.key];return `<tr style="--hv:${pk(r.key)}"${r.durum==='calisiyor'?` data-jx="${esc(r.key+'|'+r.is)}"`:''}><td>${jrKey(r.key,` class="jr-k" style="--kc:${pk(r.key)}" title="Maddeler sekmesinde açılır"`)}${x?`<span class="jt-tt">${esc(x.title)}</span>`:''}</td>
    <td class="jt-is">${r.is==='dok'?'Dokümantasyon':'Test'}</td><td class="jt-who">${r.who?esc(r.who):r.is==='test'&&r.src&&!/^atlas$/i.test(r.src)?'<small class="jt-src">Merkez</small>':'<small class="jt-src">–</small>'}</td><td class="jt-st">${st(r)}</td>
    <td>${r.is==='test'&&r.sonuc?jrTr(r.sonuc)+jrEks(r.rec):'<small class="jt-src">–</small>'}</td><td class="jt-t">${esc(jrDt(r.t))}</td>
    <td>${r.durum==='calisiyor'&&r.s0?jrClk(r.s0):jrDk(r.dk)?`<span class="jt-dk">${jrDk(r.dk)}</span>`:'<small class="jt-src">–</small>'}</td><td class="jt-ac">${pdfC(r)}${r.is==='dok'&&x&&x.doc&&x.doc.pdf===r.pdf?jrOld(x):''}${dokB(r,x)}${again(r,x)}${r.is==='test'&&x&&newest.get(r.key+'|test')===r&&typeof jrMv==='function'?jrMv(x):''}</td></tr>`};
  return `<div class="bar">${tabs}${q}<select id="jtis" aria-label="İş">${fo('','İş: Tümü',jxF.is)}${fo('test','Test',jxF.is)}${fo('dok','Dokümantasyon',jxF.is)}</select>
    ${resSel('jtres',jxF.res,rows.filter(r=>r.is==='test'&&r.sonuc).reduce((o,r)=>(o[r.sonuc]=(o[r.sonuc]||0)+1,o),{}))}${appSel([...new Set(rows.map(r=>r.key))].map(k=>by[k]).filter(Boolean))}
    <span class="jt-cnt"><b>${on}</b> çalışıyor · <b>${L.length}</b> iş</span>${jrInfo('test')}</div>
    ${jxF.t==='a'?jxAkis(L,rows,{by,pk,pass,dokB,newest,pdfC,again}):L.length?`<table class="jy-t jy-i jt-t1"><thead><tr><th>Madde</th><th>İş</th><th>Başlatan</th><th>Durum</th><th>Sonuç</th>${so('Saat')}<th>Süre</th><th>PDF ve işlemler</th></tr></thead><tbody>${L.map(row).join('')}</tbody></table>`
      :`<p class="note">${rows.length?'Seçime uyan iş yok.':'Test ve dokümantasyon verisi yok.'}</p>`}`}
// the API's list (which items have a running job: they come first); drawn again only while the tab is open
function jxGet(){if(!JR_API){jxLive=[];return}jrJobsStart();if(JRJOBS&&!$('#v-jtest').hidden)jxDraw()}
// the store changed (jira.js jrJobsOn): the open tab is drawn again; not while its search box is being typed in (then on leaving it)
function jxDraw(){const q=document.activeElement;if(q&&q.id==='jtq'){q.onblur=()=>{q.onblur=null;jxDraw()};return}jrTestTab();barFmt()}     // the shared bar layout too (render does it; a redraw without it leaves the bar large)
jrJobsOn.add(()=>{if(!$('#v-jtest').hidden)jxDraw()});
JR_INFO.test=()=>jrCard('Testler',[
  ['Maddeler','<div>Seçili kapsamda Atlas ile test eden kişilere atanmış maddeler. Satırda Testi başlat ve testin durumu durur: çalışıyorsa aşaması, bittiyse son Atlas testinin sonucu. Proje süzgeci Tümü iken maddeler projeye göre gruplanır; grup başlığına tıklanınca grup kapanır ya da açılır.</div>'],
  ['Aşama','<div>Varsayılan olarak yalnız Test aşamasındaki maddeler görünür; Unit Test, UAT, PRELIVE ve Done Aşama süzgecinden açılır. Birden çok aşama seçilince Aşama sütunu çıkar.</div>'],
  ['Akış','<div>Çalışan işin aşaması, adımları, son işlemleri ve kanıt görselleri; sayfa yenilenmeden ilerler. Kanıt görseli, adımın sonucu yazıldığında görünür. Biten iş başlığından açılır: kısa sonuç, bulunan hatalar, adımlar ve görseller. Adıma tıklanınca ayrıntısı açılır.</div>'],
  ['PDF','<div>Test PDF\'i test bitince hazırlanmaz; PDF al ile istenir ve hazır olunca aynı yerde açılır. Dokümantasyonun PDF\'i iş bitince hazırdır.</div>'],
  ['Sonuçlar','<div>Biten ve çalışan test ve dokümantasyon işleri, her iş bir satır; çalışanlar üstte, diğerleri en yeniden eskiye.</div>'],
  ['Arama','<div>Madde anahtarında, başlıkta, kişilerde, aşamada ve ekran adlarında yapılır.</div>'],
  ['Sıra','<div>Maddeler aşamaya göre sıralanır: Test, UAT, PRELIVE, Unit Test, en sonda Done. Aynı aşamada çalışan işler üsttedir, sonra şu an atanan kişiye en son atanan madde; Maddeler\'de Madde, Sonuçlar\'da Saat başlığına tıklanınca sıra döner. Atanma zamanı Jira geçmişinden okunur; okunamazsa maddenin aşamasına geldiği gün kullanılır.</div>'],
  ['Unit Test','<div>Unit Test maddesinde test ve dokümantasyon başlatılmaz.</div>'],
  ['Kişi','<div>Jira\'ya ekle penceresindeki Jira girişinin e-postası bir kişiyle eşleşirse sekme o kişinin maddeleriyle açılır.</div>'],
  ['Sütunlar',jrIr('Süre','işin kaç dakika sürdüğü; çalışan işte geçen süre')+jrIr('PDF ve işlemler','işin PDF\'i, Dokümantasyon, Tekrar test et, UAT\'a gönder ve Yazılımcıya geri gönder')],
  ['Başlatma','<div>Testi başlat, madde Unit Test aşamasını geçince çalışır. İş istenince hemen başlar. Ekran canlıdır: işin durumu değişince sayfa yenilenmeden güncellenir. Çalışan iş Durdur ile durdurulur. Akış ve Sonuçlar\'da maddenin son testinde Tekrar test et vardır: sonucu ne olursa olsun test yeniden başlatılır. Hata alan ya da durdurulan dokümantasyon Yeniden dene ile yeniden başlatılır. Geçen ya da kısmen geçen testten dokümantasyon istenir.</div>']]);
GRP.jtest='jr';VIEWS.jtest=jrTestTab;SHORT['#testler']='jtest';
HOOK.state.jtest=()=>({sc:jtF.scope,w:jxF.who,km:jxF.me,q:jxF.q,tt:jxF.t==='m'?'':jxF.t,is:jxF.is,rs:jxF.res,ap:jxF.app,so:jxF.so==='y'?'':jxF.so,mr:jxF.mr,as:jxF.st.join(',')==='Test'?'':jxF.st.join(',')||'-'});
HOOK.load.jtest=g=>{jtF.scope=g('sc');jxF.who=g('w')||'';jxF.me=g('km')||'';jxF.so=g('so')==='e'?'e':'y';jxF.q=g('q')||'';jxF.t=/^[as]$/.test(g('tt')||'')?g('tt'):'m';jxF.is=/^(test|dok)$/.test(g('is'))?g('is'):'';jxF.res=JRTR[g('rs')]?g('rs'):'';jxF.app=JRP[g('ap')]?g('ap'):'';jxF.mr=JRTR[g('mr')]||g('mr')==='yok'?g('mr'):'';const as=g('as')||'';jxF.st=as==='-'?[]:as?JX_ST.filter(s=>as.split(',').includes(s)):['Test']};
