// codemap map: form question panel (forms.json, UAT snapshot) and opening a form by id
// ---------- form questions (forms.json, UAT snapshot): KEYNO, question, visible / required per the form's own rules
const FM=D.FORMS=D.FORMS||{};     // filled in place as the projects' data files come in (CM's forms, E-Nabız veri paketleri)
// panel wording: a form entry may name its own units (E-Nabız veri paketleri: alan / Paket / buton); defaults are the form texts
const fmL=F=>Object.assign({key:'KEYNO',form:'Form',q:'soru',code:'kod alanı',search:'Soru ara (metin / KEYNO)…'},F.labels||{});
function fmOf(n){if(!n||!n.v)return null;for(const id in FM)if(FM[id].views.some(v=>n.v.endsWith(v)))return [id,FM[id]];return null}
// form-specific flow copied from the view's JS (form 30: CocukIzlemForm.cshtml:859 applyCocukIzlemBusinessRules)
// node: {q:KEYNO, e:effect, c:[children]} | {if:text, t:ctx=>bool, at:'file:line', c:[children]} | {note:text} | {eff:text}
const FM_CTX={30:(F,sel)=>{const kv=sel[56875]||'',kt=kv?(F.options['56875'].find(o=>o[0]===kv)||['',''])[1].toLocaleUpperCase('tr'):'',m=kt.match(/(\d+)/);
  return {any:!!kv,kv,no:m?+m[1]:null,bebek:kt.includes('BEBEK'),cocuk:kt.includes('ÇOCUK'),it:sel[56876]||'',ks:sel[56882]||'',kr:kv==='94'||kv==='95'}}};
const L30='CocukIzlemForm.cshtml:';
const FM_TREE={30:[
  {q:56892,e:'zorunlu',at:L30+'890'},
  {q:56876,e:'zorunlu',at:L30+'922'},
  {q:56875,e:'zorunlu',at:L30+'891',c:[
    {if:'= 94 / 95 Kritik DKH ilk / tekrar tarama',t:x=>x.kr,at:L30+'894',c:[
      {q:56882,e:'zorunlu',at:L30+'905',c:[
        {if:'= 3 Tarama yapılmadı',t:x=>x.ks==='3',at:L30+'910',c:[{q:668899,e:'zorunlu',at:L30+'911'}]}]},
      {note:'diğer 11 soru gizlenir (yalnız İzlem Tarihi, İşlem Türü, Kaçıncı İzlem, Kritik DKH Sonucu kalır)',at:L30+'895'}]},
    {if:'diğer izlemler (bebek 1–9, çocuk 10–16, yaş 6–21, performans dışı)',t:x=>x.any&&!x.kr,at:L30+'922',c:[
      {q:56883,e:'isteğe bağlı',c:[{if:'İşlem Türü = Gerçek zamanlı',t:x=>!!x.it&&x.it!=='2',at:L30+'929',c:[{eff:'zorunlu'}]}]},
      {q:56884,e:'isteğe bağlı',c:[{if:'3. izlem (bebekte)',t:x=>x.bebek&&x.no===3,at:L30+'934',c:[{eff:'zorunlu'}]}]},
      {q:56886,e:'isteğe bağlı',c:[{if:'izlem no 9 / 16',t:x=>x.no===9||x.no===16,at:L30+'939',c:[{eff:'biri zorunlu (Hematokrit ile)'}]}]},
      {q:56885,e:'isteğe bağlı',c:[{if:'izlem no 9 / 16',t:x=>x.no===9||x.no===16,at:L30+'939',c:[{eff:'biri zorunlu (Hemoglobin ile)'}]}]},
      {q:56888,e:'isteğe bağlı',c:[{if:'izlem no 5 / 15',t:x=>x.no===5||x.no===15,at:L30+'944',c:[{eff:'zorunlu'}]}]},
      {q:56889,e:'isteğe bağlı',c:[{if:'bebek izlemi',t:x=>x.bebek,at:L30+'950',c:[{eff:'zorunlu'}]},{if:'çocuk izlem 4–7',t:x=>x.cocuk&&x.no>=4&&x.no<=7,at:L30+'949',c:[{eff:'gizli'}]}]},
      {q:56873,e:'isteğe bağlı'},{q:56874,e:'isteğe bağlı'},{q:51,e:'isteğe bağlı'},{q:209,e:'isteğe bağlı'},{q:56890,e:'isteğe bağlı'}]}]}]};
// tree connectors drawn from the real card positions (card middles), so they meet exactly whatever the card heights
function fmLines(box){const t=box&&box.querySelector('.fm-tree');if(!t||!t.offsetParent)return;t.classList.add('fm-js');
  const old=t.querySelector(':scope>svg.fm-ln');if(old)old.remove();
  const R=t.getBoundingClientRect(),sx=t.scrollLeft,sy=t.scrollTop;
  const P=e=>{const r=e.getBoundingClientRect();return {l:r.left-R.left+sx,r:r.right-R.left+sx,b:r.bottom-R.top+sy,m:Math.round((r.top+r.bottom)/2-R.top+sy)+.5}};
  let d='';
  t.querySelectorAll('li').forEach(li=>{const card=li.querySelector(':scope>.nc'),ul=li.querySelector(':scope>ul');if(!card||!ul||li.closest('.fm-grid'))return;     // card grids (wide tab): no connectors
    const ks=[...ul.querySelectorAll(':scope>li>.nc')].map(P);if(!ks.length)return;const p=P(card);
    if(li.classList.contains('fm-sl')){const x=Math.round(p.l+12)+.5;d+=`M${x} ${p.b}V${ks[ks.length-1].m}`;ks.forEach(k=>d+=`M${x} ${k.m}H${k.l}`)}
    else{const x=Math.round((p.r+Math.min(...ks.map(k=>k.l)))/2)+.5,ys=ks.map(k=>k.m);
      d+=`M${p.r} ${p.m}H${x}M${x} ${Math.min(p.m,...ys)}V${Math.max(p.m,...ys)}`;ks.forEach(k=>d+=`M${x} ${k.m}H${k.l}`)}});
  const s=document.createElementNS(NS,'svg');s.setAttribute('class','fm-ln');s.setAttribute('width',t.scrollWidth);s.setAttribute('height',t.scrollHeight);
  s.innerHTML=`<path d="${d}" fill="none" stroke="var(--link)" stroke-width="1.5"/>`;t.prepend(s)}
