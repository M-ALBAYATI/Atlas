// ======================================================================================================================
// domains/medical/mm/web/mm.js: MM / Material Management (DEMO.MM.CP.2.0 .NET Core services + DEMO.MM.CP.2.0.WEB DepoPlus MVC) part of the map.
// codemap.py puts it in place of its "@web:mm/mm.js" mark in web/shell.html (one HTML file, same <script>). Uses the shared code (go, render,
// flow, sch, nav, fo, typed ...) and registers itself through app(), SCH, HOOK; the shared code never names MM.
// ======================================================================================================================

// ---------- MM entity / table map: view <- web action <- API action <- AppService/Data method <- proc <- table (and the other way)
// D.MM: T [name, schema, entity, map file:line, cols [[prop, col, key]], rels [[nav, one|many, fk, target table, at]]], V/W/A/D/P names,
// VW view -> web, WA web -> api, AD api -> data, DP data -> procs, DT data -> [[table, W|R]], PT proc -> [[table, W|R]], DU data -> AppService methods
let MM=null;onData('mm',()=>{MM=D.MM||null;MCU=null});     // D.MM comes with the data file
let mmMode='ent',mmSel=null,mmView=null,mmPin=null,mmKey='';
const mmF={q:'',mode:'',cap:60,mod:'',sch:''};
const mmShort=s=>String(s).replace(/^[\w.]+:/,'');
// API module (Demo.MM.Service.Warehouse -> Warehouse; the legacy WCF services, DepoPlus.Api.Web) for the module filter
const mmMod=a=>{const p=String(MM.A[a]).split(':')[0];return p.startsWith('Demo.MM.Service.')?p.slice(15):p==='DepoPlus.Service.ServiceImplementations'?'WCF (eski ekranlar)':p.replace(/^DepoPlus\./,'')};
const mmKey_=()=>mmMode+'|'+(mmMode==='ent'?mmSel:mmView);     // a change of this drops the pinned chain
function mme(){
  const sec=$('#v-mme');
  if(!MM||!MM.T){sec.innerHTML='<p class="note">MM verisi yok.</p>';return}
  const T=MM.T,byT=new Map(T.map((t,i)=>[t[0],i])),byE=new Map(T.filter(t=>t[2]).map(t=>[t[2],byT.get(t[0])]));
  const inv=m=>{const o={};for(const k in m)for(const v of m[k])(o[Array.isArray(v)?v[0]:v]=o[Array.isArray(v)?v[0]:v]||[]).push(Array.isArray(v)?[+k,v[1]]:+k);return o};
  const TD=inv(MM.DT),TP=inv(MM.PT),PD=inv(MM.DP),DA=inv(MM.AD),AW=inv(MM.WA),WV=inv(MM.VW);
  // what a view reaches: view -> web -> api -> data -> (proc ->) table
  const viewTabs=v=>{const ts=new Map(),put=(t,m)=>{if(ts.get(t)!=='W')ts.set(t,m)};
    for(const w of MM.VW[v]||[])for(const a of MM.WA[w]||[])for(const d of MM.AD[a]||[]){for(const [t,m] of MM.DT[d]||[])put(t,m);for(const p of MM.DP[d]||[])for(const [t,m] of MM.PT[p]||[])put(t,m)}return ts};
  if(mmSel==null){let b=0,bn=-1;T.forEach((t,i)=>{const n=(TD[i]||[]).length+(TP[i]||[]).length;if(n>bn){bn=n;b=i}});mmSel=b}
  if(mmView==null){let b=0,bn=-1;MM.V.forEach((v,i)=>{const n=viewTabs(i).size;if(n>bn){bn=n;b=i}});mmView=b}
  const tOk=x=>!mmF.sch||T[x][1]===mmF.sch;
  if(mmMode==='ent'&&!tOk(mmSel)){const i=T.findIndex((x,j)=>tOk(j)&&((TD[j]||[]).length||(TP[j]||[]).length));if(i>=0)mmSel=i}
  const t=T[mmSel],CAP=mmF.cap||Infinity,q=lc(mmF.q.trim());
  const vlist=MM.V.map((v,i)=>i).filter(i=>(MM.VW[i]||[]).length);
  const mods=[...new Set(MM.A.map((x,a)=>mmMod(a)))].sort((a,b)=>a.localeCompare(b,'tr')),schs=[...new Set(T.map(x=>x[1]))].filter(Boolean).sort();
  sec.innerHTML=`<div class="bar"><span class="fm-vw" role="group" aria-label="Yön"><button data-m="ent" class="${mmMode==='ent'?'on':''}">Tablo → Ekran</button><button data-m="scr" class="${mmMode==='scr'?'on':''}">Ekran → Tablo</button></span>
    ${mmMode==='ent'?`<input type="text" id="mmin" list="mml" placeholder="Tablo ya da entity seç…" value="${esc(t[0])}"><datalist id="mml">${T.filter((x,j)=>tOk(j)).map(x=>`<option value="${esc(x[0])}">${esc(x[2]||'')}</option>`).join('')}${T.filter((x,j)=>x[2]&&tOk(j)).map(x=>`<option value="${esc(x[2])}">${esc(x[0])}</option>`).join('')}</datalist>`
      :`<input type="text" id="mmvi" list="mmvl" placeholder="Ekran (view) seç…" value="${esc(MM.V[mmView]||'')}"><datalist id="mmvl">${vlist.map(i=>`<option value="${esc(MM.V[i])}">`).join('')}</datalist>`}
    <select id="mmmod">${fo('','Tüm modüller',mmF.mod)}${mods.map(x=>fo(x,x,mmF.mod)).join('')}</select>
    <select id="mmsch">${fo('','Tüm şemalar',mmF.sch)}${schs.map(x=>fo(x,x,mmF.sch)).join('')}</select>
    <input type="text" id="mmq" placeholder="API aksiyonu ara…" value="${esc(mmF.q)}">${modeSel('mmmode',mmF.mode)}
    <select id="mmcap">${[30,60,150,0].map(n=>fo(n,n?`Sütun başına ${n}`:'Sınırsız',mmF.cap)).join('')}</select>${clrBtn('mmclr')}
    ${legend}</div><div class="schwrap"><div class="card" id="mmf"></div><div class="card side" id="mms"></div></div>
    `;
  sec.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{mmMode=b.dataset.m;mme()});
  typed('mmq',v=>mmF.q=v);$('#mmmode').onchange=x=>{mmF.mode=x.target.value;mme()};$('#mmcap').onchange=x=>{mmF.cap=+x.target.value;mme()};
  $('#mmmod').onchange=x=>{mmF.mod=x.target.value;mme()};$('#mmsch').onchange=x=>{mmF.sch=x.target.value;mme()};
  $('#mmclr').onclick=()=>{Object.assign(mmF,{q:'',mode:'',cap:60,mod:'',sch:''});mmPin=null;mme()};
  if($('#mmin'))$('#mmin').onchange=x=>{const v=x.target.value.trim(),i=byT.has(v)?byT.get(v):byT.has(v.toUpperCase())?byT.get(v.toUpperCase()):byE.get(v);if(i!=null){mmSel=i;mme()}};
  if($('#mmvi'))$('#mmvi').onchange=x=>{const i=MM.V.indexOf(x.target.value.trim());if(i>=0){mmView=i;mme()}};
  const links=[],ln=new Set(),L2=(a,b,m)=>{const k=a+'>'+b;if(!ln.has(k)){ln.add(k);links.push({a,b,m})}};
  const mOk=m=>!mmF.mode||m===mmF.mode,qa=a=>(!q||qHit(q,MM.A[a]))&&(!mmF.mod||mmMod(a)===mmF.mod);
  const vs=new Set(),ws=new Set(),as=new Set(),ds=new Map(),ps=new Map(),ts=new Map(),put=(M,k,m)=>{if(M.get(k)!=='W')M.set(k,m)};
  if(mmMode==='ent'){
    for(const [p,m] of TP[mmSel]||[])if(mOk(m)){put(ps,p,m);L2('p'+p,'t'+mmSel,m)}
    for(const [d,m] of TD[mmSel]||[])if(mOk(m)){put(ds,d,m);L2('d'+d,'t'+mmSel,m)}
    for(const [p,m] of ps)for(const d of PD[p]||[]){put(ds,d,m);L2('d'+d,'p'+p,m)}
    for(const [d,m] of ds)for(const a of DA[d]||[])if(qa(a)){as.add(a);L2('a'+a,'d'+d,m)}
    for(const a of as)for(const w of AW[a]||[]){ws.add(w);L2('w'+w,'a'+a)}
    for(const w of ws)for(const v of WV[w]||[]){vs.add(v);L2('v'+v,'w'+w)}
    ts.set(mmSel,'');
  }else{
    vs.add(mmView);
    for(const w of MM.VW[mmView]||[]){ws.add(w);L2('v'+mmView,'w'+w);for(const a of MM.WA[w]||[])if(qa(a)){as.add(a);L2('w'+w,'a'+a)}}
    for(const a of as)for(const d of MM.AD[a]||[]){let hit=false;
      for(const [x,m] of MM.DT[d]||[])if(mOk(m)&&tOk(x)){hit=true;put(ds,d,m);put(ts,x,m);L2('d'+d,'t'+x,m)}
      for(const p of MM.DP[d]||[])for(const [x,m] of MM.PT[p]||[])if(mOk(m)&&tOk(x)){hit=true;put(ds,d,m);put(ps,p,m);put(ts,x,m);L2('d'+d,'p'+p,m);L2('p'+p,'t'+x,m)}
      if(hit)L2('a'+a,'d'+d)}
  }
  const srt=(M,names)=>[...M].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||String(names[x[0]]).localeCompare(String(names[y[0]]))).slice(0,CAP);
  const mk=m=>m==='W'?'var(--w)':m==='R'?'var(--r)':'';
  const cols=[
    {title:'Ekran (view)',nodes:[...vs].slice(0,CAP).map(v=>({id:'v'+v,label:MM.V[v].replace(/^(?:DepoPlus\.Web\/)?Views\//,''),title:`<b>${esc(MM.V[v])}</b>`,onclick:()=>{mmView=v;mmMode='scr';mme()}}))},
    {title:'Web aksiyonu (DepoPlus.Web)',nodes:[...ws].slice(0,CAP).map(w=>({id:'w'+w,label:mmShort(MM.W[w]),title:esc(MM.W[w])}))},
    {title:'API aksiyonu (Demo.MM.Service)',nodes:[...as].slice(0,CAP).map(a=>({id:'a'+a,label:mmShort(MM.A[a]),title:esc(MM.A[a])}))},
    {title:'AppService → Data metodu',nodes:srt(ds,MM.D).map(([d,m])=>({id:'d'+d,label:mmShort(MM.D[d]),mark:mk(m),title:`${esc(MM.D[d])}${(MM.DU[d]||[]).length?'<br>AppService: '+MM.DU[d].slice(0,4).map(esc).join(', '):''}<br>${m==='W'?'yazıyor':'okuyor'}`}))},
    {title:'Prosedür',nodes:srt(ps,MM.P).map(([p,m])=>({id:'p'+p,label:MM.P[p],mark:mk(m),title:`${esc(MM.P[p])}<br>${m==='W'?'yazıyor':'okuyor'}`}))},
    {title:'Tablo',nodes:mmMode==='ent'?[{id:'t'+mmSel,label:t[0],mark:'var(--hl)',title:`<b>${esc(t[0])}</b>${t[2]?'<br>entity '+esc(t[2]):''}`}]
      :srt(ts,T.map(x=>x[0])).map(([x,m])=>({id:'t'+x,label:T[x][0],mark:mk(m),title:`<b>${esc(T[x][0])}</b>${T[x][2]?'<br>entity '+esc(T[x][2]):''}`,onclick:()=>{mmSel=x;mmMode='ent';mme()}}))}];
  if(!ps.size)cols.splice(4,1);
  const empty=mmMode==='ent'?!(TD[mmSel]||[]).length&&!(TP[mmSel]||[]).length:!ts.size;
  if(empty)$('#mmf').innerHTML=`<p class="note">${mmMode==='ent'?'Bu tabloyu okuyan / yazan Data metodu ya da prosedür bulunamadı.':'Bu ekrandan tabloya giden bir zincir bulunamadı.'}</p>`;
  else{const k=mmKey_();if(k!==mmKey){mmKey=k;mmPin=null}
    flow($('#mmf'),cols,links,{colW:210,gap:50,pin:true,pinned:mmPin,onpin:id=>{mmPin=id}})}
  let h='';
  if(mmMode==='ent'){
    const nw=new Set([...(TD[mmSel]||[]).filter(x=>x[1]==='W').map(x=>'d'+x[0]),...(TP[mmSel]||[]).filter(x=>x[1]==='W').map(x=>'p'+x[0])]).size;
    const nr=(TD[mmSel]||[]).length+(TP[mmSel]||[]).length-nw,sg=SCH.mm&&SCH.mm.S.t.indexOf(t[0]);
    const rel=sg!=null&&sg>=0?[...SCH.mm.nb[sg].entries()].sort((a,b)=>b[1].fk-a[1].fk||b[1].n-a[1].n):[];
    const jc=new Set(rel.flatMap(([,o])=>o.pairs.map(p=>p[0])));
    h=`<h3>${esc(t[0])} <span style="color:var(--mute);font-weight:400">· ${esc(t[1]||'şema yok')}</span></h3>${rel.length?`<span class="lnk2" data-sch="${esc(t[0])}">tablo ilişkileri (şema) →</span>`:''}
      <div class="fm-info" style="margin:0"><dl><dt>Entity</dt><dd>${t[2]?`<code>${esc(t[2])}</code>`:'— (yalnız SQL / prosedürde geçiyor)'}</dd><dt>Eşleme</dt><dd>${t[3]?`<code>${esc(t[3])}</code>`:'—'}</dd>
      <dt>Yazan / okuyan</dt><dd>${nw} metot / prosedür yazıyor, ${nr} okuyor</dd></dl></div>
      <h3 style="margin-top:12px">İlişkiler (${rel.length})</h3>${rel.slice(0,60).map(([o,v])=>{const j=byT.get(SCH.mm.S.t[o]);return `<div class="rel"${j!=null?` data-t="${j}"`:''}><b>${esc(SCH.mm.S.t[o])}</b> ${v.fk?'<span style="color:var(--w)">FK</span>':''} <span style="color:var(--mute)">${v.n} kullanım</span><br>${v.pairs.slice(0,4).map(([x,y,k,n,d])=>`<code>${esc(x)} ${k==='fk'?(d==='->'?'→':'←'):'='} ${esc(y)}</code>`).join(' · ')}</div>`}).join('')||'<div class="sm-meta">İlişki bulunamadı.</div>'}
      ${(t[5]||[]).length?`<h3 style="margin-top:12px">EF gezinme özellikleri (${t[5].length})</h3>${t[5].map(r=>`<div class="rel"${byE.has(r[3])?` data-t="${byE.get(r[3])}"`:''}><b>${esc(r[0])}</b> <span style="color:var(--mute)">${r[1]==='many'?'çok (HasMany)':'tek (HasOne)'}</span>${r[3]?` → <span class="lnk2">${esc(r[3])}</span>`:''}${r[2]?`<br><code>FK ${esc(r[2])}</code>`:''}<div class="sm-meta">${esc(r[4]||'')}</div></div>`).join('')}`:''}
      <h3 style="margin-top:14px">Kolonlar (${t[4].length}) <span style="color:var(--mute);font-weight:400">· turuncu = anahtar / ilişkide</span></h3>
      <div class="colgrid">${t[4].map(([p,c,k])=>`<span class="${k||jc.has(c)?'j':''}" title="${esc(p)}">${p&&p!==c?esc(p)+' → ':''}${esc(c)}</span>`).join('')||'<span>kolon bilgisi yok</span>'}</div>`;
  }else{
    const vt=viewTabs(mmView);
    h=`<h3>${esc(MM.V[mmView])}</h3><div class="sm-meta">${(MM.VW[mmView]||[]).length} web aksiyonu</div>
      <h3 style="margin-top:12px">Ulaştığı tablolar (${vt.size})</h3>${[...vt].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||T[x[0]][0].localeCompare(T[y[0]][0])).map(([x,m])=>`<div class="rel" data-t="${x}"><span class="tc ${m}">${esc(T[x][0])}</span> ${T[x][2]?`<span class="sm-meta">${esc(T[x][2])}</span>`:''}</div>`).join('')||'<div class="sm-meta">Yok.</div>'}`;
  }
  $('#mms').innerHTML=h;
  $('#mms').querySelectorAll('[data-t]').forEach(d=>d.onclick=()=>{mmSel=+d.dataset.t;mmMode='ent';mme()});
  $('#mms').querySelectorAll('[data-sch]').forEach(d=>d.onclick=()=>{schUse('mm');const j=S.t.indexOf(d.dataset.sch);if(j>=0)selS=j;go('mms');scrollTo(0,0)});
}

// ---------- MM risk: MM_* tables written from the most API actions / screens, Data methods and procedures reached from the most of them
const mmRiskF={q:'',cap:30,mode:'w',kind:''};
function mmRiskData(){   // api -> views (screens), data method -> [apis, views], table -> writers / readers (data methods, procs)
  const inv=m=>{const o={};for(const k in m)for(const v of m[k])(o[Array.isArray(v)?v[0]:v]=o[Array.isArray(v)?v[0]:v]||[]).push(Array.isArray(v)?[+k,v[1]]:+k);return o};
  const AW=inv(MM.WA),WV=inv(MM.VW),DA=inv(MM.AD),PD=inv(MM.DP),TD=inv(MM.DT),TP=inv(MM.PT);
  const AV={};for(let a=0;a<MM.A.length;a++){const v=new Set();for(const w of AW[a]||[])for(const x of WV[w]||[])v.add(x);AV[a]=v}
  const reach=apis=>{const v=new Set();for(const a of apis)for(const x of AV[a]||[])v.add(x);return v};
  const DAp=d=>DA[d]||[],PAp=p=>[...new Set((PD[p]||[]).flatMap(DAp))];
  return {AV,DA,PD,TD,TP,reach,DAp,PAp}}
function mmPinTo(kind,i){   // a Data method / procedure -> MM: Entity / Tablo on its (written) table with that box pinned
  const tl=(kind==='d'?MM.DT[i]:MM.PT[i])||[],srt=tl.slice().sort((x,y)=>(x[1]!=='W')-(y[1]!=='W'));
  if(!srt.length)return false;mmMode='ent';mmSel=srt[0][0];Object.assign(mmF,{q:'',mode:'',mod:'',sch:''});mmPin=kind+i;mmKey=mmKey_();return true}
function mmNoTab(p){const {PD}=mmRiskData(),ds=(PD[p]||[]).map(d=>mmShort(MM.D[d]));    // a procedure with no table on either side: say who calls it
  toast(`${MM.P[p]}: tablo bilgisi yok (gövdesi repoda yok). Çağıranlar: ${ds.slice(0,4).join(', ')||'yok'}${ds.length>4?' …':''}`)}
function mmRisk(){
  const sec=$('#v-risk');
  if(!MM||!MM.T){sec.innerHTML='<p class="note">MM verisi yok.</p>';return}
  const q=lc(mmRiskF.q.trim()),w=mmRiskF.mode==='w',{TD,TP,reach,DAp,PAp}=mmRiskData();
  // score = what a change would reach: writing API actions count most, then the screens (views) behind them
  let tr=MM.T.map((t,i)=>{const wa=new Set(),ra=new Set();let wd=0;
    for(const [d,m] of TD[i]||[]){if(m==='W')wd++;for(const a of DAp(d))(m==='W'?wa:ra).add(a)}
    for(const [p,m] of TP[i]||[]){if(m==='W')wd++;for(const a of PAp(p))(m==='W'?wa:ra).add(a)}
    const wv=reach(wa),v=reach([...wa,...ra]);return {id:i,n:t[0],w:wa.size,r:ra.size,wv:wv.size,c:v.size,wd,s:w?wa.size*3+wv.size*2:wa.size*3+ra.size+v.size*2}}).filter(x=>w?x.w:x.w+x.r);
  const one=(k,i,n,apis)=>{const tl=(k==='d'?MM.DT[i]:MM.PT[i])||[],tw=tl.filter(x=>x[1]==='W').length,v=reach(apis);
    return {id:k+i,k,i,n:mmShort(n),full:n,a:apis.length,c:v.size,tw,tr:tl.length,s:apis.length+v.size*2+(w?tw*4:0)}};
  // procedures: their tables are not in the repo (no package source), so they rank by callers only and stay in both modes
  let pr=[...(mmRiskF.kind!=='p'?MM.D.map((n,d)=>one('d',d,n,DAp(d))):[]),...(mmRiskF.kind!=='d'?MM.P.map((n,p)=>one('p',p,n,PAp(p))):[])].filter(x=>x.k==='p'?x.a:x.tr&&(!w||x.tw));
  const sortCut=xs=>xs.filter(x=>!q||qHit(q,x.full||x.n)).sort((a,b)=>b.s-a.s||a.n.localeCompare(b.n));
  tr=sortCut(tr);pr=sortCut(pr);
  const lvl=(xs,x)=>{const all=xs.length,i=xs.indexOf(x);return i<all*.1?['Yüksek','var(--w)']:i<all*.35?['Orta','#e0a23a']:['Düşük','var(--r)']};
  const rows=(xs,lab,num,title)=>{const mx=Math.max(1,...xs.map(x=>x.s));return xs.slice(0,mmRiskF.cap||Infinity).map(x=>{const [lt,lc2]=lvl(xs,x);
    return `<div class="rk-row" data-k="${lab}" data-i="${esc(x.id)}" title="${esc(title(x))}"><b><span class="rk-lv" style="background:${lc2}">${lt}</span>${esc(x.n)}</b><span class="rk-bar"><i style="width:${Math.round(100*x.s/mx)}%;background:${lc2}"></i></span><span class="rk-n">${num(x)}</span></div>`}).join('')||'<p class="note">Uyan yok.</p>'};
  sec.innerHTML=`<div class="bar"><input type="text" id="mrq" placeholder="Tablo, Data metodu ya da prosedür ara…" value="${esc(mmRiskF.q)}">
    <select id="mrm">${fo('w','Yazma riski (yazılan tablo, yazan metot / prosedür)',mmRiskF.mode)}${fo('a','Tüm erişim (okuma dahil)',mmRiskF.mode)}</select>
    <select id="mrk">${fo('','Data metotları + prosedürler',mmRiskF.kind)}${fo('d','Yalnız Data metotları',mmRiskF.kind)}${fo('p','Yalnız prosedürler',mmRiskF.kind)}</select>
    <select id="mrc">${[30,60,150,0].map(n=>fo(n,n?`İlk ${n}`:'Hepsi',mmRiskF.cap)).join('')}</select>${clrBtn('mrclr')}</div>
    <div class="rk"><div class="card"><h3>MM tabloları</h3><div class="sm-meta">${tr.length} tablo</div>${rows(tr,'t',x=>`${x.w} yazan · ${x.r} okuyan · ${x.c} ekran`,x=>`${x.n}: ${x.w} API aksiyonu yazıyor (${x.wd} metot / prosedür), ${x.r} okuyor, ${x.c} ekrandan ulaşılıyor`)}</div>
    <div class="card"><h3>Data metotları ve prosedürler</h3><div class="sm-meta">${pr.length} metot / prosedür</div>${rows(pr,'d',x=>`${x.a} API · ${x.c} ekran · ${x.tw} tablo`,x=>`${x.full}${x.k==='p'?' (prosedür)':''}: ${x.a} API aksiyonu çağırıyor, ${x.c} ekran, ${x.tw} tabloya yazıyor, ${x.tr-x.tw} tabloyu okuyor`)}</div></div>`;
  typed('mrq',v=>mmRiskF.q=v);$('#mrm').onchange=e=>{mmRiskF.mode=e.target.value;render()};$('#mrk').onchange=e=>{mmRiskF.kind=e.target.value;render()};
  $('#mrc').onchange=e=>{mmRiskF.cap=+e.target.value;render()};$('#mrclr').onclick=()=>{Object.assign(mmRiskF,{q:'',cap:30,mode:'w',kind:''});render()};
  sec.querySelectorAll('.rk-row').forEach(r=>r.onclick=()=>{const id=r.dataset.i;
    if(r.dataset.k==='t'){mmSel=+id;mmMode='ent';Object.assign(mmF,{q:'',mode:'',mod:'',sch:''});mmPin=null;go('mme')}
    else{const k=id[0],i=+id.slice(1),{PD}=mmRiskData(),d=k==='p'&&(PD[i]||[]).find(d=>(MM.DT[d]||[]).length);
      if(mmPinTo(k,i)||d!=null&&d!==false&&mmPinTo('d',d))go('mme');else mmNoTab(i)}scrollTo(0,0)});
}

// ---------- MM column meanings: every UAT table of the MM schemas, each column with its type, a short Turkish meaning and where it came from
// MMCOL (domains/medical/mm/web/data/mm_columns.js): T [table, table comment, [[column, type, nullable Y|N, pk 0|1, meaning, source, reference, values?]]]
// values (PREPROD, type / status / flag columns): {v: [[value, short label, detail, evidence]], n: note}; detail and note go to the tooltip
let MMC=null;onData('mm',()=>{MMC=typeof MMCOL!=='undefined'?MMCOL:null});
const mcF={q:'',t:'',sch:'',s:'',d:false,v:false},mcOpen={},mcSchO={};
const mcVt=c=>c[7]?c[7].v.map(v=>v[0]+' '+v[1]+' '+v[2]).join(' '):'';
const mcVo={};      // values stay on one line (mcFit hides what does not fit) with "Tümünü gör (N)"; click opens all
const mcVals=(t,c)=>{if(!c[7])return '';const k=t[0]+'.'+c[0];
  return `<div class="mc-vals${mcVo[k]?'':' cl'}">${c[7].v.map(([v,m,x])=>`<span class="mc-vl" title="${esc(x)}"><code>${esc(v)}</code>${m&&!/bulunamad/.test(m)?' '+esc(m):''}</span>`).join('')}${c[7].n?`<span class="mc-vn" title="${esc(c[7].n)}">ⓘ</span>`:''}<button type="button" class="mc-vall" data-v="${esc(k)}"${mcVo[k]?'':' hidden'}>${mcVo[k]?'Daha az':`Tümünü gör (${c[7].v.length})`}</button></div>`};
const mcFit=sec=>sec.querySelectorAll('.mc-vals.cl').forEach(el=>{const vs=[...el.querySelectorAll('.mc-vl')],b=el.querySelector('.mc-vall');
  if(el.scrollWidth<=el.clientWidth)return;b.hidden=false;while(el.scrollWidth>el.clientWidth&&vs.length>1)vs.pop().hidden=true});
// usage (domains/medical/mm/code/colusage.py): c[8] = [[file index in MMCOL.UF, line, s SQL | e EF | m mapping / entity property]]; the search summary and table headers add up SQL + EF
const mcHo={};      // table header "N yer" clicked: the files and lines of the searched columns of that table
const mcHl=cs=>{const F=MMC.UF||[],sh=f=>{const p=f.replace(/^(Demo\.MM\.Web\/)?/,'').split('/');return p.length>2?p[0]+'/…/'+p[p.length-1]:p.join('/')};
  return `<div class="mc-uses">${cs.filter(c=>(c[8]||[]).some(x=>x[2]!=='m')).map(c=>{const by=new Map();for(const [f,ln,x] of c[8])if(x!=='m')(by.get(f)||by.set(f,[]).get(f)).push(ln);
    return `<div><b>${esc(c[0])} (${[...by.values()].reduce((a,v)=>a+v.length,0)})</b>${[...by].map(([f,ls])=>`<span title="${esc(F[f])}">${esc(sh(F[f]))}: ${ls.join(', ')}</span>`).join('')}</div>`}).join('')}</div>`};
const mcUn=c=>(c[8]||[]).reduce((a,x)=>(a[x[2]]=(a[x[2]]||0)+1,a),{s:0,e:0,m:0});
const mcTy=t=>/^(NUMBER|INTEGER|FLOAT)/.test(t)?'n':/CHAR/.test(t)?'s':/^(DATE|TIMESTAMP)/.test(t)?'d':'b';
// usage: how many Data methods write / read the table (directly or through a procedure; MM graph); code: the table is in the code at all
// (mapped, used, or a column with evidence). Most used first, then by name; tables the code never touches, or empty / old in PREPROD (tdWhy), go under the list, by schema.
let MCU=null;
const mcUse=()=>{if(MCU)return MCU;const ix=MM&&MM.T?new Map(MM.T.map((t,i)=>[t[0],i])):new Map(),ds=new Map();
  const put=(ti,d)=>{const k=MM.T[ti][0];(ds.get(k)||ds.set(k,new Set()).get(k)).add(d)};
  if(MM&&MM.T){for(const d in MM.DT||{})for(const [t] of MM.DT[d])put(t,+d);for(const d in MM.DP||{})for(const p of MM.DP[d])for(const [t] of (MM.PT||{})[p]||[])put(t,+d)}
  const U=new Map(MMC.T.map(t=>{const n=(ds.get(t[0])||new Set()).size;return [t[0],{n,code:n>0||ix.has(t[0])||t[2].some(c=>c[5]!=='yok')}]}));
  return MCU={U,T:[...MMC.T].sort((a,b)=>U.get(b[0]).n-U.get(a[0]).n||U.get(b[0]).code-U.get(a[0]).code||a[0].localeCompare(b[0]))}};
const MCS={yorum:'Oracle yorumu',kod:'kod','etiket':'ekran etiketi','ÜTS':'ÜTS','İTS':'İTS','çıkarım':'çıkarım',yok:'bulunamadı'};
function mmCols(){
  const sec=$('#v-mmc');
  if(!MMC||!MMC.T){sec.innerHTML='<p class="note">MM kolon anlamı verisi yok.</p>';return}
  const gW=new Set();if(MM&&MM.T)for(const L of [MM.DT||{},MM.PT||{}])for(const x in L)for(const [ti,m] of L[x])if(m==='W'&&MM.T[ti])gW.add(MM.T[ti][0]);
  const {U,T:TS}=mcUse(),all=!!(mcF.t||lc(mcF.q.trim())||mcF.s||mcF.v),low=new Map(),put=(s,r)=>(low.get(s)||low.set(s,[]).get(s)).push(r);
  const q=lc(mcF.q.trim()),has=new Set(MMC.T.flatMap(t=>t[2].map(c=>c[5]==='İTS'?'ÜTS':c[5]))),schs=[...new Set(MMC.T.map(t=>t[0].split('.')[0]))].sort(),cnt={};
  const tOk=t=>(!mcF.t||t[0]===mcF.t)&&(!mcF.sch||t[0].startsWith(mcF.sch+'.'));
  const cOk=(t,c)=>(!mcF.s||c[5]===mcF.s||mcF.s==='ÜTS'&&c[5]==='İTS')&&(!mcF.v||c[7])&&(!q||qHit(q,t[0]+' '+c[0]+' '+c[4]+' '+c[6]+' '+mcVt(c)));
  for(const t of MMC.T)if(tOk(t))for(const c of t[2])if((!mcF.v||c[7])&&(!q||qHit(q,t[0]+' '+c[0]+' '+c[4]+' '+c[6]+' '+mcVt(c))))cnt[c[5]]=(cnt[c[5]]||0)+1;
  const nv=MMC.T.reduce((a,t)=>a+t[2].filter(c=>c[7]).length,0);
  const byT=MM&&MM.T?new Map(MM.T.map((t,i)=>[t[0],i])):new Map();
  let html='',nt=0,nc=0,nu=0;
  for(const t of TS){if(!tOk(t))continue;const cs=t[2].filter(c=>cOk(t,c));if(!cs.length&&(q||mcF.s||mcF.v))continue;nt++;nc+=cs.length;
    const tu=cs.reduce((a,c)=>{const n=mcUn(c);return a+n.s+n.e},0);nu+=tu;
    const k=t[0],u=U.get(k),sc=k.split('.')[0],why=[...(u.code?[]:[{k:'kod',l:'kodda yok',t:'MM kodunda geçmiyor; Data metodu ya da prosedür bağı yok.'}]),...tdWhy('mm',k,u.code&&!gW.has(k))],lo=why.length>0;
    if(lo&&!all&&!mcSchO[sc]){put(sc,'');continue}
    const open=all?true:!!mcOpen[k],ent=byT.get(k);
    const row=`<details class="sm-sec mc-t" data-${lo?'u':'k'}="${esc(k)}"${open?' open':''}><summary><b>${esc(k)}</b>${tdB(why)}${u.code?`<span class="kb${u.n?' db':''}" title="${u.n?`${u.n} Data metodu yazıyor / okuyor (doğrudan ya da prosedürle)`:u.code?'Kodda var (eşleme / kolon kanıtı), Data metodu bulunamadı':'Kodda hiç geçmiyor'}">${u.n?u.n+' kullanım':'kodda'}</span>`:''}<span class="n">${cs.length===t[2].length?t[2].length:cs.length+' / '+t[2].length} kolon</span>${q&&tu?`<button type="button" class="kb mc-use${mcHo[k]?' on':''}" data-h="${esc(k)}" title="Bu tablodaki aranan kolonların kodda kullanıldığı yer (SQL + EF)">${tu} yer</button>`:''}${t[1]?`<span class="n">${esc(t[1])}</span>`:''}${ent!=null?`<button type="button" class="lnk mc-e" data-e="${ent}" title="Entity / Tablo sekmesinde aç">Entity / Tablo</button>`:''}</summary>
      ${open?cs.map(c=>`<div class="mc-r"><code class="mc-c">${esc(c[0])}${c[3]?'<span class="kb db" title="Birincil anahtar">PK</span>':''}</code><span class="mc-ty"><b class="mc-tp mc-t${mcTy(c[1])}">${esc(c[1])}</b></span><span class="mc-m">${c[5]==='yok'||/bulunamad/.test(c[4])?'':esc(c[4])}</span>${mcF.d&&c[6]?`<span class="sm-meta mc-ref">${esc(c[6])}</span>`:''}${mcVals(t,c)}</div>`).join(''):''}${q&&mcHo[k]?mcHl(cs):''}</details>`;
    if(!lo)html+=row;else put(sc,row)}
  const nl=[...low.values()].reduce((a,r)=>a+r.length,0);
  if(nl)html+=`<h3 class="cl-un-h">Boş, eski ya da kodda geçmeyen tablolar<span class="n">${nl} tablo</span></h3>`+[...low].sort((a,b)=>a[0].localeCompare(b[0])).map(([s,rs])=>{const o=all||!!mcSchO[s];
    return `<details class="sm-sec cl-sch" data-s="${esc(s)}"${o?' open':''}><summary><b>${esc(s)}</b><span class="kb">${rs.length} tablo</span></summary>${o?`<div class="cl-sb">${rs.join('')}</div>`:''}</details>`}).join('')
  sec.innerHTML=`<div class="bar"><input type="text" id="mcq" placeholder="Kolon, anlam ya da tablo ara…" value="${esc(mcF.q)}">${q?`<span class="mc-sum">${nt} tabloda · ${nc} kolon · kodda ${nu} yer</span>`:''}
    <input type="text" id="mct" list="mctl" placeholder="Tablo seç (hepsi)…" value="${esc(mcF.t)}"><datalist id="mctl">${TS.filter(t=>!mcF.sch||t[0].startsWith(mcF.sch+'.')).map(t=>`<option value="${esc(t[0])}">${esc(t[1]||'')}</option>`).join('')}</datalist>
    <select id="mcsch">${fo('','Tüm şemalar',mcF.sch)}${schs.map(x=>fo(x,x,mcF.sch)).join('')}</select>
    <span class="fm-vw" role="group" aria-label="Kaynak">${[['','Hepsi'],['yorum','Yorum'],['kod','Kod'],['etiket','Etiket'],['ÜTS','ÜTS / İTS'],['çıkarım','Çıkarım'],['yok','Bulunamadı']].filter(([s])=>!s||has.has(s)||mcF.s===s).map(([s,l])=>`<button type="button" data-mcs="${s}" class="${mcF.s===s?'on':''}">${l}${s?` (${(cnt[s]||0)+(s==='ÜTS'?cnt['İTS']||0:0)})`:''}</button>`).join('')}</span>
    <label class="fm-sw"><input type="checkbox" id="mcd"${mcF.d?' checked':''}><span class="tr"></span>Açıklamalar</label>
    ${nv?`<label class="fm-sw" title="Belli değerler alan kolonlar (tip, durum, işaret); değerler PREPROD'dan"><input type="checkbox" id="mcv"${mcF.v?' checked':''}><span class="tr"></span>Değer listesi olanlar (${nv})</label>`:''}${clrBtn('mcclr')}</div>
    ${html||'<p class="note">Uyan kolon yok.</p>'}`;
  typed('mcq',v=>mcF.q=v);
  $('#mct').onchange=e=>{const v=e.target.value.trim();mcF.t=MMC.T.some(t=>t[0]===v)?v:'';render()};
  $('#mcsch').onchange=e=>{mcF.sch=e.target.value;if(mcF.t&&!mcF.t.startsWith(mcF.sch+'.'))mcF.t='';render()};
  sec.querySelectorAll('[data-mcs]').forEach(b=>b.onclick=()=>{mcF.s=b.dataset.mcs;render()});
  $('#mcd').onchange=e=>{mcF.d=e.target.checked;render()};if($('#mcv'))$('#mcv').onchange=e=>{mcF.v=e.target.checked;render()};
  sec.querySelectorAll('[data-h]').forEach(b=>b.onclick=e=>{e.preventDefault();e.stopPropagation();mcHo[b.dataset.h]=!mcHo[b.dataset.h];render()});
  mcFit(sec);sec.querySelectorAll('.mc-vall').forEach(b=>b.onclick=()=>{mcVo[b.dataset.v]=!mcVo[b.dataset.v];render()});
  $('#mcclr').onclick=()=>{Object.assign(mcF,{q:'',t:'',sch:'',s:'',v:false});render()};
  sec.querySelectorAll('details.mc-t').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k||d.dataset.u;if(mcOpen[k]===d.open)return;mcOpen[k]=d.open;if(d.open&&!d.querySelector('.mc-r'))render()});
  sec.querySelectorAll('details.cl-sch').forEach(d=>d.ontoggle=()=>{if(all)return;const s=d.dataset.s,was=!!mcSchO[s];mcSchO[s]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('.mc-e').forEach(b=>b.onclick=e=>{e.preventDefault();mmSel=+b.dataset.e;mmMode='ent';mmPin=null;go('mme');scrollTo(0,0)});
}

// ---------- Stok hareketleri: one card per StockTransactionTypes value (mm_txtypes.js, read from the MM code and checked by a second reader):
// where it is created (screen / button / job), the call chain, the tables it writes, ERP / ÜTS / İTS, the columns it fills
let MMX=null;onData('mm',()=>{MMX=typeof MMTX!=='undefined'?MMTX:null});
const mxF={q:'',k:''},mxOpen={};
const mxT=x=>[x.id,x.name,x.enum,x.summary,x.stock,x.notes,...x.screens.map(s=>s.screen+' '+s.button),...x.svc,...x.tables.map(t=>t.table),...x.reads.map(t=>t.table),x.erp.how,x.uts.how,x.its.how,...x.fields.map(f=>f.column)].join(' ');
const mxI=i=>`<li>${i.q?`<b>${esc(i.q)}</b>: `:''}<span>${esc(i.text)}</span>${i.screen?` <i class="mx-sc">${esc(i.screen)}</i>`:''}${i.tables.map(t=>` <button type="button" class="lnk2 mx-t" data-t="${esc(t)}" title="${esc(t)}">${esc(t.split('.').pop())}</button>`).join('')}${i.sql?`<details class="mx-sql"><summary>Örnek SQL</summary><button type="button" class="mx-cp" title="Kopyala">Kopyala</button><pre>${esc(i.sql)}</pre></details>`:''}</li>`;
const mxSt=st=>`<ol class="mx-fl">${st.map(s=>`<li><span>${esc(s.text)}</span>${[...s.reads.map(t=>({table:t,op:'OKUR'})),...s.writes].map(t=>` <button type="button" class="lnk2 mx-t${t.op==='OKUR'?'':' mx-w'}" data-t="${esc(t.table)}" title="${esc(t.table+(t.n?' · '+t.n:''))}"><span class="kb">${esc(t.op)}</span>${esc(t.table.split('.').pop())}</button>`).join('')}</li>`).join('')}</ol>`;
const mxWire=sec=>{sec.querySelectorAll('.mx-cp').forEach(b=>b.onclick=()=>{copyText(b.nextElementSibling.textContent).catch(()=>{});b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1200)});
  sec.querySelectorAll('.mx-t').forEach(b=>b.onclick=()=>{Object.assign(mcF,{t:b.dataset.t,q:'',sch:'',s:'',v:false});go('mmc')})};
function mmTx(){
  const sec=$('#v-mmh');
  if(!MMX||!MMX.T){sec.innerHTML='<p class="note">Stok hareketi verisi yok.</p>';return}
  const q=lc(mxF.q.trim()),K={erp:x=>x.erp.sends,uts:x=>x.uts.sends,its:x=>x.its.sends,db:x=>x.db},cnt=k=>MMX.T.filter(K[k]).length;
  const xs=MMX.T.filter(x=>(!mxF.k||K[mxF.k](x))&&(!q||qHit(q,mxT(x))));
  const ext=(l,o)=>o.sends?`<div class="mx-x"><b>${l}</b><span>${esc(o.how)}</span></div>`:'';
  const tl=(h,a)=>a.length?`<h4>${h}</h4><ul class="mx-l">${a.map(t=>`<li><button type="button" class="lnk2 mx-t" data-t="${esc(t.table)}">${esc(t.table)}</button>${t.op?` <span class="kb">${esc(t.op)}</span>`:''} ${esc(t.what)}</li>`).join('')}</ul>`:'';
  const body=x=>`<p class="mx-s">${esc(x.summary)}</p>${x.stock?`<p class="mx-st"><b>Stok etkisi:</b> ${esc(x.stock)}</p>`:''}
    ${x.screens.length?`<h4>Nereden oluşur</h4><ul class="mx-l">${x.screens.map(s=>`<li><b>${esc(s.screen)}</b>${s.button?` · «${esc(s.button)}»`:''}</li>`).join('')}</ul>`:''}
    ${x.svc.length?`<h4>Servis ve prosedür</h4><div class="mx-ch">${x.svc.map(c=>`<span class="mx-c">${esc(c)}</span>`).join('')}</div>`:''}
    ${x.types?`<h4>Türleri</h4><ul class="mx-l">${x.types.map(t=>`<li><b>${esc(t.name)}</b>: ${esc(t.text)}</li>`).join('')}</ul>`:''}
    ${x.before?`<h4>Önce yapılması gerekenler</h4><ol class="mx-fl">${x.before.map(mxI).join('')}</ol>`:''}
    ${x.flows?x.flows.map(f=>`<h4>Akış · ${esc(f.from)}</h4>${f.about?`<p class="mx-ab">${esc(f.about)}</p>`:''}${mxSt(f.steps)}`).join(''):tl('Yazdığı tablolar',x.tables)+tl('Okuduğu tablolar',x.reads)}
    ${x.why?`<h4>Neden çıkmıyor?</h4><ul class="mx-fl">${x.why.map(mxI).join('')}</ul>`:''}
    ${x.erp.sends||x.uts.sends||x.its.sends?`<h4>Dış sistemler</h4>${ext('ERP',x.erp)}${ext('ÜTS',x.uts)}${ext('İTS',x.its)}`:''}
    ${x.fields.length?`<h4>Doldurduğu kolonlar</h4><div class="mx-f">${x.fields.map(f=>`<span><code>${esc(f.column)}</code> ${esc(f.value)}</span>`).join('')}</div>`:''}
    ${x.notes?`<p class="mx-n">${esc(x.notes)}</p>`:''}`;
  sec.innerHTML=`<div class="bar"><input type="text" id="mxq" placeholder="Hareket, ekran, tablo ya da kolon ara…" value="${esc(mxF.q)}">
    <span class="fm-vw" role="group" aria-label="Süz">${[['','Hepsi'],['db','Veritabanında kaydı var'],['erp','ERP\'ye gidenler'],['uts','ÜTS'],['its','İTS']].map(([k,l])=>`<button type="button" data-mx="${k}" class="${mxF.k===k?'on':''}">${l}${k?` (${cnt(k)})`:''}</button>`).join('')}</span>${clrBtn('mxclr')}</div>
    ${xs.map(x=>{const open=q||mxF.k?true:!!mxOpen[x.id];return `<details class="sm-sec mx-k" data-k="${x.id}"${open?' open':''}><summary><code class="mx-id">${x.id}</code><b>${esc(x.name)}</b><span class="n">${esc(x.enum)}</span>${x.db?'':'<span class="kb" title="PREPROD\'da bu tipte kayıt görülmedi">kayıt yok</span>'}${x.erp.sends?'<span class="kb mx-e">ERP</span>':''}${x.uts.sends?'<span class="kb mx-u">ÜTS</span>':''}${x.its.sends?'<span class="kb mx-i">İTS</span>':''}</summary>${open?`<div class="mx-b">${body(x)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan hareket yok.</p>'}`;
  typed('mxq',v=>mxF.q=v);
  sec.querySelectorAll('[data-mx]').forEach(b=>b.onclick=()=>{mxF.k=b.dataset.mx;render()});
  $('#mxclr').onclick=()=>{Object.assign(mxF,{q:'',k:''});render()};
  sec.querySelectorAll('details.mx-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(mxOpen[k]===d.open)return;mxOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  mxWire(sec);
}

// ---------- ERP entegrasyonu: every MM <-> ERP (Fusion) flow (mm_erp.js): service, timing, tables, reply status, resend, why it did not go; mapping tables with their codes
let MME=null;onData('mm',()=>{MME=typeof MMERP!=='undefined'?MMERP:null});
const meF={q:'',k:'',v:'g'},meOpen={};
const ME_ORD=['kalem-ana-veri','tedarikci-sozlesme-fiyat','satinalma-talebi','merkez-depo-talebi','min-max-otomatik-talep','talep-durum','po-durum-konsinye-fatura','po-form-pdf','talep-satir-iptal',
  'sevkiyat-inv076','e-irsaliye','teslim-alma-rcv020','teslim-alma-duzeltme-rcv021','tedarikci-iade-rcv022','muhtelif-islem-ent-inv090','gunluk-net-stok-duzeltme','pts-uts-erp','maliyet-eldeki-stok','eski-ent-stok-aktarim'];
const ME_PC=[['Ana veri','#4db6ac',['kalem-ana-veri','tedarikci-sozlesme-fiyat']],['Satın alma','#64b5f6',['satinalma-talebi','po-durum-konsinye-fatura','po-form-pdf']],
  ['Talep durumu ve iptali (satın alma ve transfer)','#7986cb',['talep-durum','talep-satir-iptal']],['Transfer ve sevkiyat','#ba68c8',['merkez-depo-talebi','min-max-otomatik-talep','sevkiyat-inv076','e-irsaliye']],
  ['Teslim alma ve iade','#81c784',['teslim-alma-rcv020','teslim-alma-duzeltme-rcv021','tedarikci-iade-rcv022']],['Stok hareketleri','#ffb74d',['muhtelif-islem-ent-inv090','gunluk-net-stok-duzeltme','pts-uts-erp']],
  ['Sorgu ve eski sistem','#90a4ae',['maliyet-eldeki-stok','eski-ent-stok-aktarim']]];
const ME_SN={'kalem-ana-veri':'Kalem ana verisi','tedarikci-sozlesme-fiyat':'Tedarikçi ve anlaşma fiyatları','satinalma-talebi':'Satın alma talebi (PR)','merkez-depo-talebi':'Dahili talep / transfer emri (TO)',
  'min-max-otomatik-talep':'Min-max otomatik talep','talep-durum':'Talep durumu (PR / TO)','po-durum-konsinye-fatura':'PO durumu, konsinye, fatura tarihi','po-form-pdf':'Sipariş (PO) PDF',
  'talep-satir-iptal':'Talep satırı iptali','sevkiyat-inv076':'Transfer sevkiyatı','e-irsaliye':'Sevkiyat e-İrsaliyesi','teslim-alma-rcv020':'Teslim alma (PO / TO)',
  'teslim-alma-duzeltme-rcv021':'Teslim alma düzeltmesi','tedarikci-iade-rcv022':'Tedarikçiye iade','muhtelif-islem-ent-inv090':'Muhtelif giriş / çıkış','gunluk-net-stok-duzeltme':'Günlük net stok düzeltmesi',
  'pts-uts-erp':'PTS / ÜTS köprüsü','maliyet-eldeki-stok':'Eldeki stok ve maliyet','eski-ent-stok-aktarim':'Eski ENT aktarımı (DepoPlus 1.0)'};
const ME_BI=new Set(['teslim-alma-rcv020']),ME_NOERP={'e-irsaliye':'ornek e-İrsaliye (ERP değil)','pts-uts-erp':'İTS / Tracey (ERP değil)','eski-ent-stok-aktarim':'EBS ara tablosu (DB link)'};
const meC=k=>(ME_PC.find(p=>p[2].includes(k))||[,'#90a4ae'])[1];
const meTone=(v,m)=>/bekl|henüz/i.test(m)?'wait':/error|reject|cancel|fail|=\s*[02]\b|'E'/i.test(v)?'bad':/start|boş|null|'F'|pending/i.test(v)?'wait':/=\s*1\b|'T'|success|approved|completed|onaylan/i.test(v)?'ok':/hata|reddet|gönderilemedi|gitmedi|başarısız|iptal/i.test(m)?'bad':/başar|onaylan|alındı|kabul/i.test(m)?'ok':'';
const meT=f=>[...(f.codes||[]),f.codeHow,f.name,f.about,f.when,f.from,f.service,f.dir,f.resend,f.notes,f.status.where,...f.status.values.map(v=>v.v+' '+v.meaning),...f.maps.map(m=>m.t+' '+m.d),...f.steps.map(s=>s.text+' '+s.reads.join(' ')+' '+s.writes.map(w=>w.table).join(' ')),...f.why.map(w=>w.q+' '+w.text)].join(' ');
// ---------- CM entegrasyonu: every CM <-> MM flow (mm_cm.js): CM screen, MM API, what MM does, tables, result status, why it did not arrive
let MMCMD=null;onData('mm',()=>{MMCMD=typeof MMCM!=='undefined'?MMCM:null});
const mcmF={q:'',v:'g'},mcmOpen={};
const mcmT=f=>[f.name,f.dir,f.about,f.from,f.cm,f.api,f.mm,f.notes,f.status.where,...f.status.values.map(v=>v.v+' '+v.meaning),...f.steps.map(s=>s.text+' '+s.reads.join(' ')+' '+s.writes.map(w=>w.table).join(' ')),...f.why.map(w=>w.q+' '+w.text)].join(' ');
const mcmC=d=>/iki/.test(d)?'#4db6ac':/^CM/.test(d)?'#64b5f6':'#ba68c8';
function mcmSchema(F){
  const W=1400,X1=16,W1=300,X2=X1+W1,X3=X2+250,W3=280,XT=X3+W3+16,WT=W-XT-16,T=60,LH=19,MX=6;
  const cut=(s,n)=>s.length>n?s.slice(0,n-1)+'…':s;
  const tabs=f=>{const w=new Map(),r=new Set();for(const s of f.steps){for(const x of s.writes){const os=w.get(x.table)||new Set();for(const m of x.op.toUpperCase().matchAll(/\b(INSERT|UPDATE|DELETE|MERGE)\b/g))os.add(m[1]);w.set(x.table,os)}for(const t of s.reads)r.add(t)}
    const L=[...[...w].map(([t,o])=>({k:'yazar',t,o:[...o].join('/')})),...[...r].filter(t=>!w.has(t)).map(t=>({k:'okur',t}))];return {L:L.slice(0,MX),more:Math.max(0,L.length-MX)}};
  const wrap=(s,n,max)=>{const o=[];let l='';for(const w of s.split(/\s+/)){if((l+' '+w).trim().length>n){o.push(l);l=w}else l=(l+' '+w).trim()}if(l)o.push(l);return o.slice(0,max).map((x,i,a)=>i===max-1&&o.length>max?x+'…':x)};
  let y=T;const rows=F.map((f,i)=>{const tb=tabs(f),c=mcmC(f.dir),fr=wrap(f.from,38,3),mm=wrap(f.mm,31,3);
    const n=Math.max(tb.L.length+(tb.more?1:0),fr.length+1,mm.length,2),BH=12+n*LH,y0=y;y+=BH+14;const cy=y0+BH/2,out=/^CM/.test(f.dir),bi=/iki/.test(f.dir),ax1=X2+12,ax2=X3-12,mx=(ax1+ax2)/2;
    const tt=[...tb.L.map(x=>`<tspan x="${XT+12}" dy="${LH}" class="me-tk ${x.k}">${x.k}</tspan><tspan class="me-tn" data-t="${esc(x.t)}"> ${esc(x.t.split('.').pop())}${x.o?` <tspan class="me-to">${esc(x.o)}</tspan>`:''}</tspan>`),...(tb.more?[`<tspan x="${XT+12}" dy="${LH}" class="me-tk">+${tb.more} tablo daha (akış kartında)</tspan>`]:[])].join('')||`<tspan x="${XT+12}" dy="${LH}" class="me-tk">tablo yok</tspan>`;
    const tip=`<div class="me-tip"><b>${i+1}. ${esc(f.name)}</b><div><span class="kb">${esc(f.dir)}</span> <code>${esc(f.api)}</code></div><p>${esc(f.about)}</p>${f.status.where?`<div><span class="n">Sonuç:</span> <code>${esc(f.status.where)}</code></div>`:''}</div>`;
    return `<g class="me-gr" data-fl="${esc(f.key)}" data-tip="${esc(tip)}" style="--sc:${c}">
      <rect x="${X1}" y="${y0}" width="${W1}" height="${BH}" rx="8" class="me-gb"/><text y="${y0+4}" class="me-gtt"><tspan x="${X1+14}" dy="${LH}" class="me-gn">${i+1}</tspan><tspan class="me-gt"> ${esc(cut(f.name,30))}</tspan>${fr.map(l=>`<tspan x="${X1+14}" dy="${LH}" class="me-tk">${esc(l)}</tspan>`).join('')}</text>
      <line x1="${ax1}" y1="${cy}" x2="${ax2}" y2="${cy}" class="me-ga${out||bi?'':' in'}" marker-end="url(#mc-ar)"${bi?' marker-start="url(#mc-ar)"':''} ${out||bi?'':`transform="rotate(180 ${mx} ${cy})"`}/>
      <text x="${mx}" y="${cy-8}" class="me-gc">${bi?'iki yönlü':out?'CM gönderir':'MM gönderir'}</text><text x="${mx}" y="${cy+18}" class="me-gm">${esc(cut(f.api,34))}</text>
      <rect x="${X3}" y="${y0}" width="${W3}" height="${BH}" rx="8" class="me-ge"/><text y="${y0+4}" class="me-gtt">${mm.map(l=>`<tspan x="${X3+12}" dy="${LH}" class="me-en">${esc(l)}</tspan>`).join('')}</text>
      <line x1="${X3+W3}" y1="${cy}" x2="${XT}" y2="${cy}" class="me-gj"/>
      <rect x="${XT}" y="${y0}" width="${WT}" height="${BH}" rx="8" class="me-gtb"/><text y="${y0+4}" class="me-gtt">${tt}</text></g>`}).join('');
  return `<div class="me-lg">${[['CM → MM','#64b5f6'],['MM → CM','#ba68c8'],['İki yönlü','#4db6ac']].map(([t,c])=>`<span style="--sc:${c}"><i></i>${t}</span>`).join('')}</div>
    <div class="me-sc me-gw"><svg viewBox="0 0 ${W} ${y+16}" width="${W}" class="me-g" role="img" aria-label="CM MM entegrasyon şeması">
    <defs><marker id="mc-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" class="me-gah"/></marker></defs>
    <text x="${X1+W1/2}" y="24" class="me-gh">CM (ekran / iş)</text><text x="${(X2+X3)/2}" y="24" class="me-gh">Yön · MM servisi</text><text x="${X3+W3/2}" y="24" class="me-gh">MM'de ne olur</text><text x="${XT+WT/2}" y="24" class="me-gh">Tablolar</text>
    <line x1="${X1}" y1="36" x2="${W-16}" y2="36" class="me-gl"/>${rows}</svg></div>
    `;
}
function mmCm(){
  const sec=$('#v-mmcm');
  if(!MMCMD||!MMCMD.F){sec.innerHTML='<p class="note">CM entegrasyonu verisi yok.</p>';return}
  const q=lc(mcmF.q.trim()),TX=Object.fromEntries((MMX&&MMX.T||[]).map(x=>[x.id,x.name])),fs=MMCMD.F.filter(f=>!q||qHit(q,mcmT(f)));
  const body=f=>`<p class="mx-s">${esc(f.about)}</p>
    <dl class="me-dl"><dt>Nereden</dt><dd>${esc(f.from)}</dd><dt>CM tarafı</dt><dd>${esc(f.cm)}</dd><dt>MM servisi</dt><dd><code>${esc(f.api)}</code></dd><dt>MM'de</dt><dd>${esc(f.mm)}</dd>
    ${f.movements.length?`<dt>Stok hareketleri</dt><dd>${f.movements.map(i=>`<button type="button" class="lnk2 me-x" data-x="${i}">${i} ${esc(TX[i]||'')}</button>`).join(' ')}</dd>`:''}</dl>
    <h4 class="me-h me-ha">Akış</h4>${mxSt(f.steps)}
    ${f.status.where?`<h4 class="me-h me-hs">Sonuç / hata nerede</h4><p class="mx-ab"><code>${esc(f.status.where)}</code></p>${f.status.values.length?`<table class="me-tb me-st"><tbody>${f.status.values.map(v=>`<tr class="${meTone(v.v,v.meaning)}"><td><code>${esc(v.v)}</code></td><td>${esc(v.meaning)}</td></tr>`).join('')}</tbody></table>`:''}`:''}
    ${f.why.length?`<h4 class="me-h me-hw">Gitmeme ya da hata nedenleri</h4><ul class="mx-fl">${f.why.map(w=>mxI(Object.assign({screen:'',tables:[]},w))).join('')}</ul>`:''}
    ${f.notes?`<p class="mx-n">${esc(f.notes)}</p>`:''}`;
  sec.innerHTML=`<div class="bar"><input type="text" id="mcmq" placeholder="İşlem, ekran, servis, tablo ya da mesaj ara…" value="${esc(mcmF.q)}">
    <span class="fm-vw" role="group" aria-label="Görünüm">${[['g','Şema'],['f',`Akışlar (${MMCMD.F.length})`]].map(([k,l])=>`<button type="button" data-cv="${k}" class="${mcmF.v===k?'on':''}">${l}</button>`).join('')}</span>${clrBtn('mcmclr')}</div>
    ${mcmF.v==='g'?mcmSchema(fs):fs.map((f,i)=>{const open=q?true:!!mcmOpen[f.key],c=mcmC(f.dir);return `<details class="sm-sec mx-k me-k" data-k="${esc(f.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="mx-id">${MMCMD.F.indexOf(f)+1}</code><b>${esc(f.name)}</b><span class="kb" style="color:${c};border-color:${c}">${esc(f.dir)}</span><span class="n">${esc(f.api)}</span></summary>${open?`<div class="mx-b">${body(f)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan akış yok.</p>'}`;
  typed('mcmq',v=>mcmF.q=v);
  sec.querySelectorAll('[data-cv]').forEach(b=>b.onclick=()=>{mcmF.v=b.dataset.cv;render()});
  $('#mcmclr').onclick=()=>{mcmF.q='';render()};
  sec.querySelectorAll('details.me-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(mcmOpen[k]===d.open)return;mcmOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  sec.querySelectorAll('.me-gr[data-tip]').forEach(g=>{g.onmousemove=e=>tipOn(e,g.dataset.tip);g.onmouseleave=tipOff;g.addEventListener('click',tipOff)});
  sec.querySelectorAll('.me-tn[data-t]').forEach(t=>t.addEventListener('click',e=>{e.stopPropagation();Object.assign(mcF,{t:t.dataset.t,q:'',sch:'',s:'',v:false});go('mmc')}));
  sec.querySelectorAll('.me-gr').forEach(g=>g.onclick=()=>{mcmF.v='f';mcmF.q='';mcmOpen[g.dataset.fl]=true;render();sec.querySelector(`details[data-k="${g.dataset.fl}"]`)?.scrollIntoView()});
  sec.querySelectorAll('.me-x').forEach(b=>b.onclick=()=>{Object.assign(mxF,{q:'',k:''});mxOpen[b.dataset.x]=true;go('mmh')});
  mxWire(sec);
}

// ---------- Loglar: every MM log (mm_logs.js): what it records, who writes it, columns, which value finds a record and where to get it, tested SQL
let MML=null;onData('mm',()=>{MML=typeof MMLOG!=='undefined'?MMLOG:null});
const mlF={q:'',g:''},mlOpen={};
const ML_G=[['Charge ve hasta hesabı','#e57373'],['ERP servis logları','#64b5f6'],['ÜTS / İTS / Tracey','#ba68c8'],['Stok hareketi ve depo','#ffb74d'],['Talep / sipariş geçmişi','#7986cb'],['Mirth ve entegrasyon','#4db6ac'],['Mail / bildirim','#f06292'],['Uygulama logu','#81c784'],['Diğer','#90a4ae']];
const mlC=g=>(ML_G.find(x=>x[0]===g)||ML_G[ML_G.length-1])[1];
const mlT=l=>[l.name,l.group,l.where,l.kind,l.what,l.view,l.notes,...l.examples,...l.who.map(w=>w.text+' '+w.screen),...l.cols.map(c=>c.c+' '+c.m),...l.need.map(n=>n.v+' '+n.from),...l.more.map(m=>m.q)].join(' ');
const mlSql=s=>`<div class="ml-sql"><button type="button" class="mx-cp" title="Kopyala">Kopyala</button><pre>${esc(s).replace(/(:[A-Z][A-Z0-9_]*)/g,'<b class="ml-bind">$1</b>')}</pre></div>`;
function mmLogs(){
  const sec=$('#v-mml');
  if(!MML||!MML.L){sec.innerHTML='<p class="note">MM log verisi yok.</p>';return}
  const q=lc(mlF.q.trim()),gi=g=>{const i=ML_G.findIndex(x=>x[0]===g);return i<0?99:i};
  const L=MML.L.slice().sort((a,b)=>gi(a.group)-gi(b.group)||a.name.localeCompare(b.name,'tr'));
  const xs=L.filter(l=>(!mlF.g||l.group===mlF.g)&&(!q||qHit(q,mlT(l))));
  const gs=[...new Set(L.map(l=>l.group))].sort((a,b)=>gi(a)-gi(b));
  const body=l=>`<p class="mx-s">${esc(l.what)}</p>
    ${l.examples.length?`<div class="ml-ex">${l.examples.map(e=>`<span>${esc(e)}</span>`).join('')}</div>`:''}
    <dl class="me-dl"><dt>Nerede</dt><dd><code>${esc(l.where)}</code> <span class="kb">${esc(l.kind)}</span></dd>
      ${l.who.length?`<dt>Kim yazar</dt><dd>${l.who.map(w=>`<div>${esc(w.text)}${w.screen?` <i class="mx-sc">${esc(w.screen)}</i>`:''}</div>`).join('')}</dd>`:''}
      ${l.view?`<dt>Ekranda</dt><dd>${esc(l.view)}</dd>`:''}
      ${l.rows||l.last?`<dt>UAT</dt><dd>${l.rows?`${esc(l.rows)} kayıt`:''}${l.last?` · son kayıt ${esc(l.last)}`:''}</dd>`:''}</dl>
    ${l.cols.length?`<h4 class="me-h me-ha">Önemli kolonlar</h4><table class="me-tb"><tbody>${l.cols.map(c=>`<tr><td><code>${esc(c.c)}</code></td><td>${esc(c.m)}</td></tr>`).join('')}</tbody></table>`:''}
    <h4 class="me-h me-hr">Nasıl ulaşılır</h4>
    ${l.need.length?`<ul class="mx-fl">${l.need.map(n=>`<li><b>${esc(n.v)}</b>: ${esc(n.from)}</li>`).join('')}</ul>`:''}
    ${l.sql?mlSql(l.sql):''}
    ${l.more.length?`<h4 class="me-h me-hs">Başka sorgular</h4><ul class="mx-fl">${l.more.map(m=>`<li><b>${esc(m.q)}</b><details class="mx-sql"><summary>SQL</summary>${mlSql(m.sql)}</details></li>`).join('')}</ul>`:''}
    ${l.notes?`<p class="mx-n">${esc(l.notes)}</p>`:''}`;
  sec.innerHTML=`<div class="bar"><input type="text" id="mlq" placeholder="Log, tablo, kolon, ekran ya da değer ara…" value="${esc(mlF.q)}">
    <span class="fm-vw" role="group" aria-label="Grup">${[['','Hepsi'],...gs.map(g=>[g,g])].map(([k,l])=>`<button type="button" data-mg="${esc(k)}" class="${mlF.g===k?'on':''}"${k?` style="--sc:${mlC(k)}"`:''}>${esc(l)}${k?` (${L.filter(x=>x.group===k).length})`:` (${L.length})`}</button>`).join('')}</span>${clrBtn('mlclr')}</div>
    ${xs.map((l,i)=>{const open=q?true:!!mlOpen[l.key],c=mlC(l.group);return `<details class="sm-sec mx-k me-k" data-k="${esc(l.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="mx-id">${L.indexOf(l)+1}</code><b>${esc(l.name)}</b><span class="kb" style="color:${c};border-color:${c}">${esc(l.group)}</span><span class="n">${esc(l.where.split(/[ ,;(]/)[0])}</span>${l.rows?`<span class="kb">${esc(l.rows)}</span>`:''}</summary>${open?`<div class="mx-b">${body(l)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan log yok.</p>'}`;
  typed('mlq',v=>mlF.q=v);
  sec.querySelectorAll('[data-mg]').forEach(b=>b.onclick=()=>{mlF.g=b.dataset.mg;render()});
  $('#mlclr').onclick=()=>{Object.assign(mlF,{q:'',g:''});render()};
  sec.querySelectorAll('details.me-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(mlOpen[k]===d.open)return;mlOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  mxWire(sec);
}
function meSchema(SV){
  const o=k=>{const i=ME_ORD.indexOf(k);return i<0?99:i},F=MME.F.slice().sort((a,b)=>o(a.key)-o(b.key));
  const sh=s=>s.replace(/\s*\(.*$/,'').replace(/\s+-\s+.*$/,'').replace(/ Fusion'[ad]an MM'ye| Fusion'a gönderme| ERP'den| ERP'ye/g,'').trim();
  const W=1400,X1=16,W1=280,XT=X1+W1+16,WT=390,X2=XT+WT,X3=X2+250,W3=W-X3-16,T=60,LH=19,MX=6;
  const cut=(s,n)=>s.length>n?s.slice(0,n-1)+'…':s,LOG=/_LOG$|SERVICE_LOG|ERP_TOKEN/;
  const tabs=f=>{const w=new Map(),r=new Set();for(const s of f.steps){for(const x of s.writes)if(!LOG.test(x.table)){const os=w.get(x.table)||new Set();for(const m of x.op.toUpperCase().matchAll(/\b(INSERT|UPDATE|DELETE|MERGE)\b/g))os.add(m[1]);w.set(x.table,os)}for(const t of s.reads)if(!LOG.test(t))r.add(t)}
    const st=(f.status.where.match(/\b[A-Z][A-Z0-9_]+\.[A-Z][A-Z0-9_]+(?:\.[A-Z][A-Z0-9_]+)?/)||[])[0]||'';
    const L=[...[...w].map(([t,o])=>({k:'yazar',t,o:[...o].join('/')})),...[...r].filter(t=>!w.has(t)).map(t=>({k:'okur',t}))];
    return {L:L.slice(0,MX),more:Math.max(0,L.length-MX),st}};
  const way=f=>{const h=f.codeHow||'',d=/doğrudan/i.test(h),m=/mirth/i.test(h);return ME_NOERP[f.key]?'ERP dışı':d&&m?'doğrudan + Mirth':m?'Mirth üzerinden':'doğrudan'};
  let y=T;const rows=F.map((f,i)=>{const tb=tabs(f),codes=f.codes||[],ne=ME_NOERP[f.key];
    const el=codes.length?codes.slice(0,4).map(k=>({k,n:SV[k]?SV[k].n:'resmi listede yok'})):[{k:'',n:ne||sh(f.service.split(/\.\s|MM tarafı/)[0])}];
    const n=Math.max(tb.L.length+(tb.more?1:0)+(tb.st?1:0),el.length,2),BH=12+n*LH,y0=y;y+=BH+14;
    const c=meC(f.key),out=f.dir.startsWith('MM'),bi=ME_BI.has(f.key),cy=y0+BH/2,w=way(f),ax1=X2+12,ax2=X3-12,mx=(ax1+ax2)/2;
    const tt=[...tb.L.map(x=>`<tspan x="${XT+12}" dy="${LH}" class="me-tk ${x.k}">${x.k}</tspan><tspan class="me-tn" data-t="${esc(x.t)}"> ${esc(x.t.split('.').pop())}${x.o?` <tspan class="me-to">${esc(x.o)}</tspan>`:''}</tspan>`),
      ...(tb.more?[`<tspan x="${XT+12}" dy="${LH}" class="me-tk">+${tb.more} tablo daha (akış kartında)</tspan>`]:[]),
      ...(tb.st?[`<tspan x="${XT+12}" dy="${LH}" class="me-tk durum">durum</tspan><tspan class="me-tn" data-t="${esc(tb.st.split('.').slice(0,2).join('.'))}"> ${esc(cut(tb.st.split('.').slice(1).join('.'),40))}</tspan>`]:[])].join('')||`<tspan x="${XT+12}" dy="${LH}" class="me-tk">MM tablosu yok</tspan>`;
    const et=el.map(e=>`<tspan x="${X3+12}" dy="${LH}">${e.k?`<tspan class="me-ek">${esc(e.k)}</tspan> `:''}<tspan class="${e.k&&!SV[e.k]?'me-tk':'me-en'}">${esc(cut(e.n,e.k?30:44))}</tspan></tspan>`).join('');
    const tip=`<div class="me-tip"><b>${i+1}. ${esc(f.name)}</b><div><span class="kb me-d${out?'o':'i'}">${bi?'iki yönlü':esc(f.dir)}</span> <span class="kb">${esc(w)}</span></div>
      ${codes.length?`<div>${codes.map(k=>`<code>${esc(k)}</code> ${esc(SV[k]?SV[k].n+' ('+SV[k].srv+')':'resmi listede yok')}`).join('<br>')}</div>`:''}
      ${tb.st?`<div><span class="n">Dönüş durumu:</span> <code>${esc(tb.st)}</code></div>`:''}${f.codeHow?`<p>${esc(f.codeHow)}</p>`:''}</div>`;
    return `<g class="me-gr" data-fl="${esc(f.key)}" data-tip="${esc(tip)}" style="--sc:${c}">
      <rect x="${X1}" y="${y0}" width="${W1}" height="${BH}" rx="8" class="me-gb"/><text x="${X1+14}" y="${cy+5}" class="me-gn">${i+1}</text><text x="${X1+40}" y="${cy+5}" class="me-gt">${esc(cut(ME_SN[f.key]||sh(f.name),30))}</text>
      <line x1="${X1+W1}" y1="${cy}" x2="${XT}" y2="${cy}" class="me-gj"/>
      <rect x="${XT}" y="${y0}" width="${WT}" height="${BH}" rx="8" class="me-gtb"/><text y="${y0+4}" class="me-gtt">${tt}</text>
      <line x1="${ax1}" y1="${cy}" x2="${ax2}" y2="${cy}" class="me-ga${out||bi?'':' in'}" marker-end="url(#me-ar)"${bi?' marker-start="url(#me-ar)"':''} ${out||bi?'':`transform="rotate(180 ${mx} ${cy})"`}/>
      <text x="${mx}" y="${cy-8}" class="me-gc">${bi?'iki yönlü':out?'MM gönderir':'ERP gönderir'}</text><text x="${mx}" y="${cy+18}" class="me-gm">${esc(w)}</text>
      <rect x="${X3}" y="${y0}" width="${W3}" height="${BH}" rx="8" class="me-ge"/><text y="${y0+4}" class="me-gtt">${et}</text></g>`}).join('');
  const H=y+16;
  return `<div class="me-lg">${ME_PC.map(([t,c])=>`<span style="--sc:${c}"><i></i>${esc(t)}</span>`).join('')}</div>
    <div class="me-sc me-gw"><svg viewBox="0 0 ${W} ${H}" width="${W}" class="me-g" role="img" aria-label="MM ERP entegrasyon şeması">
    <defs><marker id="me-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" class="me-gah"/></marker></defs>
    <text x="${X1+W1/2}" y="24" class="me-gh">MM (DepoPlus) işlemi</text><text x="${XT+WT/2}" y="24" class="me-gh">MM tabloları</text><text x="${(X2+X3)/2}" y="24" class="me-gh">Yön · yol</text><text x="${X3+W3/2}" y="24" class="me-gh">ERP servis kodu · adı</text>
    <line x1="${X1}" y1="36" x2="${W-16}" y2="36" class="me-gl"/>${rows}</svg></div>
    `;
}
function mmErp(){
  const sec=$('#v-mmerp');
  if(!MME||!MME.F){sec.innerHTML='<p class="note">ERP entegrasyonu verisi yok.</p>';return}
  const q=lc(meF.q.trim()),TX=Object.fromEntries((MMX&&MMX.T||[]).map(x=>[x.id,x.name]));
  const MT=new Set(MME.M.map(m=>m.table)),SV=Object.fromEntries((MME.S||[]).map(s=>[s.c,s]));
  const svcB=c=>`<button type="button" class="kb me-sv${SV[c]?'':' me-sx'}" data-sv="${esc(c)}" title="${esc(SV[c]?SV[c].n+' · '+SV[c].srv:'Resmi servis listesinde yok')}">${esc(c)}${SV[c]?` <span>${esc(SV[c].n)}</span>`:''}</button>`;
  const mapL=m=>`<div>${m.t?(MT.has(m.t)?`<button type="button" class="lnk2 me-m" data-m="${esc(m.t)}">${esc(m.t)}</button>`:`<code>${esc(m.t)}</code>`):''}${m.d?` <span class="n">${esc(m.d)}</span>`:''}</div>`;
  const body=f=>`<p class="mx-s">${esc(f.about)}</p>
    <dl class="me-dl">${f.codes&&f.codes.length?`<dt>Servis kodu</dt><dd>${f.codes.map(svcB).join(' ')}${f.codeHow?` <span class="n">${esc(f.codeHow)}</span>`:''}</dd>`:''}<dt>Ne zaman</dt><dd>${esc(f.when)}</dd><dt>Nereden</dt><dd>${esc(f.from)}</dd><dt>Servis</dt><dd>${esc(f.service)}</dd>
    ${f.movements.length?`<dt>Stok hareketleri</dt><dd>${f.movements.map(i=>`<button type="button" class="lnk2 me-x" data-x="${i}">${i} ${esc(TX[i]||'')}</button>`).join(' ')}</dd>`:''}
    ${f.maps.length?`<dt>Eşleşme tabloları</dt><dd>${f.maps.map(mapL).join('')}</dd>`:''}</dl>
    <h4 class="me-h me-ha">Akış</h4>${mxSt(f.steps)}
    <h4 class="me-h me-hs">Dönüş durumu</h4><p class="mx-ab"><code>${esc(f.status.where)}</code></p>${f.status.values.length?`<table class="me-tb me-st"><tbody>${f.status.values.map(v=>`<tr class="${meTone(v.v,v.meaning)}"><td><code>${esc(v.v)}</code></td><td>${esc(v.meaning)}</td></tr>`).join('')}</tbody></table>`:''}
    <h4 class="me-h me-hr">Yeniden gönderme</h4><p class="mx-ab">${esc(f.resend)}</p>
    ${f.why.length?`<h4 class="me-h me-hw">ERP'ye gitmeme nedenleri</h4><ul class="mx-fl">${f.why.map(w=>mxI(Object.assign({screen:'',tables:[]},w))).join('')}</ul>`:''}
    ${f.notes?`<p class="mx-n">${esc(f.notes)}</p>`:''}`;
  const card=(f,n,c)=>{const open=q||meF.k?true:!!meOpen[f.key];return `<details class="sm-sec mx-k me-k" data-k="${esc(f.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="mx-id">${n}</code><b>${esc(f.name)}</b><span class="kb me-d${f.dir.startsWith('MM')?'o':'i'}">${esc(f.dir)}</span>${f.codes&&f.codes.length?f.codes.map(c=>`<span class="kb me-sv${SV[c]?'':' me-sx'}">${esc(c)}</span>`).join(''):`<span class="n">${esc(f.service.split(/\.\s|MM tarafı/)[0].replace(/[\s(,;:]+$/,'').slice(0,70))}</span>`}</summary>${open?`<div class="mx-b">${body(f)}</div>`:''}</details>`};
  const fs=MME.F.filter(f=>(!meF.k||f.dir===meF.k)&&(!q||qHit(q,meT(f))));
  const ms=MME.M.map(m=>({m,rows:q?m.rows.filter(r=>qHit(q,r.join(' '))):m.rows})).filter(o=>!q||o.rows.length||qHit(q,o.m.table+' '+o.m.what+' '+o.m.used));
  const dirs=[...new Set(MME.F.map(f=>f.dir))];
  sec.innerHTML=`<div class="bar"><input type="text" id="meq" placeholder="İşlem, servis, tablo, durum ya da kod ara…" value="${esc(meF.q)}">
    <span class="fm-vw" role="group" aria-label="Görünüm">${[['g','Şema'],['f',`Akışlar (${MME.F.length})`],...(MME.S?[['s',`Servis kodları (${MME.S.length})`]]:[]),['m',`Eşleşme tabloları (${MME.M.length})`]].map(([k,l])=>`<button type="button" data-mv="${k}" class="${meF.v===k?'on':''}">${l}</button>`).join('')}</span>
    ${meF.v==='f'?`<span class="fm-vw" role="group" aria-label="Yön">${[['','Hepsi'],...dirs.map(d=>[d,d])].map(([k,l])=>`<button type="button" data-md="${esc(k)}" class="${meF.k===k?'on':''}">${esc(l)}</button>`).join('')}</span>`:''}${clrBtn('meclr')}</div>
    ${meF.v==='f'?`<div class="me-lg">${ME_PC.map(([t,c])=>`<span style="--sc:${c}"><i></i>${esc(t)}</span>`).join('')}</div>
      ${(()=>{const o=k=>{const i=ME_ORD.indexOf(k);return i<0?99:i},N=Object.fromEntries(MME.F.slice().sort((a,b)=>o(a.key)-o(b.key)).map((f,i)=>[f.key,i+1]));
        return fs.slice().sort((a,b)=>N[a.key]-N[b.key]).map(f=>card(f,N[f.key],meC(f.key))).join('')})()||'<p class="note">Uyan akış yok.</p>'}`
    :meF.v==='g'?meSchema(SV)
    :meF.v==='s'?(()=>{const by=c=>MME.F.filter(f=>(f.codes||[]).includes(c)),hit=s=>!q||qHit(q,[s.c,s.n,s.srv,s.url,...by(s.c).map(f=>f.name)].join(' '));
      const fb=f=>`<button type="button" class="lnk2 me-fl" data-fl="${esc(f.key)}">${esc(f.name)}</button>`;
      const rows=MME.S.filter(hit).map(s=>`<tr id="me-sv-${esc(s.c)}"><td><code class="me-svc">${esc(s.c)}</code></td><td>${esc(s.n)}</td><td><span class="kb me-srv${s.srv==='Fusion'?'f':'o'}">${esc(s.srv)}</span></td><td><code class="me-url">${esc(s.url)}</code></td><td>${by(s.c).map(fb).join('<br>')||'<span class="n">—</span>'}</td></tr>`).join('');
      const xs=(MME.X||[]).filter(x=>!q||qHit(q,x.code+' '+x.what));
      return `<div class="me-sc"><table class="me-tb me-svt"><thead><tr><th>Kod</th><th>Servis adı</th><th>Sunucu</th><th>Adres</th><th>Kullanan akışlar</th></tr></thead><tbody>${rows}</tbody></table></div>
        ${xs.length?`<h4 class="me-h me-hw" style="margin-top:14px">Resmi listede olmayan kodlar</h4><table class="me-tb"><tbody>${xs.map(x=>`<tr><td><code class="me-svc">${esc(x.code)}</code></td><td>${esc(x.what)}</td><td>${by(x.code).map(fb).join('<br>')}</td></tr>`).join('')}</tbody></table>`:''}`})()
    :ms.map(({m,rows})=>{const open=q?true:!!meOpen['m:'+m.table];return `<details class="sm-sec mx-k me-k" data-k="m:${esc(m.table)}" id="me-${esc(m.table)}"${open?' open':''}><summary><b>${esc(m.table)}</b><span class="n">${esc(m.what)}</span><span class="kb">${m.rows.length} satır</span></summary>${open?`<div class="mx-b"><p class="mx-ab"><b>Kullanan:</b> ${esc(m.used)}</p><div class="me-sc"><table class="me-tb"><thead><tr>${m.cols.map(c=>`<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(c=>`<td${/^(IN|OUT|T|F)$/.test(c)?` class="me-v${c[0]}"`:''}>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>${m.notes?`<p class="mx-n">${esc(m.notes)}</p>`:''}</div>`:''}</details>`}).join('')||'<p class="note">Uyan eşleşme yok.</p>'}`;
  typed('meq',v=>meF.q=v);
  sec.querySelectorAll('[data-mv]').forEach(b=>b.onclick=()=>{meF.v=b.dataset.mv;render()});
  sec.querySelectorAll('[data-md]').forEach(b=>b.onclick=()=>{meF.k=b.dataset.md;render()});
  $('#meclr').onclick=()=>{Object.assign(meF,{q:'',k:''});render()};
  sec.querySelectorAll('details.me-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(meOpen[k]===d.open)return;meOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  sec.querySelectorAll('.me-m').forEach(b=>b.onclick=()=>{meF.v='m';meF.q='';meOpen['m:'+b.dataset.m]=true;render();document.getElementById('me-'+b.dataset.m)?.scrollIntoView()});
  sec.querySelectorAll('[data-sv]').forEach(b=>b.onclick=()=>{meF.v='s';meF.q='';render();document.getElementById('me-sv-'+b.dataset.sv)?.scrollIntoView({block:'center'})});
  sec.querySelectorAll('.me-gr[data-tip]').forEach(g=>{g.onmousemove=e=>tipOn(e,g.dataset.tip);g.onmouseleave=tipOff;g.addEventListener('click',tipOff)});
  sec.querySelectorAll('.me-tn[data-t]').forEach(t=>t.addEventListener('click',e=>{e.stopPropagation();Object.assign(mcF,{t:t.dataset.t,q:'',sch:'',s:'',v:false});go('mmc')}));
  sec.querySelectorAll('.me-fl,.me-gr').forEach(b=>b.onclick=()=>{meF.v='f';meF.q='';meF.k='';meOpen[b.dataset.fl]=true;render();sec.querySelector(`details[data-k="${b.dataset.fl}"]`)?.scrollIntoView()});
  sec.querySelectorAll('.me-x').forEach(b=>b.onclick=()=>{Object.assign(mxF,{q:'',k:''});mxOpen[b.dataset.x]=true;go('mmh')});
  mxWire(sec);
}

// ---------- registration: tabs, header, schema data set, Ctrl K, link state
onData('mm',()=>schSet('mm',D.MM&&D.MM.SG?Object.assign(mkSch(D.MM.SG),{pin:true,     // EF / DDL FKs and SQL JOINs: the FK / JOIN choice stays
  legend:[[gsSw('var(--w)'),'EF ilişkisi / tanımlı FK: çocuk.FK → ana.anahtar'],[gsSw('var(--mute)'),'JOIN (SQL ve prosedürlerdeki kolon eşleşmesi)'],[gsLw,'çizgi kalınlığı: kaç sorguda geçtiği']],
  hint:''}):null));
Object.assign(SCOL,{STK_DEPO:'#26a69a',STK_KALEM:'#2e86ab',STK_MAGAZA:'#8e5ea2',STK_SATINALMA:'#c98a0b',STK_TEDARIK:'#d1495b'});     // schema dots in the schema view
// Ekran ⇄ Tablo: the shared view (web/core/flowview.js) on this project's own layers (core/views/flowmap.py, D.FL.mm)
const MMF=flowTab('mm','mmf',{lay:[[1,'API'],[2,'AppService'],[3,'Data']],midTitle:'API → AppService → Data',actTitle:'Web aksiyonu (DepoPlus.Web)',scrTitle:'Ekran (view / JS)',termTitle:'Data metodu / prosedür',tabTitle:'MM tablosu',unit:'Data metodu',ckLabel:'MM'});
app('mm',{views:{mmf:[()=>MMF.F?MMF.F.scr($('#v-mmf')):($('#v-mmf').innerHTML='<p class="note">Ekran ⇄ Tablo verisi yok.</p>')],mm:[nav,'nav'],mme:[mme],mms:[sch,'sch'],mmr:[mmRisk,'risk'],mmc:[mmCols],mmh:[mmTx],mmerp:[mmErp],mmcm:[mmCm],mml:[mmLogs]},nav:'mm',navFlow:true,sch:{mms:'mm'},ck:'MM arayüz',preset:'mm',navCond:true,
  hash:{'#mmekran':'mmf','#mm':'mm','#mmentity':'mme','#mmschema':'mms','#mmkolon':'mmc','#mmhareket':'mmh','#mmerp':'mmerp','#mmlog':'mml','#mmcm':'mmcm'},nodata:"<p class=\"note\">MM verisi yok.</p>",
  hdr:()=>({title:'MM Kod Haritası',sub:`${(D.MM||{}).sub||'MM verisi yok'} · güncelleme: ${D.built||'-'}`,L:(D.MM||{}).layers||{},ly:(D.MM||{}).ly||[]})});
// Ctrl K: tables / entities, views, web and API actions, AppService and Data methods, procedures -> "MM: Entity / Tablo" with the box pinned
HOOK.ck.push(add=>{if(!MM||!MM.T)return;const clr=()=>Object.assign(mmF,{q:'',mode:'',mod:'',sch:''}),tabOpen=i=>()=>{mmSel=i;mmMode='ent';clr();mmPin=null;go('mme')};
    const inv=m=>{const o={};for(const k in m)for(const v of m[k])(o[v]=o[v]||[]).push(+k);return o},WV=inv(MM.VW),DA=inv(MM.AD);
    MM.T.forEach((t,i)=>{add('MM tablosu',t[0],(t[2]?'entity '+t[2]+' · ':'')+'kim yazıyor / okuyor',tabOpen(i));if(t[2])add('MM entity',t[2],t[0]+(t[3]?' · '+t[3].split('/').pop():''),tabOpen(i))});
    MM.V.forEach((v,i)=>{if((MM.VW[i]||[]).length)add('MM ekranı (view)',v.replace(/^DepoPlus\.Web\//,''),'ulaştığı API, Data metotları ve tablolar',()=>{mmView=i;mmMode='scr';clr();mmPin=null;go('mme')})});
    const viaData=(ds,pin)=>{const d=ds.find(d=>(MM.DT[d]||[]).length||(MM.DP[d]||[]).some(p=>(MM.PT[p]||[]).length));if(d==null||!mmPinTo('d',d))return false;mmPin=pin||'d'+d;mmKey=mmKey_();return true},PD=inv(MM.DP);
    MM.W.forEach((n,w)=>add('MM web aksiyonu',mmShort(n),n.split(':')[0]+' · ekrandan tabloya',()=>{const v=(WV[w]||[])[0];
      if(v!=null){mmView=v;mmMode='scr';clr();mmPin='w'+w;mmKey=mmKey_();go('mme')}else if(viaData((MM.WA[w]||[]).flatMap(a=>MM.AD[a]||[]),'w'+w))go('mme')}));
    MM.A.forEach((n,a)=>add('MM API aksiyonu',mmShort(n),n.split(':')[0]+' · tablosu',()=>{if(viaData(MM.AD[a]||[],'a'+a))go('mme')}));
    MM.D.forEach((n,d)=>add('MM Data metodu',mmShort(n),n.split(':')[0]+((MM.DU[d]||[]).length?' · AppService '+MM.DU[d].map(mmShort).slice(0,2).join(', '):''),()=>{if(mmPinTo('d',d))go('mme')}));
    const US={};for(const d in MM.DU)for(const u of MM.DU[d])(US[u]=US[u]||[]).push(+d);
    for(const u in US)add('MM AppService metodu',mmShort(u),u.split(':')[0]+' · çağırdığı Data metodu',()=>{if(viaData(US[u]))go('mme')});
    MM.P.forEach((n,p)=>add('MM prosedürü',n,'çağıran Data metodu',()=>{if(mmPinTo('p',p)||viaData(PD[p]||[]))go('mme');else mmNoTab(p)}));     // procs have no table of their own here: the calling Data method
    if(SCH.mm)SCH.mm.S.t.forEach((t,i)=>add('MM tablo ilişkileri',t,'MM şema ilişkileri',()=>{go('mms');selS=i;schPin=null;render()}))});
HOOK.state.mme=()=>MM&&MM.T?{m:mmMode,t:mmSel!=null?MM.T[mmSel][0]:'',vw:mmView!=null?MM.V[mmView]:'',q:mmF.q,em:mmF.mode,cap:mmF.cap,mod:mmF.mod,sch:mmF.sch,pin:mmPin}:{};
// Ctrl K: every MM column (table.column with its meaning) and every table -> "Kolon anlamları" opened on it
HOOK.ck.push(add=>{if(!MMC||!MMC.T)return;const to=(t,q)=>()=>{Object.assign(mcF,{t,q,sch:'',s:''});go('mmc')};
  for(const t of MMC.T){add('MM kolon anlamları',t[0],`${t[2].length} kolon${t[1]?' · '+t[1]:''}`,to(t[0],''));for(const c of t[2])add('MM kolonu',t[0].split('.')[1]+'.'+c[0],`${c[4]} · ${MCS[c[5]]||c[5]}`,to(t[0],c[0]))}});
HOOK.ck.push(add=>{if(!MMX||!MMX.T)return;for(const x of MMX.T)add('MM stok hareketi',`${x.id} ${x.name}`,`${x.enum}${x.stock?' · '+x.stock:''}`,()=>{Object.assign(mxF,{q:'',k:''});mxOpen[x.id]=true;go('mmh')})});
HOOK.ck.push(add=>{if(!MME||!MME.F)return;for(const f of MME.F)add('MM ERP akışı',f.name,`${f.dir} · ${f.service}`,()=>{Object.assign(meF,{q:'',k:'',v:'f'});meOpen[f.key]=true;go('mmerp')});
  for(const s of MME.S||[])add('MM ERP servis kodu',`${s.c} ${s.n}`,`${s.srv} · ${s.url.split('/').pop()}`,()=>{Object.assign(meF,{q:s.c,k:'',v:'s'});go('mmerp')});
  for(const m of MME.M)add('MM ERP eşleşme tablosu',m.table,m.what,()=>{Object.assign(meF,{q:'',k:'',v:'m'});meOpen['m:'+m.table]=true;go('mmerp')})});
HOOK.ck.push(add=>{if(!MML||!MML.L)return;for(const l of MML.L)add('MM logu',l.name,`${l.group} · ${l.where.split(/[ ,;(]/)[0]}`,()=>{Object.assign(mlF,{q:'',g:''});mlOpen[l.key]=true;go('mml')})});
HOOK.ck.push(add=>{if(!MMCMD||!MMCMD.F)return;for(const f of MMCMD.F)add('MM CM entegrasyonu',f.name,`${f.dir} · ${f.api}`,()=>{Object.assign(mcmF,{q:'',v:'f'});mcmOpen[f.key]=true;go('mmcm')})});
HOOK.state.mmcm=()=>({q:mcmF.q,cv:mcmF.v});
HOOK.load.mmcm=(g)=>Object.assign(mcmF,{q:g('q'),v:g('cv')||'g'});
HOOK.state.mml=()=>({q:mlF.q,lg:mlF.g});
HOOK.load.mml=(g)=>Object.assign(mlF,{q:g('q'),g:g('lg')});
HOOK.state.mmerp=()=>({q:meF.q,k:meF.k,ev:meF.v});
HOOK.load.mmerp=(g)=>Object.assign(meF,{q:g('q'),k:g('k'),v:g('ev')||'g'});
HOOK.state.mmh=()=>({q:mxF.q,k:mxF.k});
HOOK.load.mmh=(g)=>Object.assign(mxF,{q:g('q'),k:g('k')});
HOOK.state.mmc=()=>({q:mcF.q,t:mcF.t,sch:mcF.sch,s:mcF.s,d:mcF.d,val:mcF.v});
HOOK.load.mmc=(g,n,b)=>Object.assign(mcF,{q:g('q'),t:g('t'),sch:g('sch'),s:g('s'),d:b('d'),v:b('val')});
HOOK.state.mmr=()=>({q:mmRiskF.q,cap:mmRiskF.cap,m:mmRiskF.mode,k:mmRiskF.kind});
HOOK.load.mme=(g,n,b)=>{if(!MM||!MM.T)return;mmMode=g('m')==='scr'?'scr':'ent';const t=MM.T.findIndex(x=>x[0]===g('t'));if(t>=0)mmSel=t;const w=MM.V.indexOf(g('vw'));if(w>=0)mmView=w;
    Object.assign(mmF,{q:g('q'),mode:g('em'),cap:n('cap',60),mod:g('mod'),sch:g('sch')});mmPin=g('pin')||null;mmKey=mmKey_()};
HOOK.load.mmr=(g,n,b)=>Object.assign(mmRiskF,{q:g('q'),cap:n('cap',30),mode:g('m')||'w',kind:g('k')});
gecisTab('mmgc',{own:/^MM_\w+\./,g:'mm',data:()=>typeof GEC_mm!=='undefined'?GEC_mm:null,state:()=>typeof GECS_mm!=='undefined'?GECS_mm:null,sch:'mm',flows:[()=>(D.FL||{}).mm],ck:'MM'});
