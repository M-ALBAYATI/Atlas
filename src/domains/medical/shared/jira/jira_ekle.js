// ---------- Jira'ya ekle (16.11.2026): beside every test / documentation PDF chip (jrPdf) a button attaches that PDF to the item in Jira
// under the user's own Jira account. The login (Jira e-mail + the person's Atlassian API token) stays only in this browser, in two layers:
// localStorage (with navigator.storage.persist(); written only once Jira took the login) and the browser's password manager (the window is a real login form: username /
// current-password, so the browser offers to save it and fills it when localStorage is empty). It goes to the API's page call
// POST <atlas-api>jira-ekle/<KEY> as Authorization: Basic, which passes it to Jira for that one request and keeps nothing.
// The window opens on the first press (no login stored), when Jira refuses the login, and on a PDF already added from this browser
// (adding it again, or Girişimi unut). A page built without the API draws no button.
const JE_LS='atlas-jira-giris',JE_DONE='atlas-jira-ek';
const jeGet=k=>{try{return JSON.parse(localStorage.getItem(k)||'null')}catch(e){return null}};
const jeSet=(k,v)=>{try{v==null?localStorage.removeItem(k):localStorage.setItem(k,JSON.stringify(v))}catch(e){}};
const jeLogin=()=>{const o=jeGet(JE_LS);return o&&o.u&&o.t?o:null};
// the Jira e-mail: only the part before @ornek.com is typed (the domain is a fixed suffix in the field); a pasted full address is taken
// as it is. Under the field the person's name: the stored Jira name (GET /myself when the login is kept), else the team (jira_team.js), else
// ad.soyad as Ad Soyad
const JE_DOM='ornek.com',JE_DOMRE=new RegExp('@'+JE_DOM.replace(/\./g,'\\.')+'$','i');
const jeAscii=s=>String(s||'').replace(/[çÇ]/g,'c').replace(/[ğĞ]/g,'g').replace(/[ıIİ]/g,'i').replace(/[öÖ]/g,'o').replace(/[şŞ]/g,'s').replace(/[üÜ]/g,'u').toLowerCase();
const jeCap=s=>String(s||'').split(/\s+/).filter(Boolean).map(w=>w[0].toLocaleUpperCase('tr')+w.slice(1)).join(' ');
function jeWho(local,L){const l=jeAscii(local).replace(/@.*$/,'');if(!l)return '';
  if(L&&L.ad&&jeAscii(L.u).replace(/@.*$/,'')===l)return L.ad;
  const T=[...(typeof JT_ATLAS_TEST!=='undefined'?JT_ATLAS_TEST:[]),...(typeof JT_TEST!=='undefined'?JT_TEST:[]),...Object.keys(typeof JT_TITLES!=='undefined'?JT_TITLES:{})];
  for(const n of T){const w=jeAscii(n).split(/\s+/);if(w.length>1&&(w[0]+'.'+w.at(-1)===l||w.join('.')===l))return n===n.toLowerCase()?jeCap(n):n}
  return jeCap(l.split(/[._-]+/).join(' '))}
const jeFull=v=>{v=String(v||'').trim();return v.includes('@')?v:v?v+'@'+JE_DOM:''};
const jeLocal=v=>String(v||'').trim().replace(JE_DOMRE,'');
// the login rows of every Jira window (Jira'ya ekle, Testi başlat, UAT'a gönder): a real login form for the browser's password manager
const jeRows=L=>`<label class="bd-l" for="je-u">Jira e-postası</label><div class="je-em"><input id="je-u" name="username" type="text" inputmode="email" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="254" placeholder="ad.soyad" value="${esc(L?jeLocal(L.u):'')}"><span class="je-sx">@${JE_DOM}</span></div>
    <span></span><small class="je-hn"><b class="je-nm"></b><span>Jira, API anahtarını e-posta ile birlikte ister; kişinin kendi kurum e-postası girilir.</span></small>
    <label class="bd-l" for="je-p">API anahtarı</label><input id="je-p" name="password" type="password" autocomplete="current-password" maxlength="400" value="${esc(L?L.t:'')}">`;
const jeHow=open=>`<details class="je-how"${open?' open':''}><summary>Anahtar nasıl alınır?</summary><ol>
    <li><a href="https://id.atlassian.com/manage-profile/security/api-tokens" target="_blank" rel="noopener">id.atlassian.com › API tokens</a> sayfası açılır.</li>
    <li>Jira hesabıyla giriş yapılır.</li>
    <li>"Create API token" düğmesine basılır; bir ad (ör. Atlas) verilir, süre seçilir ve "Create"e basılır.</li>
    <li>"Copy" ile anahtar kopyalanır ve API anahtarı alanına yapıştırılır.</li>
    <li>E-posta, Jira'ya girilen kurum e-postasıdır.</li></ol></details>`;
// wires the rows: the suffix, the name line, the steps while the key is empty; get() -> {u,t}, or null with the field focused and the error shown
function jeWire(m,msg){const u=m.querySelector('#je-u'),p=m.querySelector('#je-p'),sx=m.querySelector('.je-sx'),nm=m.querySelector('.je-nm'),how=m.querySelector('.je-how');
  const sync=()=>{if(JE_DOMRE.test(u.value.trim()))u.value=jeLocal(u.value);
    sx.hidden=u.value.includes('@');nm.textContent=jeWho(u.value,jeLogin());if(how)how.open=!p.value};
  ['input','change'].forEach(e=>{u.addEventListener(e,sync);p.addEventListener(e,sync)});setTimeout(sync,400);sync();   // the browser may fill it a moment later
  return {u,p,sync,get(){const U=jeFull(u.value),T=p.value.trim();
    if(!/^[^\s@:]+@[^\s@:]+\.[^\s@:]+$/.test(U)||!/^[\x21-\x7e]+$/.test(U)){msg('Jira e-postası yazılmalı.',1);u.focus();return null}
    if(!/^[\x21-\x7e]{16,400}$/.test(T)){msg('API anahtarı yazılmalı.',1);p.focus();return null}return {u:U,t:T}}}}
