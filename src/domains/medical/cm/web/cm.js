// codemap map: CM tabs ("Ekran ⇄ Tablo" = Ekran → Tablo, Tablo → Ekran, Modül × Tablo behind one switch; Risk) and their registration
// the three table views share one tab: a switch at the start of each filter bar moves between them
// 4th view: screen use and performance (cm_usage_tab.js), only when the usage data is there
const flowSw=cur=>`<span class="fm-vw" role="group" aria-label="Görünüm">${[['scr','Ekran → Tablo'],['tab','Tablo → Ekran'],['heat','Modül × Tablo'],...(typeof CMU!=='undefined'&&typeof cmUsage==='function'?[['cmu','Kullanım / performans']]:[])].map(([v,t])=>`<button type="button" data-fv="${v}" class="${v===cur?'on':''}">${t}</button>`).join('')}</span>`;
document.addEventListener('click',e=>{const b=e.target.closest('[data-fv]');if(b&&b.dataset.fv!==view)go(b.dataset.fv)});
const ctrlOf=n=>n.split('.')[0].replace(/Controller$/,'');
let selCtrl=null, selTable=null, actFilter='';

// ---------- heatmap: controller x table
const heatF={ctrl:'',tab:'',mode:'',rows:30,cols:45,sort:'k'};
function heat(){
  const sec=$('#v-heat'),cf=lc(heatF.ctrl.trim()),tf=lc(heatF.tab.trim());
  const cs=[...ctrls.entries()].filter(([c])=>!cf||lc(c).includes(cf)).map(([c,as])=>{const m=new Map();for(const a of as)for(const [t,md] of a.t){if(!vis(t)||tf&&!lc(D.T[t]).includes(tf))continue;const o=m.get(t)||{w:0,r:0};md==='W'?o.w++:o.r++;m.set(t,o)}
    if(heatF.mode)for(const [t,o] of m)if(heatF.mode==='W'?!o.w:o.w)m.delete(t);return {c,as,m}}).filter(x=>x.m.size);
  const rows=cs.sort(heatF.sort==='ad'?(a,b)=>a.c.localeCompare(b.c):(a,b)=>b.m.size-a.m.size).slice(0,heatF.rows||Infinity);
  const tcount=new Map();for(const x of rows)for(const [t,o] of x.m)tcount.set(t,(tcount.get(t)||0)+(o.w?3:1));
  const cols=[...tcount.entries()].sort(heatF.sort==='ad'?(a,b)=>D.T[a[0]].localeCompare(D.T[b[0]]):(a,b)=>b[1]-a[1]).slice(0,heatF.cols||Infinity).map(x=>x[0]);
  sec.innerHTML=`<div class="bar">${flowSw('heat')}<input type="text" id="hcf" placeholder="Modül ara…" value="${esc(heatF.ctrl)}"><input type="text" id="htf" placeholder="Tablo ara…" value="${esc(heatF.tab)}">${modeSel('hmode',heatF.mode)}
    <select id="hrows">${[15,30,60,0].map(n=>fo(n,n?`${n} modül`:'Tüm modüller',heatF.rows)).join('')}</select><select id="hcols">${[25,45,80,0].map(n=>fo(n,n?`${n} tablo`:'Tüm tablolar',heatF.cols)).join('')}</select>
    <select id="hsort">${fo('k','Sıra: en çok kullanılan',heatF.sort)}${fo('ad','Sıra: ada göre',heatF.sort)}</select>${clrBtn('hclr')}${legendH('Satır: modül akışı · Sütun: kim yazıyor / okuyor')}</div><div class="card" id="hc"></div>${rows.length?'':'<p class="note">Filtreye uyan modül / tablo yok.</p>'}`;
  typed('hcf',v=>heatF.ctrl=v);typed('htf',v=>heatF.tab=v);
  $('#hmode').onchange=e=>{heatF.mode=e.target.value;render()};$('#hrows').onchange=e=>{heatF.rows=+e.target.value;render()};
  $('#hcols').onchange=e=>{heatF.cols=+e.target.value;render()};$('#hsort').onchange=e=>{heatF.sort=e.target.value;render()};
  $('#hclr').onclick=()=>{Object.assign(heatF,{ctrl:'',tab:'',mode:'',rows:30,cols:45,sort:'k'});render()};
  if(!rows.length)return;
  const cw=17,lw=170,th=150,W=lw+cols.length*cw+10,H=th+rows.length*cw+10;
  const svg=el('svg',{width:W,height:H,viewBox:`0 0 ${W} ${H}`},$('#hc'));
  cols.forEach((t,j)=>{const x=lw+j*cw+cw/2;const g=txt(svg,0,0,cut(D.T[t],24),'collbl');g.setAttribute('transform',`translate(${x+4},${th-6}) rotate(-60)`);g.onclick=()=>{selTable=t;go('tab')}});
  rows.forEach((r,i)=>{const y=th+i*cw;const lb=txt(svg,lw-8,y+12,cut(r.c,24),'rowlbl','end');lb.onclick=()=>{selCtrl=r.c;actFilter='';(selScr=null,go('scr'))};
    cols.forEach((t,j)=>{const o=r.m.get(t);el('rect',{x:lw+j*cw,y,width:cw-2,height:cw-2,rx:3,fill:'var(--line)',opacity:.35},svg);if(!o)return;
      const n=o.w+o.r,op=Math.min(1,.35+Math.log2(1+n)/5);
      const c=el('rect',{x:lw+j*cw,y,width:cw-2,height:cw-2,rx:3,fill:o.w?'var(--w)':'var(--r)',opacity:op,class:'cell'},svg);
      c.onmousemove=e=>tipOn(e,`<b>${esc(r.c)}Controller × ${esc(D.T[t])}</b><br>${o.w} aksiyon yazıyor, ${o.r} aksiyon yalnız okuyor`);c.onmouseleave=tipOff;
      c.onclick=()=>{selCtrl=r.c;actFilter='';(selScr=null,go('scr'))}})});
}


// ---------- screen -> table: the shared Ekran ⇄ Tablo view (web/core/flowview.js); CM's globals below are its state, so the other CM
// tabs, bridge.js and the link keep setting them as before
let scrPin=null,tabPin=null;
const scrF={proc:'',tab:'',mode:'',all:false,cap:45,sort:'k',ld:true,ac:true};
let selScr=null;           // a screen row: screen mode; null: module (controller) mode
const cmSt={get selCtrl(){return selCtrl},set selCtrl(v){selCtrl=v},get selScr(){return selScr},set selScr(v){selScr=v},
  get actFilter(){return actFilter},set actFilter(v){actFilter=v},get pin(){return scrPin},set pin(v){scrPin=v},scrF};
const CMCT=new Map();onData('cm',()=>{if(typeof CMCOL!=='undefined'&&CMCOL.T)for(const t of CMCOL.T){const v=[t[1],t[2].length];CMCT.set(t[0],v);CMCT.set(t[0].split('.').pop(),v)}});
function tabCard(t,inflow){
  const n=D.T[t],[base,link]=n.split('@'),c=CMCT.get(base)||CMCT.get(base.split('.').pop());
  const def=link?`Uzak tablo: <b>${esc(link)}</b> veritabanında, db link üzerinden erişiliyor.`:c?(c[0]?esc(c[0]):`Tablo açıklaması yok · ${c[1]} kolon`):'Tablo açıklaması yok.';
  return tcard(n,'',[['Tanım',def],inflow&&['Bu akışta',inflow]])}
// the flow is built when CM's data file is in (D.A, D.L, D.SCR ...); until then scrByV holds only the screen titles the page carries
// (D.SCRT: view -> title; Jira names screens with it), and opening a screen loads the file first
let CMF=null,acts=[],ctrls=new Map(),AVERB=[],kindOk,kindAct,SCRS=[],scrPairs,scrKey=new Map(),scrByV=new Map(Object.entries(D.SCRT||{}).map(([v,t])=>[v,{v,ts:[t]}])),
  viewTitle=f=>null,chains,midCols,bary,actCard,procCard,procBox,viewCol;
onData('cm',()=>{const o=selScr;CMF=mkFlow({D,id:'',st:cmSt,lay:[[1,'WebAPI'],[2,'Utility'],[3,'DAL']],midTitle:'WebAPI → Utility → DAL',actTitle:'MVC Web aksiyonu',scrTitle:'Ekran (view / JS)',
  termTitle:'Prosedür',tabTitle:'CM tablosu',bar:()=>flowSw('scr'),badge:s=>typeof cuBadge==='function'?cuBadge(s):'',vis,tabCard,onTable:t=>{selTable=t;go('tab')},actLabel:n=>n.replace(/Controller\./,'.')});
  ({acts,ctrls,AVERB,kindOk,kindAct,SCRS,scrPairs,scrKey,scrByV,viewTitle,chains,midCols,bary,actCard,procCard,procBox}=CMF);viewCol=CMF.scrCol;
  if(o)selScr=scrByV.get(o.v)||null});     // the open screen, from the new data
function openScr(s){if(!CMF){dataLoad('cm').then(()=>{const t=scrByV.get(s.v);if(t)openScr(t)},drawFail);return}CMF.openScr(s);go('scr');scrollTo(0,0)}
window.scrOpenView=v=>{const s=scrByV.get(v);if(s)openScr(s);return !!s};       // the UI map's "Ekran ⇄ Tablo'da aç"
window.scrHasView=v=>scrByV.has(v);
document.addEventListener('click',e=>{const b=e.target.closest('[data-scrv]');if(b){e.preventDefault();scrOpenView(b.dataset.scrv)}});
function scr(){CMF.scr($('#v-scr'))}


