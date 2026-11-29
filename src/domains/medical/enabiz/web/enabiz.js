// ======================================================================================================================
// domains/medical/enabiz/web/enabiz.js: E-Nabız (ENabizFrontend Angular + ENabizV3 ASP.NET Core) part of the map. codemap.py puts it in place of its
// "@web:enabiz/enabiz.js" mark in web/shell.html (one HTML file, same <script>). Uses the shared code (go, render, flow, sch, nav, fo, typed ...)
// and registers itself through app(), SCH, HOOK; the shared code never names E-Nabız.
// ======================================================================================================================

// ---------- E-Nabız entity map: entity / table <- repository <- API action <- Angular service <- component (and the other way)
let EN=null;onData('en',()=>{EN=D.EN||null;enDs=EN?[...new Set(EN.E.flatMap(e=>e[5]))].sort((a,b)=>parseInt(a)-parseInt(b)||a.localeCompare(b,'tr')):[];enDg=new Set((EN&&EN.Dg)||[])});     // D.EN comes with the data file
let enMode='ent',enSel=null,enComp=null,enGen=false,enPin=null,enKey='';
const enF={q:'',mode:'',cap:60,ds:''};
let enDs=[];   // veri paketleri ("103 Muayene Bilgisi")
let enDg=new Set();
const enShort=s=>String(s).replace(/^ENabiz(?:Web)?(?:\.\w+)?:/,'');
const enKey_=()=>enMode+'|'+(enMode==='ent'?enSel:enComp)+'|'+enGen;     // a change of this drops the pinned chain
function ent(){
  const sec=$('#v-ent');
  if(!EN){sec.innerHTML='<p class="note">E-Nabız verisi yok.</p>';return}
  const E=EN.E,byName=new Map(E.map((e,i)=>[e[0],i])),byTab=new Map();E.forEach((e,i)=>{if(!byTab.has(e[1]))byTab.set(e[1],i)});
  // inverse maps for "Ekran → Entity": component -> services -> APIs -> repository methods -> tables
  const inv=m=>{const o={};for(const k in m)for(const v of m[k])(o[v]=o[v]||[]).push(+k);return o};
  const CS=inv(EN.SC),SA=inv(EN.AS),AD=inv(EN.DA),DT={},TT={};
  for(const t in EN.T){TT[t]=EN.T[t].filter(([d])=>enGen||!enDg.has(d));for(const [d,m] of TT[t])(DT[d]=DT[d]||[]).push([t,m])}
  const nG=e=>(EN.T[e[1]]||[]).filter(([d])=>enDg.has(d)).length;
  const compTabs=c=>{const ts=new Map();for(const s of CS[c]||[])for(const a of SA[s]||[])for(const d of AD[a]||[])for(const [t,m] of DT[d]||[])if(ts.get(t)!=='W')ts.set(t,m);return ts};
  if(enSel==null){let b=0,bn=-1;E.forEach((e,i)=>{const n=(TT[e[1]]||[]).length;if(n>bn){bn=n;b=i}});enSel=b}
  if(enComp==null){let b=0,bn=-1;EN.C.forEach((c,i)=>{const n=compTabs(i).size;if(n>bn){bn=n;b=i}});enComp=b}
  const dsOk=x=>!enF.ds||x[5].includes(enF.ds);
  if(!dsOk(E[enSel])){const i=E.findIndex(dsOk);if(i>=0)enSel=i}
  const e=E[enSel],CAP=enF.cap||Infinity,eq=lc(enF.q.trim()),aOk=a=>!eq||qHit(eq,EN.A[a]);
  const tOk=t=>!enF.ds||byTab.has(t)&&dsOk(E[byTab.get(t)]);
  sec.innerHTML=`<div class="bar"><span class="fm-vw" role="group" aria-label="Yön"><button data-m="ent" class="${enMode==='ent'?'on':''}">Tablo → Ekran</button><button data-m="scr" class="${enMode==='scr'?'on':''}">Ekran → Tablo</button></span>
    ${enMode==='ent'?`<input type="text" id="enin" list="enl" placeholder="Tablo ya da entity seç…" value="${esc(e[0])}"><datalist id="enl">${E.filter(dsOk).map(x=>`<option value="${esc(x[0])}">${esc(x[1])}</option>`).join('')}${E.filter(dsOk).map(x=>`<option value="${esc(x[1])}">${esc(x[0])}</option>`).join('')}</datalist>`
      :`<input type="text" id="enci" list="encl" placeholder="Ekran (Angular bileşeni) seç…" value="${esc(EN.C[enComp][1])}"><datalist id="encl">${EN.C.map(c=>`<option value="${esc(c[1])}">${esc(c[0])}</option>`).join('')}</datalist>`}
    <label style="font-size:13px;color:var(--mute);display:flex;gap:6px;align-items:center" title="Her veri paketinden çağrılan ortak taban metotları (Dataset…)"><input type="checkbox" id="engen"${enGen?' checked':''}> Generic taban metotlarını göster</label>
    <select id="ends">${fo('','Tüm veri paketleri',enF.ds)}${enDs.map(x=>fo(x,x,enF.ds)).join('')}</select>
    <input type="text" id="enq" placeholder="API aksiyonu ara…" value="${esc(enF.q)}">${modeSel('enmode',enF.mode)}
    <select id="encap">${[30,60,150,0].map(n=>fo(n,n?`Sütun başına ${n}`:'Sınırsız',enF.cap)).join('')}</select>${clrBtn('enclr')}
    ${legend}</div><div class="schwrap"><div class="card" id="enf"></div><div class="card side" id="ens"></div></div>
    `;
  sec.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{enMode=b.dataset.m;ent()});
  $('#engen').onchange=x=>{enGen=x.target.checked;ent()};
  typed('enq',v=>enF.q=v);$('#enmode').onchange=x=>{enF.mode=x.target.value;ent()};$('#encap').onchange=x=>{enF.cap=+x.target.value;ent()};
  $('#ends').onchange=x=>{enF.ds=x.target.value;ent()};
  $('#enclr').onclick=()=>{Object.assign(enF,{q:'',mode:'',cap:60,ds:''});enPin=null;ent()};
  if($('#enin'))$('#enin').onchange=x=>{const v=x.target.value.trim(),i=byName.has(v)?byName.get(v):byTab.get(v.toUpperCase());if(i!=null){enSel=i;ent()}};
  if($('#enci'))$('#enci').onchange=x=>{const v=x.target.value.trim(),i=EN.C.findIndex(c=>c[1]===v||c[0]===v);if(i>=0){enComp=i;ent()}};
  const cols=[],links=[],ln=new Set(),L2=(a,b,m)=>{const k=a+'>'+b;if(!ln.has(k)){ln.add(k);links.push({a,b,m})}};
  if(enMode==='ent'){
    const ds=(TT[e[1]]||[]).filter(([d,m])=>(!enF.mode||m===enF.mode)&&(!eq||(EN.DA[d]||[]).some(aOk))).slice(0,CAP),as=new Set(),ss=new Set(),cs=new Set();
    for(const [d,m] of ds){L2('d'+d,'t',m);for(const a of EN.DA[d]||[]){if(!aOk(a))continue;as.add(a);L2('a'+a,'d'+d,m)}}
    for(const a of as)for(const s of EN.AS[a]||[]){ss.add(s);L2('s'+s,'a'+a)}
    for(const s of ss)for(const c of EN.SC[s]||[]){cs.add(c);L2('c'+c,'s'+s)}
    const pick=(set,n)=>[...set].slice(0,CAP);
    cols.push({title:'Ekran (Angular bileşeni)',nodes:pick(cs).map(c=>({id:'c'+c,label:EN.C[c][1],title:`<b>${esc(EN.C[c][1])}</b><br>${esc(EN.C[c][0])}`,onclick:()=>{enComp=c;enMode='scr';ent()}}))},
      {title:'Angular servisi',nodes:pick(ss).map(s=>({id:'s'+s,label:EN.S[s],title:esc(EN.S[s])}))},
      {title:'API aksiyonu (ENabizV3)',nodes:pick(as).map(a=>({id:'a'+a,label:enShort(EN.A[a]),title:esc(EN.A[a])}))},
      {title:'Repository metodu',nodes:ds.map(([d,m])=>({id:'d'+d,label:enShort(EN.D[d]),mark:m==='W'?'var(--w)':'var(--r)',title:`${esc(EN.D[d])}<br>${m==='W'?'yazıyor':'okuyor'}`}))},
      {title:'Tablo',nodes:[{id:'t',label:e[1],mark:'var(--hl)',title:`<b>${esc(e[1])}</b><br>entity ${esc(e[0])}`}]});
  }else{
    const c=enComp,ss=CS[c]||[],as=new Set(),dd=new Map(),ts=new Map();
    for(const s of ss){L2('c','s'+s);for(const a of SA[s]||[]){if(!aOk(a))continue;as.add(a);L2('s'+s,'a'+a)}}
    for(const a of as)for(const d of AD[a]||[]){const tl=(DT[d]||[]).filter(([t,m])=>(!enF.mode||m===enF.mode)&&tOk(t));if(!tl.length)continue;L2('a'+a,'d'+d);for(const [t,m] of tl){if(dd.get(d)!=='W')dd.set(d,m);if(ts.get(t)!=='W')ts.set(t,m);L2('d'+d,'t'+t,m)}}
    cols.push({title:'Ekran',nodes:[{id:'c',label:EN.C[c][1],mark:'var(--hl)',title:`<b>${esc(EN.C[c][1])}</b><br>${esc(EN.C[c][0])}`}]},
      {title:'Angular servisi',nodes:ss.slice(0,CAP).map(s=>({id:'s'+s,label:EN.S[s],title:esc(EN.S[s])}))},
      {title:'API aksiyonu (ENabizV3)',nodes:[...as].slice(0,CAP).map(a=>({id:'a'+a,label:enShort(EN.A[a]),title:esc(EN.A[a])}))},
      {title:'Repository metodu',nodes:[...dd].slice(0,CAP).map(([d,m])=>({id:'d'+d,label:enShort(EN.D[d]),mark:m==='W'?'var(--w)':'var(--r)',title:esc(EN.D[d])}))},
      {title:'Tablo (entity)',nodes:[...ts].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||x[0].localeCompare(y[0])).slice(0,CAP).map(([t,m])=>({id:'t'+t,label:t,mark:m==='W'?'var(--w)':'var(--r)',
        title:`<b>${esc(t)}</b><br>${byTab.has(t)?'entity '+esc(E[byTab.get(t)][0])+' · ':''}entity ayrıntısı`,onclick:()=>{if(byTab.has(t)){enSel=byTab.get(t);enMode='ent';ent()}}}))});
  }
  if(enMode==='ent'?!(TT[e[1]]||[]).length:!(CS[enComp]||[]).length)$('#enf').innerHTML=`<p class="note">${enMode==='ent'?'Bu entity\'yi okuyan / yazan repository metodu yok.':'Bu ekrandan entity\'ye giden API çağrısı yok.'}</p>`;
  else{const k=enKey_();if(k!==enKey){enKey=k;enPin=null}      // a new selection drops the pinned chain
    flow($('#enf'),cols,links,{colW:220,gap:60,pin:true,pinned:enPin,onpin:id=>{enPin=id}})}
  // side panel
  let h='';
  if(enMode==='ent'){
    const nw=(TT[e[1]]||[]).filter(x=>x[1]==='W').length,nr=(TT[e[1]]||[]).length-nw;
    const inc=E.map((x,i)=>[x,i]).filter(([x])=>x[6].includes(enSel));
    h=`<h3>${esc(e[0])} <span style="color:var(--mute);font-weight:400">· entity</span></h3>${SCH.en&&SCH.en.S.t.includes(e[1])?`<span class="lnk2" data-sch="${esc(e[1])}">tablo ilişkileri (şema) →</span>`:''}
      <div class="fm-info" style="margin:0"><dl><dt>Tablo</dt><dd><code>${esc(e[1])}</code></dd><dt>EF eşlemesi</dt><dd><code>${esc(e[2])}</code></dd>
      <dt>Veri paketi</dt><dd>${e[5].length?e[5].map(esc).join(', '):'—'}</dd><dt>Repository</dt><dd>${nw} metot yazıyor, ${nr} metot okuyor${nG(e)&&!enGen?` · ${nG(e)} generic taban metodu gizli`:''}</dd></dl></div>
      <h3 style="margin-top:12px">İlişkiler (${e[4].length})</h3>${e[4].map(r=>{const j=byName.get(r[3]);return `<div class="rel"${j!=null?` data-e="${j}"`:''}><b>${esc(r[0])}</b> <span style="color:var(--mute)">${r[1]==='many'?'çok (HasMany)':'tek (HasOne)'}</span>${r[3]?` → <span class="lnk2">${esc(r[3])}</span>`:''}${r[2]?`<br><code>FK ${esc(r[2])}</code>`:''}</div>`}).join('')||'<div class="sm-meta">Tanımlı ilişki yok.</div>'}
      ${inc.length?`<h3 style="margin-top:12px">Buna bağlanan entity'ler (${inc.length})</h3>${inc.map(([x,i])=>`<div class="rel" data-e="${i}"><span class="lnk2">${esc(x[0])}</span> <span style="color:var(--mute)">${esc(x[1])}</span></div>`).join('')}`:''}
      <h3 style="margin-top:14px">Kolonlar (${e[3].length}) <span style="color:var(--mute);font-weight:400">· özellik → kolon, turuncu = anahtar</span></h3>
      <div class="colgrid">${e[3].map(([p,c,k])=>`<span class="${k?'j':''}" title="${esc(p)}">${esc(p)} → ${esc(c)}</span>`).join('')||'<span>Kolon adı = özellik adı</span>'}</div>`;
  }else{
    const ts=compTabs(enComp);
    h=`<h3>${esc(EN.C[enComp][1])}</h3><div class="sm-meta">${esc(EN.C[enComp][0])}</div>
      <h3 style="margin-top:12px">Ulaştığı entity'ler (${ts.size})</h3>${[...ts].sort((x,y)=>(x[1]!=='W')-(y[1]!=='W')||x[0].localeCompare(y[0])).map(([t,m])=>{const j=byTab.get(t);return `<div class="rel"${j!=null?` data-e="${j}"`:''}><span class="tc ${m}">${esc(t)}</span> ${j!=null?`<span class="sm-meta">${esc(E[j][0])}</span>`:''}</div>`}).join('')||'<div class="sm-meta">Yok.</div>'}`;
  }
  $('#ens').innerHTML=h;
  $('#ens').querySelectorAll('[data-e]').forEach(d=>d.onclick=()=>{enSel=+d.dataset.e;enMode='ent';ent()});
  $('#ens').querySelectorAll('[data-sch]').forEach(d=>d.onclick=()=>{schUse('en');const j=S.t.indexOf(d.dataset.sch);if(j>=0)selS=j;go('ens');scrollTo(0,0)});
}

