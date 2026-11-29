// ---------- Bildir (15.11.2026): a header button opens a window in the middle of the page: name (remembered in this browser), kind
// (Hata / Geliştirme isteği), description, and a switch for the open tab's picture (the visible part, the PNG export's own xCanvas / xCrop,
// shown small). The tab and the address (#v=...) go with it. Sent to the API's page call POST <atlas-api>bildir; the server keeps it and
// mails it to the user; the page lists nothing. A page built without the API (local copy) has no Bildir. One header button with Rapor
// (17.11.2026): it opens Rapor; a Rapor | Bildir switch at the top of both windows goes from one to the other (rbSw). With a Jira login (HOOK.ad: the
// person's Jira name) the name is that name and cannot be changed (user's decision, 17.11.2026).
const BD_API=((document.querySelector('meta[name="atlas-api"]')||{}).content||'').replace(/^\/\*API\*\/$/,'');
const bdGet=k=>{try{return localStorage.getItem('atlas-bd-'+k)||''}catch(e){return ''}},bdSet=(k,v)=>{try{localStorage.setItem('atlas-bd-'+k,v)}catch(e){}};
let bdPng=null,bdBusy=false,bdKime='';
// the Rapor | Bildir switch of the two windows' headers; drawn only when both are there (Rapor: HOOK.rapor, Bildir: the API)
const rbBoth=()=>!!BD_API&&typeof HOOK.rapor==='function';
const rbSw=on=>`<div class="fm-vw rb-sw" role="group" aria-label="Pencere">${[['rapor','Rapor'],['bildir','Bildir']].map(([k,l])=>`<button type="button" class="${on===k?'on':''}" aria-pressed="${on===k}" onclick="rbGo('${k}')">${l}</button>`).join('')}</div>`;
function rbGo(k){if(k==='bildir'){if($('#bd'))return;if(typeof rpClose==='function')rpClose();bdOpen()}else{if($('#rp'))return;bdClose();HOOK.rapor()}}
const bdJn=()=>{try{return typeof HOOK.ad==='function'?String(HOOK.ad()||'').trim():''}catch(e){return ''}};
const BD_NOMAIL='E-posta ayarı yok; bildirim sunucuda saklanır.';
function bdTab(){const g=document.body.dataset.app||'';return [(typeof XAPP!=='undefined'&&XAPP[g])||g,xTab()].filter(Boolean).join(' › ')}
// the visible part of the open tab, at most 1600 px wide (a smaller file; enough to see what is meant)
async function bdShot(){const sec=xSec();if(!sec)return null;let c=xCrop(await xCanvas(sec),sec);
  if(c.width>1600){const o=document.createElement('canvas');o.width=1600;o.height=Math.max(1,Math.round(c.height*1600/c.width));o.getContext('2d').drawImage(c,0,0,o.width,o.height);c=o}
  return c.toDataURL('image/png')}
