// ---------- Yönetim raporu (16.11.2026, user's decision): the scope for the board, in the Rapor window (jira_rapor.js rpOpen). Results and
// risks, no person names and no per-person figures, no technical words; big numbers and a status light. The scope as the Kapsam raporu
// (jrScope); its helpers (jira_rapor.js: jrrDone, jrrD, jrrDd, jrrApp, jrrPc, jrrPrint, jrrOff, jrrChips) are reused. Drawn at once from the
// page's data; only "Değerlendirme (taslak)" comes from Claude. Sources: PUBS (calendar), JIRA / JIRA_T (items, priority, days, scope history
// "v" with JIRA_TV), JIRA_TUR (item type), JIRA_ZOR (difficulty), JIRA_TESTS (Atlas tests and documents), jyPubDays (jira_yon.js: releases).
// No patient-safety list (user's decision, 16.11.2026: it is scored by Claude and is not sure enough for the board).
// Parts can be turned off with the chips above the report (jrrChips 'y'); the shown parts are numbered in order, also in the PDF.
// Status light: the share of items in Test or later against the share expected from the calendar: before development 0, during development
// the elapsed part of it, from UAT on all. Up to 10 points behind: Yolunda; up to 25: Riskli; more: Gecikmede.
const JYM_ISIK=[[10,'Yolunda','#4ade80'],[25,'Riskli','#fbbf24'],[101,'Gecikmede','#f87171']];
const JYM_RULE='Takvime göre beklenen tamamlanma oranı, Test ve sonrasına geçmiş maddelerin gerçek oranıyla karşılaştırılır. Beklenen oran geliştirme başlamadan %0, geliştirme süresince geçen günlerin payı, UAT başladıktan sonra %100\'dür. Gerçek oran beklenenden en çok 10 puan gerideyse Yolunda, 10-25 puan gerideyse Riskli, daha çok gerideyse Gecikmede.';
const JYM_EG_RULE='Madde: kapsamdaki maddeler, iptal edilenler hariç. Tamamlanan: Test ve sonrasına geçen maddeler. İptal: Jira statüsü Declined. Ertelenen madde sonraki kapsamın listesine geçtiği için geçmiş kapsamların oranı %100\'e yakındır; ertelemeler "Kapsam değişikliği" bölümünde verilir. Seçili kapsam bugünkü durumuyla verilir.';
const JYM_MZ_RULE='Yasal: madde türü Yasal olan maddeler (E-Nabız, SGK / Medula, ÜTS / İTS, Bakanlık, mevzuat kaynaklı iş; Genel Bakış > Madde türü). E-Nabız: E-Nabız projesindeki maddeler. Bir madde iki satırda da sayılabilir. Madde metninde anahtar kelime aranmaz. Durum ışığı Özet\'teki kuralla hesaplanır.';
const JYM_SECS=[['oz','Özet'],['il','İlerleme'],['eg','Son 4 kapsamın eğilimi'],['kd','Kapsam değişikliği'],['mz','Mevzuat ve zorunlu işler'],['ib','İş birimleri ve madde türü'],['rk','Riskler'],['kp','Kapasite'],['ek','Ek: canlıya çıkışlar'],['deg','Değerlendirme (taslak)']];
const JYM_DEG={};     // scope -> {deg, sn} | {degh} | {bek}
const JYM_AY=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
const jymScN=s=>{const m=String(s||'').match(/^(\S+)\s+(\d{4})$/),i=m?JYM_AY.indexOf(m[1]):-1;return i<0?0:+m[2]*12+i};
function jymData(sc){const J=typeof JIRA!=='undefined'?JIRA:{items:[]},T=typeof JIRA_T!=='undefined'?JIRA_T:{},now=dayNow();
  const its=J.items.filter(x=>x.publish===sc&&x.status!=='Declined'),dn=its.filter(jrrDone).length,pct=(a,n)=>Math.round(100*a/(n||1));
  const P=typeof PUBS!=='undefined'?PUBS.find(x=>x.sc===sc):null,PI=P?PUBS.indexOf(P):-1;
  let exp=null;if(P&&P.dev)exp=now<P.dev[0]?0:now>P.dev[1]?100:pct(jrrDd(P.dev[0],now),jrrDd(P.dev[0],P.dev[1]));
  const gap=exp==null?null:exp-pct(dn,its.length),isik=gap==null?null:JYM_ISIK.find(r=>gap<=r[0]);
  const blk=x=>(typeof JYP!=='undefined'&&JYP[(T[x.key]||{}).p]||[2])[0]===0,still=x=>{const t=T[x.key]||{};return t.s||t.c?jrrDd(t.s||t.c,now):0};
  const open=its.filter(x=>!jrrDone(x));
  return {J,T,its,dn,pct,P,PI,exp,gap,isik,now,blk,still,open,bk:open.filter(blk)}}