const jeHdr=L=>({'Authorization':'Basic '+btoa(L.u+':'+L.t)});
// a login Jira took: kept in localStorage (asked to persist) with the person's Jira name (GET /myself through the API)
async function jeKeep(L,ad){const o0=jeLogin()||{},o={u:L.u,t:L.t,ad:ad||(o0.u===L.u?o0.ad:'')||''};jeSet(JE_LS,o);jgDraw();
  try{navigator.storage&&navigator.storage.persist&&navigator.storage.persist().catch(()=>{})}catch(e){}
  if(!ad)try{const r=await fetch(JR_API+'jira-ben',{method:'POST',cache:'no-store',headers:jeHdr(L)}),b=await r.json();if(r.ok&&b.ad&&(jeLogin()||{}).u===L.u){jeSet(JE_LS,{...o,ad:b.ad});jgDraw()}}catch(e){}}
// a window that only asks for the login (Testi başlat): checked with Jira (jira-ben), kept, then go(L) runs
function jeAuth(title,note,go,err){jeClose();const L=jeLogin(),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#" autocomplete="on">
  <div class="bd-hd"><b id="je-h">${esc(title)}</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd"><p class="je-nt je-lead">${esc(note)}</p><div class="bd-f">${jeRows(L)}</div>${jeHow(!L)}
  <p class="je-nt">Jira girişi yalnız bu tarayıcıda saklanır; Atlas sunucusu saklamaz.</p></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span><button type="button" class="lnk bd-no">İptal</button><button type="submit" class="lnk bd-go">Giriş yap</button></div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  const st=m.querySelector('.bd-st'),bt=m.querySelector('.bd-go'),msg=(t,e)=>{st.textContent=t;st.classList.toggle('err',!!e)},W=jeWire(m,msg);if(err)msg(err,1);
  m.onclick=e=>{if(e.target===m)jeClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=jeClose;
  m.querySelector('form').onsubmit=async e=>{e.preventDefault();const l=W.get();if(!l)return;bt.disabled=true;msg('Jira\'da doğrulanıyor.');
    let c=0,o={};try{const r=await fetch(JR_API+'jira-ben',{method:'POST',cache:'no-store',headers:jeHdr(l)});c=r.status;o=await r.json().catch(()=>({}))}catch(x){o={hata:'Atlas sunucusuna ulaşılamadı.'}}
    if(c!==200){bt.disabled=false;return msg(o.hata||'Jira girişi kabul edilmedi.',1)}
    jeKeep(l,o.ad);jeClose();go({...l,ad:o.ad})};
  (W.u.value?(W.p.value?bt:W.p):W.u).focus()}
// ---------- one Jira login check for the four actions (Testi başlat, Dokümantasyon, UAT'a gönder, Yazılımcıya geri gönder; user's decision,
// 16.11.2026): with a login the job runs; without one (or when Jira refused the stored one: err) the login window comes first, then the job.
// The API checks the login with Jira again on each of them (GET /myself). The sign-in box in the bars (Testler, Maddeler): name + Çıkış, or
// "Jira ile giriş"
function jrGiris(then,err){const L=jeLogin();if(L&&!err){if(then)then(L);return}
  jeAuth('Jira ile giriş','Testi başlat, Dokümantasyon, UAT\'a gönder, Yazılımcıya geri gönder ve Claude\'a sor kişinin Jira girişiyle yapılır.',L=>{jgDraw();if(then)then(L)},err)}
// the header's sign-in box (17.11.2026, user's pick): one pill: the Jira mark and the name, the Claude mark, the sign-out icon. A mark is lit in
// its own colour while that account is in use (Jira: signed in; Claude: the person's own key on), grey otherwise; the words are in the hints
const JG_JIRA='<svg class="jg-lg" viewBox="0 0 24 24" aria-hidden="true"><path d="M11.6 2.4 21.6 12.4a.9.9 0 0 1 0 1.2l-4.4 4.4-5.6-5.6-5.6 5.6-4.4-4.4a.9.9 0 0 1 0-1.2z" fill="currentColor" opacity=".55"/><path d="M11.6 7.4 17.2 13l-5.6 5.6L6 13z" fill="currentColor"/></svg>';
const JG_CLAUDE='<svg class="jg-lg" viewBox="0 0 24 24" aria-hidden="true"><g stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 2.8v6.4M12 14.8v6.4M2.8 12h6.4M14.8 12h6.4M5.5 5.5l4.5 4.5M14 14l4.5 4.5M18.5 5.5 14 10M10 14l-4.5 4.5"/></g></svg>';
const JG_OUT='<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></svg>';
const jgBox=()=>{if(jgDraw.c===undefined)jgDraw.c=jgSig();if(typeof JR_API==='undefined'||!JR_API)return '';const L=jeLogin();
  if(!L)return `<span class="jg-box"><button type="button" class="jg-in" onclick="jrGiris()" title="Testi başlat, Dokümantasyon, aşama taşıma ve Claude'a sor Jira girişiyle yapılır">${JG_JIRA}Jira ile giriş</button></span>`;
  return `<span class="jg-box jg-on"><span class="jg-j" title="Jira: ${esc(L.u)}">${JG_JIRA}<span class="jg-nm">${esc(L.ad||jeWho(L.u))}</span></span><i class="jg-sp" aria-hidden="true"></i>${typeof jcBtn==='function'?jcBtn():''}<i class="jg-sp" aria-hidden="true"></i><button type="button" class="jg-o" onclick="jgOut()" title="Çıkış: Jira girişi ve Claude anahtarı bu tarayıcıdan silinir" aria-label="Çıkış">${JG_OUT}</button></span>`};
function jgDraw(){document.querySelectorAll('.jg-box').forEach(e=>e.outerHTML=jgBox());
  const c=jgSig();if(jgDraw.c!==c&&typeof render==='function')render();jgDraw.c=c}     // unknown before (a tab without the box: Pano): drawn again too   // the move buttons and the Maddeler person picker come and go with the login
const jgSig=()=>(typeof jmCan==='function'&&jmCan())+'|'+!!jeLogin();     // the Claude button is redrawn with the box (jgDraw)
HOOK.ad=()=>{const L=jeLogin();return L?L.ad||jeWho(L.u):''};     // the Jira name for Bildir's Ad field (bildir.js): set and locked while logged in
// the sign-in box sits once in the header's top right (17.11.2026, user's decision; it was in the Testler / Maddeler / Pano bars)
// drawn after every script ran: jgBox reads consts declared further down (jeAtlasP); at load time it threw and the whole page stayed empty (17.11.2026)
setTimeout(()=>{const w=$('#pwho');if(w)try{w.innerHTML=jgBox()}catch(e){console.warn(e)}},0)
function jgOut(){jeSet(JE_LS,null);jeSet(JC_LS,null);jeSet(JC_ON,null);jgDraw();toast('Jira girişi ve Claude anahtarı bu tarayıcıdan silindi.')}
// ---------- Yorum ekle (16.11.2026, user's decision): under an item's comments, for people in the team whose title says Developer or Analist
// (jira_team.js JT_TITLES, the API's YORUM_TITLE rule; the API checks it again by accountId). Without a login the box shows and its button
// asks for the login first (jrGiris); with a login of someone else the box is not drawn. The comment goes to Jira as the person
// (POST <atlas-api>jira-yorum/<KEY>; lines, "- " bullets and "1. " numbers kept) and shows in the card at once (jira.js JR_YO)
const JR_YO_RE=/yazılım|analist/i,JR_YO_MAX=4000;
const jrYoCan=L=>{if(!L)return false;if(typeof JT_ATLAS_TAM!=='undefined'&&jeIn(L,JT_ATLAS_TAM))return true;return typeof jtTitle==='function'&&JR_YO_RE.test(jtTitle(L.ad||jeWho(L.u))||'')};
// "@" in the comment box: the team (jira_team.js) filtered as one types, in the shared dropdown list; the pick writes "@Ad Soyad", which the
// API turns into a real Jira mention (accountId by the rule of atlas_testers / team_users)
function jeTeam(){if(jeTeam.l)return jeTeam.l;const seen=new Set(),out=[];
  const add=n=>{const w=jeAscii(n).split(/\s+/),k=w[0]+' '+w.at(-1);if(w.length<2||seen.has(k))return;seen.add(k);out.push(n===n.toLowerCase()?jeCap(n):n)};
  [...(typeof JT_ATLAS_TEST!=='undefined'?JT_ATLAS_TEST:[]),...(typeof JT_TEST!=='undefined'?JT_TEST:[]),...Object.keys(typeof JT_TITLES!=='undefined'?JT_TITLES:{})].forEach(add);
  return jeTeam.l=out.sort((a,b)=>a.localeCompare(b,'tr'))}
function jeAtRe(){if(jeAtRe.r!==undefined)return jeAtRe.r;const L=jeTeam().map(n=>n.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).sort((a,b)=>b.length-a.length);
  return jeAtRe.r=L.length?new RegExp(`(^|[\\s(>])@(${L.join('|')})(?![\\wçğıöşüÇĞİÖŞÜ])`,'giu'):null}
function jeAtClose(){document.querySelectorAll('.jr-atl').forEach(l=>l.remove())}
function jeAtWire(ta){const box=ta.closest('.jr-yo');let L=[],on=0,q=null;
  const find=()=>{const s=ta.value.slice(0,ta.selectionStart),m=/(^|\s)@([^\s@]{0,24}(?: [^\s@]{0,24})?)$/.exec(s);return m?{at:s.length-m[2].length-1,q:m[2]}:null};
  const draw=()=>{jeAtClose();if(!q||!L.length)return;const l=document.createElement('div');l.className='fx-list jr-atl';l.setAttribute('role','listbox');
    L.forEach((n,i)=>{const it=document.createElement('div');it.className='fx-it'+(i===on?' on':'');it.setAttribute('role','option');it.textContent=n;it.onmousedown=e=>{e.preventDefault();pick(i)};l.appendChild(it)});
    l.style.top=(ta.offsetTop+ta.offsetHeight+4)+'px';box.appendChild(l)};
  const pick=i=>{const n=L[i];if(!n||!q)return;const v=ta.value,e=ta.selectionStart;ta.value=v.slice(0,q.at)+'@'+n+' '+v.slice(e);const c=q.at+n.length+2;ta.setSelectionRange(c,c);q=null;jeAtClose();ta.focus()};
  ta.addEventListener('input',()=>{q=find();if(!q){jeAtClose();return}const s=jeAscii(q.q);L=jeTeam().filter(n=>{const a=jeAscii(n);return !s||a.startsWith(s)||a.split(/\s+/).some(w=>w.startsWith(s))}).slice(0,8);on=0;draw()});
  ta.addEventListener('keydown',e=>{if(!q||!L.length||!box.querySelector('.jr-atl'))return;
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();on=(on+(e.key==='ArrowDown'?1:L.length-1))%L.length;draw()}
    else if(e.key==='Enter'||e.key==='Tab'){e.preventDefault();pick(on)}else if(e.key==='Escape'){e.stopPropagation();q=null;jeAtClose()}});
  ta.addEventListener('blur',()=>setTimeout(jeAtClose,150))}