// ---------- E-Nabız risk: ENABIZ tables written from the most API actions / screens, repository methods called from the most of them
const enRiskF={q:'',cap:30,mode:'w',gen:false};
function enRiskData(){   // api -> components, repository method -> [apis, components, tables written / read]
  const AC={};for(const a in EN.AS){const c=new Set();for(const s of EN.AS[a])for(const x of EN.SC[s]||[])c.add(x);AC[a]=c}
  const DC={},DT={};for(const d in EN.DA){const c=new Set();for(const a of EN.DA[d])for(const x of AC[a]||[])c.add(x);DC[d]=c}
  for(const t in EN.T)for(const [d,m] of EN.T[t])(DT[d]=DT[d]||[]).push([t,m]);
  return {AC,DC,DT}}
function enTabPin(d,DT){const tl=(DT[d]||[]).slice().sort((x,y)=>(x[1]!=='W')-(y[1]!=='W'));const i=tl.length?EN.E.findIndex(e=>e[1]===tl[0][0]):-1;   // a repository method -> its (written) entity, chain pinned
  if(i<0)return false;enSel=i;enMode='ent';if(enDg.has(+d))enGen=true;enPin='d'+d;enKey=enKey_();return true}
function enRisk(){
  const sec=$('#v-risk');
  if(!EN){sec.innerHTML='<p class="note">E-Nabız verisi yok.</p>';return}
  const q=lc(enRiskF.q.trim()),w=enRiskF.mode==='w',{AC,DC,DT}=enRiskData(),okD=d=>enRiskF.gen||!enDg.has(+d);
  // score = what a change would reach: writing API actions count most, then the screens (Angular components) behind them
  let tr=Object.keys(EN.T).map(t=>{const wa=new Set(),ra=new Set(),wc=new Set(),rc=new Set();let wd=0;
    for(const [d,m] of EN.T[t]){if(!okD(d))continue;if(m==='W')wd++;for(const a of EN.DA[d]||[]){(m==='W'?wa:ra).add(a);for(const c of AC[a]||[])(m==='W'?wc:rc).add(c)}}
    const c=new Set([...wc,...rc]);return {id:t,n:t,w:wa.size,r:ra.size,wc:wc.size,c:c.size,wd,s:w?wa.size*3+wc.size*2:wa.size*3+ra.size+c.size*2}}).filter(x=>w?x.w:x.w+x.r);
  let pr=EN.D.map((n,d)=>({id:d,n:enShort(n),full:n,a:(EN.DA[d]||[]).length,c:(DC[d]||new Set()).size,tw:(DT[d]||[]).filter(x=>x[1]==='W').length,tr:(DT[d]||[]).length,g:enDg.has(d)}))
    .filter(x=>okD(x.id)&&x.tr&&(!w||x.tw)).map(x=>({...x,s:x.a+x.c*2+(w?x.tw*4:0)}));
  const sortCut=xs=>xs.filter(x=>!q||qHit(q,x.n)).sort((a,b)=>b.s-a.s||a.n.localeCompare(b.n));
  tr=sortCut(tr);pr=sortCut(pr);
  const lvl=(xs,x)=>{const all=xs.length,i=xs.indexOf(x);return i<all*.1?['Yüksek','var(--w)']:i<all*.35?['Orta','#e0a23a']:['Düşük','var(--r)']};
  const rows=(xs,lab,num,title)=>{const mx=Math.max(1,...xs.map(x=>x.s));return xs.slice(0,enRiskF.cap||Infinity).map(x=>{const [lt,lc2]=lvl(xs,x);
    return `<div class="rk-row" data-k="${lab}" data-i="${esc(x.id)}" title="${esc(title(x))}"><b><span class="rk-lv" style="background:${lc2}">${lt}</span>${esc(x.n)}</b><span class="rk-bar"><i style="width:${Math.round(100*x.s/mx)}%;background:${lc2}"></i></span><span class="rk-n">${num(x)}</span></div>`}).join('')||'<p class="note">Uyan yok.</p>'};
  sec.innerHTML=`<div class="bar"><input type="text" id="erq" placeholder="Tablo ya da repository metodu ara…" value="${esc(enRiskF.q)}">
    <select id="erm">${fo('w','Yazma riski (yazılan tablo, yazan metot)',enRiskF.mode)}${fo('a','Tüm erişim (okuma dahil)',enRiskF.mode)}</select>
    <select id="erc">${[30,60,150,0].map(n=>fo(n,n?`İlk ${n}`:'Hepsi',enRiskF.cap)).join('')}</select>
    <label style="font-size:13px;color:var(--mute);display:flex;gap:6px;align-items:center" title="Her veri paketinden çağrılan ortak taban metotları (Dataset…)"><input type="checkbox" id="erg"${enRiskF.gen?' checked':''}> Generic taban metotları dahil</label>${clrBtn('erclr')}</div>
    <div class="rk"><div class="card"><h3>ENABIZ tabloları</h3><div class="sm-meta">${tr.length} tablo</div>${rows(tr,'t',x=>`${x.w} yazan · ${x.r} okuyan · ${x.c} ekran`,x=>`${x.n}: ${x.w} API aksiyonu yazıyor (${x.wd} repository metodu), ${x.r} okuyor, ${x.c} ekrandan ulaşılıyor`)}</div>
    <div class="card"><h3>Repository metotları</h3><div class="sm-meta">${pr.length} metot</div>${rows(pr,'d',x=>`${x.a} API · ${x.c} ekran · ${x.tw} tablo`,x=>`${x.full}${x.g?' (generic taban)':''}: ${x.a} API aksiyonu çağırıyor, ${x.c} ekran, ${x.tw} tabloya yazıyor, ${x.tr-x.tw} tabloyu okuyor`)}</div></div>`;
  typed('erq',v=>enRiskF.q=v);$('#erm').onchange=e=>{enRiskF.mode=e.target.value;render()};$('#erc').onchange=e=>{enRiskF.cap=+e.target.value;render()};
  $('#erg').onchange=e=>{enRiskF.gen=e.target.checked;render()};$('#erclr').onclick=()=>{Object.assign(enRiskF,{q:'',cap:30,mode:'w',gen:false});render()};
  sec.querySelectorAll('.rk-row').forEach(r=>r.onclick=()=>{
    if(r.dataset.k==='t'){const i=EN.E.findIndex(e=>e[1]===r.dataset.i);if(i<0)return;enSel=i;enMode='ent';enPin=null;go('ent')}
    else if(enTabPin(r.dataset.i,DT))go('ent');scrollTo(0,0)});
}