const jymSec=(n,t,h)=>`<section class="jym-sec"><h4 class="jrr-h">${n}. ${t}</h4>${h}</section>`;
const jymBig=(v,l,c)=>`<div class="jym-b" style="--pc:${c||'var(--app)'}"><b>${v}</b><span>${l}</span></div>`;
// a rule: the ⓘ card on the screen, a note line in the PDF
const jymRule=(pdf,id,t,r)=>pdf?`<p class="jym-n">${esc(r)}</p>`:infoI(id,`<div class="tpt"><b>${esc(t)}</b></div>${esc(r)}`,'Nasıl hesaplanır');
// e: the evaluation (undefined: not asked, no section); pdf: no chips, the evaluation only when written; ctx: where the chips redraw (jrrSecT)
function jymBody(sc,pdf,e,ctx){const D=jymData(sc),{J,T,its,dn,pct,P,now}=D;if(!its.length)return '<p class="sor-nt">Bu kapsamın Jira verisi yok.</p>';
  const AP=Object.keys(JRP).filter(a=>its.some(x=>jrrApp(x)===a)),apn=AP.map(a=>JRP[a][0]).join(', ');
  const bar=(d,n)=>`<span class="jy-bar jy-g jym-bar"><i style="width:${pct(d,n)}%"></i></span><b>%${pct(d,n)}</b>`;
  const S={};
  // Özet
  S.oz=()=>{const isik=D.isik?`<div class="jym-isik" style="--pc:${D.isik[2]}"><i></i><b>${D.isik[1]}</b><span>Beklenen %${D.exp}, gerçekleşen %${pct(dn,its.length)}</span>${pdf?'':jymRule(0,'jym-isik','Durum ışığı',JYM_RULE)}</div>${pdf?jymRule(1,'','',JYM_RULE):''}`:'';
    const left=P?jrrDd(now,P.live):null;
    return `<p class="jym-l">Bu kapsamda <b>${its.length}</b> madde ${AP.length} uygulamada (${esc(apn)}) teslim ediliyor${P?`; go-live <b>${jrrD(P.live)}</b>`:''}.</p>${isik}
    <div class="jym-bs">${jymBig('%'+pct(dn,its.length),'tamamlanma (Test ve sonrası)','#4ade80')}${left!=null?jymBig(left>=0?left:0,left>=0?'gün go-live\'a kalan':'gün önce canlıya çıktı','#c4b5fd'):''}${jymBig(D.open.length,'madde henüz Test\'e geçmedi','#f87171')}${jymBig(its.filter(x=>x.status==='Test').length,'madde testte bekliyor','#fbbf24')}</div>`};
  // İlerleme: per project and the calendar line with today
  S.il=()=>{const pj=`<table class="jy-t jy-oz jrr-t"><tbody>${AP.map(a=>{const L=its.filter(x=>jrrApp(x)===a),d=L.filter(jrrDone).length;return `<tr><td><b class="jrr-pc" style="--pc:${jrrPc(a)}">${esc(JRP[a][0])}</b></td><td>${d} / ${L.length} madde</td><td>${bar(d,L.length)}</td></tr>`}).join('')}</tbody></table>`;
    let tl='';if(P){const ph=[['Analiz',P.an],['Geliştirme',P.dev],['UAT',P.uat]].filter(([,r])=>r),a0=ph[0][1][0],z=P.live,W=Math.max(1,jrrDd(a0,z)),pos=d=>Math.max(0,Math.min(100,100*jrrDd(a0,d)/W));
      tl=`<div class="jym-tl">${ph.map(([l,r])=>`<span class="jym-ph" style="left:${pos(r[0])}%;width:${pos(r[1])-pos(r[0])}%"><b>${l}</b><i>${jrrD(r[0]).slice(0,5)} – ${jrrD(r[1]).slice(0,5)}</i></span>`).join('')}<span class="jym-gl" style="left:${pos(z)}%"><b>Go-live</b><i>${jrrD(z).slice(0,5)}</i></span>${now>=a0&&now<=z?`<span class="jym-today" style="left:${pos(now)}%"><b>Bugün</b></span>`:''}</div>`}
    return `<h5 class="jym-h">Uygulama bazında tamamlanma</h5>${pj}<h5 class="jym-h">Takvim</h5>${tl||'<p class="sor-nt">Takvim verisi yok.</p>'}`};
  // Son 4 kapsamın eğilimi: the scope and the three before it (PUBS order); a column chart and the table
  S.eg=()=>{const L4=D.PI>=0?PUBS.slice(Math.max(0,D.PI-3),D.PI+1):[];if(!L4.length)return '<p class="sor-nt">Kapsam eğilimi verisi yok.</p>';
    const R=L4.map(p=>{const A=J.items.filter(x=>x.publish===p.sc),I=A.filter(x=>x.status!=='Declined');return {sc:p.sc,n:I.length,d:I.filter(jrrDone).length,x:A.length-I.length,cur:p.sc===sc}});
    const mx=Math.max(1,...R.map(r=>r.n+r.x)),h=v=>Math.round(120*v/mx);
    const ch=`<div class="jym-tr">${R.map(r=>r.n+r.x?`<div class="jym-tc"><b>${r.n}</b><div class="jym-tb" style="height:${h(r.n+r.x)}px">${r.x?`<i class="x" style="flex:${r.x}"></i>`:''}${r.n-r.d?`<i class="o" style="flex:${r.n-r.d}"></i>`:''}${r.d?`<i class="d" style="flex:${r.d}"></i>`:''}</div><span>${esc(r.sc)}${r.cur?' (bugün)':''}</span></div>`
      :`<div class="jym-tc"><b>–</b><div class="jym-tb"></div><span>${esc(r.sc)}<br>veri yok</span></div>`).join('')}</div>
      <div class="jym-lg"><span><i class="d"></i>Tamamlanan</span><span><i class="o"></i>Açık</span><span><i class="x"></i>İptal</span></div>`;
    const tb=`<table class="jy-t jy-oz jrr-t"><thead><tr><th>Kapsam</th><th>Madde</th><th>Tamamlanan</th><th>Oran</th><th>İptal</th></tr></thead><tbody>${R.map(r=>r.n+r.x?`<tr><td>${r.cur?'<b>':''}${esc(r.sc)}${r.cur?'</b> (bugün)':''}</td><td>${r.n}</td><td>${r.d}</td><td>${bar(r.d,r.n)}</td><td>${r.x||'–'}</td></tr>`:`<tr><td>${esc(r.sc)}</td><td colspan="4">Veri yok.</td></tr>`).join('')}</tbody></table>`;
    return `<h5 class="jym-h">Kapsam başına madde ve tamamlanma ${pdf?'':jymRule(0,'jym-eg','Kapsam eğilimi',JYM_EG_RULE)}</h5>${ch}${tb}${pdf?jymRule(1,'','',JYM_EG_RULE):''}`};
  // Kapsam değişikliği: from the history of the Jira "Publish" field (JIRA_T[k].v = [[day, from, to]], read with jira --times; JIRA_TV: the day)
  S.kd=()=>{const TV=typeof JIRA_TV!=='undefined'?JIRA_TV:null;if(!TV||!P||!P.dev)return '<p class="sor-nt">Kapsam değişikliği verisi yok.</p>';
    // items moved out of the fetched scope into a scope Atlas does not hold (JIRA_TX: {key: {c, p, v}}) count here only, never in item lists
    const TX=typeof JIRA_TX!=='undefined'?JIRA_TX:{},have=new Set(J.items.map(x=>x.key)),XI=Object.entries(TX).filter(([k])=>!have.has(k)).map(([k,o])=>({key:k,publish:o.p,status:'',tx:o}));
    const d0=P.dev[0],tt=x=>x.tx||T[x.key]||{},hv=x=>tt(x).v||[];
    // the item's scope on day d: the last change up to d, else the scope before the first later change, else today's; null before it was opened
    const at=(x,d)=>{const t=tt(x);if(t.c&&t.c>d)return null;const v=hv(x),a=v.filter(r=>r[0]<=d);if(a.length)return a[a.length-1][2];const b=v.find(r=>r[0]>d);return b?b[1]:x.publish};
    const A=[...J.items,...XI].filter(x=>x.publish===sc||hv(x).some(r=>r[1]===sc||r[2]===sc));
    const bas=A.filter(x=>at(x,d0)===sc),son=A.filter(x=>x.publish===sc&&at(x,d0)!==sc),ert=A.filter(x=>x.publish!==sc&&jymScN(x.publish)>jymScN(sc)),ipt=A.filter(x=>x.publish===sc&&x.status==='Declined');
    const EK={};for(const x of ert)EK[x.publish]=(EK[x.publish]||0)+1;const ekl=Object.entries(EK).sort((a,b)=>jymScN(a[0])-jymScN(b[0])).map(([s,n])=>`${esc(s)} ${n}`).join(', ');
    const rule=`Başta planlanan: geliştirmenin başladığı gün (${jrrD(d0)}) bu kapsamda olan maddeler. Sonradan eklenen: bu günden sonra açılan ya da kapsamı bu kapsama alınan maddeler. Ertelenen: kapsamı daha sonraki bir kapsama alınan maddeler; yalnız Atlas'ın Jira verisindeki maddeler sayılır. İptal: Jira statüsü Declined. Kaynak: Jira'daki Publish alanının değişiklik geçmişi (${jrrD(TV)} okuması).`;
    return `<div class="jym-bs">${jymBig(bas.length,'madde başta planlandı','#c4b5fd')}${jymBig(son.length,'madde sonradan eklendi','#fbbf24')}${jymBig(ert.length,'madde sonraki kapsama ertelendi','#f87171')}${jymBig(ipt.length,'madde iptal edildi','#94a3b8')}</div>
      <p class="jym-l">Bugün kapsamda <b>${its.length}</b> madde var (iptaller hariç).${ekl?` Ertelenenlerin kapsamı: ${ekl}.`:''} ${pdf?'':jymRule(0,'jym-kd','Kapsam değişikliği',rule)}</p>${pdf?jymRule(1,'','',rule):''}`};
  // Mevzuat ve zorunlu işler: item type Yasal (jira-tur) and the E-Nabız project; no keyword guessing
  S.mz=()=>{const row=(l,L)=>{const d=L.filter(jrrDone).length,g=D.exp==null||!L.length?null:D.exp-pct(d,L.length),k=g==null?null:JYM_ISIK.find(r=>g<=r[0]);
      return `<tr><td>${l}</td><td>${L.length}</td><td>${d}</td><td>${L.length-d||'–'}</td><td>${L.length?bar(d,L.length):'–'}</td><td>${k?`<span class="jym-is" style="--pc:${k[2]}"><i></i>${k[1]}</span>`:'–'}</td></tr>`};
    const Y=typeof jyTur==='function'?its.filter(x=>jyTur(x.key)==='Z'):[],E=its.filter(x=>[].concat(x.app).includes('en'));
    return `<table class="jy-t jy-oz jrr-t"><thead><tr><th>İş</th><th>Toplam</th><th>Tamamlanan</th><th>Açık</th><th>Oran</th><th>Durum</th></tr></thead><tbody>${row('Yasal (mevzuat) maddeleri',Y)}${row('E-Nabız maddeleri',E)}</tbody></table>
      <p class="jym-n">Tamamlanan: Test ve sonrası. ${pdf?esc(JYM_MZ_RULE):jymRule(0,'jym-mz','Mevzuat ve zorunlu işler',JYM_MZ_RULE)}</p>`};
  // İş birimleri ve madde türü (Genel Bakış's data: x.bu, jyTur)
  S.ib=()=>{const BU={};for(const x of its){const o=BU[x.bu||'Belirtilmemiş']=BU[x.bu||'Belirtilmemiş']||{n:0,d:0};o.n++;if(jrrDone(x))o.d++}
    const BL=Object.entries(BU).sort((a,b)=>b[1].n-a[1].n),TY={};if(typeof jyTur==='function')for(const x of its){const o=TY[jyTur(x.key)]=TY[jyTur(x.key)]||{n:0,d:0};o.n++;if(jrrDone(x))o.d++}
    return `<table class="jy-t jy-oz jrr-t"><thead><tr><th>İş birimi</th><th>Karşılanan / toplam</th><th>Oran</th></tr></thead><tbody>${BL.slice(0,10).map(([b,o])=>`<tr><td>${esc(b)}</td><td>${o.d} / ${o.n}</td><td>${bar(o.d,o.n)}</td></tr>`).join('')}</tbody></table>
    ${BL.length>10?`<p class="jym-n">${BL.length-10} birim daha: ${BL.slice(10).reduce((s,[,o])=>s+o.n,0)} madde.</p>`:''}
    ${typeof JYT!=='undefined'?`<table class="jy-t jy-oz jrr-t"><thead><tr><th>Madde türü</th><th>Karşılanan / toplam</th><th>Oran</th></tr></thead><tbody>${['Y','D','H','Z',''].filter(t=>TY[t]).map(t=>`<tr><td><span class="jy-pr" style="--pc:${JYT[t][1]}">${JYT[t][0]}</span></td><td>${TY[t].d} / ${TY[t].n}</td><td>${bar(TY[t].d,TY[t].n)}</td></tr>`).join('')}</tbody></table>`:''}`};
  // Riskler: Blocker and long waiting items as counts per application
  S.rk=()=>{const cnt=L=>AP.map(a=>[a,L.filter(x=>jrrApp(x)===a).length]).filter(([,n])=>n).map(([a,n])=>`${JRP[a][0]} ${n}`).join(', ');
    const BK=D.bk,LW=D.open.filter(x=>D.still(x)>30);
    return `<h5 class="jym-h">Engelleyici ve uzun bekleyen maddeler</h5>
    <div class="jym-bs">${jymBig(BK.length,'engelleyici (Blocker) madde Test\'e geçmedi','#f87171')}${jymBig(LW.length,'madde 30 günden uzun süredir ilerlemiyor','#fbbf24')}</div>
    <p class="jym-l">${BK.length?`Engelleyici maddeler: ${cnt(BK)}. `:''}${LW.length?`Uzun bekleyenler: ${cnt(LW)}. `:''}${BK.length||LW.length?'Bu maddeler go-live\'a yetişmezse kapsam dışında kalır.':'Engelleyici ya da uzun bekleyen madde yok.'}</p>`};
  // Kapasite: per role, no names (managers and directors are not counted, as İş yükü); difficulty: unscored = 1
  S.kp=()=>{const z=x=>(typeof jrZn==='function'&&jrZn(x.key))||1,mg=n=>typeof jtMgr==='function'&&jtMgr(n);
    const role=(f,L)=>{const ppl=new Set(),M=L.filter(x=>[].concat(x[f]||[]).some(n=>n&&!mg(n)));for(const x of M)for(const n of [].concat(x[f]||[]))if(n&&!mg(n))ppl.add(n);const pt=M.reduce((s,x)=>s+z(x),0);return [ppl.size,M.length,pt]};
    const TT=its.filter(x=>/^(TEST|UAT)$/i.test(x.status)),tn=typeof JT_TEST!=='undefined'?JT_TEST.length:0;
    const rows=[['Yazılım',...role('dev',its)],['Analiz',...role('analyst',its)],['Test',tn,TT.length,TT.reduce((s,x)=>s+z(x),0)]];
    const TS=typeof JIRA_TESTS!=='undefined'?JIRA_TESTS:{},ik=new Set(its.map(x=>x.key)),at=Object.values(TS).filter(r=>ik.has(r.key)&&(r.runs||[]).some(u=>u.by==='Atlas'||u.kaynak==='atlas')).length,ad=Object.values(TS).filter(r=>ik.has(r.key)&&r.doc).length;
    return `<table class="jy-t jy-oz jrr-t"><thead><tr><th>Rol</th><th>Kişi</th><th>Madde</th><th title="Maddelerin zorluk puanı toplamı (1, 2, 3, 5, 8, 13); puanı olmayan madde 1 sayılır">Yük (puan)</th><th>Kişi başına</th></tr></thead><tbody>
    ${rows.map(([r,p,n,pt])=>`<tr><td>${r}</td><td>${p||'–'}</td><td>${n}</td><td>${pt}</td><td>${p?Math.round(pt/p):'–'}</td></tr>`).join('')}</tbody></table>
    <p class="jym-n"><b>Yük (puan):</b> o roldeki maddelerin zorluk puanlarının toplamıdır. Zorluk puanı her maddeye işin büyüklüğüne göre 1, 2, 3, 5, 8 ya da 13 olarak verilir (Jira > Ekip'teki puan); puanı henüz verilmemiş madde 1 sayılır. Birden çok kişide olan madde rol başına bir kez sayılır.
    <b>Kişi başına:</b> yük ÷ kişi sayısı. <b>Test satırı:</b> Test ve UAT aşamasındaki maddeler; kişi sayısı test ekibidir.</p>
    <div class="jym-bs">${jymBig(at,'madde Atlas ile test edildi','#22d3ee')}${jymBig(ad,'maddenin dokümantasyonu Atlas ile yazıldı','#c4b5fd')}</div>`};
  // Ek: the releases of the scope's period and their main screens (jyPubDays)
  S.ek=()=>{const PDL=typeof jyPubDays==='function'?jyPubDays(sc).PDL.filter(([,o])=>o.rel.size):[];
    return PDL.length?`<table class="jy-t jy-oz jrr-t jym-e"><thead><tr><th>Gün</th><th>Uygulama</th><th>Başlıca ekranlar</th></tr></thead><tbody>${PDL.map(([d,o])=>`<tr><td>${jrrD(d)}${d>now?' <i class="jy-kd">planlı</i>':''}</td><td>${[...o.rel].map(a=>esc((JRP[a]||[a])[0])).join(', ')}</td><td>${P&&d===P.live?'Kapsamın tüm ekranları':o.s.length?esc(o.s.slice(0,5).join(', '))+(o.s.length>5?` <i class="jy-kd">+${o.s.length-5}</i>`:''):'–'}</td></tr>`).join('')}</tbody></table>`:'<p class="sor-nt">Bu dönemde canlıya çıkış verisi yok.</p>'};
  // Değerlendirme (taslak): Claude's 3-5 points, a draft the person corrects before the board; only once asked (the window's button), in the
  // PDF only when written
  if(pdf?e&&e.deg:e)S.deg=()=>jymEval(e);
  const off=jrrOff('y'),V=JYM_SECS.filter(([id])=>S[id]&&!off.has(id));
  return `${pdf?'':jrrChips('y',JYM_SECS,ctx)}<div class="jrr-r jym">${V.length?V.map(([id,t],i)=>jymSec(i+1,t,S[id]())).join(''):'<p class="sor-nt">Bütün bölümler kapalı.</p>'}</div>`}
