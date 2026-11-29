// ---------- Testler > Akış (21.11.2026): the jobs as they run. A running test or documentation job is a card on top: its phases (the
// runner's own: preparing the item, signing the browser in, Claude at work, the report), the test's steps with their results as they come,
// the last actions and the evidence pictures; an ended job is the same card, closed, opened by its heading. The progress comes from the API:
// the running jobs with the page's live stream (canli.js liveOn: akis), an ended job's once when its card is opened (test-akis/<KEY>); a job
// without one (an older run, a Merkez run, a page without the API) shows its steps from the record (jira_tests.js). A picture is shown only
// when the progress lists it as showable (the job's own result names it); the page's CSP takes pictures only as data, so each is read once
// and kept as a data address. Nothing is kept in the DOM: which cards are open and which picture is chosen live in the variables below.
// A running test shows its live screen (27.11.2026: its browser streamed live, test-canli/<KEY>/<rol>); an ended test plays its
// video in a window of its own with Claude's narration under it (test-video/<KEY>, a WebM read once as a blob address; the CSP's media-src blob:).
let JXAK={};                                    // key|job -> progress of the jobs that run now
const JXAF={},JXIMG=new Map(),jxOpen=new Set(),jxSeen=new Set(),jxPick={},jxPart=new Map(),jxStep=new Set(),jxFull=new Set();let jxMore=30,jxFocus='',jxOld=false;     // jxOld: the finished jobs of earlier days are shown (the arrow under today's)
const JXP={test:[['hazirlik','Hazırlık'],['tarayici','Tarayıcı'],['istek','İstek ve veri'],['adimlar','Adımlar'],['kapanis','Kapanış'],['rapor','Sonuç']],
  dok:[['hazirlik','Hazırlık'],['tarayici','Tarayıcı'],['yazim','Yazım'],['rapor','PDF']]};
// what each phase does, one short line under its name (user's wish, 22.11.2026)
const JXPD={plan:'Analistin onayladığı adımlar',hazirlik:'Madde, ekranlar ve geçmiş testler okunur',tarayici:'Test kullanıcılarıyla giriş yapılır',istek:'İstek okunur, test verisi hazırlanır',
  adimlar:'Beklentiler ekranda denenir',kapanis:'Komşu ekranlar açılır, eksikler tamamlanır',rapor:'Sonuç denetlenir ve kaydedilir',yazim:'Belge görsellerle yazılır'};
const JXPDD={hazirlik:'Madde ve testin görselleri okunur',rapor:'PDF basılır'};     // the documentation's own wording
const JXNOW={hazirlik:'Madde bilgisi hazırlanıyor',tarayici:'Tarayıcı açılıyor',istek:'İstek okunuyor',kapanis:'Sonuç tamamlanıyor',rapor:'Sonuç kaydediliyor',yazim:'Belge yazılıyor'};
// a step's state: sign, colour (4.5:1 or more on the dark page), name
const JXS={gecti:['✓','#4ade80','Geçti'],kaldi:['✕','#f87171','Kaldı'],kismi:['◐','#fbbf24','Kısmi'],edilemedi:['–','#94a3b8','Test edilemedi'],bekliyor:['','#7c8aa0','Bekliyor']};
const JXE={git:'Sayfa açıldı',tikla:'Tıklandı',yaz:'Alan dolduruldu',oku:'Ekran okundu',uzerine:'İpucu açıldı',bekle:'Sayfa beklendi',konsol:'Konsol okundu',gorsel:'Görsel alındı',
  pdf:'PDF alındı',hasta_oku:'Salt okunur hasta açıldı',hasta_test:'Test hastasına dönüldü',sorgu:'Veritabanı sorgulandı',sozluk:'Tablo yapısı okundu',kaynak:'Prosedür kaynağı okundu',
  veriyaz:'Test verisi yazıldı',madde:'Madde bilgisi okundu',pdfoku:'PDF okundu',resim:'Jira resmi incelendi',bak:'Görsel denetlendi',sonuc:'Sonuç güncellendi',belge:'Belge yazıldı',
  harita:'Kod haritası sorgulandı',tarayici:'Tarayıcı işlemi'};
const JXROL={doktor:['Doktor','#60a5fa'],hemsire:['Hemşire','#f87171'],eczane:['Eczane','#c4b5fd'],depo:['Depo','#81c784'],admin:['CM Admin','#ffb74d'],yetkili:['Yetkili','#fbbf24']};
const jxT=s=>{s=Math.max(0,Math.round(+s||0));const h=Math.floor(s/3600),m=Math.floor(s/60)%60,x=String(s%60).padStart(2,'0');return h?`${h}:${String(m).padStart(2,'0')}:${x}`:`${m}:${x}`};
const jxGn=ad=>{const m=/^t(\d\d)_/.exec(ad||'');return m?'Görsel '+(+m[1]):String(ad||'')};
// where a running job is now, in a few words (the cells of the other views show it too: jxMini)
function jxStage(a,j){if(!a||!a.asama)return 'Başlatılıyor';
  if(a.asama==='adimlar'){const A=a.adimlar||[],d=A.filter(x=>x.durum!=='bekliyor').length;return `Adım ${Math.min(d+1,A.length)} / ${A.length}`}
  return a.asama==='rapor'&&j==='dok'?'PDF hazırlanıyor':JXNOW[a.asama]||''}
const jxMini=(s,j)=>`<button type="button" class="lnk jr-act jx-go" onclick="jxWatch('${esc(s.key)}','${j}')" title="Akış bölümünde açılır">${esc(jxStage(JXAK[s.key+'|'+j],j))}</button>`;
function jxWatch(k,j){jxF.t='a';jxFocus=k+'|'+j;if(view==='jtest')render();else go('jtest')}

// a picture of a job's run as a data address: asked once per file and change time; the <img> waiting for it is filled when it comes
function jxImg(j,k,g){const id=`${j}/${k}/${g.dosya}?${g.m||0}`,v=JXIMG.get(id);
  if(v===undefined&&JR_API){JXIMG.set(id,0);
    fetch(`${JR_API}${j}-gorsel/${encodeURIComponent(k)}/${encodeURIComponent(g.dosya)}`,{cache:'no-store'}).then(r=>r.ok?r.blob():Promise.reject()).then(b=>new Promise((ok,no)=>{const f=new FileReader();f.onload=()=>ok(f.result);f.onerror=no;f.readAsDataURL(b)}))
      .then(u=>{JXIMG.set(id,u);document.querySelectorAll(`img[data-jxi="${CSS.escape(id)}"]`).forEach(i=>{i.src=u;i.hidden=false})}).catch(()=>JXIMG.set(id,null))}
  return `<img data-jxi="${esc(id)}" alt="${esc(jxGn(g.ad))}"${v?` src="${v}"`:' hidden'}>`}
