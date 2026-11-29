// ---------- Test planı (16.11.2026): Testi başlat opens this window first (jira.js jrAsk). The server writes a short plan (POST test-plan/<KEY>,
// server/test_plan.py: role, screen and menu path, 3-8 steps, what cannot be tested, test data); the analyst edits it, writes a scenario and
// approves it, and only then the test starts with it (test-iste {plan, senaryo}); the test's Claude tests by it and the report shows it with
// who approved it and when. "Planı atla, hemen test et" starts the test as before (with the scenario, without a plan). Layout A (user's choice):
// the Jira windows' frame (#je, jeClose), steps as a table. The plan and its edits are kept for the item while the page is open (TPK)
const TPK={};
// the Test planı switch (Testler bar; user's decision, 22.11.2026): on, Testi başlat opens this window; off, the test starts at once without a plan.
// The choice is the person's own, kept in this browser (on unless turned off)
const tpOn=()=>lsGet('atlas.testPlan')!=='0';
const tpSw=()=>`<label class="fm-sw tp-sw" title="Açıkken Testi başlat önce test planı penceresini açar; kapalıyken test plansız, hemen başlar"><input type="checkbox" onchange="lsSet('atlas.testPlan',this.checked?'1':'0')"${tpOn()?' checked':''}><span class="tr"></span>Test planı</label>`;
const tpRow=(c,a,b,n)=>`<tr><td class="tp-n">${n||''}</td><td><textarea rows="1" maxlength="300" aria-label="${c[0]}">${esc(a||'')}</textarea></td><td><textarea rows="1" maxlength="${c[2]}" aria-label="${c[1]}">${esc(b||'')}</textarea></td><td><button type="button" class="bd-x tp-del" aria-label="Satırı sil" title="Satırı sil">✕</button></td></tr>`;
const TPC={st:['Yapılacak','Beklenen',300],ed:['Kısım','Neden',200]};
const tpTab=(id,c,rows,num)=>`<table class="tp-t" data-t="${id}"><thead><tr><th>${num?'#':''}</th><th>${c[0]}</th><th>${c[1]}</th><th></th></tr></thead><tbody>${rows.map((r,i)=>tpRow(c,r[0],r[1],num?i+1:'')).join('')}</tbody></table>`;
// the two boxes of a row are as tall as the taller one
const tpFit1=t=>{t.style.height='auto';t.style.height=t.scrollHeight+2+'px'};
const tpFit=tr=>{const a=[...tr.querySelectorAll('textarea')];a.forEach(t=>t.style.height='auto');const h=Math.max(...a.map(t=>t.scrollHeight+2));a.forEach(t=>t.style.height=h+'px')};
const tpNum=t=>t.querySelectorAll('tbody tr').forEach((r,i)=>{const n=r.querySelector('.tp-n');if(n&&t.dataset.t==='st')n.textContent=i+1});
function tpOpen(b,k){if(typeof jeClose==='function')jeClose();const x=typeof JIRA!=='undefined'&&JIRA.items.find(i=>i.key===k),m=document.createElement('div');m.id='je';
  m.innerHTML=`<form class="bd-box je-box tp-box" role="dialog" aria-modal="true" aria-labelledby="je-h" method="post" action="#">
  <div class="bd-hd"><b id="je-h">${esc(k)} · Test planı</b><button type="button" class="bd-x" aria-label="Kapat" title="Kapat">✕</button></div>
  <div class="je-bd">${x?`<p class="tp-ti">${esc(x.title)}</p>`:''}<div class="tp-bd"></div>
    <div class="tp-sen"><label class="bd-l" for="tp-s">Senaryo</label><textarea id="tp-s" rows="3" maxlength="3000" placeholder="İsteğe bağlı: plana eklenecek test adımları, her satıra bir adım"></textarea></div></div>
  <div class="bd-ft"><button type="button" class="lnk tp-skip" title="Plan kullanılmaz; test hemen başlar">Planı atla, hemen test et</button>${typeof jcSw==='function'?jcSw():''}<span class="bd-st" role="status"></span>
    <button type="button" class="lnk bd-no">İptal</button><button type="submit" class="lnk bd-go" disabled>Planı onayla ve testi başlat</button></div></form>`;
  document.body.appendChild(m);document.addEventListener('keydown',jeEsc,true);
  const F=m.querySelector('form'),bd=m.querySelector('.tp-bd'),st=m.querySelector('.bd-st'),go=m.querySelector('.bd-go'),sen=m.querySelector('#tp-s');
  const msg=(t,err)=>{st.textContent=t;st.classList.toggle('err',!!err)},live=()=>$('#je')===m;
  const C=TPK[k]||(TPK[k]={});sen.value=C.sen||'';
  // the plan as the window shows it now (the analyst's edits); empty rows are left out
  const read=()=>{if(!C.plan)return null;const v=s=>(m.querySelector(s)||{}).value||'',R=id=>[...bd.querySelectorAll(`.tp-t[data-t="${id}"] tbody tr`)].map(r=>[...r.querySelectorAll('textarea')].map(t=>t.value.trim())).filter(r=>r[0]);
    return {rol:v('#tp-rol').trim(),ekran:v('#tp-ek').trim(),yol:v('#tp-yol').trim(),adimlar:R('st').map(([a,b])=>({is:a,beklenen:b})),edilemez:R('ed').map(([a,b])=>({kisim:a,neden:b})),veri:v('#tp-veri').split('\n').map(s=>s.trim()).filter(Boolean)}};
  const keep=()=>{C.sen=sen.value;const p=read();if(p)C.plan=p};
  const close=()=>{keep();jeClose()};
  m.onclick=e=>{if(e.target===m)close()};m.querySelector('.bd-x').onclick=m.querySelector('.bd-no').onclick=close;
  const draw=p=>{const ed=p.edilemez||[];
    bd.innerHTML=`<div class="bd-f tp-f"><label class="bd-l" for="tp-rol">Rol</label><input id="tp-rol" maxlength="40" value="${esc(p.rol||'')}">
      <label class="bd-l" for="tp-ek">Ekran</label><input id="tp-ek" maxlength="200" value="${esc(p.ekran||'')}">
      <label class="bd-l" for="tp-yol">Menü yolu</label><input id="tp-yol" maxlength="300" value="${esc(p.yol||'')}"></div>
    <div class="tp-h"><b>Adımlar</b><button type="button" class="lnk tp-add" data-t="st">+ Adım ekle</button></div>${tpTab('st',TPC.st,(p.adimlar||[]).map(a=>[a.is,a.beklenen]),1)}
    <div class="tp-h"><b>Test edilemeyecek</b><button type="button" class="lnk tp-add" data-t="ed">+ Ekle</button></div>${tpTab('ed',TPC.ed,ed.map(a=>[a.kisim,a.neden]),0)}
    <div class="tp-h"><label for="tp-veri"><b>Test verisi</b></label></div><textarea id="tp-veri" class="tp-veri" rows="1" maxlength="2400" placeholder="Her satıra bir veri">${esc((p.veri||[]).join('\n'))}</textarea>
    <p class="tp-re"><button type="button" class="lnk tp-new">Planı yeniden hazırla</button></p>`;
    bd.querySelectorAll('.tp-t').forEach(t=>{t.classList.toggle('tp-e0',!t.querySelector('tbody tr'));t.querySelectorAll('tbody tr').forEach(tpFit)});tpFit1(bd.querySelector('.tp-veri'));
    go.disabled=false;msg('');
    // measured again when the window's width changes (a page drawn while hidden measures 0 px)
    let w0=bd.clientWidth;if(window.ResizeObserver)new ResizeObserver(()=>{if(bd.clientWidth&&bd.clientWidth!==w0){w0=bd.clientWidth;bd.querySelectorAll('.tp-t tbody tr').forEach(tpFit);tpFit1(bd.querySelector('.tp-veri'))}}).observe(bd)};
  bd.oninput=e=>{const r=e.target.closest('.tp-t tr');if(r)tpFit(r);else if(e.target.classList.contains('tp-veri'))tpFit1(e.target)};
  bd.onclick=e=>{const d=e.target.closest('.tp-del'),a=e.target.closest('.tp-add');
    if(d){const t=d.closest('table');d.closest('tr').remove();tpNum(t);t.classList.toggle('tp-e0',!t.querySelector('tbody tr'));return}
    if(a){const t=bd.querySelector(`.tp-t[data-t="${a.dataset.t}"]`),tb=t.querySelector('tbody');tb.insertAdjacentHTML('beforeend',tpRow(TPC[a.dataset.t],'','',a.dataset.t==='st'?tb.children.length+1:''));t.classList.remove('tp-e0');tb.lastElementChild.querySelector('textarea').focus();return}
    if(e.target.closest('.tp-new')){C.plan=null;load()}};
  async function load(){if(C.plan)return draw(C.plan);go.disabled=true;const t0=Date.now();
    bd.innerHTML='<p class="tp-wait"><span class="tp-sp" aria-hidden="true"></span>Plan hazırlanıyor <span class="tp-clk">0 sn</span></p>';msg('');
    const tk=setInterval(()=>{const c=bd.querySelector('.tp-clk');if(!c||!live())return clearInterval(tk);c.textContent=Math.round((Date.now()-t0)/1000)+' sn'},1000);
    const L=jeLogin();let c=0,o={};
    try{const r=await fetch(JR_API+'test-plan/'+encodeURIComponent(k),{method:'POST',cache:'no-store',headers:jeHdr(L)});c=r.status;o=await r.json().catch(()=>({}))}catch(e){o={hata:'Atlas sunucusuna ulaşılamadı.'}}
    clearInterval(tk);if(!live())return;
    if(c===200&&o.plan&&(o.plan.adimlar||[]).length){C.plan=o.plan;draw(o.plan);return}
    if(o.giris){keep();return jrGiris(()=>tpOpen(b,k),o.hata)}
    bd.innerHTML=`<p class="tp-wait tp-err">${esc(o.hata||'Plan hazırlanamadı.')}</p><p class="tp-re"><button type="button" class="lnk tp-new">Yeniden dene</button></p>`;msg('')}
  F.onsubmit=e=>{e.preventDefault();if(go.disabled)return;const p=read();
    if(!p||!p.adimlar.length){msg('Planda en az bir adım olmalı.',1);return}
    C.plan=p;C.sen=sen.value;jeClose();jrAsk(b,k,'test','iste',{plan:p,...(sen.value.trim()?{senaryo:sen.value.trim()}:{})})};
  m.querySelector('.tp-skip').onclick=()=>{keep();jeClose();jrAsk(b,k,'test','iste',sen.value.trim()?{senaryo:sen.value.trim()}:{})};
  load()}