// ---------- E-Nabız column meanings: every E_NABIZ_* table's columns with the package field and SKRS code system they carry
// ENCOL (domains/medical/enabiz/web/data/enabiz_cols.js, domains/medical/enabiz/code/columns.py build): T [table, entity, package no, package title, config file:line,
//   [[column, type, meaning, "no · FIELD", SKRS guid, SKRS name, source rehber|skrs|alan|kod|'', entity property,
//   values of a type column {k kind, v [[value, count, meaning]], s where from, x CM -> E-Nabız transform, n note} | 0]]]
let ECD=null,ECT=[];
const ecF={q:'',t:'',b:false,v:false},ecOpen={},ecSchO={};
const ecVt=c=>c[8]?c[8].v.map(v=>v[0]+' '+v[2]).join(' '):'';
const ecVo=new Set(),ecN=n=>n==null?'':(+n).toLocaleString('tr-TR');
const ecK=v=>v==='NULL'?[2,0,'']:/^-?\d+([.,]\d+)?$/.test(v)?[0,parseFloat(v.replace(',','.')),'']:[1,0,v];
const ecSort=(a,b)=>{const x=ecK(a[0]),y=ecK(b[0]);return x[0]-y[0]||x[1]-y[1]||x[2].localeCompare(y[2],'tr')};
function ecV(c,k){const d=c[8];if(!d)return '';if(!d.v.length)return '';
  return `<div class="ec-v${ecVo.has(k)?' open':''}" data-v="${esc(k)}">${[...d.v].sort(ecSort).map(([v,n,m])=>`<span class="ec-vl${/bulunamad/.test(m)?' none':''}" title="${n!=null?esc(ecN(n)+' kayıt'):''}"><code>${esc(v)}</code>${m&&!/bulunamad/.test(m)?' '+esc(m):''}</span>`).join('')}<button type="button" class="lnk ec-more">${ecVo.has(k)?'Daha az':'Tümünü gör'}</button></div>`}