addEventListener('resize',()=>{const b=$('#fmbody');if(b)fmLines(b)});
let fmQPend='',fmSel={},fmCur=null,fmDet=false,fmVw='list',fmF={req:true,cond:true,opt:true,none:true,rules:true},fmQ='',fmQM=null;const fmOpen={};
try{fmDet=localStorage.getItem('cm-fm-det')==='1';fmVw=(localStorage.getItem('cm-fm-vw')||'tree').replace(/^ico$/,'list');Object.assign(fmF,JSON.parse(localStorage.getItem('cm-fm-f')||'{}'))}catch(e){}
// question category for the filter: always required / has own conditions / optional / in the form but never drawn
const fmRules=n=>(n.c||[]).filter(c=>c.if!=null&&(c.c||[]).every(k=>k.eff));
const fmCat=n=>n.e==='zorunlu'?'req':/çizilmiyor/.test(n.e||'')?'none':fmRules(n).length?'cond':'opt';
// patient / visit context (Liste view of data forms): the form's own condition sentences read against it -> which questions stay, in which state
const fmCx={sv:'',ya:'',yt:'',ho:'',ft:'',gz:'',ghost:false};
const fmCxOn=()=>['sv','ya','yt','ho','ft','gz'].some(k=>fmCx[k]);
const FM_GEBE=['08','30','43','69','81','D5','E2'];
const fmSv=c=>String(c||'').toUpperCase().replace(/^0(?=\d$)/,'');      // '04' and '4' are one service
// one clause -> true / false / null (not known from the context)
function fmClause(t){const l=t.toLocaleLowerCase('tr'),c=fmCx;
  if(/servis/.test(l)&&!/gizli başvuru servis|hekim gizleme yetkili servis/.test(l)){
    let codes=(t.split('→')[0].match(/servis\w*\s*\(?\s*([0-9A-Z]{1,2}(?:\s*(?:,|veya)\s*[0-9A-Z]{1,2})*)/i)||[,''])[1].split(/\s*(?:,|veya)\s*/).filter(Boolean);
    if(!codes.length&&/gebelik servis/.test(l))codes=FM_GEBE;
    if(codes.length)return c.sv?codes.map(fmSv).includes(fmSv(c.sv)):null}
  if(/gebelik servis/.test(l))return c.sv?FM_GEBE.map(fmSv).includes(fmSv(c.sv)):null;
  if(/28 günlükten küçük/.test(l))return c.ya?c.ya==='yd':null;
  if(/28 günlükten büyük/.test(l))return c.ya?c.ya!=='yd':null;
  if(/18 yaş[ _]ve[ _]üzeri/.test(l))return c.ya?c.ya==='yt':null;
  if(/18 yaş altı/.test(l))return c.ya?c.ya!=='yt':null;
  if(/hasta yatan|yatan hasta|yatışlı/.test(l))return c.yt?c.yt==='Y':null;
  if(/ayaktan/.test(l))return c.yt?c.yt==='A':null;
  if(/hekim onay/.test(l))return c.ho?c.ho==='1':null;
  if(/başvuru gizli/.test(l))return c.gz?c.gz==='1':null;
  if(/hekim gizleyemiyor|gizleme yetkili serviste değil/.test(l))return null;
  if(/formtype/.test(l)){if(!c.ft)return null;const ok=[];if(/exaform|boş/.test(l))ok.push('exa');if(/adli|legal/.test(l))ok.push('legal');if(/cntrl/.test(l))ok.push('cntrl');return ok.length?ok.includes(c.ft):null}
  if(/^adli\b|adli vaka/.test(l))return c.ft?c.ft==='legal':null;
  if(/hekim (?:form )?ayarında \d+ aktif/.test(l))return true;       // the doctor's form settings: taken as on
  return null}
// a condition sentence: clauses joined by "ve" / "+" -> any false makes it false, all true makes it true
function fmPred(t){if(!t)return null;const cl=String(t).replace(/yaş ve üzeri/gi,'yaş_ve_üzeri').split(/\s+ve\s+|\s+\+\s+/);let r=true;     // "18 yaş ve üzeri" stays one clause
  for(const x of cl){const v=fmClause(x);if(v===false)return false;if(v===null)r=null}return r}
// a section's own condition (Adli Vaka only with the legal form, Kontrol Notu only with the control form, Muayene with exa / legal)
function fmSecPred(t){if(!t||!fmCx.ft)return null;const l=t.toLocaleLowerCase('tr');
  if(/yalnız formtype=legal/.test(l))return fmCx.ft==='legal';if(/yalnız formtype=cntrl/.test(l))return fmCx.ft==='cntrl';
  if(/formtype exaform, legalincidentform veya boş/.test(l))return fmCx.ft!=='cntrl';return null}
// a question under the context: shown or not, its state, which of its rules hold
function fmEval(it){let st=it.e||'isteğe bağlı';const hid=e=>/gizli|çizilmiyor|pasif/.test(e||'');const rs=it.rules.map(r=>fmPred(r.if));
  it.rules.forEach((r,k)=>{if(rs[k]===true)st=/görünür/.test(r.eff)?(hid(st)?'isteğe bağlı':st):r.eff});
  const pre=it.pre.map(p=>fmPred(p.if));
  return {st,show:!hid(st)&&!pre.includes(false),rs,pre}}
const fmLow=s=>String(s==null?'':s).toLocaleLowerCase('tr');
// search box (data-driven forms): KEYNO, question text or the code's own label
const fmHit=n=>{if(!fmQ)return true;const q=fmQM&&fmQM.get(n.q);return fmLow(n.q).includes(fmQ)||!!q&&fmLow(q[1]).includes(fmQ)||fmLow(n.lbl).includes(fmQ)};
const fmPass=n=>n.q==null||fmF[fmCat(n)]&&fmHit(n);
const fmVis=n=>n.q!=null?(fmPass(n)||(n.c||[]).some(c=>!fmRules(n).includes(c)&&fmVis(c))):n.if!=null||n.sec!=null?(n.c||[]).some(fmVis):true;   // a filtered-out question's own rule lines do not keep it
// grouped view: one column per top-level branch (FM_TREE) or per section (data tree); each question with its own conditions as one-line rules
function fmFlat(ns,pre,out,pf){for(const n of ns){
    if(n.note){out.push({note:n.note,at:n.at});continue}
    if(n.sec!=null){out.push({note:n.sec,sec:1});fmFlat(n.c||[],pre,out,pf);continue}
    if(n.q==null)continue;
    const it={q:n.q,e:n.e,at:n.at,lbl:n.lbl,pre,rules:[]};out.push(it);
    for(const c of n.c||[])if(c.if!=null){const kids=c.c||[];
      kids.filter(k=>k.eff).forEach(k=>it.rules.push({if:c.if,t:c.t,at:c.at,eff:k.eff}));
      if(kids.some(k=>k.q!=null))fmFlat(kids,[...pre,pf?{...c,if:((fmQM&&fmQM.get(n.q))||[0,n.q])[1]+' '+c.if}:c],out,pf)}}   // data trees: branch shown with its question
  return out}
function fmGroups(tree){if(tree.length&&tree[0].sec!=null)return tree.filter(s=>s.sec!=null).map(s=>({title:s.sec,cond:s.cond,items:fmFlat(s.c||[],[],[],1)}));
  const cols=[{title:'Her zaman',items:[]}];
  for(const n of tree){cols[0].items.push({q:n.q,e:n.e,at:n.at,pre:[],rules:[]});
    for(const c of n.c||[])if(c.if!=null)cols.push({title:c.if,on:n.q,t:c.t,at:c.at,items:fmFlat(c.c||[],[],[])})}
  return cols}
// CM screens with question data get their own tab (Ekran soruları, next to Arayüz haritası); other apps' panels (E-Nabız) stay under their map
const FMTAB={cm:'cmf'};let fmBox=null;const fmTL={};
function fmTabForms(g){if(fmTL[g])return fmTL[g];const out=[],seen=new Set(),save=nvPre;      // the forms whose screen is on one of the app's UI maps, with that screen node
  for(const k of Object.keys(NV.presets)){if(nvGrpOf(k)!==g)continue;nvPre=k;const N=nvTree()||[];
    for(const n of N){if(n.r>=0)continue;const f=fmOf(n);if(f&&!seen.has(f[0])){seen.add(f[0]);out.push({id:f[0],F:f[1],pre:k,i:n.i,t:n.t})}}}
  nvPre=save;out.sort((a,b)=>b.F.q.length-a.F.q.length);return fmTL[g]=out}     // the biggest screen (Muayene) first
const fmMap=()=>!!fmCur&&!!fmBox&&fmBox.id==='nvf'&&!fmBox.hidden;     // the panel shown under a map (E-Nabız): its state goes in the map's link
const fmTabOf=id=>{for(const g in FMTAB)if(fmTabForms(g).some(x=>x.id===id))return FMTAB[g];return null};
function fmShow(n){const box=$('#nvf'),f=fmOf(n);if(!box)return;if(!f){box.hidden=true;return}
  const tv=fmTabOf(f[0]);box.hidden=false;
  if(tv){const F=f[1],nf=F.q.filter(q=>Array.isArray(q[5])&&!q[5].length).length;      // the map only points to the tab
    box.innerHTML=`<div class="fm-go"><b>${esc(F.title||F.menu||F.name||f[0])}</b> <span class="sm-meta">${F.q.length-nf} soru${nf?' + '+nf+' kod alanı':''}</span> <button type="button" class="lnk2" data-fm="${esc(f[0])}">Ekran soruları sekmesinde aç →</button></div>`;return}
  fmBox=box;
  if(fmCur!==f[0]){fmSel={};fmCur=f[0];fmQ=fmLow(fmQPend||'');fmQPend=''}fmDraw(f)}    // fmQPend: a search from a shared link
// the context row: what the analyst knows about the patient and the visit; every list starts at "Hepsi" (= no filter)
function fmCxHtml(){const S=(k,lab,opts)=>`<label>${lab} <select data-cx="${k}">${opts.map(([v,t])=>`<option value="${esc(v)}"${fmCx[k]===v?' selected':''}>${esc(t)}</option>`).join('')}</select></label>`;
  const svc=Object.entries(NV.svc||{}).sort((a,b)=>String(a[1]).localeCompare(String(b[1]),'tr'));
  return `<span class="fm-cx"><span class="fm-cx-h">Hasta / başvuru</span>`+
    S('sv','Servis',[['','Hepsi'],...svc.map(([c,n])=>[c,n+' ('+c+')'])])+
    S('ya','Yaş',[['','Hepsi'],['yd','Yenidoğan (28 günden küçük)'],['ck','Çocuk (28 gün – 18 yaş)'],['yt','Yetişkin (18 yaş ve üzeri)']])+
    S('yt','Başvuru',[['','Hepsi'],['A','Ayaktan'],['Y','Yatan (yatışlı)']])+
    S('ft','Form',[['','Hepsi'],['exa','Muayene Ekle'],['legal','Adli Vaka Formu'],['cntrl','Kontrol Notu']])+
    S('ho','Hekim Onayı',[['','Hepsi'],['1','İşaretli'],['0','İşaretsiz']])+
    S('gz','Gizli başvuru',[['','Hepsi'],['1','Evet'],['0','Hayır']])+
    `</span>`+(fmCxOn()?`<label class="fm-sw"><input type="checkbox" data-cx="ghost"${fmCx.ghost?' checked':''}><span class="tr"></span>Çıkmayanları soluk göster</label>`:'')}
// question detail popup (Liste): KEYNO facts, its state, every condition in a sentence with its source line, the branch it opens on, the options
let fmLI=[];
function fmPop(o){if(!o)return;const {it,q,opts,sec,on,FL}=o;let w=$('#fmpop');
  if(!w){document.body.insertAdjacentHTML('beforeend','<div class="fm-pop" id="fmpop" hidden><div class="fm-pop-box card" role="dialog" aria-modal="true" aria-labelledby="fmpoph"><button type="button" class="fm-pop-x" aria-label="Kapat">✕</button><div id="fmpopc"></div></div></div>');
    w=$('#fmpop');w.onclick=e=>{if(e.target===w||e.target.closest('.fm-pop-x'))w.hidden=true};
    document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!w.hidden)w.hidden=true})}
  const effc=e=>/gizli|pasif|çizilmiyor/.test(e)?'fm-hid':/biri/.test(e)?'fm-one':/zorunlu/.test(e)?'fm-req':'fm-on';
  const B=e=>`<span class="fm-b ${effc(e)}">${esc(e)}</span>`;
  const base=it.e||'isteğe bağlı',forms=Array.isArray(q[5])?q[5]:[];
  const facts=[[FL.key,q[0]],[FL.form,forms.length?forms.join(', '):'yok ('+FL.code+')'],['Tür',q[2]||''],['Seçenek',opts?opts.length:'yok (serbest giriş)'],['Kod adı',q[4]||''],['Kodda',it.lbl||''],['Kaynak',it.at||'']].filter(x=>x[1]!==''&&x[1]!=null);
  const say=/gizli|çizilmiyor|pasif/.test(base)?'Ekranda varsayılan olarak çıkmaz':base==='zorunlu'?'Her zaman zorunludur':'Varsayılan olarak görünür, doldurmak isteğe bağlıdır';
  const mark=k=>on&&it.ev?(it.ev.rs[k]===true?'<span class="fp-ok">✓ bu hastada tutuyor</span>':it.ev.rs[k]===false?'<span class="fp-no">✗ bu hastada tutmuyor</span>':'<span class="fp-un">bilinmiyor</span>'):'';
  $('#fmpopc').innerHTML=`<header class="fp-hd"><div class="fp-sub">${esc(sec.title)}</div><h3 id="fmpoph">${esc(q[1])}</h3><div class="fp-st">${B(on&&it.ev?it.ev.st:base)}${on&&it.ev?`<span class="sm-meta">bu hasta için · varsayılan: ${esc(base)}</span>`:''}</div></header>
    <dl class="fp-facts">${facts.map(([k,v])=>`<dt>${esc(k)}</dt><dd>${k==='Kaynak'?`<code>${esc(v)}</code>`:esc(v)}</dd>`).join('')}</dl>
    <section class="fp-s"><h4>Durumu</h4><p>${esc(say)}${it.rules.length?`; aşağıdaki ${it.rules.length} şarttan biri tutunca değişir.`:'.'}</p></section>
    ${it.pre.length?`<section class="fp-s"><h4>Hangi cevapla açılır</h4><ol class="fp-rl">${it.pre.map(p=>`<li><span class="fp-w">Görünür, eğer</span> ${esc(p.if)}${p.at?`<code>${esc(p.at)}</code>`:''}</li>`).join('')}</ol></section>`:''}
    ${it.rules.length?`<section class="fp-s"><h4>Şartlar</h4><ol class="fp-rl">${it.rules.map((r,k)=>`<li><div><span class="fp-w">Eğer</span> ${esc(r.if)} <span class="fp-arr">→</span> ${B(r.eff)} ${mark(k)}</div>${r.at?`<code>${esc(r.at)}</code>`:''}</li>`).join('')}</ol></section>`:''}
    ${sec.cond?`<section class="fp-s"><h4>Bölümün açılma şartı</h4><p>${esc(sec.cond)}</p></section>`:''}
    ${opts?`<section class="fp-s"><h4>Seçenekler (${opts.length})</h4><table class="fp-op"><thead><tr><th>Değer</th><th>Açıklama</th></tr></thead><tbody>${opts.map(([v,t])=>`<tr><td><b>${esc(v)}</b></td><td>${esc(t)}</td></tr>`).join('')}</tbody></table></section>`:''}`;
  w.hidden=false;w.querySelector('.fm-pop-box').scrollTop=0}
