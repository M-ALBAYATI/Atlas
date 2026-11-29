// ---------- Claude'a sor (16.11.2026): a header button opens a chat box in the middle of the page (like Ctrl K). Two layers:
// 1. at once, in the page: the question's names (table, column, procedure, screen, item key) and words are looked up in the Ctrl K index
//    (ckIndex: every project's entries; their data files are loaded first). The question's intent (column meaning, who calls a procedure,
//    who writes a table, a screen) and project (CM, MM, E-Nabız, CM Admin, Jira) weigh the entries; at most 5 go into the chat, the best
//    first with its short answer; Aç opens its tab (the entry's own Ctrl K action) and the chat stays, small at the lower right.
// 2. and the server's Claude answers every question (POST <atlas-api>sor, the person's Jira login): first from the map, a short run; when the map
//    is not enough it goes on in the code by itself (the repos and UAT's data dictionary, read only). Today's earlier questions go with it.
//    A page built without the API has no second layer. The chat is one per person and day (user's decision, 16.11.2026).
const SOR_API=((document.querySelector('meta[name="atlas-api"]')||{}).content||'').replace(/^\/\*API\*\/$/,'');
let sorRes=[],sorMs=0,sorMsgs=null,sorWait=null,sorCtl=null,sorTick=0;
// pictures (17.11.2026): pasted (Ctrl V) or picked, PNG / JPG, at most 3 of 2 MB; a big one is made smaller here (long side 1568 px, Claude's
// own size). They go with the question only: never in localStorage (a question keeps their count, g); sorImgW: a message -> its pictures
// in this page's memory (Yeniden dene, Kodda ve veritabanında ara send them again)
let sorImg=[];const sorImgW=new WeakMap(),SOR_IMG_N=3,SOR_IMG_B=2*1024*1024,SOR_IMG_PX=1568;
const SOR_STOP=new Set(('ne nedir neyi neye neden nasil nasıl niye demek demektir anlam anlami anlamı anlamını anlamini mi mı mu mü bu şu su o ki ve veya ile için icin olan '+
  'hangi hangisi kim kimler kimdir nerede nereden nereye nerde var yok bir de da gibi tablo tablosu tablosundaki tablodaki tablonun tabloda tabloya tabloyu kolon kolonu '+
  'kolonun kolonunun kolonlari kolonları alan alanı alani alanın alanının sütun sütunu sutun prosedür prosedürü prosedürünü prosedürün prosedur proseduru paket paketi '+
  'ekran ekranı ekranin ekranın ekranda ekrana ekranları sayfa sayfası sayfasi çağırıyor çağıran çağrılıyor çağırır çağırıyorlar kullanıyor kullanan yazıyor yazan '+
  'okuyor okuyan göster aç bul madde maddesi maddeyi maddenin proje projesi projede cm mm e-nabız e-nabiz enabız enabiz admin cmadmin içinde içindeki olarak acaba '+
  'lütfen bana söyle açıkla anlat buton butonu menü menüsü neler nelerdir hakkında değeri değerleri tip tipi türü nereye nerden yeri hani nedır var mı oluyor olunca olur olan oldu').split(' ').map(w=>lc(w)));
// intent: [question pattern, entry type pattern, weight]
const SOR_NIY={kol:[/kolon|sütun|sutun|\balan(i|in|inin)?\b|anlam|ne demek/,/kolonu$/i,60],cag:[/çağir|çağril|kim kullan|hangi ekran|nereden çağ|kimler kullan/,/^Prosedür$|aksiyon/i,60],
  tab:[/kim yaz|yazan|okuyan|kim oku|hangi tablo/,/^Tablo$|tablosu$/i,45],ekr:[/ekran|sayfa|buton|menü|pencere|sekme/,/ekran|arayüz|^Form$|bileşen/i,30],
  log:[/\blog/,/logu$/i,40],sw:[/switch/,/switch/i,40],sur:[/süreç|surec/,/süreci$/i,40]};
