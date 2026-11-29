// ======================================================================================================================
// domains/medical/cmadmin/web/cmadmin.js: CM Admin (CmWebAdminPresentation Angular + WebApi ASP.NET Core) part of the map. codemap.py puts it in place of its
// "@web:cmadmin/cmadmin.js" mark in web/shell.html (one HTML file, same <script>). Uses the shared code (go, render, flow, sch, nav, fo, typed ...) and
// registers itself through app(), SCH, HOOK; the shared code never names CM Admin. Its "Dış bağlantılar" and "Zamanlanmış işler" tabs
// (bra, joba) are web/core/bridge.js's view on the rows of domains/medical/cmadmin/code/bridge.py.
// ======================================================================================================================

// ---------- CM Admin entity / table map: screen (Angular component) <- service <- API action <- Application <- Repository <- proc <- table
// D.AD: C [[component, title]], S / A / U / D / P names, T [[SCHEMA.TABLE, schema, entity, mapping file:line, cols [[prop, col, key]],
// rels [[nav, one|many, FK, target table, at]], view]], CS component -> services, SA service -> API, AU API -> Application, AR API -> Repository,
// UD Application -> Repository, XT 'a1' / 'u1' / 'd1' -> [[table, W|R]] (what a method reaches itself), XP 'd1' -> procs, PT proc -> [[table, W|R]]
let AD=null;onData('ad',()=>{AD=D.AD||null;ADG=null;ADU=null});     // D.AD comes with the data file
let adMode='ent',adSel=null,adView=null,adPin=null,adKey='';
const adF={q:'',mode:'',cap:60,sch:''};
const adShort=s=>String(s).replace(/^[\w.]+:/,'');
const adKey_=()=>adMode+'|'+(adMode==='ent'?adSel:adView);     // a change of this drops the pinned chain
const adNo='<p class="note">CM Admin verisi yok.</p>';
// one graph over string ids c1 s2 a3 u4 d5 p6 t7: forward (screen -> table) and reverse; m = W / R on the edges into a table
let ADG=null;
function adG(){if(ADG)return ADG;const F={},R={},add=(x,y,m)=>{(F[x]=F[x]||[]).push([y,m||'']);(R[y]=R[y]||[]).push([x,m||''])};
  const each=(M,a,b)=>{for(const k in M)for(const v of M[k])add(a+k,b+v)};
  each(AD.CS,'c','s');each(AD.SA,'s','a');each(AD.AU,'a','u');each(AD.AR,'a','d');each(AD.UD,'u','d');
  for(const k in AD.XT)for(const [t,m] of AD.XT[k])add(k,'t'+t,m);
  for(const k in AD.XP)for(const p of AD.XP[k])add(k,'p'+p);
  for(const p in AD.PT)for(const [t,m] of AD.PT[p])add('p'+p,'t'+t,m);
  return ADG={F,R}}
const adName=id=>{const k=id[0],i=+id.slice(1);return k==='c'?AD.C[i][1]||AD.C[i][0]:k==='t'?AD.T[i][0]:k==='p'?AD.P[i]:adShort(AD[{s:'S',a:'A',u:'U',d:'D'}[k]][i])};
const adFull=id=>{const k=id[0],i=+id.slice(1);return k==='c'?AD.C[i][0]:k==='t'?AD.T[i][0]:k==='p'?AD.P[i]:AD[{s:'S',a:'A',u:'U',d:'D'}[k]][i]};
// tables a node reaches downstream (screen mode, Ctrl K pins): Map(table index -> W|R)
function adTabs(id){const {F}=adG(),out=new Map(),seen=new Set([id]),q=[id];
  while(q.length){const x=q.shift();for(const [y,m] of F[x]||[]){if(y[0]==='t'){const t=+y.slice(1);if(out.get(t)!=='W')out.set(t,m||'R');continue}if(!seen.has(y)){seen.add(y);q.push(y)}}}return out}