// ---------- table -> screens
const tabF={act:'',proc:'',ctrl:'',mode:'',cap:60,reach:false};
function tab(){
  const sec=$('#v-tab');
  const names=D.T.map((n,i)=>[n,i]).sort((a,b)=>a[0].localeCompare(b[0]));
  if(selTable==null){const w=new Map();for(const a of acts)for(const [t,m] of a.t)if(m==='W'&&!hub.has(t))w.set(t,(w.get(t)||0)+1);selTable=[...w.entries()].sort((a,b)=>b[1]-a[1])[0][0]}
  sec.innerHTML=`<div class="bar">${flowSw('tab')}<input type="text" id="tin" list="tl" placeholder="Tablo seç…" value="${esc(D.T[selTable])}"><datalist id="tl">${names.map(([n])=>`<option value="${esc(n)}">`).join('')}</datalist><div id="tbf"></div>${legend}</div><div id="tb"></div>`;
  $('#tin').onchange=e=>{const i=D.T.indexOf(e.target.value.trim().toUpperCase());if(i>=0){selTable=i;render()}};
  const procs=[];for(const p in D.pt)for(const [t,m] of D.pt[p])if(t===selTable)procs.push([+p,m]);
  const pf=lc(tabF.proc.trim()),af=lc(tabF.act.trim());
  let fp=procs.filter(([p,m])=>(!tabF.mode||m===tabF.mode)&&(!pf||lc(D.P[p]).includes(pf)));
  const pm=new Map(fp),reach=acts.filter(a=>a.ps.some(p=>pm.has(p)));
  const as=reach.filter(a=>(!tabF.ctrl||a.c===tabF.ctrl)&&(!af||lc(a.n+' '+a.v.join(' ')).includes(af)));
  if(tabF.reach){const r=new Set(as.flatMap(a=>a.ps));fp=fp.filter(([p])=>r.has(p))}
  const cl=[...new Set(reach.map(a=>a.c))].sort((a,b)=>a.localeCompare(b));
  $('#tbf').outerHTML=`<input type="text" id="taf" placeholder="Ekran / aksiyon ara…" value="${esc(tabF.act)}"><input type="text" id="tpf" placeholder="Prosedür ara…" value="${esc(tabF.proc)}">
    <select id="tctl">${fo('','Tüm modüller',tabF.ctrl)}${cl.map(c=>fo(c,c+'Controller',tabF.ctrl)).join('')}</select>${modeSel('tmode',tabF.mode)}
    <select id="tcap">${[30,60,150,0].map(n=>fo(n,n?`İlk ${n} aksiyon`:'Tüm aksiyonlar',tabF.cap)).join('')}</select>
    <label class="sm-meta" title="Ekrandan çağrılmayan prosedürleri gizler"><input type="checkbox" id="treach"${tabF.reach?' checked':''}> Yalnız ekrana ulaşan prosedürler</label>${clrBtn('tclr')}`;
  typed('taf',v=>tabF.act=v);typed('tpf',v=>tabF.proc=v);
  $('#tctl').onchange=e=>{tabF.ctrl=e.target.value;render()};$('#tmode').onchange=e=>{tabF.mode=e.target.value;render()};
  $('#tcap').onchange=e=>{tabF.cap=+e.target.value;render()};$('#treach').onchange=e=>{tabF.reach=e.target.checked;render()};
  $('#tclr').onclick=()=>{Object.assign(tabF,{act:'',proc:'',ctrl:'',mode:'',cap:60,reach:false});tabPin=null;render()};
  const CAP=tabF.cap||Infinity;
  const W=as.filter(a=>a.ps.some(p=>pm.get(p)==='W'));
  const order=[...W,...as.filter(a=>!W.includes(a))].slice(0,CAP);
  const ch=chains(order,p=>pm.has(p)),links=ch.links;
  // a link is red when it leads to a proc that writes this table, blue when every proc below it only reads
  const wk=new Set([...pm].filter(([,m])=>m==='W').map(([p])=>'p'+p));
  for(let more=true;more;){more=false;for(const l of links)if(wk.has(l.b)&&!wk.has(l.a)){wk.add(l.a);more=true}}
  for(const l of links)l.m=wk.has(l.b)?'W':'R';
  for(const [p,m] of fp)links.push({a:'p'+p,b:'t',m});
  sec.querySelector('#tb').innerHTML=`<div class="card" id="tc"></div>`;
  const cols=[...viewCol(order,links),
    {title:'MVC Web aksiyonu',nodes:order.map(a=>({id:'a'+a.i,label:a.n.replace(/Controller\./,'.'),mark:W.includes(a)?'var(--w)':'var(--r)',tag:AVERB[a.i],title:()=>actCard(a,null,(W.includes(a)?'Bu tabloya yazıyor.':'Bu tabloyu okuyor.')),onclick:()=>{selCtrl=a.c;actFilter=a.n.split('.').slice(1).join('.');(selScr=null,go('scr'))}}))},
    ...midCols(ch.mid),
    {title:'Prosedür',w:1.45,nodes:fp.sort((a,b)=>(a[1]<b[1])-(a[1]>b[1])||D.P[a[0]].localeCompare(D.P[b[0]])).map(([p,m])=>({id:'p'+p,...procBox(p),mark:m==='W'?'var(--w)':'var(--r)',title:()=>procCard(p)}))},
    {title:'Tablo',nodes:[{id:'t',label:D.T[selTable],mark:'var(--hl)',title:()=>tabCard(selTable,'')}]}];
  bary(cols,links,2,2);
  flow($('#tc'),cols,links,{...fitW($('#tc'),cols),info:true,pin:true,pinned:tabPin,onpin:id=>{tabPin=id}});
}
// ---------- Risk ısı haritası: tables written from the most screens, procs called from the most screens (a change there needs wide tests)
const riskF={q:'',cap:30,mode:'w'};
function risk(){
  const sec=$('#v-risk'),q=lc(riskF.q.trim());
  const T=new Map();for(const a of acts)for(const [t,m] of a.t){if(!vis(t))continue;const o=T.get(t)||{w:new Set(),r:new Set(),c:new Set()};(m==='W'?o.w:o.r).add(a.i);o.c.add(a.c);T.set(t,o)}
  const wp=new Map();for(const p in D.pt)for(const [t,m] of D.pt[p])if(m==='W')wp.set(t,(wp.get(t)||0)+1);
  const P=new Map();for(const a of acts)for(const p of a.ps){const o=P.get(p)||{a:new Set(),c:new Set()};o.a.add(a.i);o.c.add(a.c);P.set(p,o)}
  // score = screens that would feel a change: writers count most for a table, every caller for a procedure; modules widen it
  let tr=[...T].map(([t,o])=>({id:t,n:D.T[t],w:o.w.size,r:o.r.size,c:o.c.size,p:wp.get(t)||0})).map(x=>({...x,s:riskF.mode==='w'?x.w*3+x.c:x.w*3+x.r+x.c}));
  let pr=[...P].map(([p,o])=>{const tw=(D.pt[p]||[]).filter(([t,m])=>m==='W').length;return {id:p,n:D.P[p],a:o.a.size,c:o.c.size,tw,s:o.a.size+o.c.size*2+(riskF.mode==='w'?tw*4:0)}});
  if(riskF.mode==='w'){tr=tr.filter(x=>x.w);pr=pr.filter(x=>x.tw)}
  const sortCut=xs=>xs.filter(x=>!q||qHit(q,x.n)).sort((a,b)=>b.s-a.s||a.n.localeCompare(b.n));
  tr=sortCut(tr);pr=sortCut(pr);
  // level by rank among all (before the text filter would change it): top 10 % high, next 25 % medium
  const lvl=(xs,x)=>{const all=xs.length,i=xs.indexOf(x);return i<all*.1?['Yüksek','var(--w)']:i<all*.35?['Orta','#e0a23a']:['Düşük','var(--r)']};
  const rows=(xs,lab,num,title)=>{const mx=Math.max(1,...xs.map(x=>x.s));return xs.slice(0,riskF.cap||Infinity).map(x=>{const [lt,lc2]=lvl(xs,x);
    return `<div class="rk-row" data-k="${lab}" data-i="${x.id}" title="${esc(title(x))}"><b><span class="rk-lv" style="background:${lc2}">${lt}</span>${esc(x.n)}</b><span class="rk-bar"><i style="width:${Math.round(100*x.s/mx)}%;background:${lc2}"></i></span><span class="rk-n">${num(x)}</span></div>`}).join('')||'<p class="note">Uyan yok.</p>'};
  sec.innerHTML=`<div class="bar"><input type="text" id="rq" placeholder="Tablo ya da prosedür ara…" value="${esc(riskF.q)}">
    <select id="rm">${fo('w','Yazma riski (yazılan tablo, yazan prosedür)',riskF.mode)}${fo('a','Tüm erişim (okuma dahil)',riskF.mode)}</select>
    <select id="rc">${[30,60,150,0].map(n=>fo(n,n?`İlk ${n}`:'Hepsi',riskF.cap)).join('')}</select>${clrBtn('rclr')}</div>
    <div class="rk"><div class="card"><h3>Tablolar</h3><div class="sm-meta">${tr.length} tablo</div>${rows(tr,'t',x=>`${x.w} yazan · ${x.r} okuyan · ${x.c} modül`,x=>`${x.n}: ${x.w} ekran aksiyonu yazıyor, ${x.r} yalnız okuyor, ${x.c} modül (Controller), ${x.p} prosedür yazıyor`)}</div>
    <div class="card"><h3>Prosedürler</h3><div class="sm-meta">${pr.length} prosedür</div>${rows(pr,'p',x=>`${x.a} aksiyon · ${x.c} modül · ${x.tw} tablo`,x=>`${x.n}: ${x.a} ekran aksiyonu çağırıyor, ${x.c} modül, ${x.tw} tabloya yazıyor`)}</div></div>`;
  typed('rq',v=>riskF.q=v);$('#rm').onchange=e=>{riskF.mode=e.target.value;render()};$('#rc').onchange=e=>{riskF.cap=+e.target.value;render()};
  $('#rclr').onclick=()=>{Object.assign(riskF,{q:'',cap:30,mode:'w'});render()};
  sec.querySelectorAll('.rk-row').forEach(r=>r.onclick=()=>{const i=+r.dataset.i;
    if(r.dataset.k==='t'){selTable=i;tabPin=null;go('tab')}else{actFilter='';Object.assign(scrF,{all:true,proc:D.P[i],tab:'',mode:''});scrPin=null;(selScr=null,go('scr'))}scrollTo(0,0)});
}