// the live screen: the role's browser as a live stream (test-canli, MJPEG: the <img> plays it). It follows the role of the last action
// unless a role is picked (JXCV); the <img> is kept when the card's part is patched, so the stream never starts again for a new caption
const JXCV={};
function jxCanli(a,kj,k){const c=a.canli;if(!c||!c.roller||!c.roller.length||!JR_API)return '';const R=c.roller,r=R.includes(JXCV[kj])?JXCV[kj]:c.r,Y=JXROL[c.yr];
  return `<div class="jx-box jx-im jx-cv"><h4>Canlı ekran</h4>
    ${R.length>1?`<div class="jx-vpp">${R.map(x=>{const q=JXROL[x];return `<button type="button" class="jx-vpb${x===r?' on':''}" style="--c:${q?q[1]:'var(--app)'}" onclick="jxCvRol('${esc(kj)}','${esc(x)}')"${x===r?' aria-pressed="true"':''}>${q?q[0]:esc(x)}</button>`}).join('')}</div>`:''}
    <button type="button" class="jx-big" onclick="jxZoom(this)" title="Büyük görünüm"><img data-jxc="${esc(kj)}" src="${JR_API}test-canli/${encodeURIComponent(k)}/${encodeURIComponent(r)}" alt="Canlı ekran: ${esc((JXROL[r]||[r])[0])}"></button>
    ${c.y?`<div class="jx-cap"><span class="jx-cvy">${Y?`<span class="jx-rol" style="--c:${Y[1]}">${Y[0]}</span>`:''}<b>${esc(c.y)}</b></span><span>${jxT(c.t)}</span></div>`:''}</div>`}
function jxCvRol(kj,r){JXCV[kj]=JXCV[kj]===r?'':r;jxDraw()}
// the patched part keeps its playing <img> when it shows the same role's stream
function jxCvKeep(e,h){const i=e&&e.querySelector('img[data-jxc]');if(!i)return false;const t=document.createElement('div');t.innerHTML=h;const j=t.querySelector('img[data-jxc]');
  if(!j||j.getAttribute('src')!==i.getAttribute('src'))return false;j.replaceWith(i);e.replaceChildren(...t.childNodes);return true}
// the ended test's video (28.11.2026, user's wish): the card has only its button; the video plays in a window of its own, the sentence of the
// moment under it in large type and under that every sentence of the part (a press goes to that moment, the one playing is marked). The
// sentences are Claude's narration written after the test (atlas_is.video_anlat: parca[].anlat); a part without one shows its action log
// (parca[].adim). A query that proved a save stands in the list with its SQL and answer (parca[].vt) and, at its moment, over the video.
// On a wide screen the video fills the window's left and the list stands at its right (28.11.2026, user's wish: a much larger window, the
// screen read with ease); on a narrow one the list is under the video. The video is the browser's own screen recording, one part per role (and per window it opened), read on asking as a blob
// address; it plays straight through (no jumps: the idle time was cut while recording, tarayici/kayit.cjs), at a part's end the next one
// plays. The window lives outside the tab's section, so the cards drawn again never touch the playing video
const JXVD={};let JXVW=null;
function jxVid(a,id,k){const v=a&&a.video;if(!v||v==='yok')return '';
  if(v==='hazirlaniyor')return '<div class="jx-box jx-vd"><h4>Test videosu</h4><p class="jx-nt">Video hazırlanıyor.</p></div>';
  if(!(v.parca||[]).length)return '';
  return `<div class="jx-box jx-vd"><h4>Test videosu <small>${jxT(v.sn)}</small></h4>
    <button type="button" class="jx-vp" data-jxv="${esc(id)}" onclick="jxVidOpen('${esc(id)}','${esc(k)}')"><span aria-hidden="true">▶</span> Videoyu izle</button></div>`}
const jxVidP=()=>{const w=JXVW,a=w&&JXAF[w.id],v=a&&a.video,P=v&&v.parca;return P&&P.length?{w,a,v,P,o:JXVD[w.id]}:null};
// the narration is still being written (asked again meanwhile); not for a run that ended a quarter of an hour ago (its runner fell)
const jxVidW=a=>!!(a&&a.video&&a.video.anlatim==='hazirlaniyor'&&Date.now()/1e3-(a.bas_ts+(a.sure||0))<900);
const jxVidL=p=>p.anlat&&p.anlat.length?p.anlat:(p.adim||[]).filter(x=>!(p.vt&&/^Veritabanı kontrolü:/.test(x[1])));
// a query that proved a save (28.11.2026, user's wish: the select after a save is shown): its row in the list, the SQL and the answer's first rows
const jxVidQb=q=>`<pre class="jx-vqs">${esc(q.sql)}</pre>${(q.kolon||[]).length?`<div class="jx-vqt"><table><thead><tr>${q.kolon.map(c=>`<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${(q.satir||[]).length?q.satir.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`).join(''):`<tr><td colspan="${q.kolon.length}">Kayıt yok.</td></tr>`}</tbody></table></div>`:'<p class="jx-nt">Kayıt yok.</p>'}
  ${+q.n>(q.satir||[]).length&&(q.satir||[]).length?`<p class="jx-nt">İlk ${q.satir.length} satır gösterilir.</p>`:''}`;
const jxVidQ=(s,q,j)=>`<li class="jx-vq"><button type="button" class="jx-vli" data-q="${j}" onclick="jxVidGo(${+s||0},${j})"><time>${jxT(s)}</time><span><b>Veritabanı kontrolü</b> ${esc(q.ne)} <small>${+q.n||0} satır</small></span></button>
  ${jxVidQb(q)}</li>`;