// project of a Ctrl K entry (its type) and of the question (a name in it)
const sorPj=t=>/^MM\b/.test(t)?'mm':/^E-Nabız|^Veri paketi/.test(t)?'en':/^CM.?Admin|^KLINIK_ADM/i.test(t)?'ad':/^Jira/.test(t)?'jr':'cm';
const sorPjQ=q=>/\bmm\b|material/.test(q)?'mm':/e-?nabiz|e-?nabız/.test(q)?'en':/cm ?admin|\badmin\b/.test(q)?'ad':/\bjira\b/.test(q)?'jr':/\bcm\b/.test(q)?'cm':'';
// the question's parts: ids (names written as in code: _ . $ #, CAPITALS, CamelCase, item keys), words (stems of the rest), pairs (TABLE.COLUMN)
function sorParse(q){const raw=q.replace(/[?!,;:()"“”]+/g,' ').split(/\s+/).map(w=>w.split(/['’]/)[0].replace(/^[.\-]+|[.\-]+$/g,'')).filter(Boolean);
  const ids=[],words=[];
  for(const w of raw){const l=lc(w);if(SOR_STOP.has(l))continue;
    if(/[_.$#]/.test(w)||/^[A-Z0-9]{3,}$/.test(w)||/[a-z][A-Z]/.test(w)||/^[a-z][a-z0-9]{1,15}-\d+$/i.test(w))ids.push(l);
    else if(l.length>=3&&!/^\d+$/.test(l))words.push(l.length>6?l.slice(0,6):l)}
  const ql=lc(q),niy=Object.keys(SOR_NIY).filter(k=>SOR_NIY[k][0].test(ql)),pairs=[];
  if(niy.includes('kol')||ids.length>1)for(const a of ids)for(const b of ids.concat(words))if(a!==b&&!/\./.test(b))pairs.push(a.split('.').pop()+'.'+b);
  const key=ids.find(w=>/^[a-z][a-z0-9]{1,15}-\d+$/.test(w));
  return {ids,words,pairs,niy,key,pj:sorPjQ(ql),jira:/madde|jira/.test(ql),dav:SOR_DAV.test(ql)}}
// the same thing said two ways (stems) and, for a screen question, the entry kinds that lead to a screen first
const SOR_ES={hekim:['hekim','doktor'],doktor:['doktor','hekim'],hemşir:['hemşir','nurse'],reçete:['reçete','recete'],recete:['recete','reçete']};
const SOR_EKR={'Arayüz haritası':6,'Ekran':4};
// the screens' names both ways, from the index (an Ekran entry: its Turkish name and its view folder, "Ajanda" <-> "Agenda"), stems of 6
let SOR_SYN=null,SOR_SYNX=null,SOR_SCRW=new Set();      // SOR_SCRW: a screen's own two names (Ajanda, Agenda): the strongest screen words
function sorSyn(){const X=ckIndex();if(SOR_SYN&&SOR_SYNX===X)return SOR_SYN;const S={},add=(a,b)=>{if(a.length<3||b.length<3||a===b)return;(S[a]=S[a]||new Set([a])).add(b)};
  for(const x of X){if(x.t!=='Ekran'||!/^[A-Za-z]+\/Index\.cshtml$/.test(String(x.s).split(' ')[0]))continue;const tr=lc(x.l).split(/\s+/)[0].slice(0,6),en=lc(String(x.s).split('/')[0]).slice(0,6);if(/^[a-zçğıöşü]+$/.test(tr)&&/^[a-z]+$/.test(en)&&tr!==en){add(tr,en);add(en,tr);SOR_SCRW.add(tr).add(en)}}
  for(const [k,v] of Object.entries(SOR_ES))for(const w of v)add(k,w);
  SOR_SYNX=X;return SOR_SYN=Object.fromEntries(Object.entries(S).map(([k,v])=>[k,[...v]]))}
// a behaviour question (what colour, when, why not, how): the page only lists entries, Claude answers
const SOR_DAV=/ne renk|\brenk|ne zaman|neden|niçin|niye|nasıl|görünm|çıkmıyor|çıkar mı|ne olur|oluyor|olunca|çalışır|çalışmıyor|ne yapar|işe yarar/;
// every Ctrl K entry scored against the question; at most 5, the best first
function sorFind(q){const P=sorParse(q);if(!P.ids.length&&!P.words.length)return [];const out=[],need=P.ids.length+P.words.length,SY=sorSyn();
  // the screens the question names: a word that starts a screen's name (or its other name)
  // a screen's own name ("agenda", "ajanda") wins over a word that only starts some screen's name ("randevu")
  let scr=P.words.filter(w=>SOR_SCRW.has(w));
  if(!scr.length)scr=P.words.filter(w=>(SY[w]||[w]).some(v=>ckIndex().some(x=>(x.t==='Ekran'||x.t==='Arayüz haritası')&&lc(x.l).startsWith(v))));
  for(const x of ckIndex()){const L=lc(x.l);let sc=0,hit=0;
    for(const c of P.pairs)if(L===c||L.endsWith('.'+c)){sc+=220;hit++;break}
    for(const id of P.ids){if(L===id){sc+=120;hit++}else if(L.endsWith('.'+id)||L.startsWith(id+'.')||L.startsWith(id+' ')){sc+=75;hit++}else if(x.k.includes(id)){sc+=35;hit++}}
    for(const w of P.words)for(const v of SY[w]||[w]){const i=L.indexOf(v),j=i<0?x.k.indexOf(v):i;if(j<0)continue;     // in the name more than in its line
      sc+=i<0?6:i===0||/[\s._\/·-]/.test(L[i-1])?18:10;hit++;break}
    if(!hit)continue;
    // the named screen's entries first (a table or column: only by its name); another screen's entry falls far back
    const own=!scr.length||scr.some(w=>(SY[w]||[w]).some(v=>(/ekran|arayüz|^Form$|bileşen|aksiyon/i.test(x.t)?x.k:L).includes(v)));
    if(hit>=need)sc+=25;
    for(const k of P.niy)if(SOR_NIY[k][1].test(x.t))sc+=SOR_NIY[k][2]+(k==='ekr'?SOR_EKR[x.t]||0:0);
    if(x.t==='Jira maddesi')sc+=P.key&&L===P.key?200:P.jira?0:-30;      // an item only when the question names one
    if(P.pj){const e=sorPj(x.t);sc+=e===P.pj?30:-20}
    if(scr.length)sc=own?sc+80:sc/4;
    out.push([sc-L.length/40,x])}
  out.sort((a,b)=>b[0]-a[0]);const seen=new Set(),top=[];
  for(const [s,x] of out){const k=x.t+'|'+x.l;if(seen.has(k))continue;seen.add(k);top.push({...x,sc:s});if(top.length===5)break}
  return top}
// the column's type from the project's column data (CM, MM, CM Admin keep it; E-Nabız's line already has it)
function sorColType(x){const m=/^(.+)\.([^.]+)$/.exec(x.l);if(!m)return '';const pj=sorPj(x.t),C=pj==='mm'?(typeof MMCOL!=='undefined'&&MMCOL):pj==='ad'?(typeof ADCOL!=='undefined'&&ADCOL):pj==='cm'?(typeof CMCOL!=='undefined'&&CMCOL):null;
  if(!C||!C.T)return '';const t=C.T.find(r=>r[0]===m[1]||r[0].endsWith('.'+m[1]));const c=t&&t[2].find(r=>r[0]===m[2]);return c?c[1]:''}
// a short answer for an entry: what it is, and what opens
function sorKisa(x){if(/kolonu$/i.test(x.t)){const ty=sorColType(x);return (ty?ty+' · ':'')+x.s}
  if(x.t==='Prosedür')return 'Bu prosedürü çağıran ekran aksiyonları listelenir.';
  if(x.t==='Tablo')return 'Bu tabloya yazan ve okuyan prosedürler ile ekranlar gösterilir.';
  if(x.t==='Jira maddesi')return x.s;
  return x.s||x.t}
const SOR_PJN={cm:'CM',mm:'MM',en:'E-Nabız',ad:'CM Admin',jr:'Jira'};
// ---------- the chat: one per person and day (Turkey's day), kept in this browser (localStorage atlas-sor-<day>-<Jira e-mail>; other days'
// keys are removed). Messages: q (the question), p (the page's answer: up to 5 entries), c (Claude's
// answer: map or code, its link and sources), e (an error). A question's turn (Enter): the page's entries at once (nothing opens by itself),
// then Claude answers from the map, and when the map is not enough it goes on in the code by itself.
const sorDay=()=>new Date(Date.now()+3*3600e3).toISOString().slice(0,10);
const sorWho=()=>{const L=typeof jeLogin==='function'&&jeLogin();return L?L.u:''};
const sorKey=()=>'atlas-sor-'+sorDay()+'-'+sorWho();
function sorLoad(){const k=sorKey();if(sorMsgs&&sorMsgs.k===k)return;let a=[];
  try{for(let i=localStorage.length-1;i>=0;i--){const n=localStorage.key(i);if(n&&n.startsWith('atlas-sor-')&&!n.startsWith('atlas-sor-'+sorDay()))localStorage.removeItem(n)}
    a=JSON.parse(localStorage.getItem(k)||'[]')}catch(e){a=[]}
  sorMsgs=Array.isArray(a)?a:[];sorMsgs.k=k}
function sorSave(){if(!sorMsgs)return;try{localStorage.setItem(sorMsgs.k,JSON.stringify(sorMsgs.filter(m=>m.r!=='w').slice(-80)))}catch(e){}}
function sorPush(m){sorLoad();sorMsgs.push(m);sorSave();sorPaint()}
// an entry kept in a message ({t, l, s}) back to the index entry that opens it
const sorEntry=e=>e&&(e.v?{t:'Jira',l:e.l,f:()=>go(e.v)}:ckIndex().find(x=>x.t===e.t&&x.l===e.l)||null);   // v: a Jira tab (Claude's "sekme")
const sorBtn=(e,i,j)=>`<button type="button" class="lnk sor-ac" onclick="sorOpenAt(${i},${j})">Aç</button>`;
function sorMsgHtml(m,i){
  if(m.r==='q'){const im=sorImgW.get(m);return `<div class="sor-m sor-mq"><div class="sor-mt">${esc(m.q)}</div>${im?`<div class="sor-mg">${im.map(x=>`<img src="${x.d}" alt="">`).join('')}</div>`:m.g?`<div class="sor-mgn">${m.g} görüntü</div>`:''}</div>`}
  const ent=(e,j)=>`<div class="sor-me"><span class="ck-t">${esc(e.t)}<span class="sor-pj">${SOR_PJN[sorPj(e.t)]}</span></span><span><div class="ck-l">${esc(e.l)}</div>${e.s?`<div class="ck-s">${esc(e.s)}</div>`:''}</span>${sorBtn(e,i,j)}</div>`;
  if(m.r==='p'&&!m.sure)return m.e.length?`<div class="sor-m sor-mp sor-mk"><details class="sor-od"><summary>Haritada adaylar (${m.e.length})</summary>${m.e.map(ent).join('')}</details><div class="sor-src">Sayfa araması · ${m.ms} ms</div></div>`
    :`<div class="sor-m sor-mp sor-mk"><span class="sor-nt">Haritada aday yok.</span><div class="sor-src">Sayfa araması · ${m.ms} ms</div></div>`;
  if(m.r==='p'){const [a,...o]=m.e;return `<div class="sor-m sor-mp"><div class="sor-mh">Haritada bulundu</div>
      <div class="sor-me"><span class="ck-t">${esc(a.t)}<span class="sor-pj">${SOR_PJN[sorPj(a.t)]}</span></span><span><div class="ck-l">${esc(a.l)}</div><div class="sor-ans">${esc(a.k||a.s||'')}</div></span>${sorBtn(a,i,0)}</div>`+
      (o.length?`<details class="sor-od"><summary>Diğer adaylar (${o.length})</summary>${o.map((e,j)=>`<div class="sor-me"><span class="ck-t">${esc(e.t)}<span class="sor-pj">${SOR_PJN[sorPj(e.t)]}</span></span><span><div class="ck-l">${esc(e.l)}</div>${e.s?`<div class="ck-s">${esc(e.s)}</div>`:''}</span>${sorBtn(e,i,j+1)}</div>`).join('')}</details>`:'')+
      `<div class="sor-src">Sayfa araması · ${m.ms} ms</div></div>`}
  if(m.r==='c'){const k=m.kaynaklar||[];return `<div class="sor-m sor-mc"><div class="sor-mh">Claude</div><div class="sor-ct">${esc(m.yanit)}</div>`+
    (k.length?`<div class="sor-ks">Kaynak: ${k.map(esc).join(' · ')}</div>`:'')+
    `<div class="sor-ab">${m.git?`<button type="button" class="lnk sor-ca" onclick="sorOpenAt(${i},-1)">${esc(m.git.t)}: ${esc(m.git.l)} aç</button>`:''}${m.derin||m.kod||m.hk===false||m.git&&m.git.v?'':`<button type="button" class="lnk" onclick="sorDeepAt(${i})">Kodda ve veritabanında ara</button>`}</div>`+
    `<div class="sor-src">Claude: ${m.jira?'Jira verisi':m.hk===false?'kod':m.kod||m.derin?'harita + kod':'harita'}${m.sn!=null?', '+Math.round(m.sn)+' sn':''}</div></div>`}
  if(m.r==='w')return `<div class="sor-m sor-mw" role="status"><span class="sor-dot" aria-hidden="true"></span>${m.derin?'Kodda ve veritabanında aranıyor.':'Yanıt bekleniyor.'} <b class="sor-sn">${Math.round((Date.now()-m.t0)/1000)} sn</b><button type="button" class="lnk" onclick="sorStop()">Durdur</button></div>`;
  if(m.r==='e')return `<div class="sor-m sor-me2"><span class="sor-nt err">${esc(m.hata)}</span>${m.q?`<button type="button" class="lnk" onclick="sorRetry(${i})">Yeniden dene</button>`:''}</div>`;
  return ''}
// a project file's own chat entries: SOR_CHIPS {l, re, f}: l a chip first among the examples (none now), re a typed question that runs f
// (jira_rapor.js, jira_yonetim.js: "kapsam raporu" / "yönetim raporu" open the Rapor window)
const SOR_CHIPS=[];
// example questions while the chat is empty (user's decision, 16.11.2026): each name is in the map or the Jira data (checked 16.11.2026)
const SOR_EX=["MM'de T_STOK_ISLEM.ISLEM_TIP_ID ne demek?",'Bu kapsamda en çok kim madde yapmış?','Kapsam publish ayın kaçında?',
  'Ajandada tamamlanan randevu ne renk olur?','GETIR_DIABET_RAPOR_BILGILERI prosedürünü hangi ekranlar çağırıyor?','DEMO-5143 hangi ekranları etkiliyor?'];
function sorPaint(){const m=$('#sor');if(!m)return;sorLoad();const L=m.querySelector('.sor-l'),all=sorMsgs.concat(sorWait?[sorWait]:[]);
  L.innerHTML=all.length?all.map(sorMsgHtml).join(''):`<div class="ck-empty">Tablo, kolon, prosedür, ekran, Jira maddesi ya da kapsamla ilgili sorular yanıtlanır.${SOR_API?'':' Claude\'a sor yalnız sunucudaki sayfada çalışır.'}</div>`;
  m.querySelector('.sor-ex').hidden=!!all.length;m.querySelector('.sor-cl').disabled=!sorMsgs.length||!!sorWait;
  L.scrollTop=L.scrollHeight;m.querySelector('.sor-day').textContent=sorDay().split('-').reverse().join('.')}
function sorExample(i){const m=$('#sor'),q=SOR_EX[i];if(!m||!q)return;m.querySelector('#sor-q').value=q;sorSendQ()}
// Temizle: today's chat in this browser is removed after a short confirmation (the server's log stays)
function sorClearAsk(on=true){const m=$('#sor');if(!m)return;const b=m.querySelector('.sor-ok');b.hidden=!on;if(on)b.querySelector('button').focus();else m.querySelector('#sor-q').focus()}
function sorClear(){if(sorWait)return toast('Önceki soru yanıtlanıyor.');try{localStorage.removeItem(sorKey())}catch(e){}sorMsgs=null;sorClearAsk(false);sorPaint()}
// while typing: the page's best entries under the box (Aç opens one; Enter asks)
function sorLive(){const m=$('#sor');if(!m)return;const q=m.querySelector('#sor-q').value.trim(),r=m.querySelector('.sor-r');
  const t0=performance.now();sorRes=q?sorFind(q):[];sorMs=Math.round(performance.now()-t0);
  r.innerHTML=sorRes.length?sorRes.map((x,i)=>`<div class="ck-it sor-it" onclick="sorPickLive(${i})"><span class="ck-t">${esc(x.t)}<span class="sor-pj">${SOR_PJN[sorPj(x.t)]}</span></span><span><div class="ck-l">${esc(x.l)}</div>${x.s?`<div class="ck-s">${esc(x.s)}</div>`:''}</span></div>`).join(''):'';
  r.hidden=!sorRes.length}
// the box: big in the middle (backdrop: a click outside makes it small), small at the lower right while a tab is used; ✕ hides it (the chat stays)
function sorBuild(){let m=$('#sor');if(m)return m;m=document.createElement('div');m.id='sor';m.hidden=true;
  m.innerHTML=`<div class="ck-box sor-box" role="dialog" aria-label="Claude'a sor"><div class="sor-hd"><span class="sor-ic" aria-hidden="true">✦</span><b class="sor-tt">Claude'a sor</b><span class="sor-day"></span><span class="sor-nb">Yalnız bugünün sohbeti tutulur</span>
    <button type="button" class="lnk sor-cl" onclick="sorClearAsk()">Temizle</button><button type="button" class="bd-x sor-mn" aria-label="Küçült" title="Küçült">▁</button><button type="button" class="bd-x sor-x" aria-label="Kapat" title="Kapat">✕</button></div>
    <div class="sor-l" aria-live="polite"></div><div class="sor-r" hidden></div>
    <div class="sor-ex" hidden>${SOR_CHIPS.map((c,i)=>!c.l?'':`<button type="button" class="chip sor-xc" onclick="SOR_CHIPS[${i}].f()">${esc(c.l)}</button>`).join('')}${SOR_EX.map((q,i)=>`<button type="button" class="chip" onclick="sorExample(${i})">${esc(q)}</button>`).join('')}</div>
    <div class="sor-ok" role="alertdialog" hidden><span>Bugünkü sohbet silinsin mi? Sunucudaki kayıt kalır.</span><button type="button" class="lnk" onclick="sorClear()">Sil</button><button type="button" class="lnk" onclick="sorClearAsk(false)">Vazgeç</button></div>
    <div class="sor-im" hidden></div>
    <div class="sor-in"><input id="sor-q" type="text" autocomplete="off" maxlength="400" placeholder="Soru (Enter ile gönderilir)">${SOR_API?'<input id="sor-f" type="file" accept="image/png,image/jpeg" multiple hidden><button type="button" class="lnk sor-gb" onclick="$(\'#sor-f\').click()">Görüntü ekle</button>':''}<button type="button" class="lnk sor-cb" onclick="sorSendQ()">Sor</button></div></div>`;
  document.body.appendChild(m);
  m.onclick=e=>{if(e.target===m)sorSmall(true)};m.querySelector('.sor-x').onclick=sorClose;
  m.querySelector('.sor-mn').onclick=()=>sorSmall(!m.classList.contains('kucuk'));
  m.querySelector('.sor-hd').addEventListener('click',e=>{if(m.classList.contains('kucuk')&&!e.target.closest('button'))sorSmall(false)});
  const i=m.querySelector('#sor-q');i.oninput=()=>{clearTimeout(sorBuild.t);sorBuild.t=setTimeout(sorLive,120)};
  i.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();clearTimeout(sorBuild.t);sorSendQ()}else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();sorClose()}};
  const f=m.querySelector('#sor-f');if(f)f.onchange=()=>{sorImgAdd([...f.files]);f.value=''};
  // Ctrl V: a picture on the clipboard (not text: a copied table cell carries a picture too)
  if(SOR_API)m.addEventListener('paste',e=>{const d=e.clipboardData;if(!d||d.getData('text/plain'))return;
    const F=[...d.items].filter(x=>x.kind==='file'&&/^image\//.test(x.type)).map(x=>x.getAsFile()).filter(Boolean);if(F.length){e.preventDefault();sorImgAdd(F)}});
  return m}
// the pictures waiting for the question: small previews above the input, ✕ removes one
function sorImgPaint(){const m=$('#sor');if(!m)return;const b=m.querySelector('.sor-im');b.hidden=!sorImg.length;
  b.innerHTML=sorImg.map((x,i)=>`<span class="sor-ti"><img src="${x.d}" alt="${esc(x.n)}"><button type="button" class="sor-tx" aria-label="Görüntüyü kaldır" onclick="sorImgDel(${i})">✕</button></span>`).join('')}
function sorImgDel(i){sorImg.splice(i,1);sorImgPaint();$('#sor-q')?.focus()}
async function sorImgAdd(F){for(const f of F){if(sorImg.length>=SOR_IMG_N){toast('En çok '+SOR_IMG_N+' görüntü eklenir.');break}
    if(!/^image\/(png|jpeg)$/.test(f.type)){toast('Yalnız PNG ya da JPG eklenir.');continue}
    try{sorImg.push({d:await sorImgFit(f),n:f.name||'Görüntü'})}catch(e){toast(e.message||'Görüntü okunamadı.')}}
  sorImgPaint();$('#sor-q')?.focus()}
// a picture as a data URL (the page's CSP allows data:, file: and the page's own address, not blob:): as it is when small enough, else drawn smaller (PNG stays PNG while it fits, else JPG)
function sorImgFit(f){return new Promise((ok,no)=>{const bad=()=>no(new Error('Görüntü okunamadı.')),r=new FileReader();r.onerror=bad;
  r.onload=()=>{const u=r.result,g=new Image();g.onerror=bad;
    g.onload=()=>{const k=Math.min(1,SOR_IMG_PX/Math.max(g.naturalWidth,g.naturalHeight));if(k===1&&f.size<=SOR_IMG_B)return ok(u);
      const c=document.createElement('canvas');c.width=Math.round(g.naturalWidth*k);c.height=Math.round(g.naturalHeight*k);c.getContext('2d').drawImage(g,0,0,c.width,c.height);
      const n=d=>(d.length-d.indexOf(',')-1)*3/4;let d=f.type==='image/png'?c.toDataURL('image/png'):'';
      for(const q of [.85,.7,.5])if(!d||n(d)>SOR_IMG_B)d=c.toDataURL('image/jpeg',q);
      n(d)>SOR_IMG_B?no(new Error("Görüntü 2 MB'tan büyük.")):ok(d)};g.src=u};r.readAsDataURL(f)})}
function sorSmall(on){const m=$('#sor');if(!m)return;m.classList.toggle('kucuk',on);m.querySelector('.sor-mn').title=on?'Büyüt':'Küçült';m.querySelector('.sor-mn').setAttribute('aria-label',on?'Büyüt':'Küçült');
  m.querySelector('.sor-mn').textContent=on?'▢':'▁';if(!on)m.querySelector('#sor-q').focus();const L=m.querySelector('.sor-l');L.scrollTop=L.scrollHeight}
function sorOpen(){const m=sorBuild();m.hidden=false;sorSmall(false);sorPaint();sorLive();
  const need=Object.keys(DATA_FILES).filter(g=>!DATA_OK[g]);if(!need.length)return;      // every project's entries: their data first
  const r=m.querySelector('.sor-r');r.hidden=false;r.innerHTML='<div class="ck-empty" role="status">Harita hazırlanıyor.</div>';
  Promise.all(need.map(dataLoad)).then(()=>{CKX=null;sorLive();sorPaint()},e=>{r.innerHTML=`<div class="ck-empty">${esc(e.message)}</div>`})}
function sorClose(){const m=$('#sor');if(m)m.hidden=true;$('#tsor')?.focus()}
// Esc closes the box: anywhere while it is big (it covers the page), from inside it while it is small at the lower right
addEventListener('keydown',e=>{const m=$('#sor');if(e.key!=='Escape'||!m||m.hidden)return;if(!m.classList.contains('kucuk')||m.contains(e.target)){e.preventDefault();e.stopPropagation();sorClose()}},true);
// opens an entry's tab (its Ctrl K action); the chat stays, small at the lower right
function sorGo(x){if(!x)return toast('Bu kayıt haritada artık yok.');scrollTo(0,0);x.f();syncHash();sorSmall(true)}
function sorOpenAt(i,j){sorLoad();const m=sorMsgs[i];if(!m)return;const e=j<0?m.git:m.e[j];sorGo(sorEntry(e));if(m.r==='p'&&!m.logged){m.logged=1;sorSave();sorLog(m.qq,e,m.ms)}}
function sorPickLive(i){const x=sorRes[i],q=$('#sor-q').value.trim();if(!x)return;sorGo(x);if(q)sorLog(q,{t:x.t,l:x.l,s:x.s,k:sorKisa(x)},sorMs)}
// the page's own answer goes to the log too (POST <atlas-api>sor-kayit, with the Jira login; Claude's answers the server logs itself)
function sorLog(q,e,ms){const L=typeof jeLogin==='function'&&jeLogin();if(!SOR_API||!L||String(q).trim().length<4||!e)return;
  fetch(SOR_API+'sor-kayit',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},
    body:JSON.stringify({soru:String(q).trim(),yanit:String(e.k||e.s||'').slice(0,300),git:{t:e.t,l:e.l},ms})}).catch(()=>{})}
// a question: the page's answer at once, then the tab (a sure match) or Claude
function sorSendQ(){const m=$('#sor');if(!m)return;const i=m.querySelector('#sor-q'),q=i.value.trim();if(!q)return;if(sorWait)return toast('Önceki soru yanıtlanıyor.');
  if(q.length<4)return toast('Soru en az 4 harf olmalı.');
  {const c=SOR_CHIPS.find(c=>c.re&&c.re.test(q));if(c){i.value='';sorRes=[];sorLive();return c.f()}}
  const t0=performance.now(),R=sorFind(q),ms=Math.round(performance.now()-t0);i.value='';sorRes=[];sorLive();
  // Enter only asks (user's decision, 16.11.2026): nothing opens by itself; the page's entries go into the chat (a tab opens on Aç) and
  // Claude answers every question
  const sure=R.length&&!sorParse(q).dav&&R[0].sc>=300&&(!R[1]||R[0].sc-R[1].sc>=150);
  const img=sorImg;sorImg=[];sorImgPaint();const qm={r:'q',q,...(img.length?{g:img.length}:{})};if(img.length)sorImgW.set(qm,img);
  sorPush(qm);sorPush({r:'p',qq:q,e:R.map(x=>({t:x.t,l:x.l,s:String(x.s||'').slice(0,200),k:sorKisa(x)})),ms,sure});
  if(SOR_API)sorAsk(q,R,false,undefined,undefined,img)}
function sorDeepAt(i){sorLoad();const m=sorQOf(i);if(m&&!sorWait)sorAsk(m.q,[],true,undefined,undefined,sorImgW.get(m))}
function sorRetry(i){sorLoad();const m=sorMsgs[i];if(m&&m.q&&!sorWait){sorMsgs.splice(i,1);sorSave();sorAsk(m.q,[],m.derin,m.hk,undefined,sorImgW.get(m))}}
const sorQOf=i=>{for(let j=i;j>=0;j--)if(sorMsgs[j].r==='q')return sorMsgs[j];return null};
// today's earlier questions with Claude's answers go with the question (at most 4; the server cuts them short)
function sorHist(){sorLoad();const H=[];let q=null;for(const m of sorMsgs.slice(0,-2)){if(m.r==='q'){if(q)H.push({soru:q});q=m.q}else if(m.r==='c'&&q){H.push({soru:q,yanit:m.yanit});q=null}}if(q)H.push({soru:q});return H.slice(-4)}
// ---------- the server's Claude (the person's Jira login): one run in the background (server/sor.py run_one): the map first, the code in the
// same run when the map is not enough; its state is asked every 2 s (GET sor/<id>); Durdur ends it. derin: "Kodda ve veritabanında ara"
function sorStop(){if(sorCtl)sorCtl.abort();const w=sorWait;sorWait=null;clearInterval(sorTick);
  if(w&&w.is){const L=jeLogin();if(L)fetch(SOR_API+'sor/'+w.is,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},body:'{"durdur":true}'}).catch(()=>{})}
  sorPaint()}