['focusin','input'].forEach(ev=>document.addEventListener(ev,e=>{const t=e.target;if(t&&t.matches&&t.matches('.jr-yo textarea')&&!t.dataset.at){t.dataset.at='1';jeAtWire(t);if(ev==='input')t.dispatchEvent(new Event('input'))}}));
function jrYoBox(x){if(typeof JR_API==='undefined'||!JR_API)return '';const L=jeLogin();if(L&&!jrYoCan(L))return '';const k=esc(x.key);
  return `<div class="jr-yo" data-k="${k}"><textarea maxlength="${JR_YO_MAX}" rows="3" aria-label="Yorum" placeholder="Yorum; @ ile ekipten kişi seçilir, - ile başlayan satır madde, 1. ile başlayan satır numaralı liste olur"></textarea>
    <div class="jr-yof"><small class="jr-yost" role="status"></small><button type="button" class="lnk jr-yob" onclick="jrYo(this)">Yorum ekle</button></div></div>`}
function jrYo(b){const box=b.closest('.jr-yo'),k=box.dataset.k,ta=box.querySelector('textarea'),st=box.querySelector('.jr-yost'),t=ta.value.trim();
  const msg=(s,e)=>{st.textContent=s;st.classList.toggle('err',!!e)};
  if(!t){msg('Yorum yazılmalı.',1);ta.focus();return}
  jrGiris(async L=>{if(!jrYoCan(L)){msg('Yorum eklemek ekipte Developer ve Analist olanlara açıktır.',1);return}
    b.disabled=true;msg('Jira\'ya yazılıyor.');let c=0,o={};
    try{const r=await fetch(JR_API+'jira-yorum/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},body:JSON.stringify({metin:t})});c=r.status;o=await r.json().catch(()=>({}))}
    catch(e){o={hata:'Atlas sunucusuna ulaşılamadı.'}}
    b.disabled=false;
    if(c!==200){if(o.giris)return jrGiris(()=>jrYo(b),o.hata);msg(o.hata||'Yorum eklenemedi.',1);return}
    const nw=new Date();(JR_YO[k]=JR_YO[k]||[]).unshift([o.ad||L.ad||jeWho(L.u),o.tarih||'',t,`${String(nw.getHours()).padStart(2,'0')}:${String(nw.getMinutes()).padStart(2,'0')}`]);toast(`Yorum ${k} maddesine eklendi.`);
    const d=box.closest('details.jr-d[data-s=yo]'),x=typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===k);
    if(d&&x){const n=document.createElement('div');n.innerHTML=jrCms(x);const nd=n.firstElementChild;nd.open=true;d.replaceWith(nd)}})}
const jeDone=f=>(jeGet(JE_DONE)||{})[f]||'';
const jeKey=f=>(/^([A-Z][A-Z0-9]{1,15}-\d{1,7})-[\w.-]+\.pdf$/.exec(f||'')||[])[1]||'';
const JE_IC='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4M7.5 8.5 12 4l4.5 4.5M5 14v5h14v-5"/></svg>';
// the button after a PDF chip (jira.js jrPdf): "Jira'ya ekle", or "Jira'da ✓" once this browser added it
function jrJe(f){if(typeof JR_API==='undefined'||!JR_API||!jeKey(f))return '';const d=jeDone(f);
  return `<button type="button" class="lnk jr-act jr-je${d?' ok':''}" data-f="${esc(f)}" onclick="jeClick(this)" aria-label="${d?'Jira\'ya eklendi':'Jira\'ya ekle'}" title="${d?'Jira\'ya eklendi · '+esc(d):'Jira\'ya ekle'}">${JE_IC}<span>${d?'Jira\'da ✓':'Jira\'ya ekle'}</span></button>`}
// the name is in a <span>: Testler draws the button as an icon (green once added), the other views with its name
function jeMark(f,st){document.querySelectorAll('.jr-je').forEach(b=>{if(b.dataset.f!==f)return;const d=jeDone(f);b.disabled=st==='busy';b.classList.toggle('ok',!!d&&st!=='busy');b.classList.toggle('busy',st==='busy');
  b.innerHTML=st==='busy'?'<span>Ekleniyor</span>':`${JE_IC}<span>${d?'Jira\'da ✓':'Jira\'ya ekle'}</span>`;b.title=d?'Jira\'ya eklendi · '+d:'Jira\'ya ekle';b.setAttribute('aria-label',d?'Jira\'ya eklendi':'Jira\'ya ekle')})}
function jeClick(b){const f=b.dataset.f;if(!f||b.disabled)return;const L=jeLogin();
  if(L&&!jeDone(f))return jeSend(f,L,null);jeOpen(f)}
// one upload; m: the open window (its status line shows the error), else a toast
async function jeSend(f,L,m){const k=jeKey(f),st=m&&m.querySelector('.bd-st'),go=m&&m.querySelector('.bd-go');jeMark(f,'busy');
  if(st){st.classList.remove('err');st.textContent='Jira\'ya ekleniyor.'}if(go)go.disabled=true;
  let r,o={};try{if(!/^[\x21-\x7e]+$/.test(L.u+L.t))throw new Error('giriş');r=await fetch(JR_API+'jira-ekle/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','Authorization':'Basic '+btoa(L.u+':'+L.t)},body:JSON.stringify({pdf:f})});o=await r.json().catch(()=>({}))}
  catch(e){r=null}
  if(r&&r.ok){const D=jeGet(JE_DONE)||{},n=new Date();D[f]=`${String(n.getDate()).padStart(2,'0')}.${String(n.getMonth()+1).padStart(2,'0')}.${n.getFullYear()} ${String(n.getHours()).padStart(2,'0')}:${String(n.getMinutes()).padStart(2,'0')}`;
    jeSet(JE_DONE,D);jeMark(f);
    if(m){jeKeep(L);jeClose()}   /* kept once Jira took it; the form leaving the page lets the browser offer to save it */toast(o.gif?`PDF ve hareketli tekrar (GIF), ${k} maddesine eklendi.`:`PDF, ${k} maddesine eklendi.`);return}
  jeMark(f);const msg=r?(o.hata||'Jira\'ya eklenemedi (kod '+r.status+').'):'Atlas sunucusuna ulaşılamadı.';
  if(m){st.textContent=msg;st.classList.add('err');go.disabled=false;return}
  if(r&&o.giris){jeOpen(f);const s=$('#je .bd-st');if(s){s.textContent=msg;s.classList.add('err')}return}
  toast(msg)}