// ---------- column meanings (domains/medical/cm/web/data/cm_columns.js, domains/medical/cm/code/columns.py): every KLN_DB table with its columns, a short Turkish meaning
// backed by code evidence, and where it came from; tables no code or procedure names, or empty / old in PREPROD (tdWhy), go under the list, by schema. Meanings never carry the
// values a column takes: those are the value lists (c[7], PREPROD).
let CMC=null;onData('cm',()=>{CMC=typeof CMCOL!=='undefined'?CMCOL:null});
const ccF={q:'',t:'',sch:'',s:'',d:false,v:false},ccOpen={},ccSchO={};
// c[7] value list (type / status / flag columns, PREPROD, cm_columns_vals.json): {v: [[value, label, detail, evidence]], n: note}; detail and note go to the tooltip
const ccVt=c=>c[7]?c[7].v.map(v=>v[0]+' '+v[1]+' '+v[2]).join(' '):'';
const ccVo={};      // values stay on one line (ccFit hides what does not fit) with "Tümünü gör (N)"; click opens all
const ccVals=(t,c)=>{if(!c[7])return '';const k=t[0]+'.'+c[0];
  return `<div class="cc-vals${ccVo[k]?'':' cl'}">${c[7].v.map(([v,m,x])=>`<span class="cc-vl" title="${esc(x)}"><code>${esc(v)}</code>${m&&!/bulunamad/.test(m)?' '+esc(m):''}</span>`).join('')}${c[7].n?`<span class="cc-vn" title="${esc(c[7].n)}">ⓘ</span>`:''}<button type="button" class="cc-vall" data-v="${esc(k)}"${ccVo[k]?'':' hidden'}>${ccVo[k]?'Daha az':`Tümünü gör (${c[7].v.length})`}</button></div>`};
const ccFit=sec=>sec.querySelectorAll('.cc-vals.cl').forEach(el=>{const vs=[...el.querySelectorAll('.cc-vl')],b=el.querySelector('.cc-vall');
  if(el.scrollWidth<=el.clientWidth)return;b.hidden=false;while(el.scrollWidth>el.clientWidth&&vs.length>1)vs.pop().hidden=true});