function ecFit(e){const b=e.querySelector('.ec-more'),ch=[...e.querySelectorAll('.ec-vl,.ec-vn')];ch.forEach(x=>x.classList.remove('hid'));
  if(e.classList.contains('open')||!ch.length){if(b&&!e.classList.contains('open'))b.remove();return}
  const top=ch[0].offsetTop,line=x=>x.offsetTop<=top+2;let n=0;ch.forEach(x=>{if(!line(x)){x.classList.add('hid');if(x.classList.contains('ec-vl'))n++}});
  if(!n){b.remove();return}
  for(let i=ch.length-1;i>0&&!line(b);i--)if(!ch[i].classList.contains('hid'))ch[i].classList.add('hid')
  b.textContent=`Tümünü gör (${ch.filter(x=>x.classList.contains('ec-vl')).length})`}
function ecMore(sec){sec.querySelectorAll('.ec-v[data-v]').forEach(ecFit);
  sec.querySelectorAll('.ec-more').forEach(b=>b.onclick=()=>{const e=b.parentNode,k=e.dataset.v,o=!ecVo.has(k);o?ecVo.add(k):ecVo.delete(k);e.classList.toggle('open',o);b.textContent='Daha az';ecFit(e)})}
const ECB=new Set(['ID','BILGI','ENABIZ_TRANSMISSION_STATUSU_ID','EKLE_TARIH','UPDATE_DATE','EKLE_KULLANICI','UPDATE_USER','AKTIF']);    // ENabizEntity columns, the same in every table
// most used first: repository methods reading / writing the table (generic base ones left out) + the API actions calling them; ties by name
onData('en',()=>{ECD=typeof ENCOL!=='undefined'?ENCOL:null;ECT=ECD&&ECD.T?ECD.T.map(t=>{const ds=new Set(((EN&&EN.T['ENABIZ.'+t[0]])||[]).filter(([d])=>!enDg.has(d)).map(([d])=>d)),as=new Set();
  for(const d of ds)for(const a of EN.DA[d]||[])as.add(a);return [t,ds.size+as.size,ds.size,as.size]}).sort((a,b)=>b[1]-a[1]||a[0][0].localeCompare(b[0][0])):[]});