function jeClose(){const m=$('#je');if(m)m.remove();document.removeEventListener('keydown',jeEsc,true)}
function jeEsc(e){if(e.key==='Escape'){e.stopPropagation();jeClose()}}
function jeOpen(f){jeClose();const k=jeKey(f),L=jeLogin(),d=jeDone(f),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#" autocomplete="on">
  <div class="bd-hd"><b id="je-h">Jira'ya ekle</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd"><div class="bd-f">
    <span class="bd-l">Madde</span><span class="bd-sk">${esc(k)}</span>
    <span class="bd-l">Dosya</span><span class="bd-sk je-fn">${esc(f)}</span>
    ${d?`<span class="bd-l">Durum</span><span class="bd-sk je-ok">Bu tarayıcıdan ${esc(d)} tarihinde eklendi.</span>`:''}
    ${jeRows(L)}
  </div>${jeHow(!L)}
  <p class="je-nt">Jira girişi yalnız bu tarayıcıda saklanır; Atlas sunucusu saklamaz.</p></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span>${L?'<button type="button" class="lnk je-un">Girişimi unut</button>':''}<button type="button" class="lnk bd-no">İptal</button><button type="submit" class="lnk bd-go">${d?'Yeniden ekle':L?'Ekle':'Kaydet ve ekle'}</button></div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  const F=m.querySelector('form'),st0=m.querySelector('.bd-st'),W=jeWire(m,(t,e)=>{st0.textContent=t;st0.classList.toggle('err',!!e)}),u=W.u,p=W.p;
  m.onclick=e=>{if(e.target===m)jeClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=jeClose;
  const un=m.querySelector('.je-un');if(un)un.onclick=()=>{jeSet(JE_LS,null);jeSet(JC_LS,null);jeSet(JC_ON,null);u.value='';p.value='';un.remove();W.sync();jgDraw();m.querySelector('.bd-go').textContent=d?'Yeniden ekle':'Kaydet ve ekle';
    const st=m.querySelector('.bd-st');st.classList.remove('err');st.textContent='Giriş bu tarayıcıdan silindi.';u.focus()};
  F.onsubmit=e=>{e.preventDefault();st0.classList.remove('err');const l=W.get();if(l)jeSend(f,l,m)};
  (u.value?(p.value?m.querySelector('.bd-go'):p):u).focus()}
// ---------- Jira'da ilerlet (16.11.2026, user's decision): Testler > Maddeler, an item in Test: UAT'a gönder (Assignee: who opened the item)
// and Yazılımcıya geri gönder (Assignee: its developer; an optional note goes to the item as a comment), with the same Jira login. The
// window names the item, the stage it goes to and the new Assignee (any of the team can be picked) before anything is written; the API
// reads the transition from Jira (POST <atlas-api>jira-gecis/<KEY>) and writes only after the person's press. Developers is never written.
const JM={uat:{b:'UAT\'a gönder',h:'UAT\'a gönder'},geri:{b:'Yazılımcıya geri gönder',h:'Yazılımcıya geri gönder'}};
const JM_DONE={};                                             // key -> what was done on this page (the row shows it until the data has the new stage)
// only the people who test with Atlas (jira_team.js JT_ATLAS_TEST; user's decision, 16.11.2026) see the two buttons: the stored login's Jira
// name (else the e-mail's name) is matched on its first and last word. The API checks it again by accountId. On each button the default
// Assignee in brackets (Reporter for UAT, the first developer for geri), read from Jira for the drawn rows in one call (jira-varsayilan)
const jeAtlasP=()=>[...(typeof JT_ATLAS_TEST!=='undefined'?JT_ATLAS_TEST:[]),...(typeof JT_ATLAS_TAM!=='undefined'?JT_ATLAS_TAM:[])];   // Atlas testers and the full-rights people
const jeIn=(L,list)=>{if(!L)return false;const w=jeAscii(L.ad||jeWho(L.u)).split(/\s+/);return list.some(n=>{const v=jeAscii(n).split(/\s+/);return v[0]===w[0]&&v.at(-1)===w.at(-1)})};
function jmCan(){const L=jeLogin();if(!L)return false;const w=jeAscii(L.ad||jeWho(L.u)).split(/\s+/);
  return jeAtlasP().some(n=>{const v=jeAscii(n).split(/\s+/);return v[0]===w[0]&&v.at(-1)===w.at(-1)})}
const JM_AD={},JM_ASKED=new Set();
// the name on a move button (user's decisions, 16.11.2026): uat = who opened the item, unless that is its current Assignee (the API leaves it
// out) or the signed-in person, who never gets the item from their own press; geri = always the item's developer (Developers, else its last
// developer), even the signed-in one. No such person: "(kişi seç)" and the window asks for one (the API checks it too)
const jmWho=(k,j)=>{const a=JM_AD[k];if(!a)return null;const n=a[j]||'',L=jeLogin(),me=L&&(L.ad||jeWho(L.u));return n&&!(j==='uat'&&me&&jeSame(n,me))?n:'kişi seç'};
const jmNm=(k,j)=>{const n=jmWho(k,j);return n?` (${n!=='kişi seç'&&typeof jrRoleN==='function'?jrRoleN(n):esc(n)})`:''};     // the name in its role's colour (jira_test_tab.js)
function jmFill(){clearTimeout(jmFill.t);jmFill.t=setTimeout(async()=>{const L=jeLogin();if(!L)return;
  const ks=[...new Set([...document.querySelectorAll('.jm-row[data-k]')].map(r=>r.dataset.k))].filter(k=>!JM_ASKED.has(k)).slice(0,100);if(!ks.length)return;
  ks.forEach(k=>JM_ASKED.add(k));
  try{const r=await fetch(JR_API+'jira-varsayilan',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},body:JSON.stringify({keys:ks})});
    if(!r.ok){ks.forEach(k=>JM_ASKED.delete(k));return}Object.assign(JM_AD,await r.json())}catch(e){ks.forEach(k=>JM_ASKED.delete(k));return}
  document.querySelectorAll('.jm-row[data-k] .jm-b').forEach(b=>{const s=b.querySelector('.jm-nm'),n=jmWho(b.closest('.jm-row').dataset.k,b.dataset.j);if(s)s.innerHTML=jmNm(b.closest('.jm-row').dataset.k,b.dataset.j)})},60)}