// the playing speed (28.11.2026, user's wish: the ended video plays at 2; 1.25, then 1.5 at first): the heading's button goes through JXVHS; kept while the page is open
let JXVH=2;const JXVHS=[1,1.25,1.5,2],JXVQ_SN=6;
const jxVidHzT=()=>String(JXVH).replace('.',',')+'×';
function jxVidHz(){JXVH=JXVHS[(JXVHS.indexOf(JXVH)+1)%JXVHS.length];const m=$('#jx-vm');if(!m)return;m.querySelector('.jx-vhz').textContent=jxVidHzT();const e=m.querySelector('video');if(e)e.defaultPlaybackRate=e.playbackRate=JXVH}
function jxVidOpen(id,k){const a=JXAF[id],v=a&&a.video;if(!v||!v.parca||!v.parca.length||!JR_API)return;jxVidOff();JXVW={id,k};const o=JXVD[id]||(JXVD[id]={n:0,u:{}});
  const m=document.createElement('div');m.id='jx-vm';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-label',`${k} test videosu`);
  m.innerHTML=`<div class="jx-vw"><div class="jx-vh"><b>${esc(k)}</b><span>Test videosu</span><small>${jxT(v.sn)}</small><div class="jx-vpp"></div><button type="button" class="jx-vhz" title="Oynatma hızı" aria-label="Oynatma hızı" onclick="jxVidHz()">${jxVidHzT()}</button><button type="button" class="bd-x" aria-label="Kapat" title="Kapat (Esc)">✕</button></div>
    <div class="jx-vv"></div><p class="jx-vy"></p><div class="jx-vn"></div><ol class="jx-vl"></ol></div>`;
  m.onclick=e=>{if(e.target===m||e.target.closest('.bd-x'))jxVidOff()};document.body.appendChild(m);document.addEventListener('keydown',jxVidEsc,true);m.querySelector('.bd-x').focus();jxVidPart(o.n)}
function jxVidEsc(e){if(e.key==='Escape'){e.stopPropagation();jxVidOff()}}
function jxVidOff(){const m=$('#jx-vm'),w=JXVW;JXVW=null;document.removeEventListener('keydown',jxVidEsc,true);if(!m)return;clearTimeout(m._qt);const v=m.querySelector('video');if(v)v.pause();m.remove();
  const b=w&&document.querySelector(`button.jx-vp[data-jxv="${CSS.escape(w.id)}"]`);if(b)b.focus()}
// a part chosen (or the window opened): its file is asked once, then it plays
function jxVidPart(n){const x=jxVidP();if(!x)return;const {w,o}=x;o.n=n;
  if(o.u[n]==null){o.u[n]='';fetch(`${JR_API}test-video/${encodeURIComponent(w.k)}/${n}`,{cache:'no-store'}).then(r=>r.ok?r.blob():Promise.reject()).then(b=>{o.u[n]=URL.createObjectURL(b)},()=>{o.u[n]=null})
    .then(()=>{if(JXVW&&JXVW.id===w.id&&o.n===n)jxVidDraw()})}
  jxVidDraw()}
// the window's content: the part buttons, the video (kept while its file is the same) or its loading line, the heading and the list
function jxVidDraw(){const x=jxVidP(),m=$('#jx-vm');if(!x||!m)return;const {a,P,o}=x,p=P[o.n]||P[0],u=o.u[o.n],L=jxVidL(p),nar=!!(p.anlat&&p.anlat.length),box=m.querySelector('.jx-vv'),cur=box.querySelector('video');
  m.querySelector('.jx-vpp').innerHTML=P.length>1?P.map((q,i)=>{const R=JXROL[q.rol];return `<button type="button" class="jx-vpb${i===o.n?' on':''}" style="--c:${R?R[1]:'var(--app)'}" onclick="jxVidPart(${i})"${i===o.n?' aria-pressed="true"':''}>${R?R[0]:'Pencere'} · ${i+1}</button>`}).join(''):'';
  if(!u)box.innerHTML=`<p class="jx-vs${u===null?' err':''}">${u===null?'Video açılamadı.':'Video yükleniyor.'}</p>`;
  else if(!cur||cur.getAttribute('src')!==u){jxVidDbOff();m._qj=-1;m._qgo=null;box.innerHTML=`<video controls autoplay src="${u}" ontimeupdate="jxVidT(this)" onseeked="jxVidS(this)" onplay="jxVidDbOff()" onended="jxVidE()" aria-label="Test videosu"></video>`;
    const n=box.querySelector('video');n.defaultPlaybackRate=n.playbackRate=JXVH}
  m.querySelector('.jx-vn').innerHTML=`<h4>${nar?'Anlatım':'İşlemler'} <small>${L.length}</small></h4>${!nar&&jxVidW(a)?'<span>Anlatım hazırlanıyor.</span>':''}`;
  const R=[...L.map(([s,y],i)=>({s,y,i})),...(p.vt||[]).map(([s,q],j)=>({s,q,j}))].sort((a,b)=>a.s-b.s||(a.q?1:0)-(b.q?1:0));     // the sentences and, in their place, the proving queries
  m.querySelector('.jx-vl').innerHTML=R.map(r=>r.q?jxVidQ(r.s,r.q,r.j):`<li><button type="button" class="jx-vli" data-i="${r.i}" onclick="jxVidGo(${+r.s||0})"><time>${jxT(r.s)}</time><span>${esc(r.y)}</span></button></li>`).join('')||'<li class="jx-nt">İşlem kaydı yok.</li>';
  m._i=-2;const e=box.querySelector('video');if(e)jxVidT(e);else m.querySelector('.jx-vy').textContent=L.length?L[0][1]:''}
function jxVidGo(s,j){const m=$('#jx-vm'),e=m&&m.querySelector('video');if(!e)return;m._qgo=j==null?null:j;e.currentTime=s;if(j==null)e.play().catch(()=>{})}
// the proving query in the video's flow (28.11.2026, user's wish: the select after a save is seen while watching): when the video comes to the
// query's moment it stops and the query with its answer stands over the picture for JXVQ_SN seconds (Devam or play goes on at once). A query
// is shown once on the way; going back before it shows it again, jumping over it does not
const jxVidVi=(V,t)=>{let j=-1;while(j+1<V.length&&V[j+1][0]<=t)j++;return j};
function jxVidDbOff(){const m=$('#jx-vm');if(!m)return;clearTimeout(m._qt);m._qt=0;const d=m.querySelector('.jx-vo');if(d)d.remove()}
function jxVidDbGo(){const e=document.querySelector('#jx-vm video');jxVidDbOff();if(e)e.play().catch(()=>{})}
function jxVidDb(j){const x=jxVidP(),m=$('#jx-vm'),e=m&&m.querySelector('video');if(!x||!e)return;const V=(x.P[x.o.n]||{}).vt||[],q=V[j]&&V[j][1];if(!q)return;
  jxVidDbOff();m._qj=j;e.pause();const d=document.createElement('div');d.className='jx-vo';
  d.innerHTML=`<h5>Veritabanı kontrolü <small>${esc(q.ne)} · ${+q.n||0} satır</small></h5>${jxVidQb(q)}<div class="jx-vob"><i style="animation-duration:${JXVQ_SN}s"></i><button type="button" class="jx-vod" onclick="jxVidDbGo()">Devam</button></div>`;
  m.querySelector('.jx-vv').appendChild(d);m._qt=setTimeout(jxVidDbGo,JXVQ_SN*1e3);
  const ol=m.querySelector('.jx-vl'),b=ol.querySelector(`[data-q="${j}"]`);if(b){const li=b.parentNode;ol.scrollTop=Math.max(0,li.offsetTop-8)}}