// go to the questions tab with that form open (map box, side panel link, Ctrl K, #form= links)
function fmGo(id){const tv=fmTabOf(id);if(!tv)return false;if(fmCur!==id){fmSel={};fmCur=id;fmQ=''}go(tv);scrollTo(0,0);return true}
// ---------- the questions tab: screen picker on top, the panel at full width
function fmTab(){const g=grpOf(view),sec=$('#v-'+view),L=fmTabForms(g);
  if(!L.length){sec.innerHTML='<p class="note">Ekran sorusu verisi yok.</p>';return}
  if(!L.some(x=>x.id===fmCur)){fmCur=L[0].id;fmSel={};fmQ=fmLow(fmQPend||'');fmQPend=''}
  const cur=L.find(x=>x.id===fmCur);
  sec.innerHTML=`<div class="fm-tab" id="fmtab"></div>`;
  fmBox=$('#fmtab');fmDraw([cur.id,cur.F])}
// the tab's screen picker (first in its filter row) and the way back to the screen on the map
function fmPick(){const L=fmTabForms(grpOf(view)),cur=L.find(x=>x.id===fmCur);if(!cur)return '';
  return `<select id="fmpick" aria-label="Ekran seç">${L.map(x=>{const F=x.F;return `<option value="${esc(x.id)}"${x.id===fmCur?' selected':''}>${esc(F.title||F.menu||F.name||x.id)} · ${F.q.length} soru</option>`}).join('')}</select>`+
    `<button type="button" class="lnk2 fm-where" data-fmmap="1" title="Bu ekranı Arayüz haritasında göster">Haritada: ${esc(cur.pre)} › ${esc(cur.t)}</button>`}