function jrMv(x){if(typeof JR_API==='undefined'||!JR_API||!x||x.status!=='Test'||!jmCan())return '';const k=esc(x.key);
  if(JM_DONE[x.key])return `<div class="jm-row" data-k="${k}"><small class="jm-ok">${esc(JM_DONE[x.key])}</small></div>`;
  if(!JM_AD[x.key])jmFill();
  return `<div class="jm-row" data-k="${k}">${Object.keys(JM).map(j=>`<button type="button" class="lnk jr-act jm-b jm-n" data-j="${j}" onclick="jmOpen('${k}','${j}')">${JM[j].b}<span class="jm-nm">${jmNm(x.key,j)}</span></button>`).join('')}</div>`}
const jmCall=(k,L,b)=>fetch(JR_API+'jira-gecis/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','Authorization':'Basic '+btoa(L.u+':'+L.t)},body:JSON.stringify(b)})
  .then(r=>r.json().catch(()=>({})).then(o=>[r.status,o]),()=>[0,{hata:'Atlas sunucusuna ulaşılamadı.'}]);
// the ready comment (user's choice A, 21.11.2026): when the item's last Atlas test found a fault, the API sends a short comment in the analysts'
// own way of writing (taslak; atlas_is.jira_yorum) and its screenshots. It fills the box, still editable; the screenshots are ticked under it
// ("[Görsel n]" in the text is where each goes; an unticked one is left out). Nothing goes to Jira before the press
function jmDraft(m,k,o){const n=m.querySelector('#jm-n');if(!n||!o.taslak)return;
  if(!n.value.trim()){n.value=o.taslak;n.style.height=Math.min(240,n.scrollHeight+4)+'px'}   /* the whole comment shows at once */
  if(o.uslup==='elif'){   /* Elif's way: the developer picked above is named with "@" after the question (codemap_api.YORUM_USLUP) */
    const at=()=>{const s=m.querySelector('#jm-a'),nm=s&&s.value?(s.selectedOptions[0]||{}).textContent.replace(/\s*\(.*\)\s*$/,'').trim():'';
      n.value=n.value.replace(/(Kontrol edebilir misin\?)(?: @[^\n]*)?$/m,nm?`$1 @${nm}`:'$1')};
    setTimeout(at,0);m.addEventListener('change',e=>{if(e.target&&e.target.id==='jm-a')at()})}
  n.placeholder='';const gl=m.querySelector('.jm-gl'),gs=m.querySelector('.jm-gs'),G=o.gorseller||[];if(!G.length)return;gl.hidden=gs.hidden=false;
  gs.innerHTML=G.map(g=>`<label class="jm-g"><input type="checkbox" value="${+g.n}" checked><span class="jm-gi" data-f="${esc(g.dosya)}"></span><span>Görsel ${+g.n}</span></label>`).join('');
  gs.querySelectorAll('.jm-gi').forEach(s=>fetch(`${JR_API}test-gorsel/${encodeURIComponent(k)}/${encodeURIComponent(s.dataset.f)}`,{cache:'no-store'})
    .then(r=>r.ok?r.blob():Promise.reject()).then(b=>new Promise((ok,no)=>{const f=new FileReader();f.onload=()=>ok(f.result);f.onerror=no;f.readAsDataURL(b)}))
    .then(u=>{const i=new Image();i.alt='';i.src=u;s.appendChild(i)},()=>{s.textContent='görsel açılamadı'}))}