function jxVidS(e){const x=jxVidP(),m=$('#jx-vm');if(!x||!m)return;m._qj=jxVidVi((x.P[x.o.n]||{}).vt||[],e.currentTime);
  if(m._qgo!=null){const j=m._qgo;m._qgo=null;jxVidDb(j)}else jxVidDbOff();jxVidT(e)}
// while it plays: the sentence of the moment under the picture, its row marked and kept in sight (before the first one: the first)
function jxVidT(e){const x=jxVidP(),m=$('#jx-vm');if(!x||!m)return;const p=x.P[x.o.n]||{},L=jxVidL(p),V=p.vt||[],t=e.currentTime;let i=L.length?0:-1;while(i+1<L.length&&L[i+1][0]<=t+0.3)i++;
  if(V.length&&!e.paused&&!e.seeking){const j=jxVidVi(V,t);if(j>(m._qj==null?-1:m._qj)){if(t-V[j][0]<1.5)jxVidDb(j);else m._qj=j}}
  if(m._i===i)return;m._i=i;m.querySelector('.jx-vy').textContent=i<0?'':L[i][1];
  const ol=m.querySelector('.jx-vl');ol.querySelectorAll('.on').forEach(b=>{b.classList.remove('on');b.removeAttribute('aria-current')});
  const b=ol.querySelector(`[data-i="${i}"]`);if(!b)return;b.classList.add('on');b.setAttribute('aria-current','true');
  const li=b.parentNode,r=li.offsetTop;if(r<ol.scrollTop||r+li.offsetHeight>ol.scrollTop+ol.clientHeight)ol.scrollTop=Math.max(0,r-ol.clientHeight/3)}
function jxVidE(){const x=jxVidP();if(x&&x.o.n+1<x.P.length)jxVidPart(x.o.n+1)}
function jxZoom(b){const i=b.querySelector('img');if(!i||!i.src)return;jxZoomOff();const m=document.createElement('div');m.id='jx-lb';m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');m.setAttribute('aria-label',i.alt);
  m.innerHTML=`<figure><img src="${i.src}" alt="${esc(i.alt)}"><figcaption>${esc(i.alt)}<button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></figcaption></figure>`;
  m.onclick=e=>{if(e.target===m||e.target.closest('.bd-x'))jxZoomOff()};document.body.appendChild(m);document.addEventListener('keydown',jxZoomEsc,true);m.querySelector('.bd-x').focus()}
function jxZoomEsc(e){if(e.key==='Escape'){e.stopPropagation();jxZoomOff()}}
function jxZoomOff(){const m=$('#jx-lb');if(m)m.remove();document.removeEventListener('keydown',jxZoomEsc,true)}

// the phases as a line of points: passed (with how long it took), now, still to come; a phase the job passed over is left out.
// A test's line starts with its plan (approved before the job, or none)
function jxPhases(a,j,live){const P=JXP[j]||JXP.test,G=new Map((a.gecis||[]).map(([n,t])=>[n,t])),cur=P.findIndex(p=>p[0]===a.asama),bad=a.son&&a.son!=='bitti';
  const N=P.map(([n,l],i)=>({n,l,i})).filter(p=>G.has(p.n)||(live&&p.i>cur)),A=a.adimlar||[];
  const dsc=n=>n==='plan'&&!a.plan?'Test plan onayı olmadan yapıldı':(j==='dok'&&JXPDD[n])||JXPD[n]||'';
  const li=(c,ic,l,sub,n)=>`<li class="jx-ph ${c}"><i aria-hidden="true">${ic}</i><b>${l}</b>${sub?`<small>${sub}</small>`:''}${dsc(n)?`<em class="jx-pd">${dsc(n)}</em>`:''}</li>`;
  return `<ol class="jx-phs" aria-label="Aşamalar">${j==='test'?li(a.plan?'is-done':'is-skip',a.plan?'✓':'–','Plan',a.plan?'Onaylandı':'Plansız','plan'):''}${N.map((p,x)=>{
    const t=G.get(p.n),nx=N[x+1]&&G.get(N[x+1].n),now=p.i===cur&&!a.son,end=nx!=null?nx:a.son&&t!=null?a.sure:null;
    const c=t==null?'is-todo':now?'is-now':p.i===cur&&bad?'is-fail':'is-done';
    const sub=p.n==='adimlar'&&A.length&&t!=null?`${A.filter(s=>s.durum!=='bekliyor').length} / ${A.length}`:end!=null&&t!=null?jxT(end-t):'';
    return li(c,c==='is-done'?'✓':c==='is-fail'?'✕':'',p.l,sub,p.n)}).join('')}</ol>`}