function enCols(){
  const sec=$('#v-enc');
  if(!ECD||!ECD.T){sec.innerHTML='<p class="note">E-Nabız kolon anlamı verisi yok.</p>';return}
  const q=lc(ecF.q.trim()),cnt={},tOk=t=>!ecF.t||t[0]===ecF.t;
  const cMatch=(t,c)=>(ecF.b||!ECB.has(c[0]))&&(!ecF.v||c[8])&&(!q||qHit(q,t[0]+' '+c[0]+' '+c[2]+' '+c[3]+' '+c[5]+' '+c[7]+' '+ecVt(c)));
  for(const t of ECD.T)if(tOk(t))for(const c of t[5])if(cMatch(t,c))cnt[c[6]]=(cnt[c[6]]||0)+1;
  const byE=EN?new Map(EN.E.map((e,i)=>[e[1],i])):new Map();
  // used: an entity maps the table, a repository method reads / writes it (EN.T) or a CM procedure of the graph does (D.T); the rest go to the bottom
  const gT=new Set(D.T||[]),used=k=>byE.has('ENABIZ.'+k)||byE.has(k)||!!(EN&&EN.T&&(EN.T['ENABIZ.'+k]||[]).length)||gT.has(k);
  const all=!!(ecF.t||q||ecF.v),low=new Map(),put=(s,r)=>(low.get(s)||low.set(s,[]).get(s)).push(r);
  let html='',nt=0,nc=0;
  for(const [t,u,nd,na] of ECT){if(!tOk(t))continue;const cs=t[5].filter(c=>cMatch(t,c));
    if(!cs.length&&(q||ecF.v))continue;nt++;nc+=cs.length;
    const k=t[0],u=used(k),sc='ENABIZ',why=[...(u?[]:[{k:'kod',l:'kodda yok',t:'E-Nabız kodunda ve CM prosedürlerinde geçmiyor.'}]),...tdWhy('en','ENABIZ.'+k,u&&!((EN&&EN.T&&EN.T['ENABIZ.'+k])||[]).some(x=>x[1]==='W'))],lo=why.length>0;
    if(lo&&!all&&!ecSchO[sc]){put(sc,'');continue}
    const open=all?true:!!ecOpen[k],e=byE.get('ENABIZ.'+k)??byE.get(k);
    const row=`<details class="sm-sec ec-t" data-${lo?'u':'k'}="${esc(k)}"${open?' open':''}><summary><b>${esc(k)}</b>${tdB(why)}${t[2]?`<span class="ec-ad">${esc(t[2])} · ${esc(t[3]||'')}</span>`:''}${e!=null?`<button type="button" class="lnk ec-e" data-e="${e}" title="Entity / Tablo sekmesinde aç">Entity / Tablo</button>`:''}</summary>
      ${open?cs.map(c=>`<div class="ec-r"><code class="ec-c">${esc(c[0])}</code><span class="ec-ty">${c[1]?`<b class="ec-tp ec-t${/^(NUMBER|INTEGER|FLOAT)/.test(c[1])?'n':/CHAR/.test(c[1])?'s':/^(DATE|TIMESTAMP)/.test(c[1])?'d':'b'}">${esc(c[1])}</b>`:''}</span><span class="ec-m${c[6]?'':' none'}">${esc(c[2])}</span>${ecV(c,t[0]+'.'+c[0])}</div>`).join(''):''}</details>`;
    if(!lo)html+=row;else put(sc,row)}
  const nl=[...low.values()].reduce((a,r)=>a+r.length,0);
  if(nl)html+=`<h3 class="cl-un-h">Boş, eski ya da kodda geçmeyen tablolar<span class="n">${nl} tablo</span></h3>`+[...low].sort((a,b)=>a[0].localeCompare(b[0])).map(([s,rs])=>{const o=all||!!ecSchO[s];
    return `<details class="sm-sec cl-sch" data-s="${esc(s)}"${o?' open':''}><summary><b>${esc(s)}</b><span class="kb">${rs.length} tablo</span></summary>${o?`<div class="cl-sb">${rs.join('')}</div>`:''}</details>`}).join('')
  sec.innerHTML=`<div class="bar"><input type="text" id="ecq" placeholder="Kolon, anlam, paket alanı ya da SKRS ara…" value="${esc(ecF.q)}">
    <input type="text" id="ect" list="ectl" placeholder="Tablo seç (hepsi)…" value="${esc(ecF.t)}"><datalist id="ectl">${ECT.map(([t])=>`<option value="${esc(t[0])}">${esc((t[2]?t[2]+' · ':'')+(t[3]||t[1]))}</option>`).join('')}</datalist>
    <label class="fm-sw" title="Belli değerler alan kolonlar (tip, durum, bayrak, SKRS kodu)"><input type="checkbox" id="ecv"${ecF.v?' checked':''}><span class="tr"></span>Yalnız tip kolonları</label>
    <label class="fm-sw" title="Her tabloda ortak kolonlar: ID, BILGI, ENABIZ_TRANSMISSION_STATUSU_ID, INSERT_/UPDATE_ DATE/USER, AKTIF"><input type="checkbox" id="ecb"${ecF.b?' checked':''}><span class="tr"></span>Ortak kolonlar</label>
    ${clrBtn('ecclr')}</div>
    
    ${html||'<p class="note">Uyan kolon yok.</p>'}`;
  ecMore(sec);typed('ecq',v=>ecF.q=v);
  $('#ect').onchange=e=>{const v=e.target.value.trim();ecF.t=ECD.T.some(t=>t[0]===v)?v:'';render()};
  $('#ecb').onchange=e=>{ecF.b=e.target.checked;render()};$('#ecv').onchange=e=>{ecF.v=e.target.checked;render()};
  $('#ecclr').onclick=()=>{Object.assign(ecF,{q:'',t:'',b:false,v:false});render()};
  sec.querySelectorAll('details.ec-t').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k||d.dataset.u;if(ecOpen[k]===d.open)return;ecOpen[k]=d.open;if(d.open&&!d.querySelector('.ec-r'))render()});
  sec.querySelectorAll('details.cl-sch').forEach(d=>d.ontoggle=()=>{if(all)return;const s=d.dataset.s,was=!!ecSchO[s];ecSchO[s]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('.ec-e').forEach(b=>b.onclick=e=>{e.preventDefault();enSel=+b.dataset.e;enMode='ent';enPin=null;enF.ds='';go('ent');scrollTo(0,0)});
}

// ---------- Loglar: what E-Nabız logs, where and how to reach it (domains/medical/enabiz/web/data/enabiz_logs.js). The same card format as the
// MM and CM Loglar tabs: group buttons, numbered cards in the group's colour, sections under coloured headings, code with a copy button
const elF={q:'',g:''},elOpen={};
const EL_C=['#4dd0e1','#81c784','#ffb74d'],EL_H={do:'me-ha',who:'me-hr',to:'me-hs',off:'me-hw'};     // group colours: application log, database, monitoring screens; heading colour per section kind
const elCode=s=>`<div class="ml-sql"><button type="button" class="mx-cp" title="Kopyala">Kopyala</button><pre>${brHl(esc(s))}</pre></div>`;
function enLogs(){
  const sec=$('#v-enl');
  if(typeof ELOG==='undefined'){sec.innerHTML='<p class="note">E-Nabız log verisi yok.</p>';return}
  const q=lc(elF.q.trim()),L=ELOG.flatMap((G,gi)=>G.items.map(it=>({g:G.g,c:EL_C[gi%3],k:G.g+'|'+it.t,it})));
  const xs=L.filter(x=>(!elF.g||x.g===elF.g)&&(!q||qHit(q,x.it.t+' '+x.it.sub+' '+x.it.sec.map(s=>s[0]+' '+s[2]+' '+(s[3]||'')).join(' '))));
  const body=it=>it.sec.map(([h,c,v,code])=>`<h4 class="me-h ${EL_H[c]||''}">${esc(h)}</h4><p>${esc(v)}</p>${code?elCode(code):''}`).join('');
  sec.innerHTML=`<div class="bar"><input type="text" id="elq" placeholder="Log, tablo, adres ya da kolon ara…" value="${esc(elF.q)}">
    <span class="fm-vw" role="group" aria-label="Grup">${[['','',L.length],...ELOG.map((G,gi)=>[G.g,EL_C[gi%3],G.items.length])].map(([k,c,n])=>`<button type="button" data-eg="${esc(k)}" class="${elF.g===k?'on':''}"${k?` style="--sc:${c}"`:''}>${esc(k||'Hepsi')} (${n})</button>`).join('')}</span>${clrBtn('elclr')}</div>
    ${xs.map(x=>{const open=q?true:!!elOpen[x.k];return `<details class="sm-sec mx-k me-k" data-k="${esc(x.k)}" style="--sc:${x.c}"${open?' open':''}><summary><code class="mx-id">${L.indexOf(x)+1}</code><b>${esc(x.it.t)}</b><span class="kb" style="color:${x.c};border-color:${x.c}">${esc(x.g)}</span><span class="n">${esc(x.it.sub)}</span>${x.it.tag?`<span class="kb">${esc(x.it.tag)}</span>`:''}</summary><div class="mx-b">${body(x.it)}</div></details>`}).join('')||'<p class="note">Uyan log yok.</p>'}`;
  typed('elq',v=>elF.q=v);
  sec.querySelectorAll('[data-eg]').forEach(b=>b.onclick=()=>{elF.g=b.dataset.eg;render()});
  $('#elclr').onclick=()=>{Object.assign(elF,{q:'',g:''});render()};
  sec.querySelectorAll('details.me-k').forEach(d=>d.ontoggle=()=>{elOpen[d.dataset.k]=d.open});
  sec.querySelectorAll('.mx-cp').forEach(b=>b.onclick=()=>{copyText(b.nextElementSibling.textContent).catch(()=>{});b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1200)});
}

