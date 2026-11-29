// ---------- Genel Bakış (was Yönetim; the İş Birimi tab is merged into its İş birimleri part): a director's view of the scope. Business units (demand, open / done, how long open items wait, difficulty) and priority alignment
// (done share, days from created to Test, priority inversions: a lower-priority item created later reached Test before a higher-priority one).
// Dates and priority come from jira_times.js (core/tools/jira.py --times); done = Test, UAT, PRELIVE, Done, or back from Test (wt).
const JYP={'Blocker':[0,'Blocker','#f87171'],'Highest':[0,'Blocker','#f87171'],'High':[1,'Yüksek','#fb923c'],'Medium':[2,'Orta','#fbbf24'],'Medium (migrated)':[2,'Orta','#fbbf24'],'Low':[3,'Düşük','#4ade80'],'Lowest':[3,'Düşük','#4ade80']};
// item type: JIRA_TUR (jira_types.js, classified from the item text) or Jira's Bug issue type; '' = not classified yet
const JYT={Y:['Yeni geliştirme','#22d3ee','Daha önce olmayan ekran, rapor, modül ya da entegrasyon'],D:['Değişiklik','#a78bfa','Var olan ekran ya da işlevde değişiklik, iyileştirme'],H:['Hata','#f87171','Jira türü Bug ya da metni hata bildiren madde'],Z:['Yasal','#fbbf24','E-Nabız, SGK / Medula, ÜTS / İTS, Bakanlık, mevzuat kaynaklı iş'],'':['Sınıflanmadı','#94a3b8','Türü henüz sınıflanmadı']};
const jyTur=k=>{const z=typeof JIRA_TUR!=='undefined'&&JIRA_TUR[k];if(z)return z[0];return typeof JIRA_T!=='undefined'&&(JIRA_T[k]||{}).it==='Bug'?'H':''};
// the small type badge on an item card (jira.js calls it)
window.jyTb=k=>{const t=jyTur(k);if(!t)return '';const z=typeof JIRA_TUR!=='undefined'&&JIRA_TUR[k];return `<span class="jy-tb" style="--pc:${JYT[t][1]}" title="${esc(JYT[t][0]+(z&&z[1]?': '+z[1]:t==='H'?': Jira türü Bug':''))}">${JYT[t][0]}</span>`};
const jyOpen={bu:'',t:'rap'};     // Kapsam raporu first (user's decision, 16.11.2026)
let jyLast=null;
// a publish day whose commits name no item: the commits' own titles in the Madde cell (user's decision, 13.11.2026). The title is the commit
// message up to its first ": " / "; " / sentence end, without a "fix:" kind of prefix; the whole message is in the hint. Three at most, the rest counted
const jyCh=s=>{const t=String(s).replace(/^(fix|feat|chore|refactor|docs|style|test|perf|hotfix)(\([^)]*\))?\s*:\s*/i,''),m=t.match(/^(.{12,}?)(: |; |\. )/);return (m?m[1]:t).trim()};
// the hours of a publish day under its date (user's decision, 13.11.2026): when its releases were deployed, on a view day when its commits
// were made; the first and the last when they differ. Turkish time. An hour before 06:00 is the night after the day (06:00 rule): it is written
// under that same date as it is, with no "ertesi gün" (user's decision, 13.11.2026); only the hint says it was a night deployment
const jyHm=o=>{const k=t=>(t<'06:00'?'1':'0')+t,ng=t=>t<'06:00',rel=o.t&&o.t.length,T=(rel?o.t:o.ct||[]).slice().sort((a,b)=>k(a).localeCompare(k(b)));if(!T.length)return '';
  const a=T[0],b=T[T.length-1];return `<span class="jy-hm" title="${rel?'Release saati':'Commit saati'}${a!==b?' (ilk ve son)':''}${ng(b)?'; gece 06:00 öncesi bu güne sayılır':''}">${a}${a!==b?' – '+b:''}</span>`};