function jmOpen(k,j){const L=jeLogin();if(!L)return jrGiris(()=>jmOpen(k,j));jeClose();const x=typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===k),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box jm-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#" autocomplete="on">
  <div class="bd-hd"><b id="je-h">${JM[j].h}</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd"><div class="bd-f">
    <span class="bd-l">Madde</span><span class="bd-sk je-fn">${esc(k)}${x?' · '+esc(x.title):''}</span>
    <span class="bd-l">Aşama</span><span class="bd-sk jm-st">Test → …</span>
    <label class="bd-l" for="jm-a">Yeni Assignee</label><select id="jm-a" class="jm-sel" disabled><option>Jira'dan okunuyor</option></select>
    ${j==='geri'?'<label class="bd-l" for="jm-n">Yorum</label><textarea id="jm-n" rows="3" maxlength="4000" placeholder="İsteğe bağlı; maddeye yorum olarak yazılır"></textarea><span class="bd-l jm-gl" hidden>Görsel</span><div class="jm-gs" hidden></div>':''}
  </div><p class="je-nt">İşlem kişinin kendi Jira hesabıyla yapılır; Developers alanı değişmez.</p></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span><button type="button" class="lnk bd-no">İptal</button><button type="submit" class="lnk bd-go" disabled>${JM[j].b}</button></div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  let sel=m.querySelector('#jm-a');const F=m.querySelector('form'),st=m.querySelector('.bd-st'),go=m.querySelector('.bd-go');
  m.onclick=e=>{if(e.target===m)jeClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=jeClose;
  let info=null;const msg=(t,err)=>{st.textContent=t;st.classList.toggle('err',!!err)};
  async function load(){const l=L;go.disabled=true;msg('Jira\'dan okunuyor.');const [c,o]=await jmCall(k,l,{hedef:j});if(!$('#je')||m!==$('#je'))return;
    if(c!==200){if(o.giris)return jrGiris(()=>jmOpen(k,j),o.hata||'Jira girişi kabul edilmedi.');return msg(o.hata||'Jira\'dan okunamadı.',1)}
    info=o;m.querySelector('.jm-st').textContent=`${o.durum||'Test'} → ${o.hedef||'?'}`;if(j==='geri')jmDraft(m,k,o);
    const ns=document.createElement('select');ns.id='jm-a';ns.className='jm-sel';ns.innerHTML=(o.varsayilan?'':'<option value="" selected>Kişi seçilmedi</option>')+o.kisiler.slice().sort((a,b)=>String(a[1]).localeCompare(String(b[1]),'tr')).map(([a,n])=>`<option value="${esc(a)}"${a===o.varsayilan?' selected':''}>${esc(n)}${a===o.varsayilan?(j==='uat'?' (maddeyi açan)':' (yazılımcı)'):''}</option>`).join('');
    ns.disabled=!o.izin;(sel.closest('.fx')||sel).replaceWith(ns);sel=ns;   /* a new select: the shared dropdown (fxSel) dresses it with its options */
    const pick=()=>{go.disabled=!o.izin||!sel.value};sel.addEventListener('change',pick);
   go.textContent=JM[j].b;pick();msg(o.izin?(o.varsayilan?'':(o.kisiler.length?(j==='uat'?'Atanacak kişi seçilmeli; madde kendinize atanamaz.':'Maddenin yazılımcısı bulunamadı; atanacak kişi seçilmeli.'):'Atanabilecek kişi yok.')):o.neden,!o.izin);if(o.izin)setTimeout(()=>{const fb=sel.closest('.fx');(fb&&fb.querySelector('.fx-btn')||go).focus()},30)}
  F.onsubmit=async e=>{e.preventDefault();if(go.disabled)return;
    if(!info)return;if(!sel.value){msg('Atanacak kişi seçilmeli.',1);return}
    go.disabled=true;sel.disabled=true;msg('Jira\'ya yazılıyor.');const n=m.querySelector('#jm-n');
    const gs=[...m.querySelectorAll('.jm-g input:checked')].map(i=>+i.value);
    const [c,o]=await jmCall(k,L,{hedef:j,yap:true,atanan:sel.value,not:n?n.value:'',gorseller:gs});
    if(c===200){JM_DONE[k]=`${o.hedef} aşamasına gönderildi · ${o.atanan}`;jeClose();toast(`${k}: ${o.hedef} aşamasına taşındı, Assignee ${o.atanan}.`);
      document.querySelectorAll(`.jm-row[data-k="${k}"]`).forEach(r=>r.outerHTML=jrMv({key:k,status:'Test'}));return}
    msg(o.hata||'Jira\'ya yazılamadı.',1);if(!/taşındı/.test(o.hata||'')){go.disabled=false;sel.disabled=false}};
  load()}