const CCS={yorum:'Yorum',kod:'Kod',etiket:'Etiket',enabiz:'E-Nabız',yok:'Bulunamadı'};
const ccTy=t=>/^(NUMBER|INTEGER|FLOAT)/.test(t)?'n':/CHAR/.test(t)?'s':/^(DATE|TIMESTAMP)/.test(t)?'d':'b';     // type chip colour, as in MM
function cmCols(){
  const sec=$('#v-cmc');
  if(!CMC||!CMC.T){sec.innerHTML='<p class="note">CM kolon anlamları verisi yok.</p>';return}
  const q=lc(ccF.q.trim()),schs=[...new Set(CMC.T.map(t=>t[0].split('.')[0]))].sort(),cnt={};
  // used: the name is in CM / KLN_DB code (t[4] files) or a procedure of the graph reads / writes it (D.T); the rest go to the bottom
  const gT=new Set(D.T||[]),used=t=>t[4]>0||gT.has(t[0].split('.')[1]),gW=new Set();for(const p in D.pt||{})for(const [ti,m] of D.pt[p])if(m==='W')gW.add(D.T[ti]);
  const ro=t=>!gW.has(t[0].split('.')[1]),all=!!(ccF.t||q||ccF.s||ccF.v),low=new Map(),put=(s,r)=>(low.get(s)||low.set(s,[]).get(s)).push(r);
  const tOk=t=>(!ccF.t||t[0]===ccF.t)&&(!ccF.sch||t[0].startsWith(ccF.sch+'.'));
  const qOk=(t,c)=>(!ccF.v||c[7])&&(!q||qHit(q,t[0]+' '+c[0]+' '+c[4]+' '+c[6]+' '+ccVt(c)));
  const nv=CMC.T.reduce((a,t)=>a+t[2].filter(c=>c[7]).length,0);
  for(const t of CMC.T)if(tOk(t))for(const c of t[2])if(qOk(t,c))cnt[c[5]]=(cnt[c[5]]||0)+1;
  let html='',nt=0,nc=0;
  for(const t of CMC.T){if(!tOk(t))continue;const cs=t[2].filter(c=>(!ccF.s||c[5]===ccF.s)&&qOk(t,c));if(!cs.length&&(q||ccF.s||ccF.v))continue;nt++;nc+=cs.length;
    const k=t[0],u=used(t),sc=k.split('.')[0],why=[...(u?[]:[{k:'kod',l:'kodda yok',t:'Adı CM ve KLN_DB kodunda geçmiyor.'}]),...tdWhy('cm',k,u&&ro(t))],lo=why.length>0;
    if(lo&&!all&&!ccSchO[sc]){put(sc,'');continue}
    const open=all?true:!!ccOpen[k],ti=D.T.indexOf(k.split('.')[1]);
    const row=`<details class="sm-sec cc-t" data-${lo?'u':'k'}="${esc(k)}"${open?' open':''}><summary><b>${esc(k)}</b>${tdB(why)}${t[4]?`<span class="kb db" title="Adının geçtiği kod dosyası sayısı (CM ve KLN_DB)">${t[4]} kod dosyası</span>`:''}<span class="n">${cs.length===t[2].length?t[2].length:cs.length+' / '+t[2].length} kolon</span>${t[1]?`<span class="n">${esc(t[1])}</span>`:''}${ti>=0?`<button type="button" class="lnk cc-e" data-e="${ti}" title="Ekran ⇄ Tablo'da aç">Ekran ⇄ Tablo</button>`:''}</summary>
      ${open?cs.map(c=>`<div class="cc-r"><code class="cc-c">${esc(c[0])}${c[3]?'<span class="kb db" title="Birincil anahtar">PK</span>':''}</code><span class="cc-ty"><b class="cc-tp cc-t${ccTy(c[1])}">${esc(c[1])}</b></span><span class="cc-m${c[5]==='yok'?' none':''}">${c[5]==='yok'?(c[6]?esc(c[6]):'anlamı bulunamadı'):esc(c[4])}</span>${ccF.d&&c[5]!=='yok'&&c[6]?`<span class="sm-meta cc-ref">${esc(c[6])}</span>`:''}${ccVals(t,c)}</div>`).join(''):''}</details>`;
    if(!lo)html+=row;else put(sc,row)}
  const nl=[...low.values()].reduce((a,r)=>a+r.length,0);
  if(nl)html+=`<h3 class="cl-un-h">Boş, eski ya da kodda geçmeyen tablolar<span class="n">${nl} tablo</span></h3>`+[...low].sort((a,b)=>a[0].localeCompare(b[0])).map(([s,rs])=>{const o=all||!!ccSchO[s];
    return `<details class="sm-sec cl-sch" data-s="${esc(s)}"${o?' open':''}><summary><b>${esc(s)}</b><span class="kb">${rs.length} tablo</span></summary>${o?`<div class="cl-sb">${rs.join('')}</div>`:''}</details>`}).join('')
  sec.innerHTML=`<div class="bar"><input type="text" id="ccq" placeholder="Kolon, anlam ya da tablo ara…" value="${esc(ccF.q)}">
    <input type="text" id="cct" list="cctl" placeholder="Tablo seç (hepsi)…" value="${esc(ccF.t)}"><datalist id="cctl">${CMC.T.filter(t=>!ccF.sch||t[0].startsWith(ccF.sch+'.')).map(t=>`<option value="${esc(t[0])}">${t[2].length} kolon</option>`).join('')}</datalist>
    <select id="ccsch">${fo('','Tüm şemalar',ccF.sch)}${schs.map(x=>fo(x,x,ccF.sch)).join('')}</select>
    <span class="fm-vw" role="group" aria-label="Kaynak">${[['','Hepsi'],...Object.entries(CCS)].filter(([s])=>!s||cnt[s]).map(([s,l])=>`<button type="button" data-ccs="${s}"${ccF.s===s?' class="on"':''}>${l}${s?` (${cnt[s]})`:''}</button>`).join('')}</span>
    <label class="fm-sw"><input type="checkbox" id="ccd"${ccF.d?' checked':''}><span class="tr"></span>Açıklamalar</label>
    ${nv?`<label class="fm-sw" title="Belli değerler alan kolonlar (tip, durum, işaret); değerler PREPROD'dan"><input type="checkbox" id="ccv"${ccF.v?' checked':''}><span class="tr"></span>Değer listesi olanlar (${nv})</label>`:''}${clrBtn('ccclr')}</div>
    ${html||'<p class="note">Filtreye uyan kolon yok.</p>'}`;
  typed('ccq',v=>ccF.q=v);
  $('#cct').onchange=e=>{const v=e.target.value.trim().toUpperCase();ccF.t=CMC.T.some(t=>t[0]===v)?v:'';render()};
  $('#ccsch').onchange=e=>{ccF.sch=e.target.value;if(ccF.t&&!ccF.t.startsWith(ccF.sch+'.'))ccF.t='';render()};
  sec.querySelectorAll('[data-ccs]').forEach(b=>b.onclick=()=>{ccF.s=b.dataset.ccs;render()});
  $('#ccd').onchange=e=>{ccF.d=e.target.checked;render()};if($('#ccv'))$('#ccv').onchange=e=>{ccF.v=e.target.checked;render()};
  ccFit(sec);sec.querySelectorAll('.cc-vall').forEach(b=>b.onclick=()=>{ccVo[b.dataset.v]=!ccVo[b.dataset.v];render()});
  $('#ccclr').onclick=()=>{Object.assign(ccF,{q:'',t:'',sch:'',s:'',v:false});render()};
  sec.querySelectorAll('details.cc-t').forEach(d=>d.ontoggle=()=>{if(all)return;const k=d.dataset.k||d.dataset.u,was=!!ccOpen[k];ccOpen[k]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('details.cl-sch').forEach(d=>d.ontoggle=()=>{if(all)return;const s=d.dataset.s,was=!!ccSchO[s];ccSchO[s]=d.open;if(d.open&&!was)render()});
  sec.querySelectorAll('.cc-e').forEach(b=>b.onclick=e=>{e.preventDefault();e.stopPropagation();selTable=+b.dataset.e;tabPin=null;go('tab')})}

// ---------- Loglar: every CM log (cm_logs.js, domains/medical/cm/code/logs.py): DB log / history tables and the triggers or packages that write
// them, application logs (Elasticsearch, T_LOGS, files); what it records, who writes it, columns, which value finds a record and where to get it, SQL
let CML=null;onData('cm',()=>{CML=typeof CMLOG!=='undefined'?CMLOG:null});
// which log triggers are on in PREPROD (cm_logs_state.js, read daily by `cm-logs state`); null until the first read
let CLS=null;onData('cm',()=>{CLS=typeof CMLOGST!=='undefined'&&CMLOGST&&CMLOGST.date?CMLOGST:null});
const clF={q:'',g:'',t:false,e:false,st:''},clOpen={};
const CL_ST={on:['Açık','#81c784'],part:['Kısmen açık','#ffb74d'],off:['Kapalı','#e57373'],none:['Yok','#90a4ae']};
// a trigger log there: on = every writing trigger is enabled, part = some are off or missing, off = none is enabled, none = the triggers are not there
const clSt=l=>{if(!CLS||!l.trg.length)return '';const v=l.trg.map(t=>CLS.trg[t]),on=v.filter(x=>x===1).length,off=v.filter(x=>x===0).length;
  return on===v.length?'on':on?'part':off?'off':'none'};
const clStD=l=>{const st=clSt(l);if(!st)return '';const g=x=>l.trg.filter(t=>CLS.trg[t]===x).map(t=>`<code>${esc(t)}</code>`).join(' '),off=g(0),no=g(undefined);
  return `<dt>${esc(CLS.env)}</dt><dd><b style="color:${CL_ST[st][1]}">${st==='none'?'Trigger yok':CL_ST[st][0]}</b>${st==='on'&&l.trg.length>1?` · ${l.trg.length} trigger açık`:''}${st==='part'&&off?` · kapalı: ${off}`:''}${no&&st!=='none'?` · yok: ${no}`:''}${st==='off'||st==='none'?' · bu tabloya trigger ile kayıt düşmez':''}${CLS.fn===1&&/FN_GNL_TRIGGERDISABLE/.test(l.notes)?' · şube bazında kapatma etkin':''} <span class="n">· okuma ${esc(CLS.date)}</span></dd>`};
const CL_G=[['Order, ilaç ve eczane','#e57373'],['Tanı ve tıbbi kayıt','#ffb74d'],['Sonuç, rapor ve e-imza','#64b5f6'],['Konsültasyon, ajanda ve ameliyat','#ba68c8'],
  ['Dış servis ve entegrasyon','#4db6ac'],['Tanım (CM Admin) değişiklikleri','#7986cb'],['Mail / bildirim','#f06292'],['Uygulama logu','#81c784'],['Diğer','#90a4ae']];
const clC=g=>(CL_G.find(x=>x[0]===g)||CL_G[CL_G.length-1])[1];
const clT=l=>[l.name,l.group,l.where,l.kind,l.what,l.view,l.notes,...l.examples,...l.trg,...l.readers,...l.who.map(w=>w.text+' '+w.screen),...l.cols.map(c=>c.c+' '+c.m),...l.need.map(n=>n.v+' '+n.from),...l.more.map(m=>m.q)].join(' ');
const clSql=s=>`<div class="ml-sql"><button type="button" class="mx-cp" title="Kopyala">Kopyala</button><pre>${esc(s).replace(/(:[A-Z][A-Z0-9_]*)/g,'<b class="ml-bind">$1</b>')}</pre></div>`;
const clWire=sec=>sec.querySelectorAll('.mx-cp').forEach(b=>b.onclick=()=>{copyText(b.nextElementSibling.textContent).catch(()=>{});b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1200)});
function cmLogs(){
  const sec=$('#v-cml');
  if(!CML||!CML.L){sec.innerHTML='<p class="note">CM log verisi yok.</p>';return}
  const q=lc(clF.q.trim()),gi=g=>{const i=CL_G.findIndex(x=>x[0]===g);return i<0?99:i};
  const L=CML.L.slice().sort((a,b)=>gi(a.group)-gi(b.group)||a.name.localeCompare(b.name,'tr'));
  const empty=l=>l.rows==='0';
  const xs=L.filter(l=>(!clF.g||l.group===clF.g)&&(!clF.t||l.trg.length)&&(!clF.e||!empty(l))&&(!clF.st||!CLS||clSt(l)===clF.st)&&(!q||qHit(q,clT(l))));
  const stN=k=>L.filter(l=>clSt(l)===k).length;
  const gs=[...new Set(L.map(l=>l.group))].sort((a,b)=>gi(a)-gi(b));
  const hasCol=t=>typeof CMC!=='undefined'&&CMC&&CMC.T&&CMC.T.some(x=>x[0]===t);
  const body=l=>`<p class="mx-s">${esc(l.what)}</p>
    ${l.examples.length?`<div class="ml-ex">${l.examples.map(e=>`<span>${esc(e)}</span>`).join('')}</div>`:''}
    <dl class="me-dl"><dt>Nerede</dt><dd><code>${esc(l.where)}</code> <span class="kb">${esc(l.kind)}</span>${hasCol(l.where)?` <button type="button" class="cl-col" data-t="${esc(l.where)}">Kolon anlamları</button>`:''}</dd>
      ${l.who.length?`<dt>Kim yazar</dt><dd>${l.who.map(w=>`<div>${esc(w.text)}${w.screen?` <i class="mx-sc">${esc(w.screen)}</i>`:''}</div>`).join('')}</dd>`:''}
      ${l.readers.length?`<dt>Okuyan</dt><dd>${l.readers.map(r=>`<code>${esc(r)}</code>`).join(' ')}</dd>`:''}
      ${l.view?`<dt>Ekranda</dt><dd>${esc(l.view)}</dd>`:''}
      ${l.rows||l.last?`<dt>UAT</dt><dd>${l.rows?`${l.rowsApprox?'≈ ':''}${esc(l.rows)} kayıt`:''}${l.last?` · son kayıt ${esc(l.last)}`:''}</dd>`:''}${clStD(l)}</dl>
    ${l.cols.length?`<h4 class="me-h me-ha">Önemli kolonlar</h4><table class="me-tb"><tbody>${l.cols.map(c=>`<tr><td><code>${esc(c.c)}</code></td><td>${esc(c.m)}</td></tr>`).join('')}</tbody></table>`:''}
    ${l.need.length||l.sql?`<h4 class="me-h me-hr">Nasıl ulaşılır</h4>`:''}
    ${l.need.length?`<ul class="mx-fl">${l.need.map(n=>`<li><b>${esc(n.v)}</b>: ${esc(n.from)}</li>`).join('')}</ul>`:''}
    ${l.sql?clSql(l.sql):''}
    ${l.more.length?`<h4 class="me-h me-hs">Başka sorgular</h4><ul class="mx-fl">${l.more.map(m=>`<li><b>${esc(m.q)}</b><details class="mx-sql"><summary>SQL</summary>${clSql(m.sql)}</details></li>`).join('')}</ul>`:''}
    ${l.notes?`<p class="mx-n">${esc(l.notes)}</p>`:''}`;
  const nt=L.filter(l=>l.trg.length).length;
  sec.innerHTML=`<div class="bar"><input type="text" id="clq" placeholder="Log, tablo, trigger, kolon, ekran ya da değer ara…" value="${esc(clF.q)}">
    <span class="fm-vw" role="group" aria-label="Grup">${[['','Hepsi'],...gs.map(g=>[g,g])].map(([k,l])=>`<button type="button" data-cg="${esc(k)}" class="${clF.g===k?'on':''}"${k?` style="--sc:${clC(k)}"`:''}>${esc(l)}${k?` (${L.filter(x=>x.group===k).length})`:` (${L.length})`}</button>`).join('')}</span>
    <label class="sm-meta"><input type="checkbox" id="clt"${clF.t?' checked':''}> Yalnız trigger logları (${nt})</label>
    <label class="sm-meta"><input type="checkbox" id="cle"${clF.e?' checked':''}> UAT'ta boş olanları gizle</label>
    ${CLS?`<select id="clst" aria-label="${esc(CLS.env)} durumu">${[['',`${CLS.env}: hepsi`],...['on','part','off','none'].filter(stN).map(k=>[k,`${k==='none'?'Trigger yok':CL_ST[k][0]} (${stN(k)})`])].map(([k,t])=>`<option value="${k}"${clF.st===k?' selected':''}>${esc(t)}</option>`).join('')}</select>`:''}${clrBtn('clclr')}</div>
    ${xs.map(l=>{const open=q?xs.length<=12:!!clOpen[l.key],c=clC(l.group),st=clSt(l);return `<details class="sm-sec mx-k me-k" data-k="${esc(l.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="mx-id">${L.indexOf(l)+1}</code><b>${esc(l.name)}</b><span class="kb" style="color:${c};border-color:${c}">${esc(l.group)}</span><span class="n">${esc(l.where.split(/[ ,;(]/)[0])}</span>${l.trg.length?`<span class="kb" title="${esc(l.trg.join(', '))}">trigger</span>`:''}${st?`<span class="kb st" style="--stc:${CL_ST[st][1]}"><i></i>${esc(CLS.env)}: ${CL_ST[st][0]}</span>`:''}${l.rows?`<span class="kb${empty(l)?' n':''}">${l.rowsApprox?'≈ ':''}${esc(l.rows)}</span>`:''}</summary>${open?`<div class="mx-b">${body(l)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan log yok.</p>'}`;
  typed('clq',v=>clF.q=v);
  sec.querySelectorAll('[data-cg]').forEach(b=>b.onclick=()=>{clF.g=b.dataset.cg;render()});
  $('#clt').onchange=e=>{clF.t=e.target.checked;render()};$('#cle').onchange=e=>{clF.e=e.target.checked;render()};
  if($('#clst'))$('#clst').onchange=e=>{clF.st=e.target.value;render()};
  $('#clclr').onclick=()=>{Object.assign(clF,{q:'',g:'',t:false,e:false,st:''});render()};
  sec.querySelectorAll('details.me-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(clOpen[k]===d.open)return;clOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  sec.querySelectorAll('.cl-col').forEach(b=>b.onclick=()=>{Object.assign(ccF,{t:b.dataset.t,q:'',sch:'',s:''});go('cmc')});
  clWire(sec);
}

// ---------- Switch'ler: every on / off key the CM code reads (cm_switches.js, domains/medical/cm/code/switches.py): özellik anahtarı, pilot şube,
// şube parametresi, uygulama ayarı, kullanıcı tercihi, config dosyası; what it changes, where it is used, where it is set, how it is read, SQL, UAT state
let CSW=null;onData('cm',()=>{CSW=typeof CMSWC!=='undefined'?CMSWC:null});
const swF={q:'',src:'',fam:'',st:'',scr:''},swOpen={};
const SW_FAM=[['fs','Özellik anahtarı'],['pilot','Pilot şube'],['sube','Şube parametresi'],['app','Uygulama ayarı'],['user','Kullanıcı tercihi'],['cfg','Config dosyası']];
const SW_SRC=[['ekran','Ekrandan'],['db','DB\'den'],['config','Config dosyasından']];
const SW_ST={on:['Açık','#2e7d32'],part:['Kısmen açık','#ef6c00'],off:['Kapalı','var(--mute)'],'':['Bilinmiyor','var(--mute)']};
const swN=f=>(SW_FAM.find(x=>x[0]===f)||['',f])[1];
const swT=s=>[s.code,s.name,s.src,s.what,s.on,s.off,s.screen,s.manage,s.chain,s.uatText,s.notes,...s.screens,...s.uses.map(u=>u.f+' '+u.n+' '+u.code)].join(' ');
// card language of the Süreçler tab (#v-cmp .cp-k): coloured left edge and tint per kind, coloured number and title, chips next to the
// title, a definition list with coloured labels, coloured section headings, light purple table headers, SQL block with an outlined copy button
const SW_C={fs:'#4dd0e1',pilot:'#81c784',sube:'#64b5f6',app:'#ffb74d',user:'#b39ddb',cfg:'#90a4ae'};
const SW_CSS=`<style>
#v-cms .sw-bar #swq{flex:2 1 300px;min-width:260px;max-width:460px}#v-cms .sw-bar #swscr{flex:1 1 200px;min-width:180px;max-width:280px}
#v-cms .sw-gh{margin:16px 0 6px;font-size:14px;color:var(--sc);border-bottom:2px solid color-mix(in srgb,var(--sc) 45%,transparent);padding-bottom:3px}
#v-cms .sw-gh span{font-weight:400;color:var(--mute);font-size:12px}
#v-cms details.sw-k{margin:6px 0;border:1px solid var(--line);border-left:4px solid var(--sc);border-radius:8px;background:color-mix(in srgb,var(--sc) 5%,var(--panel))}
#v-cms details.sw-k[open]{background:color-mix(in srgb,var(--sc) 8%,var(--panel))}
#v-cms details.sw-k>summary{display:flex;gap:8px 10px;align-items:center;padding:7px 10px;cursor:pointer;flex-wrap:wrap}
#v-cms details.sw-k>summary>b{color:var(--sc)}
#v-cms .sw-id{font:700 13px Consolas,monospace;color:var(--sc);min-width:22px;text-align:right}
#v-cms .sw-cd{font:12px Consolas,monospace;color:var(--mute)}
#v-cms .sw-k .kb{margin-left:0;font-size:11px;padding:1px 8px;color:var(--sc);border-color:color-mix(in srgb,var(--sc) 60%,transparent)}
#v-cms .sw-k .kb.st{font-weight:600;color:var(--stc);border-color:var(--stc);background:color-mix(in srgb,var(--stc) 12%,transparent)}
#v-cms .sw-k .kb.st i{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--stc);margin-right:5px;vertical-align:0}
#v-cms .sw-k .kb.ev{color:var(--mute);border-color:var(--line);font-size:11px;letter-spacing:.3px}
#v-cms .sw-k .kb.ev.alt{color:#ffb74d;border-color:#ffb74d;cursor:help}
#v-cms details.sw-k>summary .n{color:var(--mute);font-size:12px;margin-left:auto}
#v-cms .sw-b{padding:2px 14px 12px 42px}
#v-cms .sw-b .mx-s{margin:4px 0 8px}
#v-cms .sw-dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:6px 0}
#v-cms .sw-dl dt{color:var(--sc);font-weight:600}#v-cms .sw-dl dd{margin:0}
#v-cms .sw-dl dt.on{color:#81c784}#v-cms .sw-dl dt.off{color:#e57373}
#v-cms .sw-h{margin:14px 0 6px;font-size:13px;--hc:var(--mute);color:var(--hc);border-bottom:1px solid color-mix(in srgb,var(--hc) 40%,transparent);padding-bottom:2px}
#v-cms .sw-h.w{--hc:#4db6ac}#v-cms .sw-h.c{--hc:#64b5f6}#v-cms .sw-h.q{--hc:#ffb74d}
#v-cms details.sw-x>summary{cursor:pointer;list-style:none}#v-cms details.sw-x>summary::-webkit-details-marker{display:none}
#v-cms details.sw-x>summary.sw-h::before{content:'▸ ';}#v-cms details.sw-x[open]>summary.sw-h::before{content:'▾ '}
#v-cms .sw-w{border-collapse:collapse;font-size:12.5px;margin:2px 0 4px}
#v-cms .sw-w th{color:#c4b5fd;font-weight:600;text-align:left;padding:3px 18px 3px 0;border-bottom:1px solid var(--line)}
#v-cms .sw-w td{padding:4px 18px 4px 0;border-bottom:1px solid color-mix(in srgb,var(--line) 60%,transparent);vertical-align:top}
#v-cms .sw-w .kb,#v-cms .sw-fac .kb{margin:0 4px 3px 0}
#v-cms .sw-u{border-collapse:collapse;font-size:12px;margin:2px 0}#v-cms .sw-u td{padding:3px 12px 3px 0;vertical-align:top;border-bottom:1px solid color-mix(in srgb,var(--line) 60%,transparent)}
#v-cms .sw-u code{white-space:pre-wrap;word-break:break-word}
#v-cms .sw-sql{position:relative;margin:6px 0}
#v-cms .sw-sql pre{margin:0;padding:10px 12px;border:1px solid var(--line);border-left:3px solid #81c784;border-radius:6px;background:var(--bg);overflow:auto;font-size:12px;white-space:pre}
#v-cms .sw-sql.up pre{border-left-color:#e57373}
#v-cms .sw-sql .lnk{position:absolute;top:-24px;right:0;font-size:11px;padding:2px 9px}#v-cms .sw-sq{min-height:22px}
#v-cms .ml-bind{color:#ffb74d}
#v-cms .sw-sq{color:var(--mute);font-size:12px;margin-top:8px}
#v-cms .sw-warn{color:#e57373;font-size:12px;font-weight:600;margin-top:10px}
#v-cms .mx-n{color:var(--mute);font-size:12.5px;margin-top:8px}
@media(max-width:800px){#v-cms .sw-b{padding-left:14px}#v-cms .sw-dl{grid-template-columns:1fr}}
</style>`;
const swSql=(s,up)=>`<div class="sw-sql${up?' up':''}"><button type="button" class="lnk mx-cp" title="Kopyala">Kopyala</button><pre>${esc(s).replace(/(:[A-Z][A-Z0-9_]*)/g,'<b class="ml-bind">$1</b>')}</pre></div>`;
// where a switch is on: every facility, or per facility (and per doctor: personnel codes; names are personal data and are not in Atlas)
function swWhere(s){
  const w=s.where;
  if(w==='all')return '<span class="kb">Tüm şubeler ve doktorlar</span>';
  if(!w||!w.length)return s.fam==='fs'||s.fam==='pilot'?'<span class="n">Açık olduğu şube yok.</span>':'';
  if(s.fam==='sube')return `<div class="sw-fac">${w.map(x=>`<span class="kb">${esc(x.f)} ${esc(x.n)}</span>`).join('')}</div>`;
  const dn=CSW.DN;      // personnel code -> name, when the hand-kept name list is there
  return `<table class="sw-w"><thead><tr><th>Şube</th><th>Durum</th><th>${dn?'Doktor':'Doktor (personel kodu)'}</th></tr></thead><tbody>${w.map(x=>`<tr><td>${esc(x.f)} ${esc(x.n)}</td><td style="color:${x.on?'#81c784':'#e57373'}">${x.on?'Açık':'Kapalı'}</td><td>${x.all?'Tüm doktorlar':x.dr.length?x.dr.map(d=>`<span class="kb"${dn&&dn[d]?` title="Personel kodu ${esc(d)}"`:''}>${esc(dn&&dn[d]||d)}</span>`).join(''):'<span class="n">Seçili doktor yok</span>'}</td></tr>`).join('')}</tbody></table>`;
}
// state text without the "not in PREPROD yet" sentence (that one goes to the environment chip)
const swLag=t=>{const m=/^(.*?henüz yok; durum [^.]*\.)\s*/.exec(t||'');return m?[m[1],t.slice(m[0].length)]:['',t||'']};
const SW_STC={on:'#81c784',part:'#ffb74d',off:'#e57373','':'#90a4ae'};
function cmSwitches(){
  const sec=$('#v-cms');
  if(!CSW||!CSW.S){sec.innerHTML='<p class="note">CM switch verisi yok.</p>';return}
  const q=lc(swF.q.trim()),qs=lc(swF.scr.trim()),fi=f=>{const i=SW_FAM.findIndex(x=>x[0]===f);return i<0?9:i};
  const S=CSW.S.slice().sort((a,b)=>fi(a.fam)-fi(b.fam)||a.name.localeCompare(b.name,'tr'));
  const isOn=s=>s.uat==='on'||s.uat==='part';
  const xs=S.filter(s=>(!swF.src||s.how===swF.src)&&(!swF.fam||s.fam===swF.fam)&&(!swF.st||(swF.st==='on'?isOn(s):!isOn(s)))&&
    (!qs||qHit(qs,s.screen+' '+s.screens.join(' ')+' '+s.uses.map(u=>u.f+' '+u.n).join(' ')))&&(!q||qHit(q,swT(s))));
  const cnt=f=>S.filter(f).length,st=s=>SW_ST[s.uat]||SW_ST[''];
  const lab=s=>s.kind==='list'?['Doluyken','Boşken']:s.kind==='param'?['Değer','Değer yoksa']:['Açıkken','Kapalıyken'];
  const chips=s=>{const alt=s.env&&CSW.env&&s.env!==CSW.env,lg=swLag(s.uatText)[0];
    return `<span class="kb st" style="--stc:${SW_STC[s.uat]||SW_STC['']}"><i></i>${st(s)[0]}</span>${s.env?`<span class="kb ev${alt?' alt':''}"${alt?` title="${esc(lg||CSW.env+' verisinde yok')}"`:''}>${esc(s.env)}</span>`:''}<span class="kb">${esc(swN(s.fam))}${s.kind==='list'?' · liste':s.kind==='param'?' · parametre':''}</span>`};
  const body=s=>{const wh=swWhere(s),ut=swLag(s.uatText)[1],dd=(k,v,c)=>v?`<dt${c?` class="${c}"`:''}>${k}</dt><dd>${v}</dd>`:'';
    return `<p class="mx-s">${esc(s.what)}</p>
    <dl class="sw-dl">${dd(lab(s)[0],esc(s.on),'on')}${dd(lab(s)[1],esc(s.off),'off')}
      ${dd('Ekran',esc(s.screen||(s.screens.length?s.screens.slice(0,4).join(', ')+(s.nScreens>4?' …':''):'')))}
      ${dd('Nereden açılır',esc(s.manage))}
      ${dd('Değer',`<code>${esc(s.code)}</code>${s.onv?` · açık <code>${esc(s.onv)}</code>, kapalı <code>${esc(s.offv)}</code>`:''}${s.scope?` · kapsam: ${esc(s.scope)}`:''}`)}
      ${dd('Durum',(!wh||s.fam==='sube')&&ut?esc(ut):'')}</dl>
    ${wh?`<div class="sw-h w">Açık olduğu yer${s.env?` · ${esc(s.env)}`:''}</div>${wh}`:''}
    <details class="sw-x"><summary class="sw-h c">Okunma zinciri ve kod satırları (${s.nUses})</summary>
      <dl class="sw-dl">${dd('Okunma zinciri',esc(s.chain))}${dd('Önbellek',esc(s.cache))}${dd('Aksiyonlar',s.screens.map(a=>`<code>${esc(a)}</code>`).join(', ')+(s.nScreens>s.screens.length?' …':''))}</dl>
      ${s.uses.length?`<table class="sw-u"><tbody>${s.uses.map(u=>`<tr><td class="n">${esc(u.lay||'')}</td><td><code>${esc(u.f.split('/').pop())}:${u.l}</code></td><td><code>${esc(u.code)}</code></td></tr>`).join('')}</tbody></table>`:''}</details>
    ${s.sql?`<details class="sw-x"><summary class="sw-h q">SQL</summary><div class="sw-sq">Şu anki değer</div>${swSql(s.sql)}
      ${s.more.map(m=>`<div class="sw-sq">${esc(m.q)}</div>${swSql(m.sql)}`).join('')}
      ${s.upd?`<div class="sw-warn">Açma / kapama: çalıştırmadan önce onay alınır</div>${swSql(s.upd,1)}`:''}</details>`:''}
    ${s.notes?`<p class="mx-n">${esc(s.notes)}</p>`:''}`};
  const sel=(id,cur,opts)=>`<select id="${id}">${opts.map(([k,l])=>`<option value="${esc(k)}"${cur===k?' selected':''}>${esc(l)}</option>`).join('')}</select>`;
  let lastF='';
  sec.innerHTML=SW_CSS+`<div class="bar sw-bar"><input type="text" id="swq" placeholder="Switch, parametre ya da açıklama ara…" value="${esc(swF.q)}">
    <input type="text" id="swscr" placeholder="Ekran / aksiyon / dosya" value="${esc(swF.scr)}">
    ${sel('sws',swF.src,[['','Nereden: hepsi ('+S.length+')'],...SW_SRC.map(([k,l])=>[k,`${l} (${cnt(s=>s.how===k)})`])])}
    ${sel('swt',swF.st,[['','Durum: hepsi'],['on',`Açık (${cnt(isOn)})`],['off',`Kapalı (${cnt(s=>!isOn(s))})`]])}
    ${sel('swf',swF.fam,[['','Tür: hepsi'],...SW_FAM.filter(f=>S.some(s=>s.fam===f[0])).map(([k,l])=>[k,`${l} (${cnt(s=>s.fam===k)})`])])}
    ${clrBtn('swclr')}</div>
    <p class="note" style="margin:0 0 4px">${xs.length} switch${CSW.env?` · durum ${esc(CSW.env)} verisi; ${esc(CSW.env)}'da olmayanlar UAT'tan`:''}</p>
    ${xs.map(s=>{const open=q||qs?xs.length<=6:!!swOpen[s.key],c=SW_C[s.fam]||SW_C.cfg;
      const gh=s.fam!==lastF?`<div class="sw-gh" style="--sc:${c}">${esc(swN(s.fam))} <span>${S.filter(x=>x.fam===s.fam).length}</span></div>`:'';lastF=s.fam;
      return gh+`<details class="sw-k" data-k="${esc(s.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="sw-id">${S.indexOf(s)+1}</code><b>${esc(s.name)}</b>${s.name!==s.code?`<span class="sw-cd">${esc(s.code)}</span>`:''}${chips(s)}<span class="n">${esc(s.fam==='cfg'?'sunucu':s.scope||'')}${s.nScreens?` · ${s.nScreens} aksiyon`:''}</span></summary>${open?`<div class="sw-b">${body(s)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan switch yok.</p>'}`;
  typed('swq',v=>swF.q=v);typed('swscr',v=>swF.scr=v);
  $('#sws').onchange=e=>{swF.src=e.target.value;render()};$('#swt').onchange=e=>{swF.st=e.target.value;render()};$('#swf').onchange=e=>{swF.fam=e.target.value;render()};
  $('#swclr').onclick=()=>{Object.assign(swF,{q:'',src:'',fam:'',st:'',scr:''});render()};
  sec.querySelectorAll('details.sw-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(swOpen[k]===d.open)return;swOpen[k]=d.open;if(d.open&&!d.querySelector('.sw-b'))render()});
  clWire(sec);
}

// ---------- registration: CM is the default application (grpOf falls back to 'cm'); its own tabs, header, short address and Ctrl+K / link parts
app('cm',{navFlow:true,views:{heat:[heat],scr:[scr],tab:[tab],risk:[risk],cmc:[cmCols],cml:[cmLogs],cms:[cmSwitches]},hub:['heat','scr','tab','sch','risk'],hash:{'#ekran':'nav','#cmkolon':'cmc','#cmlog':'cml','#cmswitch':'cms'},
  hdr:()=>({title:'CM Kod Haritası',sub:`${D.A.length} ekran aksiyonu · ${D.P.length} prosedür · ${D.T.length} CM tablosu · güncelleme: ${D.built||'-'}`,L:D.layers,
    ly:[['view','View'],['js','JS'],['web','Web action'],['api','WebAPI'],['util','Utility'],['dal','DAL'],['proc','Prosedür'],['table','Tablo/View']]})});
HOOK.ck.push(add=>{
  SCRS.forEach(s=>add('Ekran',s.key,[s.v.replace(/^Views\//,''),...s.ts.slice(1)].join(' · '),()=>openScr(s)));
  acts.forEach(a=>add('Ekran aksiyonu',a.n,a.v.slice(0,2).join(', '),()=>{scrF.all=false;Object.assign(scrF,{proc:'',tab:'',mode:''});selCtrl=a.c;actFilter=a.n.split('.').slice(1).join('.');scrPin=null;(selScr=null,go('scr'))}));
  D.P.forEach((n,i)=>add('Prosedür',n,'hangi ekranlar çağırıyor',()=>{actFilter='';Object.assign(scrF,{all:true,proc:n,tab:'',mode:''});scrPin=null;(selScr=null,go('scr'))}));
  D.T.forEach((n,i)=>add('Tablo',n,'kim yazıyor / okuyor',()=>{selTable=i;tabPin=null;go('tab')}));
  if(CMC&&CMC.T){const to=(t,q)=>()=>{Object.assign(ccF,{t,q,sch:'',s:''});go('cmc')};
    for(const t of CMC.T){if(!t[4])continue;add('CM kolon anlamları',t[0],`${t[2].length} kolon${t[1]?' · '+t[1]:''}`,to(t[0],''));
      for(const c of t[2])if(c[5]!=='yok')add('CM kolonu',t[0].split('.')[1]+'.'+c[0],`${c[4]} · ${CCS[c[5]]||c[5]}`,to(t[0],c[0]))}}});
HOOK.ck.push(add=>{if(!CML||!CML.L)return;for(const l of CML.L)add('CM logu',l.name,`${l.group} · ${l.where.split(/[ ,;(]/)[0]}`,()=>{Object.assign(clF,{q:'',g:'',t:false,e:false});clOpen[l.key]=true;go('cml')})});
HOOK.ck.push(add=>{if(!CSW||!CSW.S)return;for(const s of CSW.S)add('CM switch',s.name===s.code?s.code:`${s.name} (${s.code})`,`${swN(s.fam)} · ${(SW_ST[s.uat]||SW_ST[''])[0]}`,()=>{Object.assign(swF,{q:'',src:'',fam:'',st:'',scr:''});swOpen[s.key]=true;go('cms')})});
HOOK.state.cms=()=>({q:swF.q,ss:swF.src,sf:swF.fam,st:swF.st,sc:swF.scr});
HOOK.load.cms=(g,n,b)=>Object.assign(swF,{q:g('q'),src:g('ss'),fam:g('sf'),st:g('st'),scr:g('sc')});
HOOK.state.cml=()=>({q:clF.q,lg:clF.g,lt:clF.t,le:clF.e});
HOOK.load.cml=(g,n,b)=>Object.assign(clF,{q:g('q'),g:g('lg'),t:b('lt'),e:b('le')});
HOOK.state.cmc=()=>({q:ccF.q,t:ccF.t,sch:ccF.sch,s:ccF.s,d:ccF.d});
HOOK.load.cmc=(g,n,b)=>Object.assign(ccF,{q:g('q'),t:g('t'),sch:g('sch'),s:g('s'),d:b('d')});
HOOK.state.scr=()=>({sv:selScr?selScr.v:'',sk:scrF.ld&&scrF.ac?'':(scrF.ld?'l':'')+(scrF.ac?'i':''),c:selScr?'':selCtrl,a:actFilter,sp:scrF.proc,st:scrF.tab,sm:scrF.mode,sa:scrF.all,sc:scrF.cap,so:scrF.sort,pin:scrPin});
HOOK.state.tab=()=>({t:selTable!=null?D.T[selTable]:'',ta:tabF.act,tp:tabF.proc,tc:tabF.ctrl,tm:tabF.mode,tk:tabF.cap,tr:tabF.reach,pin:tabPin});
HOOK.state.heat=()=>({hc:heatF.ctrl,ht:heatF.tab,hm:heatF.mode,hr:heatF.rows,hk:heatF.cols,hs:heatF.sort});
HOOK.state.risk=()=>({q:riskF.q,cap:riskF.cap,m:riskF.mode});
HOOK.load.scr=(g,n,b)=>{selScr=scrByV.get(g('sv'))||null;if(ctrls.has(g('c')))selCtrl=g('c');actFilter=g('a');const sk=g('sk');Object.assign(scrF,{proc:g('sp'),tab:g('st'),mode:g('sm'),all:b('sa'),cap:n('sc',45),sort:g('so')||'k',ld:!sk||sk.includes('l'),ac:!sk||sk.includes('i')});scrPin=g('pin')||null};
HOOK.load.tab=(g,n,b)=>{const i=D.T.indexOf(g('t'));if(i>=0)selTable=i;Object.assign(tabF,{act:g('ta'),proc:g('tp'),ctrl:g('tc'),mode:g('tm'),cap:n('tk',60),reach:b('tr')});tabPin=g('pin')||null};
HOOK.load.heat=(g,n,b)=>{Object.assign(heatF,{ctrl:g('hc'),tab:g('ht'),mode:g('hm'),rows:n('hr',30),cols:n('hk',45),sort:g('hs')||'k'});};
HOOK.load.risk=(g,n,b)=>{Object.assign(riskF,{q:g('q'),cap:n('cap',30),mode:g('m')||'w'});};

// ---------- Süreçler: every end-to-end CM business process (cm_process.js, built by domains/medical/cm/code/process.py): who uses it, where it starts,
// the ordered steps (screen, service, procedure, tables, outside system), status values, cancel / undo, related logs / outside links / MM flows,
// "why did it get stuck" items with tested SQL. Default view: the schema (process -> steps -> systems); filters: area, outside system, search.
let CMP=null;onData('cm',()=>{CMP=typeof CMPROC!=='undefined'?CMPROC:null});
const cpF={q:'',a:'',s:'',v:'g'},cpOpen={};
const cpA=k=>(CMP&&CMP.A.find(a=>a.k===k))||{k,n:k,c:'#90a4ae'};
const cpT=p=>[p.key,p.name,cpA(p.area).n,p.about,p.who,p.when,p.from,p.undo,p.notes,...p.systems,p.status.where,...p.status.values.map(v=>v.v+' '+v.meaning),
  ...p.steps.map(s=>[s.text,s.short,s.screen,s.svc,s.proc,s.ext,...s.reads,...s.writes.map(w=>w.table)].join(' ')),...p.why.map(w=>w.q+' '+w.text),...p.src.map(s=>s.v)].join(' ');
const cpTone=(v,m)=>/bekl|henüz|sırada|kuyruk/i.test(m)?'wait':/hata|reddet|gönderilemedi|gitmedi|başarısız|iptal|silin/i.test(m)?'bad':/tamam|başar|onaylan|alındı|kabul|gönderildi|sonuçlan|bitti|kapandı/i.test(m)?'ok':'';
const cpSql=s=>`<div class="cp-sql"><button type="button" class="mx-cp" title="Kopyala">Kopyala</button><pre>${esc(s).replace(/(:[A-Z][A-Z0-9_]*)/g,'<b class="ml-bind">$1</b>')}</pre></div>`;
const CP_OP={INSERT:'i',UPDATE:'u',MERGE:'m',DELETE:'d'};     // operation chip colour; a read stays muted
const cpTb=(t,op,n)=>`<button type="button" class="cp-t${op==='OKUR'?'':' w '+(CP_OP[op]||'u')}" data-t="${esc(t)}" title="${esc(t+(n?' · '+n:''))}"><span>${esc(op)}</span>${esc(t.split('.').pop())}</button>`;
const cpSteps=st=>`<ol class="cp-fl">${st.map(s=>`<li><div>${esc(s.text)}</div><div class="cp-sm">${s.screen?`<span class="cp-sc" title="Ekran / tetikleyen">${esc(s.screen)}</span>`:''}${s.svc?`<span class="cp-sv" title="Servis">${esc(s.svc)}</span>`:''}${s.proc?`<code class="cp-pr" title="Prosedür">${esc(s.proc)}</code>`:''}${s.ext?`<span class="cp-x" title="Dış sistem">→ ${esc(s.ext)}</span>`:''}</div>${s.reads.length||s.writes.length?`<div class="cp-sm">${[...s.writes.map(w=>cpTb(w.table,w.op,w.n)),...s.reads.map(t=>cpTb(t,'OKUR',''))].join('')}</div>`:''}</li>`).join('')}</ol>`;
function cpSchema(P){
  const by=new Map();for(const p of P){if(!by.has(p.area))by.set(p.area,[]);by.get(p.area).push(p)}
  const row=p=>{const c=cpA(p.area).c,n=CMP.P.indexOf(p)+1;
    return `<div class="cp-row" data-p="${esc(p.key)}" style="--sc:${c}"><div class="cp-pn"><code>${n}</code><b>${esc(p.short||p.name)}</b><span>${esc(p.from)}</span></div>
      <div class="cp-flow">${p.steps.map((s,i)=>`${i?'<i class="cp-ar">→</i>':''}<span class="cp-ch${s.ext?' ext':''}" data-tip="${esc(`<div class="me-tip"><b>${i+1}. ${esc(s.short||'')}</b><p>${esc(s.text)}</p>${s.proc?`<div><code>${esc(s.proc)}</code></div>`:''}${s.ext?`<div>Dış sistem: <b>${esc(s.ext)}</b></div>`:''}</div>`)}"><em>${i+1}</em>${esc(s.short||s.text.slice(0,28))}</span>`).join('')}</div>
      <div class="cp-sys">${p.systems.map(s=>`<span class="cp-y">${esc(s)}</span>`).join('')||'<span class="cp-y in">yalnız CM</span>'}</div></div>`};
  return `<div class="cp-hd"><span>Süreç · nereden başlar</span><span>Adımlar</span><span>Sistemler</span></div>
    ${[...by].map(([a,ps])=>{const A=cpA(a);return `<h3 class="cp-ah" style="--sc:${A.c}">${esc(A.n)} <span>${ps.length}</span></h3>${ps.map(row).join('')}`}).join('')}
    `;
}
function cpOrph(){
  const O=CMP.O||{},li=(xs,f)=>xs.length?`<ul class="cp-or">${xs.map(f).join('')}</ul>`:'<p class="note">Yok.</p>';
  return `
    <h4 class="cp-h a">Ekranlar (${(O.screens||[]).length})</h4>${li(O.screens||[],s=>`<li><b>${esc(s.n)}</b>${s.c?` <span class="kb">${esc(s.c)} aksiyon</span>`:''} ${esc(s.why||'')}</li>`)}
    <h4 class="cp-h s">Tablolar (${(O.tables||[]).length})</h4>${li(O.tables||[],t=>`<li><code>${esc(t.n)}</code> ${esc(t.why||'')}</li>`)}`;
}
function cmProc(){
  const sec=$('#v-cmp');
  if(!CMP||!CMP.P||!CMP.P.length){sec.innerHTML='<p class="note">CM süreç verisi yok.</p>';return}
  const q=lc(cpF.q.trim()),P=CMP.P.filter(p=>(!cpF.a||p.area===cpF.a)&&(!cpF.s||(cpF.s==='-'?!p.systems.length:p.systems.includes(cpF.s)))&&(!q||qHit(q,cpT(p))));
  const LG=typeof CML!=='undefined'&&CML&&CML.L?new Map(CML.L.map(l=>[l.key,l])):new Map(),MF=typeof MMCMD!=='undefined'&&MMCMD&&MMCMD.F?new Map(MMCMD.F.map(f=>[f.key,f])):new Map();
  const PK=new Map(CMP.P.map(p=>[p.key,p]));
  const SK={web:'Ekran aksiyonu',api:'WebAPI',proc:'Prosedür',table:'Tablo',trigger:'Trigger',job:'Job / servis',code:'Kod',uat:'UAT',note:'Merkez notu',doc:'Kılavuz'};
  const src=s=>['web','proc','table'].includes(s.k)?`<button type="button" class="lnk2 cp-go" data-k="${s.k}" data-v="${esc(s.v)}">${esc(s.v)}</button>`:`<code>${esc(s.v)}</code>`;
  const body=p=>`<p class="mx-s">${esc(p.about)}</p>
    <dl class="cp-inf"><div><dt>Kim kullanır</dt><dd>${esc(p.who)}</dd></div><div><dt>Ne zaman başlar</dt><dd>${esc(p.when)}</dd></div><div><dt>Nereden</dt><dd>${esc(p.from)}</dd></div>
      ${p.systems.length?`<div><dt>Dış sistemler</dt><dd>${p.systems.map(s=>`<span class="cp-y">${esc(s)}</span>`).join(' ')}</dd></div>`:''}</dl>
    <h4 class="cp-h a">Akış</h4>${cpSteps(p.steps)}
    ${p.status.where?`<h4 class="cp-h s">Durum</h4><p class="mx-ab"><code>${esc(p.status.where)}</code></p>${p.status.values.length?`<table class="cp-tb"><tbody>${p.status.values.map(v=>`<tr class="${cpTone(v.v,v.meaning)}"><td><code>${esc(v.v)}</code></td><td>${esc(v.meaning)}</td></tr>`).join('')}</tbody></table>`:''}`:''}
    ${p.undo?`<h4 class="cp-h u">İptal / geri alma / düzeltme</h4><p class="cp-p">${esc(p.undo)}</p>`:''}
    ${p.logs.length||p.bridge.length||p.mm.length||p.rel.length?`<h4 class="cp-h l">Bağlantılar</h4><dl class="cp-dl">
      ${p.logs.length?`<dt>Loglar</dt><dd>${p.logs.map(k=>`<button type="button" class="lnk2 cp-lg" data-k="${esc(k)}">${esc(LG.has(k)?LG.get(k).name:k)}</button>`).join(' · ')}</dd>`:''}
      ${p.bridge.length?`<dt>Dış bağlantılar</dt><dd>${p.bridge.map(b=>`<button type="button" class="lnk2 cp-br" data-q="${esc(b.q)}">${esc(b.n||b.q)}</button>`).join(' · ')}</dd>`:''}
      ${p.mm.length?`<dt>MM akışları</dt><dd>${p.mm.map(k=>`<button type="button" class="lnk2 cp-mm" data-k="${esc(k)}">${esc(MF.has(k)?MF.get(k).name:k)}</button>`).join(' · ')}</dd>`:''}
      ${p.rel.length?`<dt>İlgili süreçler</dt><dd>${p.rel.filter(k=>PK.has(k)).map(k=>`<button type="button" class="lnk2 cp-rl" data-k="${esc(k)}">${esc(PK.get(k).name)}</button>`).join(' · ')}</dd>`:''}</dl>`:''}
    ${p.why.length?`<h4 class="cp-h w">Neden takılır ya da gitmez</h4><ul class="cp-why">${p.why.map(w=>`<li><b>${esc(w.q)}</b><div>${esc(w.text)}</div>${w.sql?`<details class="mx-sql"><summary>Örnek SQL</summary>${cpSql(w.sql)}</details>`:''}</li>`).join('')}</ul>`:''}
    ${p.notes?`<p class="mx-n">${esc(p.notes)}</p>`:''}
    ${p.src.length?`<details class="cp-src"><summary>Kaynak (${p.src.length})</summary><ul>${p.src.map(s=>`<li><span class="kb">${esc(SK[s.k]||s.k)}</span> ${src(s)}</li>`).join('')}</ul></details>`:''}`;
  const AC=CMP.A.filter(a=>CMP.P.some(p=>p.area===a.k)),SY=[...new Set(CMP.P.flatMap(p=>p.systems))].sort((a,b)=>a.localeCompare(b,'tr'));
  const nOr=(CMP.O.screens||[]).length+(CMP.O.tables||[]).length;
  sec.innerHTML=`<div class="bar"><input type="text" id="cpq" placeholder="Süreç, ekran, prosedür, tablo, durum değeri ya da dış sistem ara…" value="${esc(cpF.q)}">
    <select id="cpa" aria-label="Alan"><option value="">Bütün alanlar (${CMP.P.length})</option>${AC.map(a=>`<option value="${esc(a.k)}"${cpF.a===a.k?' selected':''}>${esc(a.n)} (${CMP.P.filter(p=>p.area===a.k).length})</option>`).join('')}</select>
    <select id="cps" aria-label="Dış sistem"><option value="">Bütün sistemler</option><option value="-"${cpF.s==='-'?' selected':''}>Yalnız CM içinde</option>${SY.map(s=>`<option${cpF.s===s?' selected':''}>${esc(s)}</option>`).join('')}</select>
    <span class="fm-vw" role="group" aria-label="Görünüm">${[['g','Şema'],['f',`Kartlar (${P.length})`],['o',`Bağlanmayanlar (${nOr})`]].map(([k,l])=>`<button type="button" data-pv="${k}" class="${cpF.v===k?'on':''}">${l}</button>`).join('')}</span>${clrBtn('cpclr')}</div>
    ${cpF.v==='o'?cpOrph():cpF.v==='g'?(P.length?cpSchema(P):'<p class="note">Uyan süreç yok.</p>'):P.map(p=>{const open=q?P.length<=6:!!cpOpen[p.key],c=cpA(p.area).c;return `<details class="cp-k" data-k="${esc(p.key)}" style="--sc:${c}"${open?' open':''}><summary><code class="cp-id">${CMP.P.indexOf(p)+1}</code><b>${esc(p.name)}</b><span class="kb" style="color:${c};border-color:${c}">${esc(cpA(p.area).n)}</span><span class="n">${p.steps.length} adım${p.systems.length?' · '+esc(p.systems.join(', ')):''}</span></summary>${open?`<div class="cp-b">${body(p)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan süreç yok.</p>'}
    `;
  typed('cpq',v=>cpF.q=v);
  $('#cpa').onchange=e=>{cpF.a=e.target.value;render()};$('#cps').onchange=e=>{cpF.s=e.target.value;render()};
  sec.querySelectorAll('[data-pv]').forEach(b=>b.onclick=()=>{cpF.v=b.dataset.pv;render()});
  $('#cpclr').onclick=()=>{Object.assign(cpF,{q:'',a:'',s:''});render()};
  const open=k=>{Object.assign(cpF,{q:'',a:'',s:'',v:'f'});cpOpen[k]=true;render();sec.querySelector(`details[data-k="${k}"]`)?.scrollIntoView()};
  sec.querySelectorAll('.cp-row').forEach(r=>r.onclick=()=>{tipOff();open(r.dataset.p)});
  sec.querySelectorAll('.cp-ch[data-tip]').forEach(g=>{g.onmousemove=e=>tipOn(e,g.dataset.tip);g.onmouseleave=tipOff});
  sec.querySelectorAll('details.cp-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(cpOpen[k]===d.open)return;cpOpen[k]=d.open;if(d.open&&!d.querySelector('.cp-b'))render()});
  sec.querySelectorAll('.mx-cp').forEach(b=>b.onclick=()=>{copyText(b.nextElementSibling.textContent).catch(()=>{});b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1200)});
  const toTable=t=>{if(CMC&&CMC.T&&CMC.T.some(x=>x[0]===t)){Object.assign(ccF,{t,q:'',sch:'',s:''});go('cmc');return}const i=D.T.indexOf(t.split('.').pop());if(i>=0){selTable=i;tabPin=null;go('tab')}};
  sec.querySelectorAll('.cp-t').forEach(b=>b.onclick=()=>toTable(b.dataset.t));
  sec.querySelectorAll('.cp-go').forEach(b=>b.onclick=()=>{const v=b.dataset.v;if(b.dataset.k==='table')return toTable(v);
    if(b.dataset.k==='proc'){actFilter='';Object.assign(scrF,{all:true,proc:v,tab:'',mode:''});scrPin=null;(selScr=null,go('scr'));return}
    const c=ctrlOf(v);if(ctrls.has(c)){scrF.all=false;Object.assign(scrF,{proc:'',tab:'',mode:''});selCtrl=c;actFilter=v.split('.').slice(1).join('.');scrPin=null;(selScr=null,go('scr'))}});
  sec.querySelectorAll('.cp-lg').forEach(b=>b.onclick=()=>{Object.assign(clF,{q:'',g:'',t:false,e:false});clOpen[b.dataset.k]=true;go('cml')});
  sec.querySelectorAll('.cp-br').forEach(b=>b.onclick=()=>{if(typeof brF==='undefined')return;Object.assign(brF,{q:b.dataset.q,t:''});go('brc')});
  sec.querySelectorAll('.cp-mm').forEach(b=>b.onclick=()=>{if(typeof mcmF==='undefined')return;Object.assign(mcmF,{q:'',v:'f'});mcmOpen[b.dataset.k]=true;go('mmcm')});
  sec.querySelectorAll('.cp-rl').forEach(b=>b.onclick=()=>open(b.dataset.k));
}
GRP.cmp='cm';VIEWS.cmp=cmProc;SHORT['#cmsurec']='cmp';DATA_VDEP.cmp=['mm'];   // the MM flow names (MMCMD) of a process card
HOOK.ck.push(add=>{if(!CMP||!CMP.P)return;for(const p of CMP.P)add('CM süreci',p.name,`${cpA(p.area).n} · ${p.steps.length} adım`,()=>{Object.assign(cpF,{q:'',a:'',s:'',v:'f'});cpOpen[p.key]=true;go('cmp')})});
HOOK.state.cmp=()=>({q:cpF.q,pa:cpF.a,ps:cpF.s,pv:cpF.v});
HOOK.load.cmp=(g)=>Object.assign(cpF,{q:g('q'),a:g('pa'),s:g('ps'),v:g('pv')||'g'});
gecisTab('cmgc',{own:/^CM_(EHR|OROOM)\./,g:'cm',data:()=>typeof GEC_cm!=='undefined'?GEC_cm:null,state:()=>typeof GECS_cm!=='undefined'?GECS_cm:null,sch:'cm',flows:[()=>D,()=>(D.FL||{}).ad],dep:['ad'],ck:'CM'});
