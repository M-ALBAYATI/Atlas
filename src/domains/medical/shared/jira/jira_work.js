// ---------- Ekip > İş yükü: load per person (analysts, developers) as difficulty points (an unscored item counts 1) split by project.
// One view, by scope (user's decision, 13.11.2026): every item of the selected scope in the person's field, finished or open. The former "Anlık" view
// (only the items still open) was removed: with most of the scope done, a few open items read as an overload against a small average.
// The role average is a line, well above it = heavy, no item = idle. Managers / directors (jtMgr) are listed by count only and kept out of the average.
// Clicking a name lists that person's items of the current view in Maddeler.
let jtWlOpen=false,jtWlLast={};     // jtWlLast: role -> people of the last render, for the ⓘ card
// the stages where an item is on that role's desk (still open there): the open count in a row's hint
const JT_WS=Object.fromEntries(Object.entries(JT_STG).map(([r,L])=>[r,{test:s=>L.includes(s)}]));     // from the one stage table (JT_STG, jira.js)
// an item is put off by moving it to a later scope: it then leaves this scope's list, so nothing here looks for it (no comment search)
// stages where someone is working on it now (Planning, Waiting for ... and To Do are queues, waiting there is not a warning)
const JT_ACT={test:s=>Object.values(JT_STG).flat().includes(s)&&!JT_Q.includes(s)};
JR_INFO.work=()=>{const D=jtWlLast.dev,W=D?D.W:[],avg=W.length?W.reduce((s,p)=>s+p.zf,0)/W.length:0,p=W.slice().sort((a,b)=>b.zf-a.zf)[0];
  return jrCard('İş yükü',[
    ['Ne sayılıyor','<div>Seçili kapsamda kişinin alanındaki (Analist, Developer) bütün maddeler; tamamlananlar da sayılır.</div>'+'<div class="tpn">Declined maddeler sayılmaz; kapsamı ileri alınan madde bu kapsamın listesinden çıkar. Müdür ve direktör listelenmez, maddeleri ortalamaya girmez.</div>'],
    ['Formül','<div>Seçili kapsamın maddeleri. Yük = sayılan maddelerin zorluk puanı toplamı (puansız madde 1).</div><div>Kapasite = rol ortalaması × unvan katsayısı (Analist Yazılımcı 1,3 · Yazılım Uzmanı 1,2 · Uzman Yardımcısı 1,0 · Stajyer 0,9). Çubuktaki çizgi kişinin kapasitesidir.</div>'+'<div>Seviye = yük ÷ kapasite (Developer):</div>'+JT_LV.map((l,i)=>jrIr(`<span class="jw-tag jw-lv" style="--lv:${l[3]}">${l[2]}</span>`,i===4?'sayılan maddesi yok':i===3?'0,8 katın altı':i===0?'1,5 kat ve üstü':`${jtN(l[0])} – ${jtN(JT_LV[i-1][0])} kat`)).join('')],
    ['Dikkat satırı','<div>Blocker, High ya da hasta güvenliği kritik madde aktif aşamada (Analiz, Geliştirme, Test, UAT) 14+ gün; geliştirme döneminin son haftasından sonra hâlâ analiz ya da geliştirmede olan madde; Aşırı seviyedeki kişi. Planning, Waiting for …, Low ve ertelenen maddeler uyarı vermez.</div>'],
    ['Analist','<div>Analistlerin projeleri farklı büyüklükte olduğu için seviye ve ortalama hesaplanmaz; çubukta maddelerin projelere dağılımı gösterilir.</div>'],
    (()=>{const sm=Object.entries(jtWlLast).filter(([r,d])=>r!=='an'&&d.W.length&&d.W.length<=3).map(([,d])=>d);return sm.length&&['Not',`<div class="tpn">${sm.map(d=>`${d.t}: ${d.W.length} kişi`).join(', ')}; kişi sayısı az olduğu için ortalama yanıltıcı olabilir.</div>`]})(),
    p&&avg&&['Örnek',`<div>${esc(p.n)} (${D.t}): ${p.op.length} madde, ${p.z} puan; kapasite ${jtN(avg.toFixed(1))} × ${jtN(p.f)} = ${jtN((avg*p.f).toFixed(1))} → ${jtN((p.zf/avg).toFixed(1))} kat, ${jtLv(p.zf,p.op.length,avg)[2]}</div>`]])};