// ---------- Maddeler by the signed-in person (16.11.2026): Bana atanan (Assignee now), Yer aldığım (Assignee now or before: the assignee
// history jira_times.js h; or named in Developer / Analist / Tester), Tümü. With a Jira login the tab opens on Bana atanan, or on the person's
// own last choice kept in this browser (atlas-jira-kim); a link carries a changed choice (me=). Without a login: Tümü, the picker is not drawn.
// Filtreleri temizle goes back to the person's default. A key clicked elsewhere is shown whoever has it (jira.js). Testler > Maddeler has the
// same three at the top of its Kişi list, above the people who test with Atlas (jira_test_tab.js)
const JE_KIM='atlas-jira-kim',JR_KIM=[['ben','Bana atanan'],['gec','Yer aldığım'],['tum','Tümü']];
const jrKimDef=()=>{const v=jeGet(JE_KIM);return JR_KIM.some(k=>k[0]===v)?v:'ben'};
const jrKim=(m=jrF.me)=>jeLogin()?(JR_KIM.some(k=>k[0]===m)?m:jrKimDef()):'tum';     // m: the tab's own choice (Maddeler jrF.me, Testler jxF.me)
const jeSame=(a,b)=>{const f=s=>jeAscii(s).trim().split(/\s+/),x=f(a),y=f(b);return !!x[0]&&x[0]===y[0]&&x.at(-1)===y.at(-1)};
function jrKimOk(x,m){const k=jrKim(m);if(k==='tum')return true;const L=jeLogin(),me=L.ad||jeWho(L.u),is=n=>!!n&&jeSame(n,me);
  if(is(x.assignee))return true;if(k==='ben')return false;const t=typeof JIRA_T!=='undefined'&&JIRA_T[x.key];
  return (t&&t.h||[]).some(is)||[].concat(x.dev||[],x.analyst||[]).some(is)||is(x.test)}
const jrKimSel=()=>jeLogin()?`<select id="jrkim" aria-label="Kişi">${JR_KIM.map(([v,t])=>fo(v,t,jrKim())).join('')}</select>`:'';
document.addEventListener('change',e=>{if(e.target&&e.target.id==='jrkim'){jrF.me=e.target.value;jeSet(JE_KIM,jrF.me);render()}});
// ---------- the person's own Claude account (user's decision, 16.11.2026; optional): Testi başlat and Dokümantasyon then run on the server with the
// person's own Claude key (claude setup-token), from the person's own usage. The key stays only in this browser (localStorage, removed with the
// Jira login: Çıkış, Girişimi unut); it goes in X-Atlas-Claude with the job's request only, and the server keeps it in memory for that one job.
// "Kendi Claude hesabımla" (atlas-claude-kullan, on by default) shows only when a key is kept: in the test plan window and on the bar's
// Claude button (the window). Without a key, or switched off, the server's account runs the job as before
const JC_LS='atlas-claude-anahtar',JC_ON='atlas-claude-kullan',JC_RE=/^[A-Za-z0-9_-]{20,400}$/;
const jcKey=()=>{const o=jeGet(JC_LS);return o&&typeof o.t==='string'&&JC_RE.test(o.t)?o.t:''};
const jcOn=()=>!!jcKey()&&jeGet(JC_ON)!==false;
const jcHdr=()=>jcOn()?{'X-Atlas-Claude':jcKey()}:{};
const jcSet=v=>{jeSet(JC_ON,!!v);jgDraw();document.querySelectorAll('.jc-sw input').forEach(i=>i.checked=jcOn())};
// the switch (the plan window, the Claude window): only with a key kept
const jcSw=()=>jcKey()?`<label class="fm-sw jc-sw" title="Test kişinin kendi Claude hesabıyla, kendi kullanım hakkından çalışır"><input type="checkbox" onchange="jcSet(this.checked)"${jcOn()?' checked':''}><span class="tr"></span>Kendi Claude hesabımla</label>`:'';
const jcBtn=()=>{const k=jcKey(),on=jcOn(),t=k?(on?'Claude: kişinin kendi hesabı (anahtar kayıtlı, açık)':'Claude: sunucunun hesabı (anahtar kayıtlı, kapalı)'):'Claude: sunucunun hesabı. İsteğe bağlı: test ve dokümantasyon kişinin kendi Claude hesabıyla çalışır';
  return `<button type="button" class="jg-c${on?' on':''}" onclick="jcOpen()" title="${t}" aria-label="${t}">${typeof JG_CLAUDE!=='undefined'?JG_CLAUDE:''}<span>Claude</span></button>`};