function ade(){
  const sec=$('#v-ade');
  if(!AD||!AD.T){sec.innerHTML=adNo;return}
  const T=AD.T,byT=new Map(T.map((t,i)=>[t[0],i])),byE=new Map(T.filter(t=>t[2]).map(t=>[t[2],byT.get(t[0])])),{F,R}=adG();
  const used=new Set(Object.keys(R).filter(k=>k[0]==='t').map(k=>+k.slice(1)));
  if(adSel==null){let b=0,bn=-1;T.forEach((t,i)=>{const n=(R['t'+i]||[]).length;if(n>bn){bn=n;b=i}});adSel=b}
  if(adView==null){let b=0,bn=-1;AD.C.forEach((c,i)=>{const n=adTabs('c'+i).size;if(n>bn){bn=n;b=i}});adView=b}
  const tOk=x=>!adF.sch||T[x][1]===adF.sch;
  if(adMode==='ent'&&!tOk(adSel)){const i=T.findIndex((x,j)=>tOk(j)&&used.has(j));if(i>=0)adSel=i}
  const t=T[adSel],CAP=adF.cap||Infinity,q=lc(adF.q.trim()),schs=[...new Set(T.map(x=>x[1]))].filter(Boolean).sort();
  const clist=AD.C.map((c,i)=>i).filter(i=>(AD.CS[i]||[]).length).sort((a,b)=>AD.C[a][1].localeCompare(AD.C[b][1],'tr'));
  sec.innerHTML=`<div class="bar"><span class="fm-vw" role="group" aria-label="Yön"><button data-m="ent" class="${adMode==='ent'?'on':''}">Tablo → Ekran</button><button data-m="scr" class="${adMode==='scr'?'on':''}">Ekran → Tablo</button></span>
    ${adMode==='ent'?`<input type="text" id="adin" list="adl" placeholder="Tablo ya da entity seç…" value="${esc(t[0])}"><datalist id="adl">${T.filter((x,j)=>tOk(j)).map(x=>`<option value="${esc(x[0])}">${esc(x[2]||'')}</option>`).join('')}${T.filter((x,j)=>x[2]&&tOk(j)).map(x=>`<option value="${esc(x[2])}">${esc(x[0])}</option>`).join('')}</datalist>`
      :`<input type="text" id="advi" list="advl" placeholder="Ekran seç…" value="${esc(AD.C[adView][1]||AD.C[adView][0])}"><datalist id="advl">${clist.map(i=>`<option value="${esc(AD.C[i][1]||AD.C[i][0])}">${esc(AD.C[i][0])}</option>`).join('')}</datalist>`}
    <select id="adsch">${fo('','Tüm şemalar',adF.sch)}${schs.map(x=>fo(x,x,adF.sch)).join('')}</select>
    <input type="text" id="adq" placeholder="API aksiyonu ara…" value="${esc(adF.q)}">${modeSel('admode',adF.mode)}
    <select id="adcap">${[30,60,150,0].map(n=>fo(n,n?`Sütun başına ${n}`:'Sınırsız',adF.cap)).join('')}</select>${clrBtn('adclr')}
    ${legend}</div><div class="schwrap"><div class="card" id="adf"></div><div class="card side" id="ads"></div></div>
    `;
  sec.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{adMode=b.dataset.m;ade()});
  typed('adq',v=>adF.q=v);$('#admode').onchange=x=>{adF.mode=x.target.value;ade()};$('#adcap').onchange=x=>{adF.cap=+x.target.value;ade()};
  $('#adsch').onchange=x=>{adF.sch=x.target.value;ade()};
  $('#adclr').onclick=()=>{Object.assign(adF,{q:'',mode:'',cap:60,sch:''});adPin=null;ade()};
  if($('#adin'))$('#adin').onchange=x=>{const v=x.target.value.trim(),i=byT.has(v)?byT.get(v):byT.has(v.toUpperCase())?byT.get(v.toUpperCase()):byE.get(v);if(i!=null){adSel=i;ade()}};
  if($('#advi'))$('#advi').onchange=x=>{const v=x.target.value.trim(),i=AD.C.findIndex(c=>c[1]===v||c[0]===v);if(i>=0){adView=i;ade()}};
  // the chain: walk from the table up (Tablo → Ekran) or from the screen down (Ekran → Tablo); an API action filtered out by the search
  // stops the walk there, the W / R filter applies to the edges into a table
  const mOk=m=>!adF.mode||m===adF.mode,aOk=id=>id[0]!=='a'||!q||qHit(q,AD.A[+id.slice(1)]);
  const nodes=new Map(),links=[],ln=new Set(),L2=(a,b,m)=>{const k=a+'>'+b;if(!ln.has(k)){ln.add(k);links.push({a,b,m})}};
  const mark=(id,m)=>{if(nodes.get(id)!=='W')nodes.set(id,m||'R')};
  if(adMode==='ent'){
    const tid='t'+adSel;nodes.set(tid,'');let front=[];
    for(const [x,m] of R[tid]||[])if(mOk(m)&&aOk(x)){mark(x,m);L2(x,tid,m);front.push(x)}
    while(front.length){const nx=[];for(const y of front)for(const [x] of R[y]||[]){if(!aOk(x))continue;const m=nodes.get(y);L2(x,y,m);if(!nodes.has(x))nx.push(x);mark(x,m)}front=[...new Set(nx)]}
  }else{
    const cid='c'+adView,seen=new Set([cid]),E=[];let front=[cid];
    while(front.length){const nx=[];for(const x of front)for(const [y,m] of F[x]||[]){if(!aOk(y))continue;if(y[0]==='t'&&(!mOk(m)||!tOk(+y.slice(1))))continue;E.push([x,y,m]);if(!seen.has(y)&&y[0]!=='t'){seen.add(y);nx.push(y)}}front=nx}
    // keep only what reaches a table; a node's mark is the strongest it passes on (W over R)
    const keep=new Map();for(const [x,y,m] of E)if(y[0]==='t')keep.set(y,keep.get(y)==='W'?'W':m||'R');
    let ch=true;while(ch){ch=false;for(const [x,y] of E)if(keep.has(y)){const m=keep.get(y);if(!keep.has(x)||keep.get(x)!=='W'&&m==='W'){keep.set(x,m);ch=true}}}
    for(const [x,y,m] of E)if(keep.has(x)&&keep.has(y))L2(x,y,y[0]==='t'?m||'R':keep.get(y));
    for(const [k,m] of keep)nodes.set(k,k===cid?'':m)}
  const mk=m=>m==='W'?'var(--w)':m==='R'?'var(--r)':'';
  const COLS=[['c','Ekran (Angular bileşeni)'],['s','Angular servisi'],['a','API aksiyonu (WebApi)'],['u','Application'],['d','Repository'],['p','Prosedür'],['t','Tablo']];
  const ids=k=>[...nodes].filter(([id])=>id[0]===k).sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||adName(x[0]).localeCompare(adName(y[0]),'tr')).slice(0,CAP);
  const tipOf=(id,m)=>{const k=id[0],i=+id.slice(1);
    return k==='c'?`<b>${esc(AD.C[i][1])}</b><br>${esc(AD.C[i][0])}`:k==='t'?`<b>${esc(T[i][0])}</b>${T[i][2]?'<br>entity '+esc(T[i][2]):''}${T[i][6]?'<br>görünüm (ToView, salt okunur)':''}`
      :`${esc(adFull(id))}${m==='W'?'<br>yazıyor':m==='R'?'<br>okuyor':''}`};
  const cols=COLS.map(([k,title])=>({k,title,nodes:ids(k).map(([id,m])=>({id,label:adName(id),mark:id===(adMode==='ent'?'t'+adSel:'c'+adView)?'var(--hl)':k==='s'||k==='c'?'':mk(m),title:tipOf(id,m),
    onclick:k==='c'?()=>{adView=+id.slice(1);adMode='scr';ade()}:k==='t'?()=>{adSel=+id.slice(1);adMode='ent';ade()}:null}))})).filter(c=>c.k!=='p'||c.nodes.length);
  const empty=adMode==='ent'?!(R['t'+adSel]||[]).length:!nodes.size;
  if(empty)$('#adf').innerHTML=`<p class="note">${adMode==='ent'?'Bu tabloyu okuyan / yazan CM Admin kodu bulunamadı.':'Bu ekrandan tabloya giden bir zincir bulunamadı.'}</p>`;
  else{const k=adKey_();if(k!==adKey){adKey=k;adPin=null}
    flow($('#adf'),cols,links,{colW:205,gap:46,pin:true,pinned:adPin,onpin:id=>{adPin=id}})}
  let h='';
  if(adMode==='ent'){
    const ws=(R['t'+adSel]||[]).filter(x=>x[1]==='W').length,rs=(R['t'+adSel]||[]).length-ws,sg=SCH.ad&&SCH.ad.S.t.indexOf(t[0]);
    const rel=sg!=null&&sg>=0?[...SCH.ad.nb[sg].entries()].sort((a,b)=>b[1].fk-a[1].fk||b[1].n-a[1].n):[];
    const jc=new Set(rel.flatMap(([,o])=>o.pairs.map(p=>p[0]))),bare=t[0].split('.').pop(),cmi=D.T.indexOf(bare);
    h=`<h3>${esc(t[0])} <span style="color:var(--mute);font-weight:400">· ${esc(t[1]||'şema yok')}</span></h3>${rel.length?`<span class="lnk2" data-sch="${esc(t[0])}">tablo ilişkileri (şema) →</span> `:''}${cmi>=0?`<span class="lnk2" data-cm="${cmi}" title="CM'de bu tabloyu kullanan ekranlar ve prosedürler">CM'de bu tablo →</span>`:''}
      <div class="fm-info" style="margin:0"><dl><dt>Entity</dt><dd>${t[2]?`<code>${esc(t[2])}</code>`:'— (elle yazılmış SQL ya da prosedür)'}${t[6]?' · görünüm (ToView, salt okunur)':''}</dd><dt>Eşleme</dt><dd>${t[3]?`<code>${esc(t[3])}</code>`:'—'}</dd>
      <dt>Yazan / okuyan</dt><dd>${ws} metot / prosedür yazıyor, ${rs} okuyor</dd></dl></div>
      <h3 style="margin-top:12px">İlişkiler (${rel.length})</h3>${rel.slice(0,60).map(([o,v])=>{const j=byT.get(SCH.ad.S.t[o]);return `<div class="rel"${j!=null?` data-t="${j}"`:''}><b>${esc(SCH.ad.S.t[o])}</b> ${v.fk?'<span style="color:var(--w)">FK</span>':''} <span style="color:var(--mute)">${v.n} kullanım</span><br>${v.pairs.slice(0,4).map(([x,y,k,n,d])=>`<code>${esc(x)} ${k==='fk'?(d==='->'?'→':'←'):'='} ${esc(y)}</code>`).join(' · ')}</div>`}).join('')||'<div class="sm-meta">İlişki bulunamadı.</div>'}
      ${(t[5]||[]).length?`<h3 style="margin-top:12px">EF gezinme özellikleri (${t[5].length})</h3>${t[5].map(r=>`<div class="rel"${byT.has(r[3])?` data-t="${byT.get(r[3])}"`:''}><b>${esc(r[0])}</b> <span style="color:var(--mute)">${r[1]==='many'?'çok (HasMany)':'tek (HasOne)'}</span>${r[3]?` → <span class="lnk2">${esc(r[3])}</span>`:''}${r[2]?`<br><code>FK ${esc(r[2])}</code>`:''}<div class="sm-meta">${esc(r[4]||'')}</div></div>`).join('')}`:''}
      <h3 style="margin-top:14px">Kolonlar (${t[4].length}) <span style="color:var(--mute);font-weight:400">· turuncu = anahtar / ilişkide</span></h3>
      <div class="colgrid">${t[4].map(([p,c,k])=>`<span class="${k||jc.has(c)?'j':''}" title="${esc(p)}">${p&&p.toUpperCase()!==c?esc(p)+' → ':''}${esc(c)}</span>`).join('')||'<span>kolon bilgisi yok</span>'}</div>`;
  }else{
    const vt=adTabs('c'+adView),c=AD.C[adView];
    h=`<h3>${esc(c[1]||c[0])}</h3><div class="sm-meta">${esc(c[0])} · ${(AD.CS[adView]||[]).length} servis metodu</div>
      <h3 style="margin-top:12px">Ulaştığı tablolar (${vt.size})</h3>${[...vt].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||T[x[0]][0].localeCompare(T[y[0]][0])).map(([x,m])=>`<div class="rel" data-t="${x}"><span class="tc ${m}">${esc(T[x][0])}</span> ${T[x][2]?`<span class="sm-meta">${esc(T[x][2])}</span>`:''}</div>`).join('')||'<div class="sm-meta">İlişki verisi yok.</div>'}`;
  }
  $('#ads').innerHTML=h;
  $('#ads').querySelectorAll('[data-t]').forEach(d=>d.onclick=()=>{adSel=+d.dataset.t;adMode='ent';ade()});
  $('#ads').querySelectorAll('[data-sch]').forEach(d=>d.onclick=()=>{schUse('ad');const j=S.t.indexOf(d.dataset.sch);if(j>=0)selS=j;go('ads');scrollTo(0,0)});
  $('#ads').querySelectorAll('[data-cm]').forEach(d=>d.onclick=()=>{selTable=+d.dataset.cm;tabPin=null;go('tab');scrollTo(0,0)});
}
// a node -> "Entity / Tablo" on a table it reaches (a written one first) with that node pinned
function adPinTo(id){const ts=[...adTabs(id)].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W'));if(!ts.length)return false;
  adMode='ent';adSel=ts[0][0];Object.assign(adF,{q:'',mode:'',sch:''});adPin=id;adKey=adKey_();return true}

// ---------- CM Admin risk: tables written from the most API actions / screens, Repository methods and procs reached from the most of them
const adRiskF={q:'',cap:30,mode:'w',kind:''};
let ADU=null;
function adUp(id){ADU=ADU||new Map();if(ADU.has(id))return ADU.get(id);const {R}=adG(),a=new Set(),c=new Set(),seen=new Set([id]),q=[id];   // API actions and screens above a node
  while(q.length){const x=q.shift();for(const [y] of R[x]||[]){if(seen.has(y))continue;seen.add(y);if(y[0]==='a')a.add(y);if(y[0]==='c')c.add(y);q.push(y)}}
  const r={a,c};ADU.set(id,r);return r}
function adRisk(){
  const sec=$('#v-risk');
  if(!AD||!AD.T){sec.innerHTML=adNo;return}
  const {R,F}=adG(),q=lc(adRiskF.q.trim()),w=adRiskF.mode==='w';
  // score = what a change would reach: writing API actions count most, then the screens behind them
  let tr=AD.T.map((t,i)=>{const wa=new Set(),ra=new Set(),wc=new Set(),rc=new Set();let wd=0;
    for(const [x,m] of R['t'+i]||[]){if(m==='W')wd++;const u=adUp(x);for(const a of u.a)(m==='W'?wa:ra).add(a);if(x[0]==='a')(m==='W'?wa:ra).add(x);for(const c of u.c)(m==='W'?wc:rc).add(c)}
    const c=new Set([...wc,...rc]);return {id:i,n:t[0],w:wa.size,r:ra.size,wc:wc.size,c:c.size,wd,s:w?wa.size*3+wc.size*2:wa.size*3+ra.size+c.size*2}}).filter(x=>w?x.w:x.w+x.r);
  const one=id=>{const u=adUp(id),tl=[...adTabs(id)],tw=tl.filter(x=>x[1]==='W').length;return {id,k:id[0],n:adName(id),full:adFull(id),a:u.a.size,c:u.c.size,tw,tr:tl.length,s:u.a.size+u.c.size*2+(w?tw*4:0)}};
  let pr=[...(adRiskF.kind!=='p'?AD.D.map((n,i)=>one('d'+i)):[]),...(adRiskF.kind!=='d'?AD.P.map((n,i)=>one('p'+i)):[])].filter(x=>x.tr&&(!w||x.tw));
  const sortCut=xs=>xs.filter(x=>!q||qHit(q,x.full||x.n)).sort((a,b)=>b.s-a.s||a.n.localeCompare(b.n));
  tr=sortCut(tr);pr=sortCut(pr);
  const lvl=(xs,x)=>{const all=xs.length,i=xs.indexOf(x);return i<all*.1?['Yüksek','var(--w)']:i<all*.35?['Orta','#e0a23a']:['Düşük','var(--r)']};
  const rows=(xs,lab,num,title)=>{const mx=Math.max(1,...xs.map(x=>x.s));return xs.slice(0,adRiskF.cap||Infinity).map(x=>{const [lt,lc2]=lvl(xs,x);
    return `<div class="rk-row" data-k="${lab}" data-i="${esc(x.id)}" title="${esc(title(x))}"><b><span class="rk-lv" style="background:${lc2}">${lt}</span>${esc(x.n)}</b><span class="rk-bar"><i style="width:${Math.round(100*x.s/mx)}%;background:${lc2}"></i></span><span class="rk-n">${num(x)}</span></div>`}).join('')||'<p class="note">Uyan yok.</p>'};
  sec.innerHTML=`<div class="bar"><input type="text" id="arq" placeholder="Tablo, Repository metodu ya da prosedür ara…" value="${esc(adRiskF.q)}">
    <select id="arm">${fo('w','Yazma riski (yazılan tablo, yazan metot / prosedür)',adRiskF.mode)}${fo('a','Tüm erişim (okuma dahil)',adRiskF.mode)}</select>
    <select id="ark">${fo('','Repository metotları + prosedürler',adRiskF.kind)}${fo('d','Yalnız Repository metotları',adRiskF.kind)}${fo('p','Yalnız prosedürler',adRiskF.kind)}</select>
    <select id="arc">${[30,60,150,0].map(n=>fo(n,n?`İlk ${n}`:'Hepsi',adRiskF.cap)).join('')}</select>${clrBtn('arclr')}</div>
    <div class="rk"><div class="card"><h3>CM Admin tabloları</h3><div class="sm-meta">${tr.length} tablo</div>${rows(tr,'t',x=>`${x.w} yazan · ${x.r} okuyan · ${x.c} ekran`,x=>`${x.n}: ${x.w} API aksiyonu yazıyor (${x.wd} metot / prosedür), ${x.r} okuyor, ${x.c} ekrandan ulaşılıyor`)}</div>
    <div class="card"><h3>Repository metotları ve prosedürler</h3><div class="sm-meta">${pr.length} metot / prosedür</div>${rows(pr,'d',x=>`${x.a} API · ${x.c} ekran · ${x.tw} tablo`,x=>`${x.full}${x.k==='p'?' (prosedür)':''}: ${x.a} API aksiyonu çağırıyor, ${x.c} ekran, ${x.tw} tabloya yazıyor, ${x.tr-x.tw} tabloyu okuyor`)}</div></div>`;
  typed('arq',v=>adRiskF.q=v);$('#arm').onchange=e=>{adRiskF.mode=e.target.value;render()};$('#ark').onchange=e=>{adRiskF.kind=e.target.value;render()};
  $('#arc').onchange=e=>{adRiskF.cap=+e.target.value;render()};$('#arclr').onclick=()=>{Object.assign(adRiskF,{q:'',cap:30,mode:'w',kind:''});render()};
  sec.querySelectorAll('.rk-row').forEach(r=>r.onclick=()=>{const id=r.dataset.i;
    if(r.dataset.k==='t'){adSel=+id;adMode='ent';Object.assign(adF,{q:'',mode:'',sch:''});adPin=null;go('ade')}
    else if(adPinTo(id))go('ade');scrollTo(0,0)});
}

// ---------- column meanings (domains/medical/cmadmin/web/data/ad_columns.js, domains/medical/cmadmin/code/columns.py): every KLINIK_ADM table, its columns and a short meaning backed by
// CM Admin code (EF mapping -> DTO -> screen label / repository use) or CM code (the CM chat's hand-over); most used tables first, tables no
// code or procedure names, or empty / old in PREPROD (tdWhy), under the list, by schema. Meanings never carry the values a column takes (those come later from PREPROD).
let ADC=null;onData('ad',()=>{ADC=typeof ADCOL!=='undefined'?ADCOL:null});
const acF={q:'',t:'',s:'',d:false},acOpen={},acSchO={};
const ACS={adetiket:'CM Admin etiketi',adkod:'CM Admin kodu',adyorum:'CM Admin yorumu',kod:'CM kodu',etiket:'CM etiketi',yorum:'DDL yorumu',enabiz:'E-Nabız',sor:'Soruldu',yok:'Bulunamadı'};
const acTy=t=>/^(NUMBER|INTEGER|FLOAT)/.test(t)?'n':/CHAR/.test(t)?'s':/^(DATE|TIMESTAMP)/.test(t)?'d':'b';     // type chip colour, as in MM
// source filter as in MM: short groups, CM Admin and CM sides together
const ACG={yorum:['Yorum',['adyorum','yorum']],kod:['Kod',['adkod','kod']],etiket:['Etiket',['adetiket','etiket']],enabiz:['E-Nabız',['enabiz']],sor:['Soruldu',['sor']],yok:['Bulunamadı',['yok']]},acIn=(g,c)=>ACG[g]&&(ACG[g][1].includes(c[5])||ACG[g][1].includes(c[7]));
const acBadge=(s,ref)=>s?`<span class="kb ac-s ac-${esc(s)}" title="${esc(s==='yok'?'Kodda kanıt bulunamadı':ref||'')}">${esc(ACS[s]||s)}</span>`:'';
function adCols(){
  const sec=$('#v-adc');
  if(!ADC||!ADC.T){sec.innerHTML='<p class="note">CM Admin kolon anlamı verisi yok.</p>';return}
  // used: the name is in CM / KLN_DB code (t[4] files), a CM Admin method reads / writes it (t[5]) or the CM Admin graph links it to code or a procedure (AD.T)
  const q=lc(acF.q.trim()),cnt={},gT=new Set(AD&&AD.T?AD.T.map(x=>x[0]):[]),used=t=>t[4]||t[5]||gT.has(t[0]),gW=new Set();
  if(AD&&AD.T)for(const L of [AD.XT||{},AD.PT||{}])for(const x in L)for(const [ti,m] of L[x])if(m==='W'&&AD.T[ti])gW.add(AD.T[ti][0]);
  const all=!!(acF.t||q||acF.s),low=new Map(),put=(s,r)=>(low.get(s)||low.set(s,[]).get(s)).push(r);
  const tOk=t=>!acF.t||t[0]===acF.t;
  const qOk=(t,c)=>!q||qHit(q,t[0]+' '+c[0]+' '+c[4]+' '+c[6]+' '+c[8]);
  if(acF.s&&!ACG[acF.s])acF.s=Object.keys(ACG).find(g=>ACG[g][1].includes(acF.s))||'';     // old links used the single source keys
  const sOk=c=>!acF.s||acIn(acF.s,c);
  for(const t of ADC.T)if(tOk(t))for(const c of t[2])if(qOk(t,c))for(const g in ACG)if(acIn(g,c))cnt[g]=(cnt[g]||0)+1
  let html='',nt=0,nc=0;
  for(const t of ADC.T){if(!tOk(t))continue;const cs=t[2].filter(c=>sOk(c)&&qOk(t,c));if(!cs.length&&(q||acF.s))continue;nt++;nc+=cs.length;
    const k=t[0],u=!!used(t),sc=k.split('.')[0],why=[...(u?[]:[{k:'kod',l:'kodda yok',t:'Adı CM, KLN_DB ve CM Admin kodunda geçmiyor.'}]),...tdWhy('ad',k,u&&!gW.has(k))],lo=why.length>0;
    if(lo&&!all&&!acSchO[sc]){put(sc,'');continue}
    const open=all?true:!!acOpen[k],ti=AD&&AD.T?AD.T.findIndex(x=>x[0]===k):-1,found=t[2].filter(c=>c[5]!=='yok').length;
    const row=`<details class="sm-sec ac-t" data-${lo?'u':'k'}="${esc(k)}"${open?' open':''}><summary><b>${esc(k)}</b>${tdB(why)}${u?`<span class="kb db" title="${used(t)?`CM / KLN_DB kodunda ${t[4]} dosya, CM Admin'de ${t[5]} okuyan / yazan metot`:'Bu tablonun adı CM, KLN_DB ve CM Admin kodunda geçmiyor'}">${(t[4]||0)+(t[5]||0)?((t[4]||0)+(t[5]||0))+' kullanım':'kodda'}</span>`:''}<span class="n" title="Anlamı bulunan ${found} kolon">${cs.length===t[2].length?t[2].length:cs.length+' / '+t[2].length} kolon</span>${t[1]?`<span class="n">${esc(t[1])}</span>`:''}${ti>=0?`<button type="button" class="lnk ac-e" data-e="${ti}" title="Entity / Tablo'da aç">Entity / Tablo</button>`:''}</summary>
      ${open?cs.map(c=>`<div class="ac-r"><code class="ac-c">${esc(c[0])}${c[3]?'<span class="kb db" title="Birincil anahtar">PK</span>':''}</code><span class="ac-ty"><b class="ac-tp ac-t${acTy(c[1])}">${esc(c[1])}</b></span><span class="ac-m${c[5]==='yok'||c[5]==='sor'&&!c[4]?' none':''}">${c[5]==='yok'?'anlamı bulunamadı':esc(c[4]||'karar bekliyor')}</span>${acF.d&&(c[6]||c[8])&&c[5]!=='yok'?`<span class="sm-meta ac-ref">${esc(c[6])}${c[8]?'<br>'+esc(c[8]):''}</span>`:''}</div>`).join(''):''}</details>`;
    if(!lo)html+=row;else put(sc,row)}
  const nl=[...low.values()].reduce((a,r)=>a+r.length,0);
  if(nl)html+=`<h3 class="cl-un-h">Boş, eski ya da kodda geçmeyen tablolar<span class="n">${nl} tablo</span></h3>`+[...low].sort((a,b)=>a[0].localeCompare(b[0])).map(([s,rs])=>{const o=all||!!acSchO[s];
    return `<details class="sm-sec cl-sch" data-s="${esc(s)}"${o?' open':''}><summary><b>${esc(s)}</b><span class="kb">${rs.length} tablo</span></summary>${o?`<div class="cl-sb">${rs.join('')}</div>`:''}</details>`}).join('')
  sec.innerHTML=`<div class="bar"><input type="text" id="acq" placeholder="Kolon, anlam ya da tablo ara…" value="${esc(acF.q)}">
    <input type="text" id="act" list="actl" placeholder="Tablo seç (hepsi)…" value="${esc(acF.t)}"><datalist id="actl">${ADC.T.map(t=>`<option value="${esc(t[0])}">${t[2].length} kolon</option>`).join('')}</datalist>
    <span class="fm-vw" role="group" aria-label="Kaynak">${[['','Hepsi'],...Object.entries(ACG).map(([g,[l]])=>[g,l])].filter(([s])=>!s||cnt[s]||acF.s===s).map(([s,l])=>`<button type="button" data-acs="${s}"${acF.s===s?' class="on"':''}>${l}${s?` (${cnt[s]||0})`:''}</button>`).join('')}</span>
    <label class="fm-sw"><input type="checkbox" id="acd"${acF.d?' checked':''}><span class="tr"></span>Açıklamalar</label>${clrBtn('acclr')}</div>
    ${html||'<p class="note">Uyan kolon yok.</p>'}`;
  typed('acq',v=>acF.q=v);
  $('#act').onchange=e=>{const v=e.target.value.trim().toUpperCase();acF.t=ADC.T.some(t=>t[0]===v)?v:'';render()};
  sec.querySelectorAll('[data-acs]').forEach(b=>b.onclick=()=>{acF.s=b.dataset.acs;render()});
  $('#acd').onchange=e=>{acF.d=e.target.checked;render()};
  $('#acclr').onclick=()=>{Object.assign(acF,{q:'',t:'',s:''});render()};
  sec.querySelectorAll('details.ac-t').forEach(d=>d.ontoggle=()=>{if(all)return;const k=d.dataset.k||d.dataset.u,was=!!acOpen[k];acOpen[k]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('details.cl-sch').forEach(d=>d.ontoggle=()=>{if(all)return;const s=d.dataset.s,was=!!acSchO[s];acSchO[s]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('.ac-e').forEach(b=>b.onclick=e=>{e.preventDefault();e.stopPropagation();adSel=+b.dataset.e;adMode='ent';adPin=null;go('ade')})}

// ---------- registration: tabs, header, schema data set, Ctrl K, link state
onData('ad',()=>schSet('ad',AD&&AD.SG?Object.assign(mkSch(AD.SG),{pin:true,     // EF FKs, RecordRepository references and CM's PL/SQL joins: the FK / JOIN choice stays
  legend:[[gsSw('var(--w)'),'EF ilişkisi / tanımlı FK: çocuk.FK → ana.anahtar'],[gsSw('var(--mute)'),'JOIN: RecordRepository\'nin silmeden önce baktığı bağ ya da CM prosedürlerindeki kolon eşleşmesi'],[gsLw,'çizgi kalınlığı: kaç yerde geçtiği']],
  hint:''}):null));
Object.assign(SCOL,{KLINIK_ILAC_REHBER:'#3c9d5d'});     // schema dots (KLINIK_ADM, KLINIK, STK_DEPO come from the shared / MM sets)
// Ekran ⇄ Tablo: the shared view (web/core/flowview.js) on this project's own layers (core/views/flowmap.py, D.FL.ad)
const ADF=flowTab('ad','adf',{lay:[[1,'Application'],[2,'Repository']],midTitle:'Application → Repository',actTitle:'API aksiyonu (WebApi)',preTitle:'Angular servisi',scrTitle:'Ekran (Angular bileşeni)',termTitle:'Repository / prosedür',tabTitle:'Tablo',unit:'veri metodu',ckLabel:'CM Admin'});
app('ad',{views:{adf:[()=>ADF.F?ADF.F.scr($('#v-adf')):($('#v-adf').innerHTML='<p class="note">Ekran ⇄ Tablo verisi yok.</p>')],ad:[nav,'nav'],ade:[ade],ads:[sch,'sch'],adr:[adRisk,'risk'],adc:[adCols]},nav:'ad',navFlow:true,sch:{ads:'ad'},ck:'CM Admin arayüz',preset:'ad',navCond:true,
  hash:{'#adekran':'adf','#cmadmin':'ad','#adentity':'ade','#adschema':'ads','#adkolon':'adc'},nodata:adNo,
  hdr:()=>({title:'CM Admin Kod Haritası',sub:`${(AD||{}).sub||'CM Admin verisi yok'} · güncelleme: ${D.built||'-'}`,L:(AD||{}).layers||{},ly:(AD||{}).ly||[]})});
// Ctrl K: tables / entities, screens, services, API actions, Application and Repository methods, procs -> "Entity / Tablo" with the box pinned
HOOK.ck.push(add=>{if(!AD||!AD.T)return;const clr=()=>Object.assign(adF,{q:'',mode:'',sch:''}),tabOpen=i=>()=>{adSel=i;adMode='ent';clr();adPin=null;go('ade')};
  AD.T.forEach((t,i)=>{add('CM Admin tablosu',t[0],(t[2]?'entity '+t[2]+' · ':'')+'kim yazıyor / okuyor',tabOpen(i));if(t[2])add('CM Admin entity',t[2],t[0]+(t[3]?' · '+t[3].split('/').pop():''),tabOpen(i))});
  AD.C.forEach((c,i)=>{if((AD.CS[i]||[]).length)add('CM Admin ekranı',c[1]||c[0],c[0]+' · ulaştığı API, Repository metotları ve tablolar',()=>{adView=i;adMode='scr';clr();adPin=null;go('ade')})});
  const pin=(lab,k,L,sub)=>L.forEach((n,i)=>add(lab,adShort(n),sub(n),()=>{if(adPinTo(k+i))go('ade');else toast(`${adShort(n)}: tabloya giden bir zincir bulunamadı.`)}));
  pin('CM Admin servisi','s',AD.S,()=>'Angular servisi · tablosu');
  pin('CM Admin API aksiyonu','a',AD.A,n=>n.split(':')[0]+' · tablosu');
  pin('CM Admin Application','u',AD.U,n=>n.split(':')[0]+' · tablosu');
  pin('CM Admin Repository','d',AD.D,n=>n.split(':')[0]+' · tablosu');
  pin('CM Admin prosedürü','p',AD.P,()=>'çağıran Repository');
  if(SCH.ad)SCH.ad.S.t.forEach((t,i)=>add('CM Admin tablo ilişkileri',t,'CM Admin şema ilişkileri',()=>{go('ads');selS=i;schPin=null;render()}))});
HOOK.state.ade=()=>AD&&AD.T?{m:adMode,t:adSel!=null?AD.T[adSel][0]:'',c:adView!=null?AD.C[adView][0]:'',q:adF.q,em:adF.mode,cap:adF.cap,sch:adF.sch,pin:adPin}:{};
HOOK.ck.push(add=>{if(!ADC||!ADC.T)return;const to=(t,q)=>()=>{Object.assign(acF,{t,q,s:''});go('adc')};
  for(const t of ADC.T){if(!t[4]&&!t[5])continue;add('CM Admin kolon anlamları',t[0],`${t[2].length} kolon${t[1]?' · '+t[1]:''}`,to(t[0],''));
    for(const c of t[2])if(c[4])add('KLINIK_ADM kolonu',t[0].split('.')[1]+'.'+c[0],`${c[4]} · ${ACS[c[5]]||c[5]}`,to(t[0],c[0]))}});
HOOK.state.adc=()=>({q:acF.q,t:acF.t,s:acF.s,d:acF.d});
HOOK.load.adc=(g,n,b)=>Object.assign(acF,{q:g('q'),t:g('t'),s:g('s'),d:b('d')});
HOOK.state.adr=()=>({q:adRiskF.q,cap:adRiskF.cap,m:adRiskF.mode,k:adRiskF.kind});
HOOK.load.ade=(g,n,b)=>{if(!AD||!AD.T)return;adMode=g('m')==='scr'?'scr':'ent';const t=AD.T.findIndex(x=>x[0]===g('t'));if(t>=0)adSel=t;const c=AD.C.findIndex(x=>x[0]===g('c'));if(c>=0)adView=c;
  Object.assign(adF,{q:g('q'),mode:g('em'),cap:n('cap',60),sch:g('sch')});adPin=g('pin')||null;adKey=adKey_()};
HOOK.load.adr=(g,n,b)=>Object.assign(adRiskF,{q:g('q'),cap:n('cap',30),mode:g('m')||'w',kind:g('k')});

// ---------- screen guide: a CM Admin screen card in "Arayüz haritası" opens its screenshot and guide (domains/medical/cmadmin/web/data/ad_docs.js); "PDF indir" prints it
const adDocLst=(h,L)=>L&&L.length?`<section class="add-s"><h3>${h}</h3><table class="add-t">${L.map(([a,b])=>`<tr><th>${esc(a)}</th><td>${esc(b)}</td></tr>`).join('')}</table></section>`:'';
const adDocStep=x=>{const [t,sh]=Array.isArray(x)?x:[x,''],im=sh&&typeof ADSHOT!=='undefined'?ADSHOT[sh]:'';return `<li class="add-st${im?' add-sti':''}"><span>${esc(t)}</span>${im?`<img class="add-img" src="${esc(im)}" alt="${esc(t)}">`:''}</li>`};
const adDocHtml=(t,d,img,pdf)=>`<h2>${esc(t)}</h2><p class="add-ne">${esc(d.ne)}</p>${img?`<img class="add-img" src="${esc(img)}" alt="${esc(t)} ekran görüntüsü">`:''}
  <section class="add-s"><h3>Nasıl kullanılır</h3><ol class="add-steps">${d.kullanim.map(adDocStep).join('')}</ol></section>${adDocLst('Listedeki alanlar',d.alanlar)}
  ${!pdf&&d.ornek&&d.ornek.length?`<section class="add-s add-ex"><h3>Örnek</h3><ol>${d.ornek.map(x=>`<li>${esc(x)}</li>`).join('')}</ol></section>`:''}`;
function adDoc(t){const d=typeof ADDOC!=='undefined'&&ADDOC[t];if(!d)return false;
  const img=d.shot&&typeof ADSHOT!=='undefined'?ADSHOT[d.shot]||'':'';     // embedded (domains/medical/cmadmin/web/data/ad_shots.js): the map allows only data: images
  let m=$('#add-pop');if(!m){m=document.createElement('div');m.id='add-pop';document.body.appendChild(m)}
  m.innerHTML=`<div class="add-box" role="dialog" aria-modal="true" aria-label="${esc(t)} kılavuzu"><div class="add-bar"><b>${esc(t)}</b><button type="button" id="add-pdf" >PDF indir</button><button type="button" id="add-x" aria-label="Kapat" title="Kapat (Esc)">✕</button></div><div class="add-body">${adDocHtml(t,d,img)}</div></div>`;
  m.hidden=false;const close=()=>{m.hidden=true;document.removeEventListener('keydown',esc_)},esc_=e=>{if(e.key==='Escape')close()};
  document.addEventListener('keydown',esc_);$('#add-x').onclick=close;m.onclick=e=>{if(e.target===m)close()};
  $('#add-pdf').onclick=()=>{const f=document.createElement('iframe');f.style.cssText='position:fixed;right:0;bottom:0;width:0;height:0;border:0';document.body.appendChild(f);
    const w=f.contentWindow,doc=w.document;doc.open();doc.write(`<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>CM Admin - ${esc(t)}</title><style>
      body{font:12.5px/1.5 'Segoe UI',Arial,sans-serif;color:#1d1d29;margin:18mm 16mm}h2{font-size:21px;color:#4c1d95;margin:0 0 6px}h3{font-size:14px;color:#4c1d95;margin:16px 0 6px;border-bottom:1px solid #ddd6fe;padding-bottom:3px}
      .add-img{width:auto;max-width:100%;border:1px solid #ccc;border-radius:6px;margin:8px 0}table{width:100%;border-collapse:collapse}th,td{text-align:left;vertical-align:top;padding:4px 8px;border-bottom:1px solid #eee}th{width:30%;white-space:nowrap}
      .add-w li{color:#9a3412}.add-src{margin-top:16px;font-size:10.5px;color:#666}tr,li,img,.add-st{break-inside:avoid}h3{break-after:avoid}.add-s:has(.add-t){break-inside:avoid}.add-st{margin:0 0 10px}.add-st .add-img{display:block;margin:6px 0 0}</style></head><body>${adDocHtml(t,d,img,1)}</body></html>`);doc.close();
    const go_=()=>{w.focus();w.print();setTimeout(()=>f.remove(),1500)},im=doc.querySelector('img');if(im&&!im.complete){im.onload=im.onerror=go_}else go_()};
  return true}
document.addEventListener('click',e=>{if(document.body.dataset.app!=='ad'||typeof nvTree!=='function')return;const c=e.target.closest('#v-nav .nc[data-i]'),t=$('#nvt');if(!c||e.target.closest('.tg,.nf-tg')||t&&t._mv)return;     // not on the +/- toggle, not after a drag
  const N=nvTree(),n=N&&N[+c.dataset.i];if(n&&typeof ADDOC!=='undefined'&&ADDOC[n.t])setTimeout(()=>{     // capture: the card is redrawn by its own click
    if(typeof nvPop==='function')nvPop(false);adDoc(n.t)},0)},true);     // one popup: the map's own card (#nvpop) closes
gecisTab('adgc',{own:/^KLINIK_ADM\./,g:'ad',data:()=>typeof GEC_ad!=='undefined'?GEC_ad:null,state:()=>typeof GECS_ad!=='undefined'?GECS_ad:null,sch:'ad',flows:[()=>(D.FL||{}).ad],ck:'CM Admin'});