// status flow diagram + queue panel (domains/medical/enabiz/web/data/enabiz_akis.js)
function rhAkis(){
  if(typeof ENAK==='undefined')return '';
  const S=ENAK.st,P=typeof ENPK!=='undefined'?ENPK:[],ad=n=>{const p=P.find(x=>x.no===n);return p?p.ad.replace(/ \(.*\)$/,''):''};
  const box=(id,x,y,w,cls)=>{const [n,m,t]=S[id];return `<g class="ak-n ${cls||''}" data-s="${id}"><title>${esc(`${id} ${n}\n${m}\nNe yapılır: ${t}`)}</title><rect x="${x}" y="${y}" width="${w}" height="54" rx="10"/><circle cx="${x+22}" cy="${y+27}" r="13"/><text class="ak-id" x="${x+22}" y="${y+32}">${id}</text><text class="ak-nm" x="${x+42}" y="${y+33}">${esc(n)}</text></g>`};
  const lb=(x,y,t,a)=>`<text class="ak-lb" x="${x}" y="${y}"${a?` text-anchor="${a}"`:''}>${esc(t)}</text>`;
  const svg=`<svg class="ak-svg" viewBox="0 0 900 270" role="img" aria-label="Gönderim durumu akışı"><defs><marker id="akA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z"/></marker></defs>
    <g class="ak-e">
      <path d="M150,57 H222"/><path d="M402,57 H578"/><path d="M330,84 V170"/><path d="M402,197 H490 Q520,197 560,100"/>
      <path d="M690,84 V170"/><path d="M760,170 Q800,130 780,86"/><path d="M640,30 Q490,-12 340,30"/>
    </g>
    ${lb(186,46,'yazılır','middle')}${lb(490,48,'gönderim başarılı','middle')}${lb(340,132,'Bakanlık hata')}${lb(470,186,'düzeltip Gönder','middle')}
    ${lb(700,124,'veri değişti')}${lb(700,140,'(Yenile / Kaydet)')}${lb(806,124,'yeniden gider')}${lb(806,140,'→ 2 ya da 3')}${lb(490,14,'Gönderilmedi yap / Yeniden Gönder','middle')}
    <g class="ak-s"><rect x="10" y="33" width="140" height="48" rx="24"/><text x="80" y="62">CM hazırlık</text></g>
    ${box('1',224,30,178)}${box('2',580,30,200)}${box('3',224,170,178,'ak-bad')}${box('4',600,170,180,'ak-upd')}${box('5',10,190,190,'ak-off')}
  </svg>`;
  const chip=([no,by])=>`<span class="ak-c" title="${esc('Kuyruğa yazan: '+by)}"><b>${esc(no)}</b>${esc(ad(no))}</span>`;
  return `<div class="ak">
    <div class="ak-hd"><h3>Gönderim durumu akışı</h3><span class="br-info" role="button" aria-label="Açıklama" tabindex="0" title="Gönderilecek sayılan durumlar: 1, 3, 4.">ⓘ</span></div>
    ${svg}
    <div class="ak-who">${ENAK.who.map(([a,b])=>`<span title="${esc(b)}">${esc(a)}</span>`).join('')}</div>
    <div class="ak-q"><h4>Kuyruk: E_NABIZ_GONDERILECEKLER <span class="br-info" role="button" aria-label="Açıklama" tabindex="0" title="${esc(ENAK.rules.join('\n'))}">ⓘ</span></h4>
      <div class="ak-two"><div><h5>Kuyruktan hemen gidenler</h5><div class="ak-cs">${ENAK.q.map(chip).join('')}</div></div>
      <div><h5>Kuyruğa düşmeyenler · nasıl gider</h5><div class="br-cts"><table>${ENAK.nq.map(([a,b,c])=>`<tr><th>${esc(a)}</th><td><b>${esc(b)}</b> · ${esc(c)}</td></tr>`).join('')}</table></div></div></div></div>
  </div>`;
}
// ---------- Gönderim rehberi: "hasta e-Nabız'da görünmüyor" - the steps in order (domains/medical/enabiz/web/data/enabiz_rehber.js), each with its SQL to copy
const rhOpen={0:true};
function enRh(){
  const sec=$('#v-eng');
  if(typeof ENRH==='undefined'){sec.innerHTML='<p class="note">Rehber verisi yok.</p>';return}
  const ul=xs=>xs&&xs.length?`<ul class="ep-ul">${xs.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:'';
  const chain=["CM'de geliş","Hazırlık (PREPARE_101)","101 tablosu","101 gider → SYS takip no","Diğer paketler (102, 103, 105 …)","e-Nabız'da görünür"];
  const step=(s,i)=>`<details class="sm-sec rh-c" data-i="${i}"${rhOpen[i]?' open':''}><summary><span class="ep-no">${i+1}</span><b>${esc(s.t.replace(/^\d+\.\s*/,''))}</b></summary><div class="rh-b">
    <p class="rh-w">${esc(s.w)}</p>
    <div class="rh-sql"><div class="rh-sh"><span>Toad sorgusu</span><button type="button" class="lnk rh-cp" data-cp="${i}">SQL'i kopyala</button></div><pre class="br-pre">${brHl(esc(s.q))}</pre></div>
    <div class="rh-two"><div><h4>Sonuç nasıl okunur</h4>${ul(s.r)}</div><div><h4>Ne yapılır</h4>${ul(s.f)}</div></div></div></details>`;
  sec.innerHTML=rhAkis()+`<div class="rh-top"><h3>Hasta e-Nabız'da görünmüyor ya da paket gitmedi</h3>
    <div class="rh-chain">${chain.map(c=>`<span>${esc(c)}</span>`).join('<i>→</i>')}</div>
    <details class="br-f br-f-do"><summary>Nasıl işler</summary><p>${esc(ENRH.intro)}</p></details>
    <details class="br-f br-f-who"><summary>Durum kodları</summary><div class="br-cts"><table>${ENRH.st.map(([a,b,c])=>`<tr><th><code>${esc(a)}</code></th><td><b>${esc(b)}</b> · ${esc(c)}</td></tr>`).join('')}</table></div></details></div>
    ${ENRH.steps.map(step).join('')}`;
  sec.querySelectorAll('details.rh-c').forEach(d=>d.ontoggle=()=>{rhOpen[d.dataset.i]=d.open});
  sec.querySelectorAll('[data-cp]').forEach(b=>b.onclick=()=>{const t=ENRH.steps[+b.dataset.cp].q;
    copyText(t).then(()=>toast('SQL kopyalandı'),()=>prompt('SQL:',t))});
}

// ---------- Veri paketleri: one card per data package (domains/medical/enabiz/web/data/enabiz_paket.js) - what it reports, where it comes from in CM, how it is sent,
// what it needs and why it may not go; a table opens its columns in Kolon anlamları
const epF={q:''},epOpen={};
const EPCLK='<svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 4.5V8l2.4 1.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
const epHow=g=>/^\s*otomatik/i.test(g)?'Otomatik':/^\s*cm anında/i.test(g)?'CM anında':/^\s*elle/i.test(g)?'Elle':/103 ile birlikte|ile birlikte/i.test(g)?'Paketle birlikte':g?'Diğer':'';
function enPk(){
  const sec=$('#v-enp');
  if(typeof ENPK==='undefined'){sec.innerHTML='<p class="note">Veri paketi verisi yok.</p>';return}
  const q=lc(epF.q.trim()),T=typeof ENCOL!=='undefined'?ENCOL.T||[]:[];
  const txt=p=>[p.no,p.ad,p.ne,p.cmEk.join(' '),p.pr.join(' '),p.tb.join(' '),p.enEk.join(' '),p.gon,p.cmGon,p.on,p.dur,p.hata.join(' ')].join(' ');
  const C=t=>`<code>${esc(t)}</code>`,list=xs=>xs.length?`<ul class="ep-ul">${xs.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:'';
  const tbl=t=>{const n=t.replace(/^ENABIZ\./,''),r=T.find(x=>x[0]===n);return r?`<a href="#" class="ep-tb" data-tb="${esc(n)}" title="Kolon anlamlarında aç">${C(t)}</a> <span class="br-cf">${r[5].length} kolon</span>`:C(t)};
  const ps=[...ENPK].sort((a,b)=>a.no.slice(0,3)-b.no.slice(0,3)||a.no-b.no).filter(p=>!q||qHit(q,txt(p)));
  const card=p=>{const k=p.no,how=epHow(p.gon||p.cmGon),off=p.dur&&!/^\s*açık/i.test(p.dur),sub=p.no.length>3,L=[];
    const row=(h,v)=>v&&L.push(`<tr><th>${esc(h)}</th><td>${v}</td></tr>`);
    row('Ne bildirir',esc(p.ne||''));
    row("CM'de nereden",p.cmEk.map(t=>`<span class="br-x">${esc(t)}</span>`).join(''));
    row('Hazırlayan',p.pr.map(C).join(' '));
    row('Tablolar',p.tb.map(tbl).join('<br>'));
    row("E-Nabız'da",list(p.enEk));
    row('Ne zaman gider',esc(p.gon));
    if(p.cmGon&&p.cmGon!==p.gon)row('CM tarafında',esc(p.cmGon));
    row('Ön koşul',esc(p.on));
    row('Durum',esc(p.dur));
    row('Neden gitmeyebilir',list(p.hata));
    return `<details class="sm-sec ep-c${sub?' ep-sub':''}" data-k="${esc(k)}"${q||epOpen[k]?' open':''}><summary><span class="ep-no">${esc(p.no)}</span><b>${esc(p.ad||'')}</b>`
      +`${off?`<span class="ep-off" title="${esc(p.dur)}">kısıtlı</span>`:''}${how?`<span class="ep-how" title="${esc(p.gon||p.cmGon)}">${EPCLK}${esc(how)}</span>`:''}</summary>`
      +`<div class="br-cts"><table>${L.join('')}</table></div></details>`};
  sec.innerHTML=`<div class="bar"><input type="text" id="epq" placeholder="Paket no, ad, ekran, tablo ya da prosedür ara…" value="${esc(epF.q)}"></div>
    ${ps.length?ps.map(card).join(''):'<p class="note">Uyan paket yok.</p>'}`;
  typed('epq',v=>epF.q=v);
  sec.querySelectorAll('details.ep-c').forEach(d=>d.ontoggle=()=>{epOpen[d.dataset.k]=d.open});
  sec.querySelectorAll('[data-tb]').forEach(a=>a.onclick=e=>{e.preventDefault();Object.assign(ecF,{t:a.dataset.tb,q:''});go('enc');scrollTo(0,0)});
}

HOOK.ck.push(add=>{if(typeof ENPK!=='undefined')ENPK.forEach(p=>add('Veri paketi',`${p.no} ${p.ad}`,p.ne||'',()=>{epF.q=p.no;go('enp')}))});
// ---------- registration: tabs, header, schema data set, Ctrl K, link state
onData('en',()=>schSet('en',D.EN&&D.EN.SG?Object.assign(mkSch(D.EN.SG),{pin:true,noKind:true,center:'ENABIZ.E_NABIZ_PATIENT_RECORD_101',     // EF relations only: no FK / JOIN choice
  legend:[[gsSw('var(--w)'),'İlişki: çocuk.FK → ana.anahtar']],
  hint:''}):null));
// Ekran ⇄ Tablo: the shared view (web/core/flowview.js) on this project's own layers (core/views/flowmap.py, D.FL.en)
const ENF=flowTab('en','enf',{lay:[[1,'Application'],[2,'Repository']],midTitle:'Application → Repository',actTitle:'API aksiyonu (ENabizV3)',preTitle:'Angular servisi',scrTitle:'Ekran (Angular bileşeni)',termTitle:'Repository / prosedür',tabTitle:'E-Nabız tablosu',unit:'veri metodu',ckLabel:'E-Nabız'});
app('en',{views:{enf:[()=>ENF.F?ENF.F.scr($('#v-enf')):($('#v-enf').innerHTML='<p class="note">Ekran ⇄ Tablo verisi yok.</p>')],en:[nav,'nav'],ent:[ent],ens:[sch,'sch'],enc:[enCols],enp:[enPk],eng:[enRh],enl:[enLogs],enr:[enRisk,'risk']},nav:'en',navFlow:true,shotCap:'kişisel bilgiler gizli',sch:{ens:'en'},preset:'angular',ck:'E-Nabız arayüz',
  hash:{'#enekran':'enf','#enabiz':'en','#entity':'ent','#enschema':'ens','#enkolon':'enc','#enlog':'enl'},nodata:"<p class=\"note\">E-Nabız verisi yok.</p>",
  hdr:()=>({title:'E-Nabız Kod Haritası',sub:`ENabizFrontend (Angular) → ENabizV3 (ASP.NET Core) → ENABIZ tabloları ve prosedürler · güncelleme: ${D.built||'-'}`,L:D.layersEN||{},ly:[['ng','Angular bileşen'],['ngsvc','Angular servis'],['api','API aksiyonu'],['util','Application'],['dal','Repository'],['proc','Prosedür'],['table','Tablo/View']]}),
  forms:{enabiz:{form:F=>`E-Nabız · ${F.title} (Hasta detayı)`,q:'E-Nabız alanı / butonu',qs:(F,q)=>`${F.title} · ${fmL(F).form} ${(q[5]||[]).join('/')||String(q[0]).split(':')[1]||''}`}}});
HOOK.ck.push(add=>{if(!EN)return;
  EN.E.forEach((e,i)=>add('E-Nabız entity',e[0],e[1]+(e[5].length?' · '+e[5].join(', '):''),()=>{enSel=i;enMode='ent';enF.ds='';go('ent')}));
    EN.C.forEach((c,i)=>add('E-Nabız bileşeni',c[1],c[0],()=>{enComp=i;enMode='scr';enF.ds='';go('ent')}));
    // veri paketleri (the form-style panel, section opened), API actions and repository methods (Entity with the chain pinned), tables (şema)
    const F=FM.enabiz;if(F&&F.tree)F.tree.forEach(s=>{if(s.sec!=null)add('E-Nabız veri paketi',s.sec,'alanlar, kart butonları, API, ENABIZ tablosu',()=>{
      const n=openForm('enabiz');if(!n)return;(fmOpen.enabiz=fmOpen.enabiz||{})[s.sec]=true;fmQ='';fmDraw(['enabiz',F]);const x=document.querySelector(`.fm-s[data-sec="${CSS.escape(s.sec)}"]`);(x||$('#nvf')).scrollIntoView({block:'start'})})});
    EN.A.forEach((n,a)=>add('E-Nabız API aksiyonu',enShort(n),'Entity: ulaştığı tablo',()=>{const {DT}=enRiskData();
      const ds=Object.keys(EN.DA).filter(d=>EN.DA[d].includes(a)&&DT[d]).sort((x,y)=>enDg.has(+x)-enDg.has(+y));enF.q='';enF.ds='';
      if(!ds.length||!enTabPin(ds[0],DT)){enMode='ent'}else enPin='a'+a;enKey=enKey_();go('ent')}));
    EN.D.forEach((n,d)=>add('E-Nabız repository metodu',enShort(n),enDg.has(d)?'generic taban · Entity':'Entity: tablosu',()=>{enF.q='';enF.ds='';if(enTabPin(d,enRiskData().DT))go('ent')}));
    if(SCH.en)SCH.en.S.t.forEach((t,i)=>add('E-Nabız tablosu',t,'şema ilişkileri',()=>{go('ens');selS=i;schPin=null;render()}))});
// Ctrl K: every E_NABIZ_* column (table.column with its meaning) and every table -> "Kolon anlamları" opened on it
HOOK.ck.push(add=>{if(!ECD||!ECD.T)return;const to=(t,q)=>()=>{Object.assign(ecF,{t,q,s:'',k:false,v:false,b:ECB.has(q)});go('enc')};
  for(const t of ECD.T){add('E-Nabız kolon anlamları',t[0],`${t[5].length} kolon${t[2]?' · paket '+t[2]+' '+t[3]:''}`,to(t[0],''));
    for(const c of t[5])if(!ECB.has(c[0]))add('E-Nabız kolonu',t[0]+'.'+c[0],`${c[3]?c[3]+' · ':''}${c[2]}`,to(t[0],c[0]))}});
HOOK.state.enc=()=>({q:ecF.q,t:ecF.t,b:ecF.b,v:ecF.v});
HOOK.state.enl=()=>({q:elF.q,lg:elF.g});
HOOK.load.enl=g=>Object.assign(elF,{q:g('q'),g:g('lg')});
HOOK.load.enc=(g,n,b)=>Object.assign(ecF,{q:g('q'),t:g('t'),b:b('b'),v:b('v')});
HOOK.state.ent=()=>EN?{m:enMode,e:enSel!=null?EN.E[enSel][0]:'',c:enComp!=null?EN.C[enComp][1]:'',q:enF.q,em:enF.mode,cap:enF.cap,ds:enF.ds,g:enGen,pin:enPin}:{};
HOOK.state.enr=()=>({q:enRiskF.q,cap:enRiskF.cap,m:enRiskF.mode,g:enRiskF.gen});
HOOK.load.ent=(g,n,b)=>{if(!EN)return;enMode=g('m')==='scr'?'scr':'ent';const e=EN.E.findIndex(x=>x[0]===g('e'));if(e>=0)enSel=e;const c=EN.C.findIndex(x=>x[1]===g('c'));if(c>=0)enComp=c;
    enGen=b('g');Object.assign(enF,{q:g('q'),mode:g('em'),cap:n('cap',60)});enPin=g('pin')||null;enKey=enKey_();Object.assign(enF,{ds:g('ds')})};
HOOK.load.enr=(g,n,b)=>Object.assign(enRiskF,{q:g('q'),cap:n('cap',30),mode:g('m')||'w',gen:b('g')});
gecisTab('engc',{own:/^ENABIZ\./,g:'en',data:()=>typeof GEC_en!=='undefined'?GEC_en:null,state:()=>typeof GECS_en!=='undefined'?GECS_en:null,sch:'en',flows:[()=>(D.FL||{}).en,()=>(D.FL||{}).ad],dep:['ad'],ck:'E-Nabız'});