function jcOpen(){jeClose();const k=jcKey(),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box jc-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#" autocomplete="off">
  <div class="bd-hd"><b id="je-h">Kendi Claude hesabım</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd"><p class="je-nt je-lead">İsteğe bağlıdır. Anahtar girilirse Testi başlat ve Dokümantasyon sunucuda kişinin kendi Claude hesabıyla, kendi kullanım hakkından çalışır. Anahtar yoksa sunucunun hesabı kullanılır.</p>
  ${k?`<p class="jc-ok">Anahtar bu tarayıcıda kayıtlı.</p>${jcSw()}`:`<details class="je-how" open><summary>Anahtar nasıl alınır?</summary><ol>
    <li>Klavyede <b>Windows</b> tuşuna basılır, <b>PowerShell</b> yazılır ve <b>Windows PowerShell</b> açılır. Açılan koyu pencere komut yazılan yerdir (terminal).</li>
    <li>Claude Code bu bilgisayarda kurulu değilse önce şu komut kopyalanır, PowerShell penceresine sağ tıklanarak yapıştırılır ve <b>Enter</b>'a basılır.
      Kurulum bitince PowerShell kapatılıp yeniden açılır. Kuruluysa bu adım atlanır. Claude aboneliği gerekir.<div class="jc-cmd"><code>irm https://claude.ai/install.ps1 | iex</code><button type="button" class="mx-cp">Kopyala</button></div></li>
    <li>Şu komut kopyalanır, PowerShell'e yapıştırılır ve <b>Enter</b>'a basılır:<div class="jc-cmd"><code>claude setup-token</code><button type="button" class="mx-cp">Kopyala</button></div></li>
    <li>Tarayıcıda Claude sayfası açılır: Claude hesabıyla giriş yapılır ve <b>Authorize</b> (izin ver) düğmesine basılır.</li>
    <li>PowerShell'e dönülür. <b>Your OAuth token</b> satırının altında, <b>sk-ant-oat01-</b> ile başlayan sarı renkli uzun metin çıkar. Anahtar budur:
      <div class="jc-term" aria-hidden="true"><span class="ok">✓ Long-lived authentication token created successfully!</span><br>Your OAuth token (valid for 1 year):<br><span class="tk">sk-ant-oat01-</span><span class="jc-mask">gizli</span><br><span class="dim">Store this token securely. You won't be able to see it again.</span></div></li>
    <li>Sarı metnin tamamı fareyle seçilir, sağ tıklanarak (ya da Ctrl C ile) kopyalanır ve aşağıdaki alana yapıştırılır. Anahtar bir yıl geçerlidir;
      şifre gibidir, kimseyle paylaşılmaz ve ekran görüntüsüne alınmaz.</li></ol></details>
  <div class="bd-f"><label class="bd-l" for="jc-t">Claude anahtarı</label><input id="jc-t" type="password" autocomplete="off" spellcheck="false" maxlength="400"></div>`}
  <p class="je-nt">Anahtar yalnız bu tarayıcıda durur; Atlas sunucusu saklamaz, yalnız bu kişinin başlattığı test ve dokümantasyon için o işin süresince kullanır. Geçersizse iş açık bir mesajla durur; sunucunun hesabına geçilmez.</p></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span>${k?'<button type="button" class="lnk jc-del">Anahtarı sil</button>':''}<button type="button" class="lnk bd-no">${k?'Kapat':'İptal'}</button>${k?'':'<button type="submit" class="lnk bd-go">Kaydet</button>'}</div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  const st=m.querySelector('.bd-st'),msg=(t,e)=>{st.textContent=t;st.classList.toggle('err',!!e)},t=m.querySelector('#jc-t');
  m.onclick=e=>{if(e.target===m)jeClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=jeClose;
  m.querySelectorAll('.mx-cp').forEach(b=>b.onclick=()=>{copyText(b.previousElementSibling.textContent).catch(()=>{});b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1200)});
  const del=m.querySelector('.jc-del');if(del)del.onclick=()=>{jeSet(JC_LS,null);jeSet(JC_ON,null);jgDraw();jeClose();toast('Claude anahtarı bu tarayıcıdan silindi.')};
  m.querySelector('form').onsubmit=e=>{e.preventDefault();if(!t)return;const v=t.value.trim();
    if(!JC_RE.test(v)){msg(v?'Anahtarın tamamı yapıştırılmalı (boşluksuz).':'Claude anahtarı yapıştırılmalı.',1);t.focus();return}
    jeSet(JC_LS,{t:v});jeSet(JC_ON,true);try{navigator.storage&&navigator.storage.persist&&navigator.storage.persist().catch(()=>{})}catch(e){}
    jgDraw();jeClose();toast('Claude anahtarı kaydedildi: test ve dokümantasyon kişinin kendi hesabıyla çalışır.')};
  (t||m.querySelector('.bd-no')).focus()}
// ---------- Pano: the person moves their own item one stage on or back (user's decision, 17.11.2026), as on Jira's board. The buttons show only
// on a card assigned to the signed-in person; the API checks the Assignee with Jira again and takes the nearest stage Jira opens to that
// account (jira-asama). Only the stage changes
const jpMine=x=>{const L=typeof JR_API!=='undefined'&&JR_API&&jeLogin();if(!L||!x.assignee)return false;return jeSame(x.assignee,L.ad||jeWho(L.u))};
const jpMv=x=>jpMine(x)?`<div class="jp-mv" role="group" aria-label="Aşama"><button type="button" class="jp-mb" onclick="jpMove('${esc(x.key)}','geri')" title="Önceki aşamaya taşı">◀ Geri</button><i aria-hidden="true">&amp;</i><button type="button" class="jp-mb" onclick="jpMove('${esc(x.key)}','ileri')" title="Sonraki aşamaya taşı">İleri ▶</button></div>`:'';
async function jpCall(k,L,b){try{const r=await fetch(JR_API+'jira-asama/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json',...jeHdr(L)},body:JSON.stringify(b)});
  let o={};try{o=await r.json()}catch(e){}return [r.status,o]}catch(e){return [0,{hata:'Sunucuya ulaşılamadı.'}]}}
function jpMove(k,yon){const L=jeLogin();if(!L)return jrGiris(()=>jpMove(k,yon));jeClose();const x=typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===k),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#">
  <div class="bd-hd"><b id="je-h">${yon==='ileri'?'Sonraki aşamaya taşı':'Önceki aşamaya taşı'}</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd"><div class="bd-f"><span class="bd-l">Madde</span><span class="bd-sk je-fn">${esc(k)}${x?' · '+esc(x.title):''}</span>
    <span class="bd-l">Aşama</span><span class="bd-sk jm-st">${esc(x?x.status:'')} → …</span></div><p class="je-nt">İşlem kişinin kendi Jira hesabıyla yapılır; yalnız aşama değişir.</p></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span><button type="button" class="lnk bd-no">İptal</button><button type="submit" class="lnk bd-go" disabled>Taşı</button></div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  const st=m.querySelector('.bd-st'),go=m.querySelector('.bd-go'),msg=(t,e)=>{st.textContent=t;st.classList.toggle('err',!!e)},live=()=>$('#je')===m;
  m.onclick=e=>{if(e.target===m)jeClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=jeClose;
  (async()=>{msg('Jira\'dan okunuyor.');const [c,o]=await jpCall(k,L,{yon});if(!live())return;
    if(c!==200){if(o.giris)return jrGiris(()=>jpMove(k,yon),o.hata);return msg(o.hata||'Jira\'dan okunamadı.',1)}
    m.querySelector('.jm-st').textContent=`${o.durum} → ${o.hedef}`;msg('');go.disabled=false;go.focus()})();
  m.querySelector('form').onsubmit=async e=>{e.preventDefault();if(go.disabled)return;go.disabled=true;msg('Jira\'ya yazılıyor.');
    const [c,o]=await jpCall(k,L,{yon,yap:true});if(!live())return;
    if(c!==200){msg(o.hata||'Jira\'ya yazılamadı.',1);if(o.giris)jrGiris(()=>jpMove(k,yon),o.hata);return}
    if(x){x.status=o.hedef;if(typeof JIRA_T!=='undefined'){const d=new Date(),s=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;(JIRA_T[k]=JIRA_T[k]||{}).s=s}}
    jeClose();toast(`${k}: ${o.onceki} → ${o.hedef}`);render()}}