document.addEventListener('click',e=>{if(!e.target.closest('[data-fmmap]'))return;const g=grpOf(view),cur=fmTabForms(g).find(x=>x.id===fmCur);if(!cur)return;
  if(nvPre!==cur.pre){nvPre=cur.pre;nvOpen=null;$('#v-nav').dataset.ready=''}go(navOf(g));nvGo(cur.i);syncHash()});
VIEWS.cmf=fmTab;GRP.cmf='cm';
HOOK.state.cmf=()=>({f:fmCur||'',fv:fmVw!=='list'?fmVw:'',fd:fmDet,fq:fmQ,sv:fmCx.sv,ya:fmCx.ya,yt:fmCx.yt,ho:fmCx.ho,ft:fmCx.ft,gz:fmCx.gz});
HOOK.load.cmf=(g,n,b)=>{if(g('f'))fmCur=g('f');fmSel={};fmVw=(g('fv')||'list').replace(/^ico$/,'list');fmDet=b('fd');fmQ=fmLow(g('fq'));for(const k of ['sv','ya','yt','ho','ft','gz'])fmCx[k]=g(k)};
function fmDraw([id,F]){const box=fmBox||$('#nvf'),data=!FM_TREE[id]&&!!F.tree,tree=FM_TREE[id]||F.tree||F.q.map(q=>({q:q[0]})),x=FM_CTX[id]?FM_CTX[id](F,fmSel):{};
  const Q=new Map(F.q.map(q=>[q[0],q])),act=Object.keys(fmSel).some(k=>fmSel[k]);fmQM=Q;
  if(data&&!fmOpen[id]){fmOpen[id]={};const s0=tree.find(n=>n.sec!=null);if(s0)fmOpen[id][s0.sec]=true}   // big forms: only the first section open
  const effc=e=>/gizli|pasif|çizilmiyor/.test(e)?'fm-hid':/biri/.test(e)?'fm-one':/zorunlu/.test(e)?'fm-req':'fm-on';
  const catI=it=>it.e==='zorunlu'?'req':/çizilmiyor/.test(it.e||'')?'none':it.rules.length?'cond':'opt';
  const qOf=k=>Q.get(k)||[k,'?','',0];
  // card head: KEYNO + which forms it belongs to; code-only fields (no form) say so
  const FL=fmL(F);
  const qhd=q=>Array.isArray(q[5])?(q[5].length?`${esc(FL.key)} ${esc(q[0])} · ${esc(FL.form)} ${q[5].join('/')}`:`${esc(FL.code)}${q[4]?' · '+esc(q[4]):''}`):`${esc(FL.key)} ${q[0]}`;
  const qsub=n=>n.lbl?`<span class="fm-sub">kodda: ${esc(n.lbl)}</span>`:'';
  const tt=at=>at?` title="${esc(at)}"`:'';
  // question detail = its answer options (MEDICAL_QUESTION_DETAIL: DEGER, ACIKLAMA); free-entry questions say so
  const fmOpts=(q,opts)=>opts?`<ol class="fm-ol">${opts.map(([v,t])=>`<li><b>${esc(v)}</b><span>${esc(t)}</span></li>`).join('')}</ol>`:
    `<div class="fm-ol fm-free">${q[2]==='kod alanı'?'kod alanı (DB form sorusu değil), seçenek listesi yok':`serbest giriş (${esc(q[2])}), seçenek yok`}</div>`;
  const qcount=ns=>{let a=0,v=0;const w=l=>l.forEach(n=>{if(n.q!=null){a++;if(fmPass(n))v++}w(n.c||[])});w(ns);return [v,a]};
  const li=(n,off)=>{let h,on=!off;
    if(n.sec!=null){const open=!!fmQ||!!(fmOpen[id]||{})[n.sec],[v,a]=qcount(n.c||[]);
      h=`<button type="button" class="nc fm-s" data-sec="${esc(n.sec)}" aria-expanded="${open}"><span class="nl">${open?'▾':'▸'} bölüm · ${v===a?a:v+' / '+a} ${F.labels?esc(FL.q)+' / '+esc(FL.code):'soru'}</span><span class="nt1">${esc(n.sec)}</span>${n.cond?`<span class="fm-cd" title="${esc(n.cond)}">${esc(n.cond)}</span>`:''}</button>`;
      const kids=open?(n.c||[]).filter(fmVis):[];
      return `<li class="fm-sl">${h}${kids.length?`<ul${box.closest('.fm-tab')&&kids.length>=4?' class="fm-grid"':''}>${kids.map(c=>li(c,off)).join('')}</ul>`:''}</li>`}
    if(n.if!=null){const t=act&&n.t?!!n.t(x):null;on=!off&&t!==false;
      h=`<div class="nc fm-c${t===null?'':t?' fm-act':' fm-dim'}${off?' fm-dim':''}"${tt(n.at)}><span class="nt1">◆ eğer ${esc(n.if)}</span></div>`}
    else if(n.note)h=`<div class="nc fm-n${off?' fm-dim':''}"><span class="nt1" style="font-weight:400">${esc(n.note)}</span></div>`;
    else if(n.eff)h=`<div class="nc fm-e${off?' fm-dim':''}"><span class="fm-b ${effc(n.eff)}">${esc(n.eff)}</span></div>`;
    else{const q=qOf(n.q),opts=F.options[String(n.q)];
      h=`<div class="nc fm-q${off?' fm-dim':''}"${tt(n.at)}><span class="nl">${qhd(q)}</span><span class="nt1">${esc(q[1])}</span>${qsub(n)}${n.e?`<span><span class="fm-b ${effc(n.e)}">${esc(n.e)}</span></span>`:''}`+
        (fmDet?fmOpts(q,opts):'')+'</div>'}
    const kids=(n.c||[]).filter(c=>fmVis(c)&&!(n.q!=null&&!fmF.rules&&fmRules(n).includes(c)));
    if(n.q!=null&&!fmPass(n))return kids.filter(c=>c.if==null||!fmRules(n).includes(c)).map(c=>li(c,off)).join('');   // filtered out: not drawn, its branches move up
    return `<li>${h}${kids.length?`<ul>${kids.map(c=>li(c,!on)).join('')}</ul>`:''}</li>`};
  const st=t=>act&&t?(t(x)?' fm-act':' fm-dim'):'';
  function fmGrpHtml(){return `<div class="fm-cols${data?' fm-data':''}">${fmGroups(tree).map(c=>{
    let its=c.items.filter(it=>it.note||fmF[catI(it)]&&fmHit(it));
    its=its.filter((it,i)=>!it.sec||its[i+1]&&!its[i+1].note);          // section label only when something follows it
    if(!its.some(it=>!it.note))return '';
    const cst=c.t?st(c.t):'',on=!(act&&c.t&&!c.t(x)),nq=its.filter(it=>!it.note).length;
    return `<div class="fm-col${cst}"><h4>${c.t?`<span class="fm-if">◆ eğer ${esc((Q.get(c.on)||[0,''])[1])} ${esc(c.title)}</span>`:esc(c.title)}${data?` <span class="sm-meta">(${nq})</span>`:''}</h4>`+
      (c.cond?`<div class="fm-cd" title="${esc(c.cond)}">${esc(c.cond)}</div>`:'')+
      its.map(it=>{if(it.note)return `<div class="fm-nt${it.sec?' fm-sn':''}">${esc(it.note)}</div>`;
        const q=qOf(it.q),opts=F.options[String(it.q)],pv=it.pre.every(p=>!act||!p.t||p.t(x));
        return `<div class="fm-it${on&&pv?'':' fm-dim'}" style="${on&&pv?'':'opacity:.45'}"${tt(it.at)}><div class="k">${qhd(q)}</div><div class="t">${esc(q[1])} ${it.e?`<span class="fm-b ${effc(it.e)}">${esc(it.e)}</span>`:''}</div>${qsub(it)}`+
          (fmF.rules?it.pre:[]).map(p=>`<div class="fm-rl${st(p.t)}"><span class="fm-if">◆ eğer ${esc(p.if)}</span> → görünür</div>`).join('')+
          (fmF.rules?it.rules:[]).map(r=>`<div class="fm-rl${st(r.t)}"><span class="fm-if">◆ eğer ${esc(r.if)}</span> → <span class="fm-b ${effc(r.eff)}">${esc(r.eff)}</span></div>`).join('')+
          (fmDet?fmOpts(q,opts):'')+'</div>'}).join('')+'</div>'}).join('')}</div>`}
  // list view: the screen's sections in order, each question one line (name, state in words, KEYNO small on the right);
  // its conditions on short indented lines under it; questions that open on another question's answer follow it, indented
  function fmListHtml(){const on=data&&fmCxOn(),lab0=e=>e==='zorunlu'?'zorunlu':/çizilmiyor/.test(e||'')?'ekranda çizilmiyor':e||'isteğe bağlı';
    const tot={show:0,hide:0,req:0};fmLI=[];
    const html=fmGroups(tree).map(c=>{
      const sp=on?fmSecPred(c.cond):null;
      let its=c.items.filter(it=>!it.note&&fmF[catI(it)]&&fmHit(it));if(!its.length)return '';
      if(on)its.forEach(it=>{it.ev=sp===false?{st:'gizli',show:false,rs:it.rules.map(()=>null),pre:[]}:fmEval(it);it.ev.show?(tot.show++,/zorunlu/.test(it.ev.st)&&tot.req++):tot.hide++});
      const nAll=its.length;if(on&&!fmCx.ghost)its=its.filter(it=>it.ev.show);
      if(!its.length)return on?`<section class="fl-sec fl-off"><header class="fl-hd"><h4>${esc(c.title)}</h4><span class="fl-cnt">bu hasta için ${sp===false?'bölüm açılmaz':'soru kalmıyor'} · ${nAll}</span></header></section>`:'';
      const lab=it=>lab0(on?it.ev.st:it.e);
      const ct=c.cond||(c.t?'eğer '+(Q.get(c.on)||[0,''])[1]+' '+c.title:'');
      return `<section class="fl-sec${c.t?st(c.t):''}"><header class="fl-hd"><h4>${esc(c.title)}</h4><span class="fl-cnt">${on?'<b>'+its.filter(it=>it.ev.show).length+'</b> / '+nAll+' soru kalıyor':'<b>'+its.length+'</b> soru'}</span></header>${ct?`<p class="fl-sc"><span class="fl-sc-k">Açılır</span>${esc(ct)}</p>`:''}<ol class="fl">`+
        its.map((it,k)=>{const q=qOf(it.q),opts=F.options[String(it.q)],d=it.pre.length,last=it.pre[d-1],pl=k&&its[k-1].pre[its[k-1].pre.length-1],same=last&&pl&&pl.if===last.if&&its[k-1].pre.length===d,pv=it.pre.every(p=>!act||!p.t||p.t(x));
          const meta=[qhd(q).replace(/<[^>]+>/g,''),opts?opts.length+' seçenek':''].filter(Boolean);
          const ok=k2=>on?(it.ev.rs[k2]===true?' fl-yes':it.ev.rs[k2]===false?' fl-no':''):st(it.rules[k2].t);
          const li0=fmLI.push({it,q,opts,sec:c,on,st:lab(it),FL:fmL(F)})-1;
          return `<li class="fl-r${pv&&(!on||it.ev.show)?'':' fm-dim'}" style="--d:${d}" data-li="${li0}" tabindex="0">`+
            (last&&!same&&fmF.rules?`<div class="fl-br"><span class="fl-w">↳ açılır</span>${esc(last.if)}</div>`:'')+
            `<div class="fl-h"><span class="fl-t">${esc(q[1])}</span><span class="fm-b ${effc(lab(it))}">${esc(lab(it))}</span>${it.rules.length?`<span class="fl-n" title="${it.rules.length} şart">şartlı · ${it.rules.length}</span>`:''}</div>`+
            `<div class="fl-k">${meta.map(esc).join('<i>·</i>')}${it.lbl?`<i>·</i>kodda: ${esc(it.lbl)}`:''}</div>`+
            (fmF.rules&&it.rules.length?`<ul class="fl-rl">${it.rules.map((r,k2)=>`<li class="${ok(k2).trim()}"><span class="fl-w">eğer</span><span class="fl-x">${esc(r.if)}</span><span class="fm-b ${effc(r.eff)}">${esc(r.eff)}</span></li>`).join('')}</ul>`:'')+
            (fmDet&&opts?`<div class="fl-op">${opts.map(([v,t])=>`<span class="fl-o"><b>${esc(v)}</b>${esc(t)}</span>`).join('')}</div>`:'')+'</li>'}).join('')+'</ol></section>'}).join('');
    const sum=on?`<div class="fl-sum">Bu hasta için <b>${tot.show}</b> soru kalıyor${tot.req?` (<b>${tot.req}</b> zorunlu)`:''}, <b>${tot.hide}</b> soru çıkmıyor. <span class="sm-meta">Hekim form ayarları açık, cevaba bağlı sorular görünür sayıldı.</span></div>`:'';
    return sum+html}
  // body = tree / grouped columns; redrawn alone on search and section toggles so typing is not interrupted
  function fmBody(){const b=$('#fmbody');if(!b)return;
    b.innerHTML=fmVw==='grp'?fmGrpHtml():fmVw==='list'?fmListHtml():`<div class="fm-tree"><ul class="nt"><li${data?' class="fm-sl"':''}><div class="nc fm-root"><span class="nl">form açılır</span><span class="nt1">${esc(F.root||'Her zaman çıkan 3 soru')}</span></div><ul>${tree.filter(fmVis).map(n=>li(n,false)).join('')}</ul></li></ul></div>`;
    if(fmQ&&!b.querySelector('.fm-q,.fm-it'))b.insertAdjacentHTML('beforeend','<div class="sm-meta" style="margin:6px 0">Aramaya uyan soru yok.</div>');
    fmLines(b);requestAnimationFrame(()=>fmLines(b));
    b.onclick=e=>{const r=e.target.closest('.fl-r[data-li]');if(r)fmPop(fmLI[+r.dataset.li])};
    b.onkeydown=e=>{const r=e.key==='Enter'&&e.target.closest('.fl-r[data-li]');if(r)fmPop(fmLI[+r.dataset.li])};
    b.querySelectorAll('[data-sec]').forEach(s=>s.onclick=()=>{if(fmQ)return;const o=fmOpen[id]||(fmOpen[id]={});o[s.dataset.sec]=!o[s.dataset.sec];fmBody()})}
  const sel=k=>{const q=Q.get(+k);return `<label>${esc(q[1])} <span class="sm-meta">(${k})</span><select data-k="${k}"><option value="">Hepsi</option>${F.options[k].map(([v,t])=>`<option value="${esc(v)}"${fmSel[k]===v?' selected':''}>${esc(t)}</option>`).join('')}</select></label>`};
  const nf=F.q.filter(q=>Array.isArray(q[5])&&!q[5].length).length;
  const tab=!!box.closest('.fm-tab');
  const head=`<h3 style="margin:0 0 4px">${F.title?`${esc(F.title)} <span class="sm-meta">(${esc(FL.form)} ${(F.forms||[]).join(', ')}) · ${F.q.length-nf} ${esc(FL.q)}${nf?` + ${nf} ${esc(FL.code)}`:''}</span>`:`FORM_ID ${esc(id)} · ${esc(F.menu)} <span class="sm-meta">(${esc(F.name)}) · ${F.q.length} soru</span>`}</h3>
    <div class="sm-meta">${F.title?'Açılma şartı':'Popup şartı'}: ${esc(F.popup_cond)}</div>`;
  const flt=`<div class="fm-flt"><span class="sm-meta">Göster:</span>${(()=>{const all=[];const walk=ns=>ns.forEach(n=>{if(n.q!=null)all.push(n);walk(n.c||[])});walk(tree);
      const cnt=k=>all.filter(n=>fmCat(n)===k).length;
      return [['req','Her zaman zorunlu','fm-req'],['cond','Şarta bağlı','fm-one'],['opt','İsteğe bağlı','fm-on'],['none','Ekranda çizilmeyen','fm-hid']].filter(([k])=>k!=='none'||cnt(k)).map(([k,t,c])=>
        `<label class="fm-chip ${fmF[k]?'on':''}"><input type="checkbox" data-f="${k}"${fmF[k]?' checked':''}><span class="fm-b ${c}">${t}</span> ${cnt(k)}</label>`).join('')+
        `<label class="fm-chip ${fmF.rules?'on':''}"><input type="checkbox" data-f="rules"${fmF.rules?' checked':''}><span class="fm-if">◆ Şart satırları</span></label>`})()}</div>`;
  // the tab keeps the title short: the opening condition and what the badges mean are in the title's ⓘ card
  const headT=tab?head.replace(/\s*<div class="sm-meta">[\s\S]*$/,'').replace('</h3>',infoI('fmhead',`<div class="tpt"><b>${esc(F.title||F.menu||id)}</b></div><div class="tph">${F.title?'Açılma şartı':'Popup şartı'}</div>${esc(F.popup_cond)}<div class="tph">Rozetler</div>${[['zorunlu','Boş bırakılamaz.'],['isteğe bağlı','Doldurulması zorunlu değildir.'],['şartlı','Durumu şarta göre değişir; sayı şart adedidir.'],['gizli','Şart tutunca ekranda gösterilmez.'],['görünür','Şart tutunca ekranda gösterilir.']].map(([b,t])=>`<div class="fm-lgr"><span><span class="fm-b ${effc(b)}">${b}</span></span><span>${t}</span></div>`).join('')}`)+'</h3>'):'';
  box.innerHTML=`${tab?'':head}<div class="fm-bar${tab?' bar':''}">${tab?fmPick():''}${FM_CTX[id]?['56875','56876','56882'].map(sel).join(''):''}
      <span class="fm-vw" role="group" aria-label="Görünüm"><button data-vw="tree" class="${fmVw==='tree'?'on':''}">Akış ağacı</button><button data-vw="grp" class="${fmVw==='grp'?'on':''}">Gruplu</button><button data-vw="list" class="${fmVw==='list'?'on':''}">Liste</button></span>
      <label class="fm-sw"><input type="checkbox" id="fmdet"${fmDet?' checked':''}><span class="tr"></span>Soru detayı (seçenekler)</label>
      ${data?`<input type="text" id="fmq" class="fm-q-in" placeholder="${esc(FL.search)}" aria-label="Formda ara" value="${esc(fmQ)}">`:''}${tab&&data?fmCxHtml():''}${tab?flt+clrBtn('fmclr'):''}</div>
    ${tab?`<div class="fm-head">${headT}</div>`:flt}
    <div id="fmbody"></div>
    <div class="legend" style="margin-top:8px"><span><i class="sw" style="background:var(--rw)"></i>${esc(FL.q)}${F.labels?' / '+esc(FL.code):''}</span><span><i class="sw" style="background:var(--hl)"></i>◆ eğer: şart</span>${data?'<span><i class="sw" style="background:var(--r)"></i>bölüm</span>':''}${FM_CTX[id]?'':''}</div>
    <details class="fm-info"><summary>Form bilgisi (yükleme, kurallar, kayıt${F.notes&&F.notes.length?', '+F.notes.length+' dikkat noktası':''})</summary>
      <dl>${F.opened_by?`<dt>Açılış</dt><dd>${esc(F.opened_by)}</dd>`:''}<dt>Form şartı</dt><dd>${esc(F.form_cond)}</dd><dt>Sorular</dt><dd>${esc(F.load)}</dd><dt>Kurallar</dt><dd><code>${esc(F.rules_at)}</code></dd><dt>Kayıt</dt><dd>${esc(F.save)}</dd>${F.counts?`<dt>Sayılar</dt><dd>${esc(F.counts)}</dd>`:''}${F.generic?`<dt>Genel işleyiş</dt><dd>${esc(F.generic)}</dd>`:''}<dt>Kaynak</dt><dd>${esc(F.source)}</dd></dl>
      ${F.notes&&F.notes.length?`<b>Kodda dikkat çeken noktalar</b><ul>${F.notes.map(n=>`<li>${esc(n)}</li>`).join('')}</ul>`:''}</details>`;
  fmBody();
  box.querySelectorAll('select[data-k]').forEach(s=>s.onchange=()=>{fmSel[s.dataset.k]=s.value;fmDraw([id,F])});
  box.querySelectorAll('[data-f]').forEach(c=>c.onchange=()=>{fmF[c.dataset.f]=c.checked;try{localStorage.setItem('cm-fm-f',JSON.stringify(fmF))}catch(_){}fmDraw([id,F])});
  box.querySelectorAll('[data-vw]').forEach(b=>b.onclick=()=>{fmVw=b.dataset.vw;try{localStorage.setItem('cm-fm-vw',fmVw)}catch(_){}fmDraw([id,F])});
  const qi=$('#fmq');if(qi)qi.oninput=()=>{fmQ=fmLow(qi.value.trim());fmBody();syncHash()};
  box.querySelectorAll('[data-cx]').forEach(e=>e.onchange=()=>{const k=e.dataset.cx;fmCx[k]=e.type==='checkbox'?e.checked:e.value;if(k!=='ghost'&&fmCxOn()&&fmVw!=='list'){fmVw='list'}fmDraw([id,F]);syncHash()});
  const cxc=box.querySelector('#fmclr');if(cxc)cxc.onclick=()=>{Object.assign(fmCx,{sv:'',ya:'',yt:'',ho:'',ft:'',gz:'',ghost:false});Object.assign(fmF,{req:true,cond:true,opt:true,none:true,rules:true});try{localStorage.setItem('cm-fm-f',JSON.stringify(fmF))}catch(_){}fmSel={};fmQ='';fmDraw([id,F]);syncHash()};
  if(tab){barFmt();const pk=$('#fmpick');if(pk)pk.onchange=e=>{fmCur=e.target.value;fmSel={};fmQ='';render()}}
  $('#fmdet').onchange=e=>{fmDet=e.target.checked;try{localStorage.setItem('cm-fm-det',fmDet?'1':'0')}catch(_){}fmDraw([id,F])}}
document.addEventListener('click',e=>{const t=e.target.closest('[data-fm]');if(t){if(fmGo(t.dataset.fm))return;const b=$('#nvf');if(b&&!b.hidden)b.scrollIntoView({behavior:'smooth',block:'start'})}});

// ---------- form panel by id (the #form= link and the search)
function openForm(id){
  if(fmGo(id))return fmBox;      // CM screens: the questions tab
  const pre=nvPre,has=()=>{const M=nvTree();return M&&M.some(x=>{const f=fmOf(x);return f&&f[0]===id&&x.r<0})};
  if(!has())for(const k of Object.keys(NV.presets)){nvPre=k;if(has())break}      // the preset whose map shows that form's screen
  if(!has())nvPre=pre;
  if(nvPre!==pre||nvGrpOf(nvPre)!==nvGrp){nvOpen=null;$('#v-nav').dataset.ready=''}
  nvGrp=nvGrpOf(nvPre);
  go(navOf(nvGrp));
  const N=nvTree(),n=N&&N.find(x=>{const f=fmOf(x);return f&&f[0]===id&&x.r<0});
  if(n){nvReveal(N,n.i);nvSel=n.i;nvDraw(n.i,true)}
  return n}