function bdClose(){const m=$('#bd');if(m)m.remove();bdPng=null;document.removeEventListener('keydown',bdKey,true);$('#trp')?.focus()}
function bdKey(e){if(e.key==='Escape'&&!bdBusy){e.stopPropagation();bdClose()}}
async function bdOpen(){if($('#bd'))return bdClose();const m=document.createElement('div'),jn=bdJn();m.id='bd';
  m.innerHTML=`<div class="bd-box" role="dialog" aria-modal="true" aria-label="Bildir"><div class="bd-hd">${rbBoth()?rbSw('bildir'):'<b>Bildir</b>'}<button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="bd-bd"><div class="bd-f">
    <label class="bd-l" for="bd-ad">Ad</label><input id="bd-ad" type="text" maxlength="60" autocomplete="name" value="${esc(jn||bdGet('ad'))}"${jn?' readonly title="Jira girişindeki ad"':''}>
    <span class="bd-l">Tür</span><div class="fm-vw bd-tur" role="group" aria-label="Tür"><button type="button" data-t="hata" class="on">Hata</button><button type="button" data-t="gelistirme">Geliştirme isteği</button></div>
    <label class="bd-l" for="bd-ac">Açıklama</label><textarea id="bd-ac" rows="6" maxlength="4000"></textarea>
    <span class="bd-l">Sekme</span><span class="bd-sk">${esc(bdTab())}</span>
    <span class="bd-l">Kime</span><span class="bd-sk bd-km">${esc(bdKime||'…')}</span></div>
  <div class="bd-g"><label class="fm-sw"><input type="checkbox" id="bd-sw" checked><span class="tr"></span>Ekran görüntüsü ekle</label><div class="bd-pv"><span class="bd-pm">Görüntü alınıyor.</span></div></div></div>
  <div class="bd-ft"><span class="bd-st" role="status"></span><button type="button" class="lnk bd-no">İptal</button><button type="button" class="lnk bd-go">Gönder</button></div></div>`;
  document.body.appendChild(m);document.addEventListener('keydown',bdKey,true);
  m.onclick=e=>{if(e.target===m&&!bdBusy)bdClose()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=()=>{if(!bdBusy)bdClose()};
  m.querySelectorAll('.bd-tur button').forEach(b=>b.onclick=()=>m.querySelectorAll('.bd-tur button').forEach(x=>x.classList.toggle('on',x===b)));
  const sw=m.querySelector('#bd-sw'),pv=m.querySelector('.bd-pv');sw.onchange=()=>pv.classList.toggle('off',!sw.checked);
  bdWho();
  m.querySelector('.bd-go').onclick=bdSend;(jn||bdGet('ad')?m.querySelector('#bd-ac'):m.querySelector('#bd-ad')).focus();
  try{const u=await bdShot();if(!$('#bd'))return;bdPng=u;pv.innerHTML=u?`<img alt="Açık sekmenin görüntüsü">`:'<span class="bd-pm">Görüntü alınamadı.</span>';if(u)pv.querySelector('img').src=u}
  catch(e){console.warn(e);if($('#bd'))pv.innerHTML='<span class="bd-pm">Görüntü alınamadı.</span>'}}
async function bdSend(){const m=$('#bd');if(!m||bdBusy)return;const st=m.querySelector('.bd-st'),go=m.querySelector('.bd-go');
  const ad=bdJn()||m.querySelector('#bd-ad').value.trim(),ac=m.querySelector('#bd-ac').value.trim(),tur=(m.querySelector('.bd-tur button.on')||{}).dataset?.t||'hata',img=m.querySelector('#bd-sw').checked;
  st.classList.remove('err');if(!ad){st.textContent='Ad yazılmalı.';st.classList.add('err');m.querySelector('#bd-ad').focus();return}
  if(!ac){st.textContent='Açıklama yazılmalı.';st.classList.add('err');m.querySelector('#bd-ac').focus();return}
  if(img&&!bdPng){st.textContent='Görüntü hazırlanıyor; birkaç saniye sonra gönderilebilir.';return}
  if(!bdJn())bdSet('ad',ad);bdBusy=true;go.disabled=true;st.textContent='Gönderiliyor.';
  try{const r=await fetch(BD_API+'bildir',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ad,tur,aciklama:ac,sekme:bdTab(),adres:location.href,goruntu:img?bdPng:''})});
    const o=await r.json().catch(()=>({}));if(!r.ok)throw new Error(o.hata||('HTTP '+r.status));
    bdBusy=false;bdClose();toast('Bildirim gönderildi.');tfb($('#trp'),'ok','Gönderildi ✓')}
  catch(e){bdBusy=false;go.disabled=false;st.textContent='Gönderilemedi: '+e.message;st.classList.add('err')}}
// who it goes to is read once, already when the pointer comes over the button (the picture keeps the page busy for a moment after the click)
function bdWho(){if(bdWho.p)return bdWho.p;return bdWho.p=fetch(BD_API+'bildir',{cache:'no-store'}).then(r=>r.ok?r.json():{}).catch(()=>({})).then(o=>{bdKime=o.kime||BD_NOMAIL;const k=$('#bd .bd-km');if(k)k.textContent=bdKime})}
{const b=$('#trp');if(b&&BD_API)b.addEventListener('pointerenter',bdWho,{once:true})}
