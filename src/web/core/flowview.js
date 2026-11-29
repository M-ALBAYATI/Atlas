// Ekran ⇄ Tablo for every project: screen -> request -> layer column -> terminal (proc / Repository) -> table, one column per layer.
// mkFlow(cfg) builds one project's view from its data (core/views/flowmap.py shape: A, L, P, T, pt, pk, SCR); the project file only says
// its column titles and layers. CM passes its own globals as the state (st), the other projects get a fresh one.
//   cfg: {D, id: id prefix ('' for CM), st, lay: [[layer k, short name]], midTitle, actTitle, preTitle, scrTitle, termTitle, tabTitle,
//         bar: ()=>html before the picker (view switch), vis: table index -> shown?, tabCard(t, inflow), onTable(t), unit: 'prosedür',
//         actLabel(name, full), badge(screen): html after the picker (CM: use / performance)}
function mkFlow(cfg){
  const D=cfg.D,P=cfg.id||'',ID=s=>P+s,vis=cfg.vis||(()=>true),SCR=D.SCR||{},LY=D.L||{n:[],k:[],e:[]},PK=D.pk||[];
  const st=cfg.st||{selCtrl:null,selScr:null,actFilter:'',pin:null};
  st.scrF=st.scrF||{proc:'',tab:'',mode:'',all:false,cap:45,sort:'k',ld:true,ac:true};
  const scrF=st.scrF;
  const ctrlOf=n=>n.split(':').pop().split('.')[0].replace(/Controller$/,'');
  const acts=D.A.map(([n,v,ps],i)=>{const t=new Map();for(const p of ps)for(const [ti,m] of (D.pt[p]||[]))if(t.get(ti)!=='W')t.set(ti,m);return {i,n,c:ctrlOf(n),v,ps,t}});
  const ctrls=new Map();for(const a of acts){if(!ctrls.has(a.c))ctrls.set(a.c,[]);ctrls.get(a.c).push(a)}
  // HTTP verb per request (SCR.m: G P D U) and the two chips: ld = runs as the screen opens, ac = a user action (save, delete, a button)
  const AVERB=(SCR.m||[]).map(c=>({G:'GET',P:'POST',D:'DELETE',U:'PUT'})[c]||'GET');
  const kindOk=bits=>(scrF.ld&&bits&1)||(scrF.ac&&bits&2);
  const kindAct=a=>kindOk(AVERB[a.i]==='GET'?1:2);      // module mode: no call site, the verb decides
  // screens as the analyst knows them (titles from the UI map): their files and which request each calls.
  // pr: [file, A index, bits, "where label\tfile:line …", pre (Angular service index) or -1]
  const SCRS=(SCR.s||[]).map(([ts,v,fs,e,PL,PR],i)=>{const pr=[];for(let j=0;j<e.length;j+=3)pr.push([fs[e[j]],e[j+1],e[j+2],(PL||[])[j/3]||'',PR?PR[j/3]:-1]);return {i,ts,v,fs,pr}});
  const PRE=SCR.pre||[];
  const scrPairs=s=>s.pr.filter(p=>kindOk(p[2]));
  const scrKey=new Map(),scrByV=new Map();
  const short=v=>v.replace(/^(?:.*?\/)?(?:Views|Scripts|src\/app)\//,'');
  {const cnt=new Map();for(const s of SCRS)cnt.set(s.ts[0],(cnt.get(s.ts[0])||0)+1);       // a title two screens share gets its file
    for(const s of SCRS){s.key=cnt.get(s.ts[0])>1?`${s.ts[0]} (${short(s.v)})`:s.ts[0];scrKey.set(s.key,s);scrByV.set(s.v,s)}}
  const viewTitle=f=>{const s=scrByV.get(f)||scrByV.get((f.match(/Views\/.*$/)||[''])[0]);return s?s.ts[0]:null};
  const actName=a=>(cfg.actLabel||(n=>n.split(':').pop().replace(/Controller\./,'.')))(a.n);
  // ---------- picker: one list (screens first, then modules), the filters and the two chips
  function picker(sec){
    const list=[...ctrls.keys()].sort((a,b)=>a.localeCompare(b));
    if(!st.selCtrl||!ctrls.has(st.selCtrl))st.selCtrl=[...ctrls.entries()].sort((a,b)=>b[1].length-a[1].length)[0][0];
    const so=SCRS.slice().sort((a,b)=>a.key.localeCompare(b.key,'tr')).map(s=>`<option value="${esc(s.key)}" label="Ekran · ${esc([short(s.v),...s.ts.slice(1)].join(' · '))}">`).join('');
    const n=k=>st.selScr?new Set(st.selScr.pr.filter(p=>p[2]&k).map(p=>p[1])).size:'';
    // the extra filters fold away (one row less above the drawing); they stay open while one of them is set or after the user opens them
    const nx=(st.actFilter?1:0)+(scrF.proc?1:0)+(scrF.mode?1:0)+(scrF.cap!==45?1:0)+(scrF.sort!=='k'?1:0)+(!scrF.ld||!scrF.ac?1:0),less=!(fbMore[view]??nx>0);
    sec.innerHTML=`<div class="bar${less?' fb-less':''}">${cfg.bar?cfg.bar():''}<input type="text" id="${ID('cin')}" list="${ID('cl')}" placeholder="Ekran ya da modül seç…" value="${esc(st.selScr?st.selScr.key:st.selCtrl)}"${scrF.all?' disabled':''}>${cfg.badge&&st.selScr?cfg.badge(st.selScr):''}<datalist id="${ID('cl')}">${so}${list.map(c=>`<option value="${esc(c)}" label="Modül (controller)">`).join('')}</datalist>
    <label class="sm-meta"><input type="checkbox" id="${ID('fall')}"${scrF.all?' checked':''}> Tüm modüller</label>
    <input type="text" class="fb-x" id="${ID('afl')}" placeholder="Aksiyon içinde ara…" value="${esc(st.actFilter)}">
    <input type="text" class="fb-x" id="${ID('pfl')}" placeholder="${esc(cfg.termTitle||'Prosedür')} ara…" value="${esc(scrF.proc)}">
    <input type="text" id="${ID('tfl')}" class="fl-tab" placeholder="Tablo ara…" value="${esc(scrF.tab)}">
    ${modeSel(ID('fmode'),scrF.mode).replace('<select','<select class="fb-x"')}
    <select class="fb-x" id="${ID('fcap')}">${[25,45,100,0].map(n=>fo(n,n?`İlk ${n} aksiyon`:'Tüm aksiyonlar',scrF.cap)).join('')}</select>
    <span class="fm-vw fb-x" role="group" aria-label="İstek türü">${[['ld',1,'Ekran açılışı','Ekran açılırken çalışan istekler'],['ac',2,'Ekrandaki işlemler','Ekranda yapılan işlemler: kaydet, sil, güncelle, düğme ve popup çağrıları']].map(([k,b,t,h])=>`<button type="button" data-sk="${k}" class="${scrF[k]?'on':''}" aria-pressed="${scrF[k]}" title="${h}">${t}${st.selScr?` <span class="n">${n(b)}</span>`:''}</button>`).join('')}</span>
    <select class="fb-x" id="${ID('fsort')}">${fo('k','Sıra: en çok tabloya dokunan',scrF.sort)}${fo('ad','Sıra: ada göre',scrF.sort)}</select>
    <button type="button" class="lnk fb-tg" id="${ID('fmore')}" aria-expanded="${!less}">${less?`Daha fazla filtre${nx?` (${nx})`:''}`:'Daha az filtre'}</button>${clrBtn(ID('fclr'))}${legend}</div><div id="${ID('body')}"></div>`;
    const q=s=>sec.querySelector('#'+ID(s));
    q('cin').onchange=e=>{const t=e.target.value.trim(),v=t.replace(/Controller$/,'');
      if(scrKey.has(t)){st.selScr=scrKey.get(t);st.actFilter='';st.pin=null;render()}else if(ctrls.has(v)){st.selScr=null;st.selCtrl=v;st.actFilter='';st.pin=null;render()}};
    typed(ID('afl'),v=>st.actFilter=v);typed(ID('pfl'),v=>scrF.proc=v);typed(ID('tfl'),v=>scrF.tab=v);
    q('fall').onchange=e=>{scrF.all=e.target.checked;if(scrF.all)st.selScr=null;render()};
    q('fmode').onchange=e=>{scrF.mode=e.target.value;render()};
    q('fcap').onchange=e=>{scrF.cap=+e.target.value;render()};
    q('fsort').onchange=e=>{scrF.sort=e.target.value;render()};
    q('fmore').onclick=()=>{fbMore[view]=less;render()};
    sec.querySelectorAll('[data-sk]').forEach(x=>x.onclick=()=>{const k=x.dataset.sk;scrF[k]=!scrF[k];if(!scrF.ld&&!scrF.ac)scrF[k==='ld'?'ac':'ld']=true;st.pin=null;render()});   // never both off
    q('fclr').onclick=()=>{st.actFilter='';st.selScr=null;Object.assign(scrF,{proc:'',tab:'',mode:'',all:false,cap:45,sort:'k',ld:true,ac:true});st.pin=null;render()};
  }
  // ---------- layered chain: L.e[i] holds request i's links as ref pairs: -1 = the request, -(p+2) = terminal p, n >= 0 = node n of L.n
  // (layer L.k). The layers between show as one column, one box per first node; the paths behind it are listed on its card.
  const LCOL=cfg.lay||[];
  const lyShort=k=>(LCOL.find(c=>c[0]===k)||[0,''])[1];
  const lyLabel=n=>n.split(':').pop().replace(/Controller\./,'.').replace(/^(Utility|DAL)\./,'');
  const lyKey=(r,a)=>r===-1?'a'+a.i:r<-1?'p'+(-r-2):'n'+r;
  function chains(as,procOk){
    const links=[],mid=new Map(),procs=new Set();
    for(const a of as){const e=LY.e[a.i]||[],ed=[];
      for(let j=0;j<e.length;j+=2){const t=e[j+1];if(t<-1&&!procOk(-t-2))continue;ed.push([lyKey(e[j],a),lyKey(t,a)])}
      const keep=new Set(ed.filter(([,b])=>b[0]==='p').map(([,b])=>b));
      for(let ch=true;ch;){ch=false;for(const [x,y] of ed)if(keep.has(y)&&!keep.has(x)){keep.add(x);ch=true}}
      const out=new Map();for(const [x,y] of ed)if(keep.has(y)){if(!out.has(x))out.set(x,[]);out.get(x).push(y)}
      const walk=(x,path,seen)=>{for(const y of out.get(x)||[]){if(y[0]==='p'){const p=+y.slice(1);procs.add(p);
          if(!path.length)links.push({a:'a'+a.i,b:y});else{const id='m'+path[0];if(!mid.has(id))mid.set(id,new Map());mid.get(id).set(path.join('.'),path);links.push({a:'a'+a.i,b:id},{a:id,b:y})}}
        else if(!seen.has(y)){seen.add(y);walk(y,[...path,+y.slice(1)],seen);seen.delete(y)}}};
      walk('a'+a.i,[],new Set())}
    return {links,mid:[...mid].map(([id,ps])=>[id,[...ps.values()]]),procs};
  }
  const midCard=(lead,k0,paths,rest,step)=>tcard(LY.n[lead],'',[k0>LCOL[0][0]&&['Başlangıç',`${lyShort(k0)} katmanı`],
    rest.length&&[paths.length>1?`${paths.length} zincir (${rest.map(c=>c[1]).join(' → ')})`:rest.map(c=>c[1]).join(' → '),paths.slice(0,8).map(p=>rest.map(([k])=>step(p,k)).join(' → ')).join('<br>')+(paths.length>8?`<br>… ${paths.length-8} zincir daha`:'')]]);
  const midCols=mid=>LCOL.length?[{title:cfg.midTitle,nodes:mid.map(([id,paths])=>{const lead=paths[0][0],k0=LY.k[lead],nc=paths.length;
    const step=(p,k)=>{const n=p.find(n=>LY.k[n]===k);return n==null?'<i>yok</i>':esc(lyLabel(LY.n[n]))};
    const rest=LCOL.filter(([k])=>k>k0);
    return {id,label:lyLabel(LY.n[lead])+(k0>LCOL[0][0]?` (${lyShort(k0)})`:'')+(nc>1?` · ${nc} zincir`:''),title:()=>midCard(lead,k0,paths,rest,step)}})}]:[];
  // first column: the screen files calling the shown requests (a screen known in the UI map shows its title); Angular: the service
  // method between the component and the API action gets its own column
  const scrCol=(as,links,pairs)=>{const vs=new Map(),ok=new Set(as.map(a=>a.i)),pre=new Map();
    if(pairs){for(const [f,i,,,pv] of pairs)if(ok.has(i)){vs.set(f,1);
      if(pv>=0&&PRE.length){const id='s'+pv;pre.set(id,pv);links.push({a:'v'+f,b:id},{a:id,b:'a'+i})}else links.push({a:'v'+f,b:'a'+i})}}
    else for(const a of as)for(const v of a.v){vs.set(v,1);links.push({a:'v'+v,b:'a'+a.i})}
    const cols=[{title:cfg.scrTitle||'Ekran',nodes:[...vs.keys()].map(v=>{const t=viewTitle(v),f=short(v);
      return {id:'v'+v,label:t||f,title:`${t?`<b>${esc(t)}</b><br>`:''}${t?esc(v):`<b>${esc(v)}</b>`}`}})}];
    if(PRE.length&&pairs)cols.push({title:cfg.preTitle||'Servis',nodes:[...pre].map(([id,pv])=>({id,label:PRE[pv].replace(/Service\./,'.'),title:tcard(PRE[pv],'',[['Ne yapar','Ekrandaki bileşenin çağırdığı Angular servis metodu; HTTP isteğini API aksiyonuna gönderir.']])}))});
    return cols};
  function bary(cols,links,from,to){
    // order columns from..to by the mean row of their boxes' links from the left: fewer crossings
    const row=new Map(),into=new Map();cols.forEach((c,ci)=>c.nodes.forEach((n,i)=>row.set(n.id,[ci,i/Math.max(c.nodes.length-1,1)])));
    for(const l of links){if(!into.has(l.b))into.set(l.b,[]);into.get(l.b).push(l.a)}
    for(let ci=from;ci<=to;ci++){if(!cols[ci])continue;const s=new Map(cols[ci].nodes.map(n=>{const r=(into.get(n.id)||[]).map(x=>row.get(x)).filter(p=>p&&p[0]<ci).map(p=>p[1]);return [n.id,r.length?r.reduce((u,v)=>u+v,0)/r.length:2]}));
      cols[ci].nodes.sort((x,y)=>s.get(x.id)-s.get(y.id)||x.label.localeCompare(y.label));cols[ci].nodes.forEach((n,i)=>row.set(n.id,[ci,i/Math.max(cols[ci].nodes.length-1,1)]))}
  }
  // ---------- ⓘ cards: name + verb badge, "Ne yapar" (hand-written note, else the request's own code steps), tables, where this screen
  // calls it, how many other screens use it
  const actScr=new Map();for(const s of SCRS)for(const p of s.pr){const l=actScr.get(p[1])||[];if(!l.includes(s.key))l.push(s.key);actScr.set(p[1],l)}
  const tShort=t=>{const [n,l]=D.T[t].split('@');return n.replace(/^[A-Z0-9_]+\./,'')+(l?` (${l})`:'')};
  const tList=(ts,sfx,n=3)=>ts.slice(0,n).map(t=>`<b>${esc(tShort(t))}</b>`).join(', ')+(ts.length>n?` ve ${ts.length-n} ${sfx[2]}`:ts.length>1?' '+sfx[1]:' '+sfx[0]);
  const wVerb=n=>/(^|\.)(Delete|Remove|Cancel|Iptal|Sil)/i.test(n)?'siler':/(^|\.)(Update|Set|Edit|Change|Approve|Onay|Complete|Close)/i.test(n)?'günceller':'kaydeder';
  function whatTabs(tm,name){
    const W=tm.filter(x=>x[1]==='W').map(x=>x[0]),R=tm.filter(x=>x[1]!=='W').map(x=>x[0]),o=[];
    if(W.length)o.push(`${tList(W,['tablosuna','tablolarına','tabloya daha'])} ${wVerb(name)}`);
    if(R.length)o.push(`${tList(R,['tablosunu','tablolarını','tabloyu daha'])} okur`);
    return o.length?o.join('; ')+'.':'Tabloya dokunmaz (yalnız işlem yapar ya da başka sisteme gider).'}
  const otherScr=(a,cur)=>{const l=(actScr.get(a.i)||[]).filter(k=>k!==cur);return l.length?`${l.length} ekranda daha kullanılıyor: ${l.slice(0,3).map(esc).join(', ')}${l.length>3?` +${l.length-3}`:''}`:''};
  const ASTEP=SCR.d||[],ANOTE=SCR.x||{},PNOTE=SCR.y||{};
  function stepsHtml(i){const [stp,ret]=ASTEP[i]||[[],''];if(!stp.length&&!ret)return '';
    return `<ol class="fcd-ol">${stp.map(([n,t])=>`<li>${esc(n)}${t?` <span class="sm-meta">→ ${esc(t)}</span>`:''}</li>`).join('')}${ret?`<li class="fcd-ret">${esc(ret)}</li>`:''}</ol>`}
  const unit=cfg.unit||'prosedür';
  function actCard(a,place,extra){
    const [lb,src]=(place||'').split('\t');
    const note=noteHtml(ANOTE[a.i]),stp=stepsHtml(a.i);
    return tcard(actName(a),AVERB[a.i],[['Ne yapar',note?note:stp||'Adım bilgisi yok.'],note&&stp&&['Kod adımları',stp],['Tablolar',whatTabs([...a.t],a.n)+` <span class="sm-meta">(${a.ps.length} ${unit})</span>`],extra&&['Bu tabloda',extra],
      lb&&['Çağrıldığı yer',`${esc(lb)}${src?`<br><code>${esc(src)}</code>`:''}`],
      (st.selScr||place!=null)?(otherScr(a,st.selScr&&st.selScr.key)&&['Başka ekranlar',otherScr(a,st.selScr&&st.selScr.key)]):(a.v.length&&['Çağıran ekran',`${a.v.length} dosya: ${a.v.slice(0,3).map(v=>esc(viewTitle(v)||short(v))).join(', ')}${a.v.length>3?` +${a.v.length-3}`:''}`])])}
  const procCard=p=>{const nt=noteHtml(PNOTE[D.P[p]]),tb=whatTabs(D.pt[p]||[],D.P[p].split('.').pop());
    return tcard(D.P[p],PK[p]&&PK[p]!=='proc'?'':'',nt?[['Ne yapar',nt],['Tablolar',tb]]:[['Ne yapar',tb]])};
  // terminal box: name in front, package / class as a muted tag on the right (full name on the card)
  const procBox=p=>{const n=D.P[p].split(':').pop(),k=n.lastIndexOf('.');return k<0?{label:n}:{label:n.slice(k+1),sub:n.slice(0,k),subLow:1}};
  const tabCard=cfg.tabCard||((t,inflow)=>tcard(D.T[t],'',[['Tanım',D.T[t].includes('@')?`Uzak tablo: <b>${esc(D.T[t].split('@')[1])}</b> veritabanında, db link üzerinden erişiliyor.`:'Tablo'],inflow&&['Bu akışta',inflow]]));
  // ---------- the screen -> table picture
  function scr(sec){
    picker(sec);const body=sec.querySelector('#'+ID('body'));
    const af=lc(st.actFilter),pf=lc(scrF.proc),tf=lc(scrF.tab);
    const ptOf=p=>pf&&!lc(D.P[p]).includes(pf)?[]:(D.pt[p]||[]).filter(([t,m])=>vis(t)&&(!scrF.mode||m===scrF.mode)&&(!tf||lc(D.T[t]).includes(tf)));
    const sp=st.selScr?scrPairs(st.selScr):null;
    const src=sp?[...new Set(sp.map(p=>p[1]))].map(i=>acts[i]):(scrF.all?[...ctrls.values()].flat():(ctrls.get(st.selCtrl)||[])).filter(kindAct);
    let as=src.filter(a=>!af||lc(a.n).includes(af));
    as=as.map(a=>({a,k:new Set(a.ps.flatMap(p=>ptOf(p).map(([t])=>t))).size})).filter(x=>x.k)
      .sort(scrF.sort==='ad'?(x,y)=>x.a.n.localeCompare(y.a.n):(x,y)=>y.k-x.k);
    const CAP=scrF.cap||Infinity,shown=as.slice(0,CAP).map(x=>x.a);
    // one screen: where it calls each request and its opening calls first, user actions below a caption
    const place=new Map(),grp=new Map();
    if(sp){for(const [,i,b,pl] of sp){if(pl&&!place.has(i))place.set(i,pl);grp.set(i,(grp.get(i)??2)&(b&1?0:2))}
      shown.sort((x,y)=>(grp.get(x.i)?1:0)-(grp.get(y.i)?1:0))}
    const sepOf=(a,k)=>sp&&(k===0||!!grp.get(shown[k-1].i)!==!!grp.get(a.i))?(grp.get(a.i)?'Ekrandaki işlemler':'Ekran açılışı'):'';
    const tabs=new Map(),ch=chains(shown,p=>ptOf(p).length>0),links=ch.links;
    for(const p of ch.procs)for(const [t,m] of ptOf(p)){links.push({a:'p'+p,b:'t'+t,m});const o=tabs.get(t)||{w:0};if(m==='W')o.w++;tabs.set(t,o)}
    const tnodes=[...tabs.entries()].sort((a,b)=>(b[1].w>0)-(a[1].w>0)||D.T[a[0]].localeCompare(D.T[b[0]]));
    body.innerHTML=`<div class="card" id="${ID('fc')}"></div>`;
    const sc=scrCol(shown,links,sp);
    const cols=[...sc,
      {title:cfg.actTitle,nodes:shown.map((a,k)=>({id:'a'+a.i,label:scrF.all||st.selScr?actName(a):actName(a).split('.').slice(1).join('.')||actName(a),tag:AVERB[a.i],
        sub:sp?(place.get(a.i)||'').split('\t')[0].replace(/ \(.*\)$/,'').replace(/ \/ popup$/,'').replace(/ · .*$/,''):'',sep:sepOf(a,k),title:()=>actCard(a,sp?place.get(a.i)||'':null)}))},
      ...midCols(ch.mid),
      {title:cfg.termTitle||'Prosedür',w:1.45,nodes:[...ch.procs].map(p=>({id:'p'+p,...procBox(p),title:()=>procCard(p)}))},
      {title:cfg.tabTitle||'Tablo',nodes:tnodes.map(([t,o])=>({id:'t'+t,label:D.T[t],mark:o.w?'var(--w)':'var(--r)',title:()=>tabCard(t,o.w?(st.selScr?'bu ekrandan yazılıyor':'bu modülden yazılıyor'):(st.selScr?'bu ekrandan yalnız okunuyor':'bu modülden yalnız okunuyor')),onclick:cfg.onTable?()=>cfg.onTable(t):undefined}))}];
    const a0=sc.length;bary(cols,links,a0+1,a0+(LCOL.length?2:1));
    const fc=body.querySelector('#'+ID('fc'));
    flow(fc,cols,links,{...fitW(fc,cols),info:true,pin:true,pinned:st.pin,onpin:id=>{st.pin=id}});
  }
  const openScr=s=>{st.selScr=s;scrF.all=false;Object.assign(scrF,{proc:'',tab:'',mode:''});st.actFilter='';st.pin=null};
  return {st,scrF,acts,ctrls,AVERB,kindOk,kindAct,SCRS,scrPairs,scrKey,scrByV,viewTitle,chains,midCols,scrCol,bary,actCard,procCard,procBox,tabCard,whatTabs,tcard,scr,picker,openScr,short};
}
// shared card pieces (also used outside the flow)
const tcard=(title,badge,secs)=>`<div class="fcd"><div class="fcd-h"><b>${esc(title)}</b>${badge?`<span class="fcd-b${badge!=='GET'?' w':''}">${badge}</span>`:''}</div>${secs.filter(Boolean).map(([h,b])=>`<div class="fcd-s"><i>${h}</i>${b}</div>`).join('')}</div>`;
// hand-written note: [summary, 'Başlık: metin', …] -> summary + numbered steps (a plain string is shown as is)
function noteHtml(nt){if(!nt)return '';if(!Array.isArray(nt))return esc(nt);
  return `<div class="fcd-sum">${esc(nt[0])}</div>${nt.length>1?`<ol class="fcd-ol fcd-nt">${nt.slice(1).map(s=>{const m=s.match(/^([^:]{2,40}):\s(.*)$/s);return `<li>${m?`<b>${esc(m[1])}:</b> ${esc(m[2])}`:esc(s)}</li>`}).join('')}</ol>`:''}`}
// column width from the card's width: the picture fills the card, never narrower than 230px (c.w: a wider column)
const fitW=(c,cols)=>{const n=typeof cols==='number'?cols:cols.reduce((s,k)=>s+(k.w||1),0),k=typeof cols==='number'?cols:cols.length,w=c.clientWidth-26,colW=Math.max(230,Math.min(380,Math.floor((w-10-70*(k-1))/n)));return {colW,gap:Math.max(70,Math.floor((w-10-colW*n)/(k-1)))}};
// a project's Ekran ⇄ Tablo tab: data D.FL[key], its own view / section; the state goes into the link (HOOK)
// built when the project's data file is in (H.F; null: no data); a newer file builds it again on the same state
function flowTab(key,view,cfg){
  const H={F:null,st:null};
  onData(key,()=>{const FD=(D.FL||{})[key],o=H.st&&H.st.selScr;H.F=FD?mkFlow({...cfg,D:FD,id:key,st:H.st=H.st||{selCtrl:null,selScr:null,actFilter:'',pin:null}}):null;
    if(H.F&&o)H.st.selScr=H.F.scrByV.get(o.v)||null});     // the open screen, from the new data
  HOOK.state[view]=()=>{const F=H.F;return F?{sv:F.st.selScr?F.st.selScr.v:'',c:F.st.selScr?'':F.st.selCtrl||'',a:F.st.actFilter,p:F.scrF.proc,t:F.scrF.tab,m:F.scrF.mode,all:F.scrF.all?1:'',cap:F.scrF.cap,ld:F.scrF.ld?'':0,ac:F.scrF.ac?'':0,pin:F.st.pin||''}:{}};
  HOOK.load[view]=(g,n,b)=>{const F=H.F;if(!F)return;const s=F.scrByV.get(g('sv'));F.st.selScr=s||null;if(g('c'))F.st.selCtrl=g('c');F.st.actFilter=g('a');
    Object.assign(F.scrF,{proc:g('p'),tab:g('t'),mode:g('m'),all:b('all'),cap:n('cap',45),ld:g('ld')!=='0',ac:g('ac')!=='0'});F.st.pin=g('pin')||null};
  HOOK.ck.push(add=>{const F=H.F;if(F)for(const s of F.SCRS)add((cfg.ckLabel||key)+' · Ekran ⇄ Tablo',s.key,`${s.pr.length} istek · ekrandan tabloya`,()=>{F.openScr(s);go(view)})});
  return H;
}
