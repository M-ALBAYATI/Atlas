// ---------- En çok kullanılan ekranlar: CM screens (SCRS of cm.js) ranked by use × performance weight, with what each needs.
// Use: CMU.P (data/cm_usage.js, python codemap.py cm-usage fetch|build) = T_CALL_LOG calls / avg / p95 per procedure, shared out over the
// screens whose opening reaches it; without it an estimate from the UI map (how many places open the screen, how deep it is).
// Weight: static signals from the Ekran ⇄ Tablo data (opening requests, procedures, tables, repeated / looped calls, big and db-link
// tables, file size) plus p95 and T_LOGS errors. Priority by rank: top 15 % Acil, next 35 % Orta, the rest Düşük.
let CU=null;onData('cm',()=>{CU=typeof CMU!=='undefined'?CMU:null});
const cuF={q:'',pr:'',svc:'',src:''},cuOpen={};
const CU_PR=[['a','Acil gerekli','#f87171'],['o','Orta seviye','#fb8c00'],['d','Düşük','#43a047']];
// a p95 is coloured by the two limits the priority score uses: over 1000 ms red, over 300 ms amber, else as the text around it
const cuMs=v=>v>1000?' style="color:#f87171"':v>300?' style="color:#fbbf24"':'';
const cuKey=p=>D.P[p].replace(/ \(.*$/,'').toUpperCase(),cuPn=p=>D.P[p].replace(/ \(.*$/,'');
let CUR=null;onData('cm',()=>{CUR=null});
function cuRows(){
  if(CUR)return CUR;
  const U=(CU&&CU.P)||{},E=(CU&&CU.E)||{},B=(CU&&CU.B)||{},F=(CU&&CU.F)||{};
  const loopSet=new Set(((CU&&CU.L)||[]).map(x=>x[0]+'|'+x[1]));
  // UI map: per view the nodes that open it (all CM presets), the shallowest one's depth from the main menu and the services they need
  const nv=new Map();
  for(const [pk,P] of Object.entries(NV.presets||{})){if(P.app)continue;const n=P.n||[];
    n.forEach((a,i)=>{const v=a[4];if(!v||!/\.cshtml$/.test(v))return;let d=0,j=a[2];const sv=new Set((a[7]||[]).filter(c=>c[0]!=='!'));
      while(j>=0&&j!=null&&d<30){d++;for(const c of (n[j][7]||[]))if(c[0]!=='!')sv.add(c);j=n[j][2]}
      const o=nv.get(v)||{n:0,d:99,svc:new Set(),pk,i};o.n++;if(d<o.d)Object.assign(o,{d,pk,i});sv.forEach(c=>o.svc.add(c));nv.set(v,o)})}
  const big=t=>{const n=D.T[t];return B[n]?B[n]:/(_ALL|_DETAY)$/.test(n)?-1:0};
  const procs=a=>[...new Set(a.flatMap(i=>acts[i].ps))];
  const R=SCRS.map(s=>{
    const ld=[...new Set(s.pr.filter(p=>p[2]&1).map(p=>p[1]))],all=[...new Set(s.pr.map(p=>p[1]))];
    const lp=procs(ld),ap=procs(all),lt=new Set(lp.flatMap(p=>(D.pt[p]||[]).map(x=>x[0])));
    const cnt=new Map();for(const p of s.pr)cnt.set(p[1],(cnt.get(p[1])||0)+1);
    const rep=[...cnt].filter(([,c])=>c>1);
    const loops=s.pr.filter(p=>loopSet.has(p[0]+'|'+D.A[p[1]][0])).map(p=>[p[0],p[1]]);
    const bigs=[],dbl=[];
    for(const p of ap)for(const [t] of (D.pt[p]||[])){const n=D.T[t];if(n.includes('@'))dbl.push([p,t]);else if(big(t))bigs.push([p,t,big(t),lp.includes(p)])}
    const kb=s.fs.reduce((x,f)=>x+(F[f]||0),0),nv_=nv.get(s.v);
    const us=ap.map(p=>[p,U[cuKey(p)]]).filter(x=>x[1]);
    const err=ap.reduce((x,p)=>x+(E[cuKey(p)]||0),0);
    return {s,ld,all,lp,ap,lt,rep,loops,bigs,dbl,kb,nv:nv_,us,err,svc:nv_?[...nv_.svc]:[]}});
  // a procedure's calls are shared out over the screens whose opening reaches it
  const k=new Map();for(const r of R)for(const p of r.lp)k.set(p,(k.get(p)||0)+1);
  for(const r of R){const uu=r.us.filter(([p])=>r.lp.includes(p));
    r.use=Math.round(uu.reduce((x,[p,u])=>x+u[0]/k.get(p),0));
    r.p95=r.us.reduce((x,[,u])=>Math.max(x,u[2]),0);r.open=uu.reduce((x,[,u])=>x+u[1],0);
    r.est=r.nv?r.nv.n*10/Math.max(1,r.nv.d):0;
    const sw=[],add=(v,t)=>{if(v>0)sw.push([v,t]);return v};
    r.w=1+add(.5*Math.max(0,r.ld.length-3),'açılış isteği')+add(.15*Math.min(30,r.lp.length),'açılış prosedürü')+add(.04*Math.min(50,r.lt.size),'açılış tablosu')+add(.7*r.rep.length,'tekrar eden çağrı')
      +add(2*Math.min(3,r.loops.length),'döngüde çağrı')+add(.8*Math.min(4,r.bigs.filter(b=>b[3]).length),'büyük tablo (açılış)')+add(.6*Math.min(3,r.dbl.length),'db-link')
      +add(Math.min(2,r.kb/400),'dosya boyutu')+add(r.p95>1000?2:r.p95>300?1:0,'p95 süre')+add(Math.min(1.5,Math.log10(1+r.err)/2),'hata');
    r.sw=sw.sort((a,b)=>b[0]-a[0])}
  // usage rank 0..1 (percentile); a screen with no logged procedure gets its estimate rank, scaled under the logged ones
  const rank=f=>{const v=R.map(f).sort((a,b)=>a-b);return x=>{const i=v.findIndex(y=>y>=x);return v.length>1?i/(v.length-1):1}};
  const hasUse=R.some(r=>r.use>0),ru=rank(r=>r.use),re=rank(r=>r.est);
  for(const r of R){r.real=hasUse&&r.use>0;r.u=r.real?ru(r.use):hasUse?.4*re(r.est):re(r.est);r.score=+((.3+.7*r.u)*r.w).toFixed(2)}
  R.sort((a,b)=>b.score-a.score);
  // colour runs from red (top) through orange to green (bottom) by rank; pct = score against the top screen, share = part of all logged use
  const tot=R.reduce((x,r)=>x+r.use,0)||1,top=R[0]?R[0].score||1:1;
  R.forEach((r,i)=>{r.rank=i+1;r.pr=i<R.length*.15?'a':i<R.length*.5?'o':'d';
    r.pct=Math.round(100*r.score/top);r.share=r.use*100/tot});
  return CUR=R;
}
// "Şunlar lazım": concrete items from the signals, most specific first
function cuNeeds(r){
  const A=i=>`<code>${esc(D.A[i][0])}</code>`,P=p=>`<code>${esc(cuPn(p))}</code>`,T=t=>`<code>${esc(D.T[t])}</code>`,fn=f=>`<code>${esc(f.split('/').pop())}</code>`;
  const o=[],E=(CU&&CU.E)||{};
  const ldG=r.ld.filter(i=>AVERB[i]==='GET');
  if(ldG.length>3)o.push(`Açılışta ${ldG.length} GET isteği var (${ldG.slice(0,4).map(A).join(', ')}${ldG.length>4?' …':''}): ilk görünen veriler tek bir "ekran verisi" aksiyonunda birleştirilebilir, görünmeyen sekmelerinki sekme açılınca yüklenebilir.`);
  for(const [a,c] of r.rep.slice(0,3))o.push(`${A(a)} ekranda ${c} ayrı yerden çağrılıyor: sonuç saklanıp tekrar kullanılabilir ya da çağrılar birleştirilebilir.`);
  for(const [f,a] of r.loops.slice(0,3))o.push(`${fn(f)} içinde ${A(a)} döngüde çağrılıyor (N+1): listeyi tek istekte gönderen toplu bir aksiyon yazılmalı.`);
  if(r.lp.length>10)o.push(`Açılışta ${r.lp.length} prosedür ve ${r.lt.size} tablo okunuyor: açılışta gerekmeyen blokların verisi gerektiğinde (lazy) yüklenmeli.`);
  const seen=new Set();
  for(const [p,t,n,ld] of r.bigs.slice().sort((a,b)=>b[3]-a[3]||b[2]-a[2]))if(!seen.has(t)&&seen.size<3){seen.add(t);o.push(`${P(p)} ${T(t)} tablosunu okuyor${n>0?` (UAT ${(n/1e6).toFixed(1).replace('.',',')} M satır)`:''}${ld?', ekran açılışında':''}: WHERE koşulu indekse oturuyor mu, satır sınırı var mı kontrol edilmeli.`)}
  const sd=new Set();for(const [p,t] of r.dbl)if(!sd.has(t)&&sd.size<2){sd.add(t);o.push(`${P(p)} db-link tablosundan (${T(t)}) okuyor: uzak veri her açılışta çekilmemeli, önbellek ya da materialized view önerilir.`)}
  for(const [p,u] of r.us.filter(([,u])=>u[2]>300).sort((a,b)=>b[1][2]-a[1][2]).slice(0,3))o.push(`${P(p)} yavaş: ortalama ${u[1]} ms, p95 ${u[2]} ms, en çok ${u[3]} ms (${u[0].toLocaleString('tr')} çağrı): planı AWR / V$SQL ile incelenmeli.`);
  for(const [p,n] of r.ap.map(p=>[p,E[cuKey(p)]||0]).filter(x=>x[1]>20).sort((a,b)=>b[1]-a[1]).slice(0,2))o.push(`${P(p)} son 90 günde ${n} hata yazmış (T_LOGS): hata yolunu düzeltmek tekrar denemeleri de azaltır.`);
  if(r.kb>400)o.push(`Ekran ${r.kb} KB view / JS dosyası yüklüyor (${r.s.fs.length} dosya): büyük JS'ler küçültülmeli (bundle / minify), nadir kullanılan kısımlar gerektiğinde yüklenmeli.`);
  return o.slice(0,8);
}
function cmUsage(){
  const sec=$('#v-cmu');
  if(!SCRS.length){sec.innerHTML='<p class="note">Ekran verisi yok.</p>';return}
  const R=cuRows(),q=lc(cuF.q.trim()),sv=(cuF.svc.match(/\(([^)]+)\)\s*$/)||[,cuF.svc.trim()])[1];
  const xs=R.filter(r=>(!cuF.pr||r.pr===cuF.pr)&&(!cuF.src||(cuF.src==='r')===r.real)&&(!sv||(sv==='-'?!r.svc.length:r.svc.includes(sv)))
    &&(!q||qHit(q,[r.s.key,r.s.v,...r.s.ts,...r.s.fs,...r.lp.map(p=>D.P[p])].join(' '))));
  const cnt=f=>R.filter(f).length,svs=[...new Set(R.flatMap(r=>r.svc))].sort((a,b)=>svcName(a).localeCompare(svcName(b),'tr'));
  const env=CU&&CU.env?CU.env.toUpperCase():'';
  const trD=d=>String(d||'').slice(0,10).split('-').reverse().join('.');
  const src=CU&&CU.span?`${env} test trafiği · ${CU.span.n.toLocaleString('tr')} prosedür çağrısı · ${trD(CU.span.from)} – ${trD(CU.span.to)} (${CU.span.days} gün)`:'Kullanım verisi yok.';
  const css=`<style>.cu-pc{position:relative;display:inline-flex;align-items:center;justify-content:center;min-width:56px;height:20px;border-radius:999px;border:1px solid var(--neon);overflow:hidden;font-size:12px}.cu-pc i{position:absolute;left:0;top:0;bottom:0;background:color-mix(in srgb,var(--neon) 35%,transparent)}.cu-pc em{position:relative;font-style:normal;font-weight:700;color:var(--ink)}</style>`;
  const help=`<details class="cu-help"><summary class="lnk" title="Öncelik">?</summary><div class="mx-s">
    <p><b>Kullanım</b>: ${esc(src)}. Logu olmayan ekranlar, arayüz haritasında açıldığı yer sayısına göre sıralanır.</p>
    <p><b>Öncelik</b> = kullanım sırası × ağırlık. Açılıştaki istek ve prosedür sayısı, döngüde ya da tekrar çağrı, büyük ve db-link tablo, dosya boyutu, yavaş prosedür ve hata ağırlığı artırır. İlk %15 <b style="color:#e53935">Acil gerekli</b>, sonraki %35 <b style="color:#fb8c00">Orta seviye</b>, kalanı <b style="color:#43a047">Düşük</b>.</p></div></details>`;
  const btns=(arr,key,attr)=>arr.map(([k,l,c])=>`<button type="button" ${attr}="${esc(k)}" class="${cuF[key]===k?'on':''}"${c?` style="--sc:${c}"`:''}>${esc(l)}</button>`).join('');
  const row=(t,v)=>`<tr><td><b>${t}</b></td><td>${v}</td></tr>`;
  const body=r=>{const nd=cuNeeds(r),u=r.us.slice().sort((a,b)=>b[1][0]-a[1][0]),c=CU_PR.find(x=>x[0]===r.pr)[2];
    return `<div class="cu-lk"><button type="button" class="lnk cu-e" data-v="${esc(r.s.v)}" title="Ekran ⇄ Tablo'da bu ekranın istekleri, prosedürleri ve tabloları">Ekran ⇄ Tablo</button>${r.nv?`<button type="button" class="lnk cu-m" data-v="${esc(r.s.v)}" title="Ekranı Arayüz haritasında göster">Arayüz haritası (${esc(r.nv.pk)})</button>`:''}<span class="n">${esc(r.s.v)}</span></div>
    <h4 class="me-h" style="color:${c}">Öneriler</h4>${nd.length?`<ul class="mx-fl">${nd.map(x=>`<li>${x}</li>`).join('')}</ul>`:'<p class="n">Belirgin bir iyileştirme işareti yok.</p>'}
    <table class="me-tb"><tbody>
      ${row('Kullanım',r.real?`${r.use.toLocaleString('tr')} çağrı payı (${esc(env)} log)`:`logda yok · ${r.nv?`${r.nv.n} yerden açılıyor, ana menüden ${r.nv.d}. seviye`:'arayüz haritasında yok'}`)}
      ${row('Açılış',`${r.ld.length} istek (${r.ld.filter(i=>AVERB[i]==='GET').length} GET) · ${r.lp.length} prosedür · ${r.lt.size} tablo${r.open?` · prosedür ortalamaları toplamı ${r.open} ms`:''}`)}
      ${row('Ekrandaki işlemler',`${r.all.length-r.ld.length} istek · ekranın toplam ${r.ap.length} prosedürü`)}
      ${row('Dosyalar',`${r.s.fs.length} dosya · ${r.kb} KB`)}
      ${r.svc.length?row('Servis',esc(r.svc.map(svcName).join(', '))):''}
      ${row('Ağırlık',`${r.w.toFixed(1)}${r.sw.length?' · '+r.sw.slice(0,5).map(([v,t])=>`${esc(t)} +${v.toFixed(1)}`).join(', '):''}`)}
    </tbody></table>
    ${u.length?`<h4 class="me-h me-ha">Logdaki prosedürler</h4><table class="me-tb"><thead><tr><th>Prosedür</th><th>Çağrı</th><th>Ort. ms</th><th>p95 ms</th></tr></thead><tbody>${u.slice(0,12).map(([p,x])=>`<tr><td><code>${esc(cuPn(p))}</code>${r.lp.includes(p)?' <span class="kb">açılış</span>':''}</td><td>${x[0].toLocaleString('tr')}</td><td>${x[1]}</td><td${cuMs(x[2])}>${x[2]}</td></tr>`).join('')}</tbody></table>${u.length>12?`<p class="n">… ${u.length-12} prosedür daha</p>`:''}`:''}`};
  sec.innerHTML=css+`<div class="bar">${flowSw('cmu')}<input type="text" id="cuq" placeholder="Ekran, view, dosya ya da prosedür ara…" value="${esc(cuF.q)}">
    <input type="text" id="cus" list="cusl" placeholder="Servis (hepsi)" value="${esc(cuF.svc)}" style="max-width:240px"><datalist id="cusl"><option value="-" label="Servise özel olmayan ekranlar"></option>${svs.map(c=>`<option value="${esc(svcName(c))} (${esc(c)})"></option>`).join('')}</datalist>
    <span class="fm-vw" role="group" aria-label="Öncelik">${btns([['','Hepsi ('+R.length+')'],...CU_PR.map(([k,l,c])=>[k,`${l} (${cnt(r=>r.pr===k)})`,c])],'pr','data-cup')}</span>
    <span class="fm-vw" role="group" aria-label="Kullanım kaynağı">${btns([['','Tüm kaynaklar'],['r',`Logdan (${cnt(r=>r.real)})`],['e',`Logda yok (${cnt(r=>!r.real)})`]],'src','data-cur')}</span>${clrBtn('cuclr')}${help}</div>
    <p class="n cu-src">${esc(src)}${CU&&CU.date?` · güncelleme ${esc(trD(CU.date))}`:''}</p>
    ${xs.slice(0,400).map(r=>{const p=CU_PR.find(x=>x[0]===r.pr),open=q?xs.length<=6:!!cuOpen[r.s.v];return `<details class="sm-sec mx-k cu-k" data-k="${esc(r.s.v)}" style="--neon:${p[2]}"${open?' open':''}><summary><code class="mx-id">${r.rank}</code><span class="cu-pc" title="Öncelik: puanın en üstteki ekrana oranı (puan ${r.score})"><i style="width:${r.pct}%"></i><em>%${r.pct}</em></span><b>${esc(r.s.key)}</b><span class="kb" style="color:var(--neon);border-color:var(--neon)">${p[1]}</span><span class="n" title="${r.real?'Logdan çağrı payı: tüm ekranların kullanımı içindeki yüzde':'Logda yok: ekranı açan yer sayısı ve derinlik'}">${r.real?`kullanım %${r.share.toLocaleString('tr',{maximumFractionDigits:r.share<1?2:1})} (${r.use.toLocaleString('tr')} çağrı)`:'logda yok'}</span><span class="n" title="Ekran açılırken çalışan istek ve prosedürler; süre: açılış prosedürlerinin logdaki ortalamalarının toplamı">açılış ${r.ld.length} istek · ${r.lp.length} prosedür${r.open?` · ~${r.open.toLocaleString('tr')} ms`:''}</span>${r.p95?`<span class="n"${cuMs(r.p95)} title="Ekranın prosedürleri içinde en yüksek p95 (1.000 ms üstü kırmızı, 300 ms üstü sarı)">en yavaş p95 ${r.p95.toLocaleString('tr')} ms</span>`:''}</summary>${open?`<div class="mx-b">${body(r)}</div>`:''}</details>`}).join('')||'<p class="note">Uyan ekran yok.</p>'}
    ${xs.length>400?`<p class="note">İlk 400 ekran gösteriliyor (${xs.length}).</p>`:''}`;
  typed('cuq',v=>cuF.q=v);
  $('#cus').onchange=e=>{cuF.svc=e.target.value;render()};$('#cus').addEventListener('input',e=>{if(!e.target.value&&cuF.svc){cuF.svc='';render()}});
  sec.querySelectorAll('[data-cup]').forEach(b=>b.onclick=()=>{cuF.pr=b.dataset.cup;render()});
  sec.querySelectorAll('[data-cur]').forEach(b=>b.onclick=()=>{cuF.src=b.dataset.cur;render()});
  $('#cuclr').onclick=()=>{Object.assign(cuF,{q:'',pr:'',svc:'',src:''});render()};
  sec.querySelectorAll('details.cu-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if(cuOpen[k]===d.open)return;cuOpen[k]=d.open;if(d.open&&!d.querySelector('.mx-b'))render()});
  sec.querySelectorAll('.cu-e').forEach(b=>b.onclick=()=>scrOpenView(b.dataset.v));
  sec.querySelectorAll('.cu-m').forEach(b=>b.onclick=()=>{const r=R.find(x=>x.s.v===b.dataset.v);if(!r||!r.nv)return;
    if(nvPre!==r.nv.pk){nvPre=r.nv.pk;nvOpen=null;$('#v-nav').dataset.ready=''}go('nav');nvGo(r.nv.i);syncHash()});
}
GRP.cmu='cm';VIEWS.cmu=cmUsage;SHORT['#cmkullanim']='cmu';      // a view of the Ekran ⇄ Tablo tab (shell: data-also), the old address still opens it
// Ekran → Tablo: the picked screen's priority colour + use share next to the picker; a click opens its card here
function cuBadge(s){const r=(cuRows()||[]).find(x=>x.s===s);if(!r)return '';const p=CU_PR.find(x=>x[0]===r.pr);
  const u=r.real?`kullanım %${r.share.toLocaleString('tr',{maximumFractionDigits:r.share<1?2:1})}`:'logda yok';
  return `<button type="button" class="cu-bd" data-cub="${esc(s.v)}" style="--sc:${p[2]}" title="${esc(`${p[1]} · ${r.rank}. sıra · ${u} · açılış ${r.ld.length} istek, ${r.lp.length} prosedür${r.open?`, ~${r.open} ms`:''}${r.p95?` · en yavaş p95 ${r.p95} ms`:''} — Kullanım / performans'ta aç`)}"><i></i>${esc(p[1].split(' ')[0])} · ${esc(u)}</button>`}
document.addEventListener('click',e=>{const b=e.target.closest('[data-cub]');if(!b)return;const r=(cuRows()||[]).find(x=>x.s.v===b.dataset.cub);if(!r)return;
  Object.assign(cuF,{q:'',pr:'',svc:'',src:''});cuOpen[r.s.v]=true;go('cmu');setTimeout(()=>document.querySelector(`#v-cmu details[data-k="${CSS.escape(r.s.v)}"]`)?.scrollIntoView({block:'center'}),0)});
HOOK.state.cmu=()=>({uq:cuF.q,up:cuF.pr,us:cuF.svc,ur:cuF.src});
HOOK.load.cmu=(g)=>Object.assign(cuF,{q:g('uq'),pr:g('up'),svc:g('us'),src:g('ur')});