function sorAsk(q,R,derin,hk,cb,img){if(!SOR_API||typeof jrGiris!=='function')return;jrGiris(L=>sorSend(q,R,L,derin,hk,cb,img))}
async function sorSend(q,R,L,derin,hk,cb,img){const push=cb||sorPush,ad=(R||[]).slice(0,5).map(x=>({t:x.t,l:x.l,s:String(x.s||'').slice(0,200)}));
  const out=m=>{if(img&&img.length&&m.r==='e')sorImgW.set(m,img);return push(m)};
  const body={soru:q,adaylar:ad,sekme:typeof bdTab==='function'?bdTab():'',gecmis:cb?[]:sorHist(),...(derin?{derin:true}:{}),...(img&&img.length?{gorseller:img.map(x=>x.d)}:{})};   // always the map first (the Harita switch was removed, 16.11.2026)
  sorWait={r:'w',derin:!!derin,t0:Date.now()};clearInterval(sorTick);sorTick=setInterval(()=>{const b=$('#sor .sor-sn');if(sorWait&&b)b.textContent=Math.round((Date.now()-sorWait.t0)/1000)+' sn';else if(!sorWait)clearInterval(sorTick)},1000);sorPaint();
  sorCtl=new AbortController();let c=0,o={};
  try{const r=await fetch(SOR_API+'sor',{method:'POST',cache:'no-store',signal:sorCtl.signal,headers:{'Content-Type':'application/json',...jeHdr(L)},body:JSON.stringify(body)});
    c=r.status;o=await r.json().catch(()=>({}))}
  catch(e){if(e.name==='AbortError')return;o={hata:'Atlas sunucusuna ulaşılamadı.'}}
  if(c!==200){sorWait=null;clearInterval(sorTick);if(o.giris){sorPaint();return jrGiris(L2=>sorSend(q,R,L2,derin,hk,cb,img),o.hata)}return out({r:'e',hata:o.hata||'Yanıt alınamadı.',q,derin:!!derin,hk})}
  if(o.is){sorWait.is=o.is;return sorPoll(o.is,q,!!derin,hk,cb,img)}
  sorWait=null;clearInterval(sorTick);out({r:'e',hata:'Yanıt alınamadı.',q})}