function jymEval(e){const L=e&&e.deg?String(e.deg).split(/\n+/).map(s=>s.replace(/^\s*(?:[-•]|\d+[.)])\s*/,'').trim()).filter(Boolean):[];
  return !e?(SOR_API?'<p class="sor-nt">Değerlendirme bekleniyor.</p>':'<p class="sor-nt">Değerlendirme yalnız sunucudaki sayfada yazılır.</p>'):e.bek?'<p class="sor-nt">Değerlendirme bekleniyor.</p>'
    :e.degh?`<p class="sor-nt err">${esc(e.degh)}</p>`:`${L.length>1?`<ul class="jym-ul">${L.map(s=>`<li>${esc(s)}</li>`).join('')}</ul>`:`<div class="sor-ct">${esc(e.deg)}</div>`}<p class="jym-n">Claude taslağıdır; kurula sunulmadan önce gözden geçirilir.</p>`}
function jymAsk(sc,then){if(!SOR_API)return;JYM_DEG[sc]={bek:1};
  sorAsk(`${sc} kapsamı için yönetim kuruluna 3-5 maddelik değerlendirme ve öneri taslağı yaz: sonuç, riskler, karar gerektiren konular. Kişi adı ve teknik terim kullanma; maddeleri ayrı satırlarda "- " ile başlat.`,[],false,undefined,
    o=>{JYM_DEG[sc]=o.hata?{degh:o.hata}:{deg:o.yanit||'',sn:o.sn};then(JYM_DEG[sc])})}
// typed in Claude'a sor: the Rapor window opens with this report (jira_rapor.js rpOpen; no chip, user's decision, 16.11.2026)
SOR_CHIPS.push({re:/^\s*yönetim raporu(nu)?(\s+(çıkar|hazırla|ver|göster|oluştur|aç))?\s*[.!?]*\s*$/i,f:()=>rpOpen('y')});
// PDF indir: the shown sections on light A4 pages (jrrPrint), the file Atlas_Yonetim-raporu_<scope>_<day>
function jymPdfSc(sc){if(!sc)return;const e=JYM_DEG[sc]&&JYM_DEG[sc].deg?JYM_DEG[sc]:null,d=new Date();
  jrrPrint(`Atlas · Yönetim raporu · ${sc} · ${d.toLocaleDateString('tr-TR')} ${d.toTimeString().slice(0,5)}`,`Yönetim raporu · ${sc}`,jymBody(sc,true,e),`Atlas_Yonetim-raporu_${sc.replace(/\s+/g,'-')}_${dayNow()}`,'jym-pr')}