const jyCm=M=>M.slice(0,3).map(s=>`<span class="jy-cm" title="${esc(s)}">${esc(jyCh(s))}</span>`).join('')+(M.length>3?`<i class="jy-kd" title="${esc(M.slice(3).map(jyCh).join('\n'))}">+${M.length-3} commit</i>`:'');
{const h=location.hash;if(/^#(direktorluk|is-birimi)$/.test(h)||/^#v=jbu\b/.test(h))history.replaceState(null,'',/^#v=jbu\b/.test(h)?h.replace(/^#v=jbu/,'#v=jyon')+'&yt=bu':'#v=jyon&yt=bu')}
addEventListener('hashchange',e=>{const h=new URL(e.newURL).hash;if(/^#(direktorluk|is-birimi)$|^#v=jbu\b/.test(h)){history.replaceState(null,'',/^#v=jbu\b/.test(h)?h.replace(/^#v=jbu/,'#v=jyon')+'&yt=bu':'#v=jyon&yt=bu');const nh=location.hash;setTimeout(()=>{history.replaceState(null,'',nh);stateLoad(nh);go('jyon');scrollTo(0,0)},0)}},true);     // core's own hashchange may run first: open Genel Bakış after it     // figures of the last render, for the ⓘ cards
const jyWho=u=>jpWho(u);     // jira_pub.js
// a scope's publish days (Genel Bakış > Publish and the management report, jira_yonetim.js): [[day, {a: projects, rel: projects with a
// release, v: views, k: item keys, m: commit titles, s: screens, ks, t, ct, p: people}]], newest first; ym: the scope's month
function jyPubDays(scope){const J=typeof JIRA!=='undefined'?JIRA:{items:[]};
  // publish days of the scope's month: a DevOps release of any project (PUB, Publish tab) or a CM master_2.0 day (JIRA_PD: views and item keys
  // from the commits, the Publish tab's view days); several records on one day are one publish day
  const [sm,sy]=String(scope||'').split(' '),ym=sy&&JRAY.indexOf(sm)>=0?`${sy}-${String(JRAY.indexOf(sm)+1).padStart(2,'0')}`:'',PDD=typeof JIRA_PD!=='undefined'?JIRA_PD:{},PD={},IK=Object.fromEntries((J.items||[]).map(x=>[x.key,x]));
  // a scope's publish days: from the Saturday after the previous go-live to the Friday after its own (go-live is a Wednesday; Thursday and Friday
  // are the clean-up of that scope, the days after belong to the next one); a scope missing from PUBS falls back to its month
  const f2=x=>{const t=new Date(x+'T12:00');t.setDate(t.getDate()+2);return t.toISOString().slice(0,10)},SI=typeof PUBS!=='undefined'?PUBS.findIndex(x=>x.sc===scope):-1,
    inSc=d=>SI<0?d.startsWith(ym):d>(SI?f2(PUBS[SI-1].live):'')&&d<=f2(PUBS[SI].live);
  if(ym){for(const p of (typeof PUB!=='undefined'?PUB:[]))for(const r of p.r)if(inSc(r[1])){const e=PD[r[1]]=PD[r[1]]||{a:new Set(),rel:new Set(),v:[],k:[],m:[],t:[],p:new Set()};e.a.add(p.app);e.rel.add(p.app);if(r[4])e.t.push(r[4]);if(r[2]){const w=(typeof PUBN!=='undefined'&&PUBN[r[2]])||r[2];e.p.add(typeof jpWhoN==='function'?jpWhoN(w):w)}}
    for(const [d,o] of Object.entries(PDD))if(inSc(d)){const e=PD[d]=PD[d]||{a:new Set(),rel:new Set(),v:[],k:[],m:[],t:[],p:new Set()};e.v=o.v;e.k=o.k;e.m=(o.m||[]).slice();e.ct=o.t||null;if(o.v.length||o.k.length)e.a.add('cm');
      const pv=typeof PUBV!=='undefined'&&PUBV.find(x=>x[0]===d);if(pv)for(const n of pv[1].split(/,\s*/))if(n)e.p.add(n);if(!pv)for(const u of o.u||[])e.p.add(jyWho(u))}
    for(const o of Object.values(PD)){o.s=[...new Set(o.v.flatMap(v=>typeof jpScrs==='function'?jpScrs(v):[v]))].sort((a,b)=>a.localeCompare(b,'tr'));o.cs=o.s.slice();o.ks=[]}
    // MM, E-Nabız, CM Admin releases: the items and screens of the commits since that project's previous release (jpOutA, jira_pub.js)
    if(typeof jpOutA==='function')for(const [d,o] of Object.entries(PD))for(const a of o.a)if(a!=='cm'){const O=jpOutA(a,d);if(!O)continue;     // a planned release: what is in the repo so far
      o.ks.push(...O.KS.map(([k,v])=>[k,v,a]));for(const s of O.M||[])if(!o.m.includes(s))o.m.push(s);o.k=[...new Set([...o.k,...O.K])];o.s=[...new Set([...o.s,...O.V])].sort((x,y)=>x.localeCompare(y,'tr'))}
    // no screen file changed (a backend / service release): the Jira module of its items names the area
    for(const o of Object.values(PD))if(!o.s.length&&o.k.length){o.s=[...new Set(o.k.map(k=>((IK[k]||{}).module||'').split(' / ').pop()).filter(Boolean))];o.sm=o.s.length>0}}     // screen titles of the day's views
  return {PDL:Object.entries(PD).filter(([,o])=>o.a.size||o.v.length).sort((a,b)=>b[0].localeCompare(a[0])),ym}}
function jrYon(){const sec=$('#v-jyon'),J=typeof JIRA!=='undefined'?JIRA:{items:[]},T=typeof JIRA_T!=='undefined'?JIRA_T:{},{scopes,scope}=jrScope(J);
  const its=J.items.filter(x=>(jtF.all||!scope||x.publish===scope)&&x.status!=='Declined'),now=dayNow();
  const dd=(a,b)=>Math.max(0,Math.round((new Date(b)-new Date(a))/864e5)),avg=L=>L.length?L.reduce((s,v)=>s+v,0)/L.length:null,f1=v=>v==null?'–':jtN(v.toFixed(v<10?1:0));
  const done=x=>/^(TEST|UAT|PRELIVE|DONE)$/i.test(x.status)||!!x.wt,pr=x=>JYP[(T[x.key]||{}).p]||[2,'Orta','#fbbf24'];
  const key=(x,a)=>jrKey(x.key,` style="--pc:${(JRP[[].concat(x.app)[0]]||['','var(--n1)'])[1]}"${jtCls(x.key)} title="${esc(jtTip(x.key))}"`,`${esc(x.key)}${a?` <i class="jy-kd">${a}</i>`:''}`);
  // business units
  // business units (moved here from the former İş Birimi tab: project split, time logged, Done, Declined)
  const nb=()=>({n:0,dn:0,st:0,dc:0,min:0,apps:{},w:[],ws:[],z:0,items:[],dec:[]}),BU={};
  for(const x of its){const b=x.bu||'Belirtilmemiş',o=BU[b]=BU[b]||nb(),t=T[x.key]||{},a=[].concat(x.app)[0];o.n++;o.z+=jrZn(x.key)||0;o.items.push(x);o.min+=jrSum(x);o.apps[a]=(o.apps[a]||0)+1;if(x.status==='Done')o.st++;
    if(done(x))o.dn++;else{if(t.c)o.w.push(dd(t.c,now));if(t.s)o.ws.push(dd(t.s,now))}}
  const DEC=J.items.filter(x=>(jtF.all||!scope||x.publish===scope)&&x.status==='Declined');for(const x of DEC){const o=BU[x.bu||'Belirtilmemiş']=BU[x.bu||'Belirtilmemiş']||nb();o.dc++;o.dec.push(x)}
  const minA=its.reduce((s,x)=>s+jrSum(x),0),stA=its.filter(x=>x.status==='Done').length;
  const chips=o=>Object.entries(o.apps).sort((a,b)=>b[1]-a[1]).map(([a,c])=>{const st=o.items.filter(x=>[].concat(x.app)[0]===a).map(x=>x.status),dn=st.filter(t=>t==='Done').length,dv=st.filter(t=>/^(Test|UAT|PRELIVE|Done)$/.test(t)).length;
    return `<span class="jr-pre jt-pg${dn===c?' jt-full':''}" style="--pc:${(JRP[a]||['','var(--n1)'])[1]};--pg:${Math.round(100*dn/c)}%;--pa:${Math.round(100*dv/c)}%" title="${esc((JRP[a]||[a])[0])}: ${dn} madde Done, ${dv-dn} madde geliştirmesi bitti (Test, UAT, PRELIVE), ${c-dv} madde devam ediyor">${esc((JRP[a]||[a])[0])} · <b>${dn}</b>/${c}</span>`}).join('');
  const L=Object.entries(BU).sort((a,b)=>b[1].n-a[1].n||b[1].z-a[1].z),mx=L.length?L[0][1].n:1,dnA=its.filter(done).length,wA=its.filter(x=>!done(x)&&(T[x.key]||{}).c).map(x=>dd(T[x.key].c,now));
  // priorities
  const P={};for(const x of its){const [r,l,c]=pr(x),o=P[r]=P[r]||{l,c,n:0,dn:0,d:[]},t=T[x.key]||{};o.n++;if(done(x))o.dn++;if(t.c&&t.t)o.d.push(dd(t.c,t.t))}
  const PR=Object.keys(P).sort().map(r=>[+r,P[r]]),dmx=Math.max(1,...PR.map(([,o])=>avg(o.d)||0));
  const inv=[];for(const h of its){const [rh]=pr(h),th=T[h.key]||{};if(rh>1||!th.c)continue;const end=th.t||now;
    const lo=its.filter(x=>{const t=T[x.key]||{};return pr(x)[0]===3&&t.c&&t.t&&t.c>=th.c&&t.t<end});if(lo.length)inv.push([h,lo])}
  inv.sort((a,b)=>b[1].length-a[1].length||pr(a[0])[0]-pr(b[0])[0]);
  const grp=rs=>{const d=PR.filter(([r])=>rs.includes(r)).flatMap(([,o])=>o.d);return avg(d)},hi=grp([0,1]),lo=grp([3]),md=grp([2]);
  const sum=hi==null?'':`Blocker ve yüksek öncelikliler Test'e ortalama ${f1(hi)} günde, ${lo!=null?`düşük öncelikliler ${f1(lo)} günde`:`orta öncelikliler ${f1(md)} günde`} geçiyor.`;
  // open items: days since created and days since the status last changed (no movement), the longest standstill first
  const WL=its.filter(x=>!done(x)&&(T[x.key]||{}).c).map(x=>{const t=T[x.key];return {x,o:dd(t.c,now),s:dd(t.s||t.c,now)}}).sort((a,b)=>b.s-a.s||b.o-a.o),
    sA=WL.map(w=>w.s),w30=sA.filter(v=>v>30).length,wN=jyOpen.w?WL.length:10;
  // types: share, done, days to Test, open; and business unit x type
  const TY={};for(const x of its){const t=jyTur(x.key),o=TY[t]=TY[t]||{n:0,dn:0,d:[],ks:[]},tt=T[x.key]||{};o.n++;o.ks.push(x.key);if(done(x))o.dn++;if(tt.c&&tt.t)o.d.push(dd(tt.c,tt.t))}
  const TYL=['Y','D','H','Z',''].filter(t=>TY[t]),BUT=L.slice(0,8).map(([b,o])=>{const c={};for(const x of o.items){const t=jyTur(x.key);c[t]=(c[t]||0)+1}return [b,o.n,c]});
  const {PDL:PDL0,ym}=jyPubDays(scope),PDL=jtF.all?[]:PDL0,IK=Object.fromEntries((J.items||[]).map(x=>[x.key,x])),pdK=new Set(PDL.flatMap(([,o])=>o.k)),pdV=new Set(PDL.flatMap(([,o])=>o.s)).size;
  jyLast={n:its.length,dn:dnA,w:wA,WL,top:L[0],PR,inv,hi,lo,TY,PDL,ym};
  // every figure explains itself in its ⓘ card; tabs keep the page short, Özet first: what a director looks at
  const kpi=(v,l,c,w,h)=>`<div class="jy-k${w?' jy-kw':''}" style="--pc:${c||'#a78bfa'}"><b>${v}</b><span>${l}${h?infoI('jy-'+l,`<div class="tpt"><b>${l}</b></div>${esc(h)}`,'Nasıl hesaplanır'):''}</span></div>`;     // w: a name, not a number: wider card; h: hover text
  const H={n:'Seçili kapsamda Declined olmayan madde sayısı',op:'Henüz Test\'e geçmemiş madde',dn:'Test, UAT, PRELIVE ya da Done olan; Test\'e gidip geri dönenler de',
    w:'Açık maddelerin oluşturulduğundan bugüne ortalama gün',ws:'Açık maddelerin mevcut statüsünde geçen ortalama gün',mx:'En uzun bekleyen açık madde, gün',
    z:'Maddelerin zorluk puanı toplamı (1, 2, 3, 5, 8, 13)',tt:'Oluşturmadan ilk Test\'e geçişe kadar ortalama gün',pct:'Test ve sonrasına geçmiş madde oranı'};
  const pc=(a,n)=>`<span class="jy-bar jy-g"><i style="width:${Math.round(100*a/(n||1))}%"></i></span><span class="jy-nm" title="${a} / ${n} madde Test ve sonrasında">%${Math.round(100*a/(n||1))}</span>`;
  const tyCards=TYL.map(t=>`<div class="jy-k jy-kc" data-jty="${t}" style="--pc:${JYT[t][1]}" title="${esc(JYT[t][2])}"><b>%${Math.round(100*TY[t].n/(its.length||1))}</b><span>${JYT[t][0]} · ${TY[t].n} madde</span></div>`).join('');
  const more=t=>`<button type="button" class="lnk jy-more-t" data-jyt="${t}">Ayrıntı →</button>`;
  const B={
  // Kapsam raporu (jira_rapor.js, the same drawing as Claude'a sor's chip): one scope only
  rap:jtF.all?'<p class="note">Kapsam raporu tek kapsam seçilince çizilir.</p>':jrrYon(scope),
  oz:`<div class="jy-ks">${kpi(its.length,'madde','',0,H.n)}${kpi(its.length-dnA,'açık','#fbbf24',0,H.op)}${kpi('%'+Math.round(100*dnA/(its.length||1)),'Test ve sonrası','#4ade80',0,H.dn)}${kpi(f1(avg(wA)),'gün ort. açık bekleme','#fb923c',0,H.w)}${kpi(f1(avg(sA)),'gün ort. hareketsiz','#f472b6',0,H.ws)}${kpi(inv.length,'sırası bozulan','#f87171',0,'Kendisinden sonra açılan Low maddeler daha önce Test\'e geçen Blocker / High madde sayısı')}</div>
    ${WL.length?`<h3 class="jy-h">Bekleyen maddeler ${jrInfo('ywait')}</h3>
    <p class="jy-s">${WL.length} açık madde ortalama ${f1(avg(WL.map(w=>w.o)))} gündür açık, ortalama ${f1(avg(sA))} gündür hareketsiz.${w30?` ${w30} madde 30 günden uzun süredir hareketsiz; en uzunu ${sA[0]} gün.`:''}</p>
    <table class="jy-t jy-w"><thead><tr><th>Madde</th><th>Kimde</th><th>Statü</th><th>Öncelik</th><th>Açık (gün)</th><th>Hareketsiz (gün)</th></tr></thead><tbody>
    ${WL.slice(0,wN).map(({x,o,s})=>{const [,l,c]=pr(x);return `<tr><td><div class="jt-keys">${key(x)}</div><span class="jy-tt">${esc(x.title)}</span></td><td>${esc(x.assignee||'–')}</td><td><span class="jy-pr" style="--pc:${jrKc(x.status)}">${esc(x.status)}</span></td><td><span class="jy-pr" style="--pc:${c}">${l}</span></td><td>${o}</td><td${s>30?' class="jy-w3"':s>14?' class="jy-w2"':''}>${s}</td></tr>`}).join('')}</tbody></table>
    ${WL.length>10?`<button type="button" class="lnk jy-wall">${jyOpen.w?'İlk 10 maddeyi göster':`Tümünü göster (${WL.length})`}</button>`:''}`:''}
    <h3 class="jy-h">En çok talep eden birimler ${more('bu')}</h3>
    <table class="jy-t jy-oz"><tbody>${L.slice(0,5).map(([b,o])=>`<tr><td><b>${esc(b)}</b></td><td><span class="jy-bar" title="${o.dn} / ${o.n} madde Test ve sonrasında (koyu kısım)"><i style="width:${Math.round(100*o.n/mx)}%"><i style="width:${Math.round(100*o.dn/(o.n||1))}%"></i></i></span><span class="jy-nm">${o.n} madde</span></td><td title="${H.op}">${o.n-o.dn} açık</td><td title="${H.w}">${o.w.length?f1(avg(o.w))+' gün bekleme':'–'}</td></tr>`).join('')}</tbody></table>
    <h3 class="jy-h">Madde türü ${more('tur')}</h3><div class="jy-ks">${tyCards}</div>`,
  // Publish: a part of its own, not under Özet (user's decision, 13.11.2026); only with one scope picked
  pub:ym&&!jtF.all?`<h3 class="jy-h">Publish ${jrInfo('ypub')}</h3>
    <div class="jy-ks">${kpi(PDL.filter(([,o])=>o.rel.size).length,'publish günü','#c4b5fd',0,'Kapsam boyunca DevOps release ile canlıya çıkılan gün sayısı')}${kpi(PDL.filter(([,o])=>!o.rel.size).length,'view günü','#f472b6',0,'Release olmadan yalnız CM ekranı (view) güncellenen gün sayısı')}</div>
    ${PDL.length?`<table class="jy-t jy-pd"><thead><tr><th>Gün</th><th title="Publish: DevOps release · View: release olmadan CM ekranı güncellendi">Tür</th><th title="O gün canlıya çıkan projeler; kesikli çerçeve: yalnız view">Proje</th><th title="Release'i çıkaran ya da ekranı güncelleyen kişiler">Çıkan</th><th title="O gün değişen ekranlar">Ekranlar</th><th title="O günün commit'lerinde geçen madde anahtarları">Madde</th><th title="O gün değişen ekran sayısı">Ekran</th></tr></thead><tbody>
    ${PDL.map(([d,o])=>`<tr class="jy-r3" data-pd="${d}" title="${o.k.length?'O günün maddeleri':'Madde anahtarı yok'}"><td><b>${d.split('-').reverse().join('.')}</b>${d>now?' <i class="jy-kd">çıkılacak</i>':''}${jyHm(o)}</td><td><span class="jy-ty2 ${o.rel.size?'p':'v'}">${o.rel.size?'Publish':'View'}</span></td><td>${[...o.a].map(a=>`<span class="jy-tb${o.rel.has(a)?'':' jy-tbv'}" style="--pc:${(JRP[a]||['','var(--mute)'])[1]}" title="${o.rel.has(a)?'DevOps release':'Yalnız view güncellemesi'}">${esc((JRP[a]||[a])[0])}</span>`).join('')}</td><td>${o.p&&o.p.size?esc([...o.p].join(', ')):'–'}</td><td class="jy-sc"${o.ks.length?` data-ttw="min(1400px,calc(100vw - 16px))" title="${esc(o.ks.map(([k,v])=>k+': '+v.join(', ')).join('\n')+(o.cs.length?'\nCM view: '+o.cs.join(', '):''))}"`:o.s.length>4&&!(typeof PUBS!=='undefined'&&PUBS.some(x=>x.live===d))?` title="${esc(o.s.join(', '))}"`:''}>${typeof PUBS!=='undefined'&&PUBS.some(x=>x.live===d)?'<i class="jy-kd">★ Kapsam publish: kapsamın tüm ekranları</i>':o.ks.length&&!o.sm?esc(o.s.slice(0,4).join(', '))+(o.s.length>4?` <i class="jy-kd">+${o.s.length-4} ekran</i>`:''):o.sm?`<span title="Ekran dosyası değişmedi (servis tarafı); maddelerin Jira modülü">${esc(o.s.join(', '))} <i class="jy-kd">(modül)</i></span>`:o.s.length?esc(o.s.slice(0,4).join(', '))+(o.s.length>4?` <i class="jy-kd">+${o.s.length-4} ekran</i>`:''):'–'}</td><td class="jy-mk">${!o.k.length?(o.m.length?jyCm(o.m):'–'):typeof PUBS!=='undefined'&&PUBS.some(x=>x.live===d)?o.k.length+' madde':o.k.slice(0,6).map(k=>jrKey(k,` style="--pc:${(JRP[[].concat((IK[k]||{}).app||'cm')[0]]||['','var(--n1)'])[1]}"${typeof jtCls==='function'?jtCls(k):''} title="${esc(typeof jtTip==='function'?jtTip(k):k)}"`)).join('')+(o.k.length>6?` <i class="jy-kd">+${o.k.length-6}</i>`:'')}</td><td>${o.sm?'–':o.s.length||'–'}</td></tr>`).join('')}</tbody></table>`:'<p class="note">Publish verisi yok.</p>'}`:'',
  bu:`<h3 class="jy-h">İş birimleri ${jrInfo('ybu')}</h3>
    <div class="jy-ks">${kpi(its.length,'madde','',0,H.n)}${kpi(its.length-dnA,'açık','#fbbf24',0,H.op)}${kpi('%'+Math.round(100*dnA/(its.length||1)),'Test ve sonrası','#4ade80',0,H.dn)}${kpi(f1(avg(wA)),'gün ort. açık bekleme','#fb923c',0,H.w)}${kpi(stA,'Done ★','#facc15',0,'Jira statüsü Done olan madde')}${kpi(DEC.length,'iptal','#f87171',0,'Declined (iptal edilen) madde; madde sayısına katılmaz')}${kpi('⏱ '+jrT(minA),'harcanan süre','#94a3b8',0,'Bu maddelere herkesin girdiği toplam süre (Jira worklog)')}${L.length?kpi(esc(L[0][0]),`en çok talep eden birim · ${L[0][1].n} madde`,'#22d3ee',1,'Seçili kapsamda en çok madde açan iş birimi'):''}</div>
    <table class="jy-t jy-bu"><thead><tr><th title="Jira'daki iş birimi (maddeyi isteyen)">Birim</th><th title="${H.n}; koyu kısım tamamlanan">Madde</th><th title="${H.op}">Açık</th><th title="${H.dn}">Biten</th><th title="${H.w}">Bekleme ort.</th><th title="${H.mx}">En uzun</th><th title="${H.ws}">Statüde ort.</th><th title="${H.z}">Zorluk</th><th title="Jira statüsü Done olan madde">Done ★</th><th title="Declined (iptal edilen) madde">İptal</th><th title="Bu birimin maddelerine girilen toplam süre">Süre</th></tr></thead><tbody>
    ${L.map(([b,o])=>`<tr class="jy-r${jyOpen.bu===b?' on':''}" data-bu="${esc(b)}"><td><b>${esc(b)}</b><div class="jy-pj">${chips(o)}</div></td><td><span class="jy-bar"><i style="width:${Math.round(100*o.n/mx)}%"><i style="width:${Math.round(100*o.dn/(o.n||1))}%"></i></i></span><span class="jy-nm">${o.n}</span></td><td>${o.n-o.dn||'–'}</td><td>${o.dn}</td>
      <td>${f1(avg(o.w))}</td><td>${o.w.length?Math.max(...o.w):'–'}</td><td>${f1(avg(o.ws))}</td><td>${o.z||'–'}</td><td>${o.st||'–'}</td><td>${o.dc||'–'}</td><td>${o.min?jrT(o.min):'–'}</td></tr>${jyOpen.bu===b?`<tr class="jy-x"><td colspan="11"><button type="button" class="jy-mo" data-jbk="${esc(b)}">Maddeler'de aç</button><div class="jt-keys">${o.items.slice().sort((a,c)=>done(a)-done(c)||((T[a.key]||{}).c||'').localeCompare((T[c.key]||{}).c||'')).map(x=>key(x,done(x)?'':(T[x.key]||{}).c?dd(T[x.key].c,now)+' g':'')).join('')}${o.dec.map(x=>`<a href="#" data-jk="${esc(x.key)}" style="--pc:${(JRP[[].concat(x.app)[0]]||['','var(--n1)'])[1]}" class="jt-dec" title="İptal · ${esc(jtTip(x.key))}">${esc(x.key)}</a>`).join('')}</div></td></tr>`:''}`).join('')||'<tr><td colspan="11">Madde verisi yok.</td></tr>'}</tbody></table>
    ${jtDecBox(DEC)}`,
  tur:`<h3 class="jy-h">Madde türü ${jrInfo('ytur')}</h3><div class="jy-ks">${tyCards}</div>
    <table class="jy-t jy-ty"><thead><tr><th>Tür</th><th title="Bu türdeki madde sayısı">Madde</th><th title="${H.pct}">Tamamlanan</th><th title="${H.tt}">Test'e süre (gün)</th><th title="${H.op}">Açık</th></tr></thead><tbody>
    ${TYL.map(t=>{const o=TY[t],a=avg(o.d);return `<tr class="jy-r2" data-jty="${t}"><td><span class="jy-pr" style="--pc:${JYT[t][1]}" title="${esc(JYT[t][2])}">${JYT[t][0]}</span></td><td>${o.n}</td><td>${pc(o.dn,o.n)}</td><td title="${o.d.length} maddenin ortalaması">${f1(a)}</td><td>${o.n-o.dn||'–'}</td></tr>`}).join('')}</tbody></table>
    <h3 class="jy-h">Birime göre tür</h3>
    <table class="jy-t jy-but"><thead><tr><th>Birim</th><th title="Birimin maddelerinin türlere dağılımı">Türe göre</th>${TYL.map(t=>`<th style="color:${JYT[t][1]}" title="${esc(JYT[t][2])}">${JYT[t][0]}</th>`).join('')}</tr></thead><tbody>
    ${BUT.map(([b,n,c])=>`<tr><td><b>${esc(b)}</b></td><td><span class="jy-stk">${TYL.filter(t=>c[t]).map(t=>`<i style="flex:${c[t]} 1 0;--pc:${JYT[t][1]}" title="${JYT[t][0]}: ${c[t]} madde"></i>`).join('')}</span></td>${TYL.map(t=>`<td title="${esc(b)}: ${c[t]||0} / ${n} madde ${JYT[t][0].toLocaleLowerCase('tr')}">${c[t]?`${c[t]} <small>%${Math.round(100*c[t]/n)}</small>`:'–'}</td>`).join('')}</tr>`).join('')}</tbody></table>`,
  pr:`<h3 class="jy-h">Öncelik uyumu ${jrInfo('ypr')}</h3>
    ${sum?`<p class="jy-s">${sum}</p>`:''}
    <div class="jy-ks">${PR.map(([,o])=>kpi(f1(avg(o.d)),`gün · ${o.l}`,o.c,0,`${o.l} öncelikli maddelerin ${H.tt.toLocaleLowerCase('tr')}`)).join('')}${kpi(inv.length,'sırası bozulan','#f87171',0,'Kendisinden sonra açılan Low maddeler daha önce Test\'e geçen Blocker / High madde sayısı')}</div>
    <table class="jy-t jy-p"><thead><tr><th title="Jira önceliği">Öncelik</th><th title="Bu öncelikteki madde sayısı">Madde</th><th title="${H.pct}">Tamamlanan</th><th title="${H.tt}">Test'e süre (gün)</th><th title="${H.op}">Açık</th></tr></thead><tbody>
    ${PR.map(([,o])=>{const a=avg(o.d);return `<tr><td><span class="jy-pr" style="--pc:${o.c}">${o.l}</span></td><td>${o.n}</td><td>${pc(o.dn,o.n)}</td>
      <td title="${o.d.length} maddenin ortalaması"><span class="jy-bar" style="--pc:${o.c}"><i style="width:${Math.round(100*(a||0)/dmx)}%"></i></span><span class="jy-nm">${f1(a)}</span></td><td>${o.n-o.dn||'–'}</td></tr>`}).join('')}</tbody></table>
    <h3 class="jy-h">Sırası bozulanlar <span class="jt-n" style="--pc:#f87171" title="Kendisinden sonra açılan Low maddeler daha önce Test'e geçen Blocker / High maddeler">${inv.length}</span></h3>
    ${inv.length?`<table class="jy-t jy-i"><thead><tr><th>Madde</th><th>Öncelik</th><th title="Oluşturmadan Test'e geçişe gün; hâlâ açıksa bugüne kadar">Test'e</th><th title="Bu maddeden sonra açılıp ondan önce Test'e geçen Low öncelikli maddeler">Sonra açılıp önce biten düşük öncelikli</th></tr></thead><tbody>${inv.slice(0,25).map(([h,lo])=>{const th=T[h.key]||{},[,l,c]=pr(h);
      return `<tr><td><div class="jt-keys">${key(h)}</div><span class="jy-tt">${esc(h.title)}</span></td><td><span class="jy-pr" style="--pc:${c}">${l}</span></td><td>${th.t?dd(th.c,th.t)+' gün':`açık · ${dd(th.c,now)} gün`}</td>
        <td><b>${lo.length}</b> madde<div class="jt-keys">${lo.slice(0,6).map(x=>key(x,dd(T[x.key].c,T[x.key].t)+' g')).join('')}${lo.length>6?`<span class="jy-more">+${lo.length-6}</span>`:''}</div></td></tr>`}).join('')}</tbody></table>${inv.length>25?`<p class="jy-more">+${inv.length-25} madde daha</p>`:''}`:'<p class="note">Sırası bozulan madde yok.</p>'}`};
  const TABS=[['rap','Kapsam raporu'],['oz','Özet'],['bu','İş birimleri'],['tur','Madde türü'],['pr','Öncelik'],['pub','Publish']].filter(([k])=>B[k]);if(!B[jyOpen.t])jyOpen.t='rap';
  sec.innerHTML=`<div class="bar"><span class="fm-vw jy-tabs" role="tablist" aria-label="Bölüm">${TABS.map(([k,l])=>`<button type="button" role="tab" data-jyt="${k}"${jyOpen.t===k?' class="on" aria-selected="true"':''}>${l}</button>`).join('')}</span><select id="jyscope"${jtF.all?' disabled':''}>${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select><span class="fm-vw" role="group" aria-label="Dönem"><button type="button" data-jt="0"${jtF.all?'':' class="on"'}>Kapsam</button><button type="button" data-jt="1"${jtF.all?' class="on"':''}>Tümü</button></span>${jyOpen.t==='rap'&&!jtF.all?jrrYonBt(scope):''}</div>${B[jyOpen.t]}`;
  sec.querySelectorAll('tr[data-pd]').forEach(r=>r.onclick=()=>{const o=PD[r.dataset.pd]||{k:[]};history.pushState(null,'',location.hash);
    if(o.k.length){jrF.from=true;jrF.q='Publish '+r.dataset.pd.split('-').reverse().join('.');jrF.ks=o.k.slice();jtF.all=false;go('jira')}else go('jpub');scrollTo(0,0)});
  sec.querySelectorAll('[data-jyt]').forEach(b=>b.onclick=()=>{jyOpen.t=b.dataset.jyt;render()});     // render, not jrYon: the shared filter bar layout (barFmt) is applied after every draw
  sec.querySelectorAll('[data-jt]').forEach(b=>b.onclick=()=>{jtF.all=b.dataset.jt==='1';render()});$('#jyscope').onchange=e=>{jtF.scope=e.target.value;render()};
  sec.querySelectorAll('[data-jty]').forEach(e=>e.onclick=()=>{const t=e.dataset.jty,o=(jyLast.TY||{})[t];if(!o)return;history.pushState(null,'',location.hash);jrF.from=true;jrF.q=JYT[t][0];jrF.ks=o.ks.slice();go('jira');scrollTo(0,0)});
  sec.querySelectorAll('[data-jbk]').forEach(e=>e.onclick=ev=>{ev.stopPropagation();const o=BU[e.dataset.jbk];if(!o)return;history.pushState(null,'',location.hash);jrF.from=true;jrF.q=e.dataset.jbk;jrF.ks=o.items.concat(o.dec).map(x=>x.key);go('jira');scrollTo(0,0)});
  sec.querySelectorAll('tr.jy-r').forEach(r=>r.onclick=()=>{jyOpen.bu=jyOpen.bu===r.dataset.bu?'':r.dataset.bu;render()});
  {const b=sec.querySelector('.jy-wall');if(b)b.onclick=()=>{jyOpen.w=!jyOpen.w;render()}}
  sec.querySelectorAll('[data-jk]').forEach(a=>a.onclick=e=>{e.preventDefault();e.stopPropagation();jrF.q=a.dataset.jk;go('jira')})}
HOOK.state.jyon=()=>({all:jtF.all,sc:jtF.scope,yt:jyOpen.t==='rap'?'':jyOpen.t});HOOK.load.jyon=(g,n,b)=>{Object.assign(jtF,{all:b('all'),scope:g('sc')});jyOpen.t=g('yt')||'rap'};
JR_INFO.ybu=()=>{const d=jyLast||{},t=d.top;return jrCard('İş birimleri',[
  ['Ne sayılıyor','<div>Seçili kapsamın Declined olmayan maddeleri, Jira\'daki iş birimine göre; en çok madde isteyen birim üstte.</div>'],
  ['Hesap',jrIr('Proje','birimin maddeleri projeye göre: Done / toplam; dolu kısım Done, açık kısım Test, UAT, PRELIVE')+jrIr('Done ★','Jira statüsü Done')+jrIr('İptal','Declined; madde sayısına katılmaz')+jrIr('Süre','maddelere herkesin girdiği worklog toplamı')+jrIr('Biten','Test, UAT, PRELIVE, Done ya da Test\'ten dönen')+jrIr('Bekleme ort.','açık maddeler: oluşturulduğundan bugüne gün')+jrIr('Statüde ort.','açık maddeler: mevcut statüye girdiğinden bugüne')+jrIr('Zorluk','maddelerin zorluk puanı toplamı')],
  t&&['Örnek',`<div>${esc(t[0])}: ${t[1].n} madde, ${t[1].n-t[1].dn} açık${t[1].w.length?`, açıkların ortalama beklemesi ${Math.round(t[1].w.reduce((s,v)=>s+v,0)/t[1].w.length)} gün`:''}</div>`]])};
JR_INFO.ywait=()=>{const w=((jyLast||{}).WL||[])[0];return jrCard('Bekleyen maddeler',[
  ['Ne sayılıyor','<div>Seçili kapsamda henüz Test\'e geçmemiş maddeler; en uzun süredir hareketsiz olan üstte.</div>'],
  ['Hesap',jrIr('Açık','oluşturulduğu günden bugüne gün')+jrIr('Hareketsiz','statünün son değiştiği günden bugüne gün')+jrIr('Kimde','maddenin şu an üzerinde olduğu kişi')+jrIr('Renk','hareketsiz gün 14\'ü geçince sarı, 30\'u geçince kırmızı')],
  w&&['Örnek',`<div>${esc(w.x.key)}: ${w.o} gündür açık, ${w.s} gündür ${esc(w.x.status)} statüsünde.</div>`]])};
JR_INFO.ypr=()=>{const d=jyLast||{};return jrCard('Öncelik uyumu',[
  ['Ne sayılıyor','<div>Maddenin Jira önceliği (Blocker, High, Medium, Low) ve statü geçmişi.</div>'],
  ['Hesap',jrIr('Test\'e süre','oluşturmadan ilk Test\'e geçişe gün, ortalama')+jrIr('Tamamlanan','biten / madde')+jrIr('Sırası bozulan','Blocker / High maddeden sonra açılıp ondan önce Test\'e geçen Low madde')],
  d.hi!=null&&['Örnek',`<div>Blocker + High ortalama ${Math.round(d.hi)} gün${d.lo!=null?`, Low ${Math.round(d.lo)} gün`:''}; ${d.inv.length} madde sırası bozulan.</div>`],
  ['Not','<div class="tpn">Maddelerin çoğu taşımadan kalma "Medium (migrated)" önceliğinde.</div>']])};
JR_INFO.ytur=()=>{const d=(jyLast||{}).TY||{},n=Object.values(d).reduce((s,o)=>s+o.n,0);return jrCard('Madde türü',[
  ['Nereden','<div>Bug türündeki madde Hata sayılır; diğer maddelerin türü başlık ve açıklamasına göre belirlenir.</div>'],
  ['Türler',jrIr('Yasal','E-Nabız, SGK / Medula, ÜTS / İTS, Bakanlık, mevzuat kaynaklı iş')+jrIr('Yeni geliştirme','olmayan ekran, rapor, modül, entegrasyon')+jrIr('Değişiklik','var olan ekran ya da işlevde değişiklik, iyileştirme')+jrIr('Hata','Bug ya da metni hata bildiren madde')],
  ['Hesap',jrIr('Tamamlanan','Test, UAT, PRELIVE, Done ya da Test\'ten dönen')+jrIr('Test\'e süre','oluşturmadan ilk Test\'e gün, ortalama')],
  d['']&&['Not',`<div class="tpn">Türü belirlenmemiş madde: ${d[''].n} / ${n}.</div>`]])};
JR_INFO.ypub=()=>{const d=jyLast||{},L=d.PDL||[],t=L.find(([,o])=>o.k.length||o.v.length);return jrCard('Publish',[
  ['Publish','<div>Bir projenin DevOps release ile canlıya çıktığı gün. Aynı gündeki birden çok release tek publish sayılır.</div>'],
  ['View','<div>Release olmadan güncellenen CM ekranı; o gün değişen ekran dosyaları sayılır.</div>'],
  ['Madde','<div>O gün çıkan commit\'lerde geçen DEMO anahtarları. Anahtar yoksa commit\'in başlığı yazılır.</div>'],
  t&&['Örnek',`<div>${t[0].split('-').reverse().join('.')}: ${t[1].k.length} madde, ${t[1].v.length} view</div>`]])};