async function sorPoll(j,q,derin,hk,cb,img){const out=m=>{if(img&&img.length&&m.r==='e')sorImgW.set(m,img);return (cb||sorPush)(m)};while(sorWait&&sorWait.is===j){await new Promise(r=>setTimeout(r,2000));if(!sorWait||sorWait.is!==j)return;
    let o={};try{const r=await fetch(SOR_API+'sor/'+j,{cache:'no-store'});o=await r.json().catch(()=>({}))}catch(e){o={}}
    if(!sorWait||sorWait.is!==j)return;
    if(o.durum==='bitti'){sorWait=null;clearInterval(sorTick);return out(cb?o:{...sorAnswer(o,derin),hk})}
    if(o.durum&&o.durum!=='calisiyor'){sorWait=null;clearInterval(sorTick);return out({r:'e',hata:o.hata||'Yanıt alınamadı.',q,derin,hk})}}}
// Claude's answer and its link: one of the page's candidates, else the best entry for Claude's search text
const SOR_JT={jyon:'Genel Bakış',jekip:'Ekip',jpano:'Pano',jira:'Maddeler',jpub:'Publish'};
function sorAnswer(o,derin){const g=o.git||{};let x=null;
  if(g.sekme&&SOR_JT[g.sekme])return {r:'c',yanit:o.yanit||'',git:{t:'Jira',l:SOR_JT[g.sekme],v:g.sekme},kaynaklar:o.kaynaklar||[],derin,kod:!!o.kod,jira:!!o.jira,sn:o.sn};
  if(g.t&&g.l)x=sorEntry(g);
  if(!x&&g.ara){const r=sorFind(g.ara);x=r[0]||ckFind(g.ara)[0]||null}
  return {r:'c',yanit:o.yanit||'',git:x?{t:x.t,l:x.l}:null,kaynaklar:o.kaynaklar||[],derin,kod:!!o.kod,jira:!!o.jira,sn:o.sn}}
// a question needs the person's Jira login (user's decision, 16.11.2026): without one the shared login window comes first, then the box
// (a page built without the API has no login and no second layer: the box opens at once)
{const b=$('#tsor');if(b)b.onclick=()=>{const m=$('#sor');if(m&&!m.hidden)return sorClose();if(SOR_API&&typeof jrGiris==='function')jrGiris(()=>{sorMsgs=null;sorOpen()});else sorOpen()}}
