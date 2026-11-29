// ---------- CM "Dış bağlantılar" tab, second view "Açılan dış ekranlar" (dxc, #disekran). Lives in its own file so cm.js / bridge.js stay
// untouched; loaded after core/bridge.js. The tab button (shell.html brc) carries data-also="dxc"; both views get the same switch, first in their filter panel.
const xsSw=cur=>`<span class="fm-vw xs-sw" role="group" aria-label="Görünüm">${[['brc','Servis bağlantıları','Sunucudan sunucuya çağrılar (HTTP, SOAP, DB link)'],['dxc','Açılan dış ekranlar','CM ekranlarından açılan dış sistem ekranları (popup, iframe, yeni sekme)']].map(([v,t,h])=>`<button type="button" data-fv="${v}" class="${v===cur?'on':''}" title="${h}">${t}</button>`).join('')}</span>`;
// ---------- Dış ekranlar: screens CM opens that are not its own (D.XS, domains/medical/cm/code/extscreens.py + data/ext_screens.json):
// which system, from which CM screen / button (and its condition), how (popup, iframe, new tab), where the address comes from, what goes to it
let XS=null;onData('cm',()=>{XS=D.XS||null});     // D.XS comes with CM's data file
const xsF={q:'',s:'',off:false},xsOpen={};
const xsC=s=>(XS&&XS.sys[s]||['#90a4ae'])[0];
const xsT=x=>[x.sys,x.name,x.how,x.url,x.src,x.note||'',...x.params,...x.at.map(a=>`${a.screen} ${a.label} ${a.cond} ${a.f}`)].join(' ');
const xsOff=x=>x.at.every(a=>a.off);
function cmExt(){
  const sec=$('#v-dxc');
  if(!XS||!XS.S){sec.innerHTML='<p class="note">Dış ekran verisi yok.</p>';return}
  const q=lc(xsF.q.trim()),sys=Object.keys(XS.sys),si=s=>{const i=sys.indexOf(s);return i<0?99:i};
  const S=XS.S.slice().sort((a,b)=>si(a.sys)-si(b.sys)||a.name.localeCompare(b.name,'tr'));
  const M=XS.M||[];
  const xs=S.filter(x=>(!xsF.s||x.sys===xsF.s)&&(xsF.off||!xsOff(x))&&(!q||qHit(q,xsT(x))));
  const ms=M.filter(m=>(!xsF.s||m.sys===xsF.s)&&(!q||qHit(q,`${m.sys} ${m.label} ${m.url} ${m.src} ${m.note}`)));
  const cnt=s=>S.filter(x=>x.sys===s&&(xsF.off||!xsOff(x))).length+M.filter(m=>m.sys===s).length;
  const nPl=S.reduce((n,x)=>n+x.at.filter(a=>!a.off).length,0),nOff=S.filter(xsOff).length;
  const place=a=>`<tr class="${a.off?'xs-off':''}"><td><b>${esc(a.screen)}</b></td><td>${esc(a.label)}</td><td>${a.cond?esc(a.cond):'<span class="n">—</span>'}${a.off?' <span class="kb xs-k">kapalı</span>':''}</td><td><code class="xs-f${a.ok?'':' xs-miss'}" title="${a.ok?'':'kalıp kodda bulunamadı'}">${esc(a.f.replace(/^CM\/AtlasPlus\.Web\//,''))}</code></td></tr>`;
  const body=x=>`<dl class="me-dl xs-dl"><dt>Adres</dt><dd><code>${esc(x.url)}</code></dd><dt>Adres nereden</dt><dd>${esc(x.src)}</dd>
      <dt>Nasıl açılır</dt><dd>${esc(x.how)}</dd>${x.params.length?`<dt>Giden parametreler</dt><dd>${x.params.map(p=>`<span class="xs-p">${esc(p)}</span>`).join(' ')}</dd>`:''}
      ${x.note?`<dt>Not</dt><dd>${esc(x.note)}</dd>`:''}</dl>
    <table class="me-tb xs-tb"><thead><tr><th>CM ekranı</th><th>Buton / menü</th><th>Şart</th><th>Kod</th></tr></thead><tbody>${x.at.filter(a=>xsF.off||!a.off||xsOff(x)).map(place).join('')}</tbody></table>`;
  sec.innerHTML=`<div class="bar">${xsSw('dxc')}<input type="text" id="xsq" placeholder="Sistem, ekran, buton, adres, parametre ya da anahtar ara…" value="${esc(xsF.q)}">
    <span class="fm-vw xs-sy" role="group" aria-label="Sistem">${[['','Hepsi'],...sys.filter(cnt).map(s=>[s,s])].map(([k,l])=>`<button type="button" data-xs="${esc(k)}" class="${xsF.s===k?'on':''}"${k?` style="--sc:${xsC(k)}" title="${esc(XS.sys[k][1])}"`:''}>${esc(l)} (${k?cnt(k):S.filter(x=>xsF.off||!xsOff(x)).length+M.length})</button>`).join('')}</span>
    <label class="sm-meta"><input type="checkbox" id="xsoff"${xsF.off?' checked':''}> Kapalı olanları göster (${nOff})</label>${clrBtn('xsclr')}</div>
    <p class="note me-g"><b>${S.length} dış ekran</b> · ${nPl} açılış yeri · ana menüde ${M.length} CM dışı modül</p>
    ${xs.map(x=>{const open=q?xs.length<=10:!!xsOpen[x.id],c=xsC(x.sys),na=x.at.filter(a=>!a.off).length;return `<details class="sm-sec xs-k" data-k="${esc(x.id)}" style="--sc:${c}"${open?' open':''}><summary><span class="kb xs-sys" style="color:${c};border-color:${c}">${esc(x.sys)}</span><b>${esc(x.name)}</b><span class="kb">${esc(x.how)}</span><span class="n">${na?`${na} yerden`:'kapalı'} · ${esc([...new Set(x.at.map(a=>a.screen))].slice(0,3).join(', '))}${new Set(x.at.map(a=>a.screen)).size>3?' …':''}</span>${xsOff(x)?'<span class="kb xs-k">kapalı</span>':''}</summary>${open?`<div class="xs-b">${body(x)}</div>`:''}</details>`}).join('')||(ms.length?'':'<p class="note">Uyan dış ekran yok.</p>')}
    ${ms.length?`<h3 class="xs-h">Ana menüdeki CM dışı modüller</h3><table class="me-tb xs-tb"><thead><tr><th>Sistem</th><th>Menü</th><th>Adres</th><th>Kaynak</th><th>Profil</th><th>Not</th></tr></thead><tbody>${ms.map(m=>`<tr><td><span class="kb xs-sys" style="color:${xsC(m.sys)};border-color:${xsC(m.sys)}">${esc(m.sys)}</span></td><td><b>${esc(m.label)}</b></td><td><code>${esc(m.url)}</code></td><td><code>${esc(m.src)}</code></td><td>${esc(m.prof.join(', '))}</td><td class="n">${esc(m.note)}</td></tr>`).join('')}</tbody></table><p class="note">Menü kaydı: <code>CEKIRDEK_PROFIL.SC_MODUL</code> (MODUL_URL), profil şartı <code>SC_PROFIL_MODUL</code>; modül aynı sekmede açılır.</p>`:''}`;
  typed('xsq',v=>xsF.q=v);
  sec.querySelectorAll('[data-xs]').forEach(b=>b.onclick=()=>{xsF.s=b.dataset.xs;render()});
  $('#xsoff').onchange=e=>{xsF.off=e.target.checked;render()};
  $('#xsclr').onclick=()=>{Object.assign(xsF,{q:'',s:'',off:false});render()};
  sec.querySelectorAll('details.xs-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(xsOpen[k]===d.open)return;xsOpen[k]=d.open;if(d.open&&!d.querySelector('.xs-b'))render()});
}

GRP.dxc='cm';VIEWS.dxc=cmExt;SHORT['#disekran']='dxc';
{const _brc=VIEWS.brc;VIEWS.brc=()=>{_brc();const b=$('#v-br .bar');if(b&&!b.querySelector('.xs-sw'))(b.querySelector(':scope>.fb-r1')||b).insertAdjacentHTML('afterbegin',xsSw('brc'))}}
HOOK.ck.push(add=>{if(!XS||!XS.S)return;for(const x of XS.S){const to=()=>{Object.assign(xsF,{q:'',s:'',off:xsOff(x)});xsOpen[x.id]=true;go('dxc')};
  add('Dış ekran',x.name,`${x.sys} · ${x.how}`,to);for(const a of x.at)add('Dış ekran açılışı',`${a.screen} → ${x.name}`,`${a.label}${a.off?' · kapalı':''}`,to)}
  for(const m of XS.M||[])add('Dış ekran (ana menü)',m.label,`${m.sys} · ${m.url}`,()=>{Object.assign(xsF,{q:m.label,s:'',off:false});go('dxc')})});
HOOK.state.dxc=()=>({q:xsF.q,xs:xsF.s,xo:xsF.off});
HOOK.load.dxc=(g,n,b)=>Object.assign(xsF,{q:g('q'),s:g('xs'),off:b('xo')});