// load level = the person's load / capacity (role average x title factor): [lowest ratio, key, label, colour]; Boşta = nothing open
const JT_LV=[[1.5,'as','Aşırı','#f87171'],[1.2,'yu','Yüksek','#fb923c'],[.8,'no','Normal','#cbd5e1'],[0,'du','Düşük','#60a5fa'],[-1,'bo','Boşta','#94a3b8']];
const jtLv=(z,n,avg)=>!n?JT_LV[4]:!avg?JT_LV[2]:JT_LV.find(l=>z/avg>=l[0]);
const JT_WR=[['dev','Developer','var(--n1)'],['an','Analist','var(--n2)']];
function jtWork(roles){const T=typeof JIRA_T!=='undefined'?JIRA_T:{},now=dayNow(),byK=Object.fromEntries((typeof JIRA!=='undefined'?JIRA.items:[]).map(x=>[x.key,x]));
  const dd=a=>Math.round((new Date(now)-new Date(a))/864e5),zv=k=>jrZn(k)||1,att=[],str=[];     // att: [rank, kind, html], str: structural notes
  // one block per role: every scope item of the person; the warnings and notes come from it too;
  // a manager / director (jtMgr) is not listed and their items count for no one's load or average
  const blk=(r,t,c)=>{
    const P=Object.entries(roles[r]).filter(([n])=>!JT_OUT.includes(n)&&!jtMgr(n)).map(([n,o])=>{const all=o.items,open=all.filter(([k])=>JT_WS[r].test(jtSt(k))),op=all,ap={};
      for(const [k,a] of op)ap[a]=(ap[a]||0)+zv(k);const z=op.reduce((s,[k])=>s+zv(k),0),f=jtKf(n)||1;return {n,op,open,ap,z,f,zf:z/f,m:jtMgr(n)}});     // f: title factor (as in Performans), zf: load per unit of capacity
    if(!P.some(p=>p.op.length))return '';
    const W=P.filter(p=>!p.m);jtWlLast[r]={t,W};const pj=r==='an',avg=W.length?W.reduce((s,p)=>s+(pj?p.z:p.zf),0)/W.length:0,mx=Math.max(1,...P.map(p=>p.z),...W.map(p=>pj?0:avg*p.f));     // avg: title-adjusted role average (analysts: plain)
    P.sort((a,b)=>b.z-a.z||b.op.length-a.op.length||a.n.localeCompare(b.n,'tr'));
    // analysts each own different projects (CM is the biggest), so they get no level / average: their bar is read by its project slices
    for(const p of W){p.lv=pj?null:jtLv(p.zf,p.op.length,avg);p.hi=!!p.lv&&p.lv[1]==='as';p.idle=!!p.lv&&p.lv[1]==='bo'}
    W.filter(p=>p.hi).forEach(p=>att.push([2,'hi',`<b>${esc(p.n)}</b> (${t}): ${p.z} puan, unvanına göre kapasitesinin ${jtN((p.zf/avg).toFixed(1))} katı`]));
    const idle=W.filter(p=>p.idle);if(idle.length)str.push(`Boşta (${t}): ${idle.map(p=>esc(p.n)).join(', ')}`);
    if(r==='dev'){// one person holds every item of a project / module in the scope (3 or more items)
      const by={};for(const p of W)for(const [k,a] of p.op){const x=byK[k]||{};for(const g of [(JRP[a]||[a])[0],x.module].filter(Boolean)){const o=by[g]=by[g]||{p:new Set(),n:new Set()};o.p.add(p.n);o.n.add(k)}}
      for(const [g,o] of Object.entries(by))if(o.p.size===1&&o.n.size>=3)str.push(`${esc(g)}: ${o.n.size} madde tek kişide (${esc([...o.p][0])})`)}
    const row=p=>`<div class="jw-r${p.lv?` jw-l-${p.lv[1]}`:''}${p.m?' jw-m':''}"${p.lv?` style="--lv:${p.lv[3]}"`:''}><a href="#" class="jw-n" data-jw="${r}" data-jwm="0" data-jn="${esc(p.n)}" title="${esc(p.n)}: kapsamdaki maddeler">${esc(p.n)}</a>
      <span class="jw-b"><span class="jw-f" style="width:${Math.round(100*p.z/mx)}%">${Object.entries(p.ap).sort((a,b)=>b[1]-a[1]).map(([a,z])=>`<i style="flex:${z} 1 0;--pc:${(JRP[a]||['','var(--mute)'])[1]}" title="${esc((JRP[a]||[a])[0])}: ${z} puan"></i>`).join('')}</span>${!p.m&&!pj&&avg?`<b class="jw-avg" style="left:${(100*avg*p.f/mx).toFixed(1)}%" title="Kapasite: ortalama ${jtN(avg.toFixed(1))} × unvan ${jtN(p.f)} = ${jtN((avg*p.f).toFixed(1))} puan"></b>`:''}</span>
      <span class="jw-v" title="${p.open.length} açık, ${p.op.length-p.open.length} tamamlanan ya da sonraki aşamada">${p.m?`${p.op.length} madde`:`<b>${p.z}</b> · ${p.op.length} madde`}</span>${p.lv?`<span class="jw-tag jw-lv" aria-label="${avg?jtN((p.zf/avg).toFixed(1))+' kat kapasite':''}">${p.lv[2]}</span>`:pj&&!p.m&&p.op.length?(([a])=>`<span class="jw-tag jw-lv" style="--lv:${(JRP[a]||['','var(--mute)'])[1]}">${esc((JRP[a]||[a])[0])}</span>`)(Object.entries(p.ap).sort((x,y)=>y[1]-x[1])[0]):'<span class="jw-tag"></span>'}</div>`;
    return `<div class="jw-c" style="--neon:${c}"><h4>${t}<span>${pj?(o=>Object.entries(o).sort((a,b)=>b[1]-a[1]).map(([a,z])=>`${esc((JRP[a]||[a])[0])} ${z}`).join(' · '))(W.reduce((o,p)=>{for(const a in p.ap)o[a]=(o[a]||0)+p.ap[a];return o},{})):`ort. ${jtN(avg.toFixed(1))} · unvana göre`}</span></h4>${P.map(row).join('')||'<p class="jt-note">Kimse yok</p>'}</div>`};
  const blocks=JT_WR.map(([r,t,c])=>blk(r,t,c));
  // waiting that needs a look: Blocker / High or patient-safety critical items 14+ days in an active stage; and, from the last week of the
  // scope's development window on, items still in analysis or development. Queues, Low priority, put-off items and managers' items are left out.
  const J=typeof JIRA!=='undefined'?JIRA:{items:[]},{scope}=jrScope(J),S=(typeof PUBS!=='undefined'?PUBS:[]).find(p=>p.sc===scope),pr=k=>(typeof JYP!=='undefined'&&JYP[(T[k]||{}).p]||[2])[0];
  const late=S&&S.dev&&dd(S.dev[1])>=-7,crit=[],gl=[];
  for(const x of J.items){if((!jtF.all&&x.publish!==scope)||!JT_ACT.test(x.status)||pr(x.key)===3||jtMgr(x.assignee||''))continue;const t=T[x.key]||{},d=t.s?dd(t.s):0;
    if((pr(x.key)<=1||typeof hgKi==='function'&&hgKi(x.key))&&d>=14)crit.push([x,d]);
    if(late&&[...JT_STG.an,...JT_STG.dev].includes(x.status)&&!JT_Q.includes(x.status))gl.push([x,d])}
  const ks=L=>L.sort((a,b)=>b[1]-a[1]).slice(0,3).map(([x,d])=>jrKey(x.key,` style="--pc:${(JRP[[].concat(x.app)[0]]||['','var(--n1)'])[1]}" title="${esc(jtTip(x.key))} · ${d} gündür ${esc(x.status)}"`)).join(' ')+(L.length>3?` <span class="jw-more">+${L.length-3}</span>`:'');
  if(gl.length)att.push([0,'gl',`Go-live ${S.live.split('-').reverse().join('.')}: ${gl.length} madde hâlâ analizde ya da geliştirmede ${ks(gl)}`]);
  if(crit.length)att.push([1,'old',`Öncelikli / kritik ${crit.length} madde 14+ gündür aynı aşamada ${ks(crit)}`]);
  att.sort((a,b)=>a[0]-b[0]);
  const ic={hi:'▲',gl:'⚑',old:'⏱'},top=att.slice(0,4);
  return `<details class="jw"${jtWlOpen?' open':''}><summary>İş yükü${jrInfo('work')}<span class="jw-sum">${top.length?`${top.length} dikkat`:''}</span></summary>
    ${top.length?`<ul class="jw-att">${top.map(([,k,h])=>`<li class="jw-a-${k}"><i>${ic[k]}</i>${h}</li>`).join('')}</ul>`:''}${str.length?`<p class="jw-str">${str.join(' · ')}</p>`:''}<div class="jw-g jw-g2">${blocks.join('')}</div></details>`}
function jtWorkOn(sec){const d=sec.querySelector('details.jw');if(!d)return;d.ontoggle=()=>{jtWlOpen=d.open};  sec.querySelectorAll('a[data-jw]').forEach(a=>a.onclick=e=>{e.preventDefault();e.stopPropagation();const r=a.dataset.jw,n=a.dataset.jn;
    const J=typeof JIRA!=='undefined'?JIRA:{items:[]},{scope}=jrScope(J),f={an:'analyst',dev:'dev',test:'test'}[r];
    const ks=J.items.filter(x=>(jtF.all||x.publish===scope)&&x.status!=='Declined'&&[].concat(x[f]||[]).some(v=>String(v).replace(/\s*\(.*$/,'').trim()===n)&&(a.dataset.jwm!=='1'||JT_WS[r].test(x.status))).map(x=>x.key);
    history.pushState(null,'',location.hash);jrF.from=true;jrF.q=n;jrF.ks=ks;go('jira');scrollTo(0,0)})}