// a text's first sentence (the short form of a summary or of what was seen)
const jxS1=t=>{t=String(t||'').trim();const m=/^[\s\S]*?[.!?](?=\s+[A-ZÇĞİÖŞÜ0-9"'(]|$)/.exec(t);return m?m[0]:t};
// the steps, short (user's wish, 21.11.2026): state, expectation and the minute its result came; a step that did not pass says why in one
// line. The step's row opens the rest (screen, what was seen, the reason's explanation, its pictures); which rows are open is jxStep
function jxSteps(A,id,j,k,live,a){if(!A.length)return '';
  const cur=live&&a&&a.asama==='adimlar'?A.findIndex(x=>x.durum==='bekliyor'):-1,G=new Map(((a&&a.gorseller)||[]).filter(g=>g.ok).map(g=>[g.ad,g]));
  return `<ol class="jx-st">${A.map((s,i)=>{const now=i===cur,[ic,c,l]=JXS[s.durum]||JXS.bekliyor,im=(s.gorsel||[]).filter(n=>G.has(n)),sid=id+'#'+i,more=!!(s.ekran||s.kanit||s.aciklama||im.length),open=more&&jxStep.has(sid);
    const why=/^(kaldi|kismi|edilemedi)$/.test(s.durum)?s.neden||jxS1(s.kanit):'';
    return `<li class="${now?'is-now':s.durum==='bekliyor'?'is-todo':''}${more?' has-more':''}${open?' open':''}" style="--c:${now?'#38bdf8':c}"${more?` onclick="jxStepTog(event,'${esc(sid)}')" aria-expanded="${open}"${im.length?` data-g="${esc(G.get(im[0]).dosya)}"`:''}`:''}><span class="jx-si" role="img" aria-label="${now?'Deneniyor':l}" title="${now?'Deneniyor':l}">${ic}</span>
      <div class="jx-sb"><b>${esc(s.madde)}</b>${why&&!open?`<p class="jx-why">${esc(why)}</p>`:''}${open?`${s.ekran?`<span class="jt-sc">${esc(s.ekran)}</span>`:''}${s.kanit?`<p>${esc(s.kanit)}</p>`:''}${s.neden?`<p class="jx-why">${esc(s.neden)}${s.aciklama?': '+esc(s.aciklama):''}</p>`:''}
        ${im.length?`<div class="jx-sg">${im.map(n=>`<button type="button" class="jx-gt${jxPick[id]===G.get(n).dosya?' on':''}" onclick="jxSel('${esc(id)}','${esc(G.get(n).dosya)}')" title="${esc(jxGn(n))}: sağda büyük gösterilir"${jxPick[id]===G.get(n).dosya?' aria-pressed="true"':''}>${jxImg(j,k,G.get(n))}</button>`).join('')}</div>`:''}`:''}</div>
      <span class="jx-stt">${now?'deneniyor':s.t!=null?jxT(s.t):''}${more?`<i class="jx-sc" aria-hidden="true">${open?'▾':'▸'}</i>`:''}</span></li>`}).join('')}</ol>`}
// a step opened: its first picture goes to the big view on the right (user's wish, 22.11.2026: the pictures themselves, not their names)
function jxStepTog(e,sid){if(e.target.closest('a,button'))return;if(jxStep.has(sid))jxStep.delete(sid);else{jxStep.add(sid);const g=e.currentTarget&&e.currentTarget.dataset.g;if(g)jxPick[sid.slice(0,sid.lastIndexOf('#'))]=g}jxDraw()}
function jxSel(id,f){jxPick[id]=f;jxDraw()}
// an ended test in short: how many steps passed, the summary's first sentence (the rest on asking) and the errors found, one line each
const JXON={kritik:['Kritik','#f87171'],onemli:['Önemli','#fbbf24'],dusuk:['Düşük','#94a3b8']};
function jxSum(r,A,sum){const n=k=>A.filter(s=>s.durum===k).length,C=[['gecti','geçti'],['kismi','kısmi'],['kaldi','kaldı'],['edilemedi','test edilemedi']].filter(([k])=>n(k)),F=r.rec&&r.rec.findings||[],s1=jxS1(sum),full=jxFull.has(r.id);
  if(!sum&&!F.length&&!r.hata)return '';
  return `<div class="jx-res">${r.hata?`<p class="jt-why">${esc(r.hata)}</p>`:''}
    ${A.length&&r.is==='test'?`<p class="jx-cnt"><b>${A.length} adım</b>${C.map(([k,l])=>`<span style="--c:${JXS[k][1]}">${n(k)} ${l}</span>`).join('')}</p>`:''}
    ${sum?`<p class="jx-oz">${esc(full?sum:s1)}${s1.length<sum.length?` <button type="button" class="lnk" onclick="jxFullTog('${esc(r.id)}')">${full?'Kısalt':'Tamamı'}</button>`:''}</p>`:''}
    ${F.length?`<div class="jx-er"><h4>Bulunan hatalar <small>${F.length}</small></h4><ul>${F.map((f,i)=>jxBu(r,f,i)).join('')}</ul></div>`:''}</div>`}
// a finding; one the test was not sure belongs to the item (kapsam "belirsiz") is yellow "Emin değil" with Tamam: the analyst marks it as not the
// item's, the run's result is worked out again on the server (POST test-bulgu; user's choice A, 28.11.2026). Who and when stay under it, with Geri al
function jxBu(r,f,i){const b=f.kapsam==='belirsiz',ok=b&&f.ok,can=b&&r.rid&&typeof JR_API!=='undefined'&&JR_API,k=esc(r.key),id=esc(r.rid);
  const tag=b?`<span class="jt-b" style="--c:#fbbf24">Emin değil</span>`:`<span class="jt-b" style="--c:${(JXON[f.onem]||JXON.dusuk)[1]}">${(JXON[f.onem]||[esc(f.onem||'')])[0]}</span>`;
  return `<li class="${b?'jx-bu':''}${ok?' jx-bok':''}">${tag}<span class="jx-bt">${esc(f.baslik)}${ok?`<small>Maddeyle ilgisiz · ${esc(f.ok.ad)} · ${esc(f.ok.tarih)}</small>`:b?'<small>Maddeyle ilgisi belirsiz</small>':''}</span>
    ${can?`<button type="button" class="lnk jx-bb${ok?' jx-bg':''}" onclick="jxBul(this,'${k}','${id}',${i},${!ok})" title="${ok?'Onayı geri al':'Maddeyle ilgisiz olarak kapat'}">${ok?'Geri al':'Tamam'}</button>`:''}</li>`}
function jxBul(b,k,rid,i,ok){
  jrGiris(async L=>{b.disabled=true;let c=0,j={};
    try{const r=await fetch(JR_API+'test-bulgu/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},
      body:JSON.stringify({run:rid,i,ok})});c=r.status;j=await r.json().catch(()=>({}))}
    catch(e){j={hata:'Atlas sunucusuna ulaşılamadı.'}}
    b.disabled=false;
    if(c!==200){if(j.giris)return jrGiris(()=>jxBul(b,k,rid,i,ok),j.hata);if(typeof toast==='function')toast(j.hata||'Bulgu kaydedilemedi.');return}
    const x=JIRA.items.find(y=>y.key===k),run=x&&(x.runs||[]).find(y=>y.id===rid);
    if(run){run.findings=j.findings;run.result=j.result}
    if(typeof toast==='function')toast(ok?`Bulgu maddeyle ilgisiz sayıldı; sonuç: ${(JXS[{GECTI:'gecti',KALDI:'kaldi',KISMI:'kismi',TETKIK_EDILEMEDI:'edilemedi'}[j.result]]||[])[2]||j.result}.`:'Onay geri alındı.');
    jxDraw()})}
function jxFullTog(id){if(jxFull.has(id))jxFull.delete(id);else jxFull.add(id);jxDraw()}
// the evidence pictures: the chosen one (else the newest) large, the others as a strip under it
function jxShots(a,id,j,k){const G=(a.gorseller||[]).filter(g=>g.ok);if(!G.length)return '';const sel=G.find(g=>g.dosya===jxPick[id])||G.at(-1);
  return `<div class="jx-box jx-im"><h4>Kanıt görselleri <small>${G.length}</small></h4>
    <button type="button" class="jx-big" onclick="jxZoom(this)" title="Büyük görünüm">${jxImg(j,k,sel)}</button><div class="jx-cap"><b>${esc(jxGn(sel.ad))}</b><span>${jxT(sel.t)}</span></div>
    ${G.length>1?`<div class="jx-th">${G.map(g=>`<button type="button" class="jx-tb${g===sel?' on':''}" onclick="jxSel('${esc(id)}','${esc(g.dosya)}')" title="${esc(jxGn(g.ad))}"${g===sel?' aria-pressed="true"':''}>${jxImg(j,k,g)}</button>`).join('')}</div>`:''}</div>`}
// the last actions, newest first: time, the browser's role, what was done (the same action in a row is counted)
function jxFeed(a,n){const L=(a.olaylar||[]).slice(-n).reverse();if(!L.length)return '';const rol=L.some(o=>JXROL[o[2]]);
  return `<div class="jx-box"><h4>Son işlemler <small>${a.tur||0} tur</small></h4><ul class="jx-ev${rol?'':' jx-nr'}">${L.map(([t,k,r,ad,c])=>`<li><time>${jxT(t)}</time>${JXROL[r]?`<span class="jx-rol" style="--c:${JXROL[r][1]}">${JXROL[r][0]}</span>`:rol?'<span></span>':''}<span>${JXE[k]||JXE.tarayici}${ad?` <em>${esc(jxGn(ad))}</em>`:''}${c>1?` <small>× ${c}</small>`:''}</span></li>`).join('')}</ul></div>`}
// a card's body in parts (phases, steps, actions, pictures): a running card's parts are replaced one by one, only the ones that changed
function jxParts(a,id,j,k,live,rec){const A=(a.adimlar&&a.adimlar.length?a.adimlar:rec)||[],st=jxSteps(A,id,j,k,live,a);
  return {ph:a.gecis?jxPhases(a,j,live):'',
    st:st?`<div class="jx-box"><h4>${j==='test'&&A.some(s=>s.kaynak==='plan')?'Plan adımları':'Beklentiler'} <small>${A.filter(s=>s.durum==='gecti').length} / ${A.length} geçti</small></h4>${st}</div>`
      :live&&j==='test'?'<div class="jx-box"><h4>Beklentiler</h4><p class="jx-nt">Beklentiler çıkarılıyor.</p></div>':'',
    ev:live?jxFeed(a,j==='dok'?12:7):'',im:jxShots(a,id,j,k),cv:live&&j==='test'?jxCanli(a,id,k):'',vd:!live&&j==='test'?jxVid(a,id,k):''}}
// left: the steps (a job without steps: its actions); right: the live screen or the video, the pictures, then the actions
const jxFrame=p=>[p.ph,p.st,p.ev,p.im,p.cv,p.vd].map(x=>x?1:0).join('');
const jxBody=(p,sum,live)=>{const d=n=>`<div data-p="${n}">${p[n]}</div>`,L=p.st?['st']:p.ev?['ev']:['im'],R=(p.st?['cv','vd','im','ev']:p.ev?['cv','im']:[]).filter(n=>p[n]);
  if(!p.st&&!p.ev&&!p.im)return `${p.ph?d('ph'):''}${sum||(p.ph||live?'':'<p class="jx-nt">Adım kaydı yok.</p>')}`;
  return `${p.ph?d('ph'):''}${sum||''}<div class="jx-g${R.length?'':' one'}"><div class="jx-c">${L.map(d).join('')}</div>${R.length?`<div class="jx-c">${R.map(d).join('')}</div>`:''}</div>`};
// the running job's card
function jxRun(r,x,pc){const kj=r.key+'|'+r.is,a=JXAK[kj]||{},p=jxParts(a,kj,r.is,r.key,true);jxPart.set(kj,p);jxSeen.add(kj);
  return `<article class="jx-job jx-run" data-jx="${esc(kj)}" style="--pc:${pc}"><header class="jx-hd">${jrKey(r.key,` class="jr-k" style="--kc:${pc}" title="Maddeler sekmesinde açılır"`)}
    <span class="jx-tt">${x?esc(x.title):''}</span><span class="jt-b jx-on" style="--c:#38bdf8">${JRJ[r.is].on}</span><b class="jx-now">${esc(jxStage(a,r.is))}</b>${jrWho(r.who)}${r.s0?jrClk(r.s0):''}${jrBtn(r.key,r.is,'durdur')}</header>
    <div class="jx-bd">${jxBody(p,'',true)}</div></article>`}
// the progress moved: the running cards' changed parts are replaced (a job that has no card yet, or the sub-tab's count, waits for the next draw)
function jxPatch(){const sec=$('#v-jtest');if(!sec||sec.hidden||jxF.t!=='a')return;
  for(const [kj,a] of Object.entries(JXAK)){const c=sec.querySelector(`.jx-job[data-jx="${CSS.escape(kj)}"]`);if(!c){jxDraw();return}
    const [k,j]=kj.split('|'),p=jxParts(a,kj,j,k,true),o=jxPart.get(kj)||{};
    if(jxFrame(p)!==jxFrame(o)){jxDraw();return}     // a part came or went: the card's frame changes
    for(const n of ['ph','st','ev','im','cv'])if(p[n]!==o[n]){if(n==='cv'&&jxCvKeep(c.querySelector('[data-p="cv"]'),p.cv))continue;const e=c.querySelector(`[data-p="${n}"]`);if(e)e.innerHTML=p[n]}
    jxPart.set(kj,p);const w=c.querySelector('.jx-now');if(w)w.textContent=jxStage(a,j)}}
// an ended job's progress: asked once when its card is open; it is that run's only when its end is the row's time (within ten minutes)
const jxEp=t=>{const m=/^(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d)/.exec(t||'');return m?Date.UTC(+m[1],m[2]-1,+m[3],+m[4]-3,+m[5])/1000:NaN};
// (again: asked once more while its video or the video's narration is being made; the open video window takes what came)
function jxAsk(r,again){if(!JR_API||(!again&&r.id in JXAF))return;if(!again)JXAF[r.id]=0;
  fetch(`${JR_API}${r.is}-akis/${encodeURIComponent(r.key)}`,{cache:'no-store'}).then(q=>q.ok?q.json():null).then(a=>{
    JXAF[r.id]=a&&a.son&&Math.abs(a.bas_ts+(a.sure||0)-jxEp(r.t))<600?a:null;if(JXAF[r.id]&&(a.video==='hazirlaniyor'||jxVidW(a)))setTimeout(()=>jxAsk(r,1),a.video==='hazirlaniyor'?15000:8000);
    if(JXVW&&JXVW.id===r.id)jxVidDraw();
    if(!$('#v-jtest').hidden&&jxF.t==='a')jxDraw()}).catch(()=>{if(!again)JXAF[r.id]=null})}
// the analyst's ready comment (user's wish, 22.11.2026): the last Atlas test's (atlas_is.jira_yorum; every result, in the analysts' way of writing),
// editable; "Jira'ya yorum ekle" adds it to the item as the person, with the ticked pictures (POST test-yorum; stage and Assignee untouched).
// That it was added is kept with the run (yorum-eklendi.json), so every viewer sees it
const JXYO={},JXYT={hata:'Hata',gecti:'Geçti',kismi:'Kısmi',edilemedi:'Test edilemedi'};
// a fault's comment names the item's developers with "@" after the question (user's wish, 22.11.2026); the API makes a team member's "@Ad Soyad" a Jira mention
const jxYoDev=(k,t)=>{const x=typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===k),D=[].concat((x&&x.dev)||[]).filter(Boolean);
  return D.length?t.replace(/(Kontrol edebilir misin\?)(?![^\n]*@)/,`$1 ${D.map(n=>'@'+n).join(' ')}`):t};
function jxYo(r,a){const y=a&&a.yorum;if(r.is!=='test'||!y||!y.metin)return '';const id=esc(r.id),o=JXYO[r.id]||(JXYO[r.id]={t:y.tur==='hata'?jxYoDev(r.key,y.metin):y.metin,off:new Set()}),ek=y.eklendi;
  const G=(y.gorseller||[]).map(g=>({...g,ag:(a.gorseller||[]).find(x=>x.dosya===g.dosya)}));
  return `<div class="jx-box jx-yo"><h4>Analist yorumu <small>${esc(JXYT[y.tur]||'')}</small></h4>
    <textarea class="jx-yt" rows="${Math.min(9,o.t.split('\n').length+1)}" maxlength="4000" aria-label="Jira yorumu" oninput="jxYoT('${id}',this.value)">${esc(o.t)}</textarea>
    ${G.length?`<div class="jx-yg">${G.map(g=>`<label class="jx-yi"><input type="checkbox"${o.off.has(g.n)?'':' checked'} onchange="jxYoG('${id}',${g.n},this.checked)"><span>Görsel ${g.n}</span>${g.ag?jxImg('test',r.key,g.ag):''}</label>`).join('')}</div>`:''}
    <div class="jx-ya"><button type="button" class="lnk jr-act jx-yb" onclick="jxYoSend(this,'${id}','${esc(r.key)}')">${ek?'Yeniden ekle':'Jira\'ya yorum ekle'}</button><small class="jx-ys" role="status">${ek?`Jira'ya eklendi · ${esc(ek.ad)} · ${esc(ek.tarih)}`:''}</small></div></div>`}
function jxYoT(id,v){if(JXYO[id])JXYO[id].t=v}
function jxYoG(id,n,on){const o=JXYO[id];if(o){if(on)o.off.delete(n);else o.off.add(n)}}
function jxYoSend(b,id,k){const o=JXYO[id],a=JXAF[id],y=a&&a.yorum,s=b.parentNode.querySelector('.jx-ys');if(!o||!y)return;
  const msg=(t,e)=>{s.textContent=t;s.classList.toggle('err',!!e)};
  if(!o.t.trim()){msg('Yorum boş.',1);return}
  jrGiris(async L=>{b.disabled=true;msg('Jira\'ya yazılıyor.');let c=0,j={};
    try{const r=await fetch(JR_API+'test-yorum/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},
      body:JSON.stringify({metin:o.t,gorseller:(y.gorseller||[]).map(g=>g.n).filter(n=>!o.off.has(n))})});c=r.status;j=await r.json().catch(()=>({}))}
    catch(e){j={hata:'Atlas sunucusuna ulaşılamadı.'}}
    b.disabled=false;
    if(c!==200){if(j.giris)return jrGiris(()=>jxYoSend(b,id,k),j.hata);msg(j.hata||'Yorum eklenemedi.',1);return}
    y.eklendi=j.eklendi;b.textContent='Yeniden ekle';msg(`Jira'ya eklendi · ${j.eklendi.ad} · ${j.eklendi.tarih}`);if(typeof toast==='function')toast(`Yorum ${k} maddesine eklendi.`)})}
const jxRec=r=>((r.rec&&r.rec.items)||[]).map(i=>({madde:i[0],durum:i[1],kanit:i[2],...(i[3]?{ekran:i[3].ekran,neden:i[3].neden,aciklama:i[3].aciklama,kaynak:i[3].kaynak}:{})}));
// the steps' states as a row of small blocks in the heading of an ended test
const jxBar=A=>A.length?`<span class="jx-seg" role="img" aria-label="${A.filter(s=>s.durum==='gecti').length} / ${A.length} adım geçti" title="${A.filter(s=>s.durum==='gecti').length} / ${A.length} adım geçti">${A.map(s=>`<i style="--c:${(JXS[s.durum]||JXS.bekliyor)[1]}"></i>`).join('')}</span>`:'';
function jxTog(e,id){if(e.target.closest('a,button,select,input,.jr-kw,.jt-why'))return;if(jxOpen.has(id))jxOpen.delete(id);else jxOpen.add(id);jxDraw()}
// an ended job's card: the heading (item, job, state or result, the steps' blocks, time, length, PDF) opens the same body
function jxDone(r,x,pc,ctx){const open=jxOpen.has(r.id),a=JXAF[r.id]||null,rec=jxRec(r),A=a&&a.adimlar&&a.adimlar.length?a.adimlar:rec,J=JRJ[r.is];
  if(open&&ctx.newest.get(r.key+'|'+r.is)===r&&(r.is==='dok'||!r.src||/^atlas$/i.test(r.src)))jxAsk(r);
  const st=r.durum==='hata'?`<span class="jt-b" style="--c:#f87171">${J.fail}</span>`:r.durum==='durduruldu'?`<span class="jt-b" style="--c:#94a3b8">${J.stop}</span>`
    :r.is==='test'&&r.sonuc?jrTr(r.sonuc):'<span class="jt-b" style="--c:#4ade80">Bitti</span>';
  const sum=r.rec&&r.rec.summary||r.doc&&r.doc.summary||'',bd=()=>{const p=jxParts(a||{},r.id,r.is,r.key,false,rec);return jxBody(p,jxSum(r,A,sum)+jxYo(r,a))};
  // the card's actions in a line of their own under the heading (user's choice 2, 28.11.2026): Tekrar test et, Dokümantasyon, the Jira moves
  const act=`${r.is==='dok'&&(r.durum==='hata'||r.durum==='durduruldu')?jrBtn(r.key,r.is,'iste'):''}${ctx.again(r,x)}${ctx.dokB(r,x)}${r.is==='test'&&x&&ctx.newest.get(r.key+'|test')===r&&typeof jrMv==='function'?jrMv(x):''}`;
  return `<article class="jx-job jx-done${open?' open':''}" style="--pc:${pc}"><header class="jx-hd" onclick="jxTog(event,'${esc(r.id)}')" aria-expanded="${open}"><span class="jx-ch" aria-hidden="true">${open?'▾':'▸'}</span>
    ${jrKey(r.key,` class="jr-k" style="--kc:${pc}" title="Maddeler sekmesinde açılır"`)}<span class="jx-tt">${x?esc(x.title):''}</span>
    <span class="jx-is">${r.is==='dok'?'Dokümantasyon':'Test'}</span>${st}${r.is==='test'?jrEks(r.rec):''}${r.is==='test'?jxBar(A):''}<span class="jx-mt">${esc(jrDt(r.t))}${jrDk(r.dk)?` · ${jrDk(r.dk)}`:''}</span>${jrWho(r.who)}
    ${ctx.pdfC(r)}${r.is==='dok'&&x&&x.doc&&x.doc.pdf===r.pdf?jrOld(x):''}</header>${act.trim()?`<div class="jx-act">${act}</div>`:''}
    ${open?`<div class="jx-bd">${bd()}</div>`:''}</article>`}
// the sub-tab: the day in numbers (a result's number filters by it), the running jobs, then the ended ones, newest first
function jxAkis(L,rows,ctx){
  const today=new Date(Date.now()+3*36e5).toISOString().slice(0,10),run=L.filter(r=>r.durum==='calisiyor'),end=L.filter(r=>r.durum!=='calisiyor');
  const base=rows.filter(r=>r.durum!=='calisiyor'&&ctx.pass(r,1)),nR=k=>base.filter(r=>r.is==='test'&&r.sonuc===k).length,dk=base.filter(r=>r.is==='test'&&+r.dk>0).map(r=>+r.dk);
  const on=new Set(run.map(r=>r.key+'|'+r.is));     // a job watched here opens by itself when it ends (its newest row, once it no longer runs)
  for(const r of end)if(!on.has(r.key+'|'+r.is)&&jxSeen.delete(r.key+'|'+r.is))jxOpen.add(r.id);
  const tile=(n,l,c,k)=>k?`<button type="button" class="jx-tile${jxF.res===k?' on':''}" style="--c:${c}" data-jxr="${k}" aria-pressed="${jxF.res===k}"><b>${n}</b><span>${l}</span></button>`:`<div class="jx-tile" style="--c:${c}"><b>${n}</b><span>${l}</span></div>`;
  // only today's finished jobs show (user's wish, 21.11.2026); the earlier days open from the arrow under them
  const now=end.filter(r=>String(r.t||'').slice(0,10)===today),old=end.filter(r=>String(r.t||'').slice(0,10)!==today);
  const kj=r=>r.key+'|'+r.is;if(jxFocus&&!run.some(r=>kj(r)===jxFocus)&&!now.some(r=>kj(r)===jxFocus)&&old.some(r=>kj(r)===jxFocus))jxOld=true;     // a job opened from Maddeler shows even when it ended earlier
  const card=r=>(r.durum==='calisiyor'?jxRun:jxDone)(r,ctx.by[r.key],ctx.pk(r.key),ctx);
  return `<div class="jx-sum">${tile(run.length,'Çalışan iş','#38bdf8')}${tile(base.filter(r=>String(r.t||'').slice(0,10)===today).length,'Bugün biten','var(--app)')}
      ${['GECTI','KISMI','KALDI','TETKIK_EDILEMEDI'].map(k=>tile(nR(k),(JRTR[k]||[k])[0],JXS[{GECTI:'gecti',KISMI:'kismi',KALDI:'kaldi',TETKIK_EDILEMEDI:'edilemedi'}[k]][1],k)).join('')}
      ${tile(dk.length?jrDk(Math.round(dk.reduce((a,b)=>a+b,0)/dk.length)):'–','Ortalama test süresi','#c4b5fd')}</div>
    ${run.length?`<h3 class="jx-h">Çalışan işler <small>${run.length}</small></h3>${run.map(card).join('')}`:''}
    ${end.length?`<h3 class="jx-h">Bugün biten işler <small>${now.length}</small></h3>${now.length?now.map(card).join(''):'<p class="note">Bugün biten iş yok.</p>'}
      ${old.length?`<p class="jx-mr"><button type="button" class="lnk jx-old" id="jxold" aria-expanded="${jxOld}">${jxOld?'▴ Eski işleri gizle':`▾ Eski işler (${old.length})`}</button></p>`:''}
      ${jxOld?old.slice(0,jxMore).map(card).join('')+(old.length>jxMore?`<p class="jx-mr"><button type="button" class="lnk" id="jxmore">Daha eski ${Math.min(30,old.length-jxMore)} iş</button></p>`:''):''}`
      :run.length?'':`<p class="note">${rows.length?'Seçime uyan iş yok.':'Test ve dokümantasyon verisi yok.'}</p>`}`}
function jxAkisOn(sec){sec.querySelectorAll('[data-jxr]').forEach(b=>b.onclick=()=>{jxF.res=jxF.res===b.dataset.jxr?'':b.dataset.jxr;render()});
  if($('#jxmore'))$('#jxmore').onclick=()=>{jxMore+=30;jxDraw()};if($('#jxold'))$('#jxold').onclick=()=>{jxOld=!jxOld;jxMore=30;jxDraw()};
  if(jxFocus){const c=sec.querySelector(`.jx-job[data-jx="${CSS.escape(jxFocus)}"]`);jxFocus='';if(c)c.scrollIntoView({block:'nearest'})}}
// the live stream's progress: kept, the cells that show a job's stage are filled again, the open sub-tab's cards are patched
if(JR_API)liveOn('akis',o=>{if(!o||typeof o!=='object')return;const old=JXAK;JXAK=o;
  for(const kj of new Set([...Object.keys(old),...Object.keys(o)])){const [k,j]=kj.split('|');if(jxStage(old[kj],j)===jxStage(o[kj],j))continue;
    document.querySelectorAll(`.jr-tbs[data-k="${CSS.escape(k)}"][data-j="${j}"] .jx-go,tr[data-jx="${CSS.escape(kj)}"] .jx-go`).forEach(b=>b.textContent=jxStage(o[kj],j))}
  jxPatch()});
