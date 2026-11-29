// ---------- Geçişler: one tab per project, what is entered for a new hospital (şube) and in which order. A project calls gecisTab(view, cfg):
//   cfg: {g: data group, data: ()=>list (core/tools/gecis.py build: a, yeni, t, e), state: ()=>counts (gecis state: env, date, h, n, err),
//         sch: schema data set (SCH key; its foreign keys order the steps), flows: [()=>Ekran ⇄ Tablo data] (who writes a table), dep: [groups], ck: label}
// A step's state compares the new hospital's rows with a reference hospital's (only counts are read). The two hospitals are shared by the four tabs.
const GC_P=['#4fc3f7','#81c784','#ffb74d','#ce93d8','#f48fb1','#4db6ac','#aed581','#90caf9'];
const GC_ST={var:['Var','#66bb6a'],az:['Az','#ffca28'],eksik:['Eksik','#ef5350'],yok:['Referansta yok','#90a4ae'],say:['Sayılmadı','#78909c']};
const GC_REF='48';      // the reference hospital (Mimoza); a new hospital is compared with it once gecis.json names it ("yeni")
// column headings: the page's own tooltip shows the first line bold, the rest under it
const GC_TH={'Sıra':'Giriş sırası: önce aşama, aşama içinde başka tablonun başvurduğu tablo.',
  'Tablo':'Verinin girildiği tablo. Zorunlu: satırı yoksa bir süreç çalışmaz.',
  'Girilecek veri':'Yeni hastane için bu tabloya girilen kayıt.',
  'Giriş':'Verinin girildiği ekran ve menü yolu. Ekranı olmayan tablo Script ile doldurulur.',
  'Önce':'Bu tablodan önce doldurulan tablolar (yabancı anahtar). Numara, tablonun listedeki sırasıdır.',
  'Yeni':'Yeni hastanenin bu tablodaki satır sayısı.',
  'Referans':'Referans hastanenin bu tablodaki satır sayısı.',
  'Mimoza':'Mimoza hastanesinin (48) bu tablodaki satır sayısı; yeni hastane bu tablolara Mimoza örnek alınarak girilir.',
  'Durum':'Var: yeni hastanede satır var.\nAz: referansın yarısından az.\nEksik: referansta var, yeni hastanede yok.\nReferansta yok: iki hastanede de satır yok.\nSayılmadı: şube kolonu yok ya da tablo okunamadı.',
  'Şube kolonu':'Satırların hastaneye göre sayıldığı kolon.',
  'Hastane':'Bu tabloda satırı olan hastane sayısı.',
  'Kolon':'Tablonun kolonu. Anahtar: kaydı tekil yapan kolon. Boş olamaz: değer verilmeden kayıt yazılmaz.',
  'Tip':'Kolonun veritabanındaki tipi.',
  "Script'te":'Örnek scriptte bu kolona yazılan değer.',
  'Anlamı':'Kolonun anlamı: Kolon anlamları, yoksa veritabanındaki kolon açıklaması.'};
// example script of a step entered by script: the reference hospital's rows copied with the new hospital's code (only the column list is read)
const GC_SEC=/SIFRE|PASSWORD|PASSWD|PASS$|_PASS_|TOKEN|SECRET|API_?KEY/i;
const GC_NEW=/^(CREATED|CREATED_TARIH|CREATE_TARIH|EKLENEN_TARIH|EKLE_TARIH|INSERTDATE|RECORD_DATED|EKLEME_TARIHI)$/i;
const GC_UPD=/^(LAST_?MODIFIED|LAST_?MODIFIED_BY|GUNCELLENEN_TARIH|UPDATED_BY|UPDATE_DATE|UPDATE_USER|GUNCELLEME_DATED)$/i;
const GC_CM={ID:'Kayıt numarası.',CREATED:'Kayıt tarihi.',CREATED_BY:'Kaydı giren kullanıcı.',LASTMODIFIED:'Son değişiklik tarihi.',LASTMODIFIED_BY:'Son değiştiren kullanıcı.',
  EKLENEN_TARIH:'Kayıt tarihi.',EKLENEN_BY:'Kaydı giren kullanıcı.',GUNCELLENEN_TARIH:'Son değişiklik tarihi.',UPDATED_BY:'Son değiştiren kullanıcı.',
  DELETED:'Silindi işareti; 0 geçerli kayıt.',ACTIVE:'Aktiflik; 1 aktif.',SUBEKODU:'Hastanenin şube kodu.',FACILITY_CODE:'Hastanenin şube kodu.',FACILITY_ID:'Hastane.',
  PARAMETER_CODE:'Parametrenin kodu.',PARAMETRE_DEGER:'Parametrenin değeri.',PARAMETRE_DESC:'Parametrenin açıklaması.',USER_ID:'Kullanıcı.',DESCRIPTION:'Açıklama.'};
function gcScript(r,C,y,ref,kul){
  const t=gcBare(r.t),fc=C.find(c=>c[0]===r.col),core=/^CORE/.test(t)&&r.col==='FACILITY_ID',num=fc&&fc[1]==='NUMBER';
  const code=(v,p)=>core?`(SELECT ID FROM CORE.CR_SUBE WHERE FACILITY_CODE = ${v?`'${v}'`:p})`:v?(num&&/^\d+$/.test(v)?v:`'${v}'`):p;
  const yv=code(y,':YENI_SUBE'),rv=code(ref,':REFERANS_SUBE'),pkf=C.some(c=>c[3]&&c[0]===r.col),use=C.filter(c=>!c[4]);
  const copy=!!(r.col&&fc&&!kul&&!/\.(CR_SUBE|SUBELER)$/.test(t));
  const how=c=>c[0]===r.col?[yv,core?'Yeni hastanenin CR_SUBE kaydı':'Yeni hastanenin kodu']:GC_SEC.test(c[0])?['NULL','Boş yazılır; değer elle girilir']
    :GC_NEW.test(c[0])&&/DATE|TIMESTAMP/.test(c[1])?['SYSDATE','Bugünün tarihi']:GC_UPD.test(c[0])&&c[2]==='Y'?['NULL','Boş']
    :copy&&(c[3]&&!pkf||/^(ID|SQ_\w+)$/.test(c[0]))?(c[1]==='NUMBER'?[`(SELECT NVL(MAX(${c[0]}), 0) FROM ${t}) + ROWNUM`,'Yeni değer; en büyük değerden devam eder']:[`NULL /* yeni ${c[0]} */`,'Yeni değer verilir']):copy?[c[0],'Referanstan kopyalanır']:[':'+c[0],'Değer girilir'];
  const ex=use.map(c=>how(c)[0]),cl=use.map(c=>c[0]),ch=[];for(let i=0;i<cl.length;i+=5)ch.push(cl.slice(i,i+5).join(', '));
  const head=`INSERT INTO ${t}\n       (${ch.join(',\n        ')})\n`;
  const sql=copy?`${head}SELECT ${ex.join(',\n       ')}\n  FROM ${t}\n WHERE ${r.col} = ${rv};`:`${head}VALUES (${ex.join(',\n        ')});`;
  return {copy,sql,cols:C.map(c=>({c,h:c[4]?['—','Yazılmaz; veritabanı verir']:how(c),m:(r.cm||{})[c[0]]||c[5]||GC_CM[c[0]]||''}))}}
// the column list of the example script, with what is written to each column and its meaning
function gcCols(cols){return `<table class="gc-ct">${gcHead(['Kolon','Tip',"Script'te",'Anlamı'])}<tbody>${cols.map(({c,h,m})=>`<tr><td><code class="gc-t">${gcWb(c[0])}</code>${c[3]?'<span class="kb">anahtar</span>':''}${c[2]==='N'&&!c[4]?'<span class="kb">boş olamaz</span>':''}</td>
  <td class="gc-m">${esc(c[1])}</td><td>${esc(h[1])}</td><td>${m?esc(m):'<span class="n">—</span>'}</td></tr>`).join('')}</tbody></table>`}
const gcHead=(cols,cls)=>`<thead><tr>${cols.map((c,i)=>`<th${cls?` class="${cls[i]}"`:''} title="${esc(c+'\n'+(GC_TH[c]||''))}">${esc(c)}</th>`).join('')}</tr></thead>`;
const gcBare=t=>String(t).split('@')[0].toUpperCase();
const gcShort=t=>gcBare(t).split('.').pop();
// why a listed table looks unused: the shared table state (tdWhy, core.js: empty / old in PREPROD), no row in this tab's own count either,
// or no code reader / writer and no database object (kodda yok)
function gcWhy(g,r,S,DS){const w=tdWhy(g,r.t),n=(S.n||{})[r.t];
  if(!w.some(x=>x.k==='bos')&&n&&!Object.values(n).some(v=>v>0))w.unshift({k:'bos',l:'boş',t:`${S.env||''}'da satır yok (${S.date||''}).`});
  if(r.u===0&&(!DS||!DS.has(r.t)))w.push({k:'kod',l:'kodda yok',t:'Kodda ve veritabanı nesnelerinde geçmiyor.'});
  return w}
const gcWb=t=>esc(t).replace(/([._])/g,'$1<wbr>');      // long table names break after a dot or an underscore
function gecisTab(view,cfg){
  const H={G:null,S:null,W:null,O:null,f:{q:'',a:'',d:'',auto:true,zr:false,all:false},open:{},sc:new Set()};
  GRP[view]=cfg.g;VIEWS[view]=draw;if(cfg.dep)DATA_VDEP[view]=cfg.dep;
  onData(cfg.g,()=>{H.G=cfg.data();H.S=cfg.state();H.W=null;H.O=null});
  for(const d of cfg.dep||[])onData(d,()=>{H.W=null});
  // who writes a table: the screens of the project's Ekran ⇄ Tablo data whose user action (not the opening) writes it
  function writers(){
    if(H.W)return H.W;const W=new Map();
    for(const fd of cfg.flows||[]){let FD=null;try{FD=fd()}catch(e){}if(!FD||!FD.A||!FD.SCR)continue;
      const at=FD.A.map(([,,ps])=>{const s=new Set();for(const p of ps||[])for(const [ti,m] of (FD.pt[p]||[]))if(m==='W'&&FD.T[ti])s.add(gcBare(FD.T[ti]));return s});
      for(const [ts,,,e] of FD.SCR.s||[])for(let j=0;j<e.length;j+=3){if(!(e[j+2]&2))continue;
        for(const t of at[e[j+1]]||[])for(const k of [t,gcShort(t)]){if(!W.has(k))W.set(k,new Set());W.get(k).add(ts[0])}}}
    return H.W=W}
  // the steps in order: stage, then the schema's foreign keys (a referenced table first), then the list's own order (gecis.json first)
  function order(){
    if(H.O)return H.O;const G=H.G,A=G.a.map(a=>a[0]),SD=SCH[cfg.sch],rows=G.t.map((r,i)=>({i,t:r[0],a:r[1],veri:r[2],giris:r[3],sk:r[4],col:r[5],el:r[6],m:r[7],z:r[8],zn:r[9],u:r[10],cm:r[11],par:[]}));
    if(SD&&SD.S){const ix=new Map();SD.S.t.forEach((n,i)=>{ix.set(gcBare(n),i);if(!ix.has(gcShort(n)))ix.set(gcShort(n),i)});
      const of=r=>ix.get(gcBare(r.t))??ix.get(gcShort(r.t)),by=new Map();for(const r of rows){const i=of(r);if(i!=null)by.set(i,r)}
      for(const r of rows){const i=of(r);if(i==null)continue;for(const [j,o] of SD.nb[i])if(j!==i&&by.has(j)&&o.pairs.some(p=>p[2]==='fk'&&p[4]==='->'))r.par.push(by.get(j))}}
    // a table no code reader / writer and no database object uses goes to the end of its stage (a required one stays)
    // an unused table goes to the end of its stage (a required one stays): empty in the counted database (gcWhy)
    const DS=H.S&&H.S.u?new Set(H.S.u):null;for(const r of rows){r.why=gcWhy(cfg.g,r,H.S||{},DS);r.nu=!r.z&&r.why.length>0}
    const si=r=>{const k=A.indexOf(r.a);return 2*(k<0?A.length:k)+(r.nu?1:0)},done=new Set(),out=[];
    const rest=rows.slice().sort((x,y)=>si(x)-si(y)||x.i-y.i);
    while(rest.length){let k=rest.findIndex(r=>r.par.every(p=>done.has(p)||si(p)>si(r)));if(k<0)k=0;const r=rest.splice(k,1)[0];done.add(r);out.push(r)}
    out.forEach((r,i)=>r.no=i+1);return H.O=out}
  function hosps(){const S=H.S||{},h=S.h||[],n=S.n||{},tot=new Map();
    for(const c of Object.values(n))for(const [k,v] of Object.entries(c)){const o=tot.get(k)||[0,0];o[0]++;o[1]+=v;tot.set(k,o)}
    return {h,tot}}
  function pick(){const {h,tot}=hosps(),codes=new Set(h.map(x=>x[0]));
    const y=H.G.yeni&&codes.has(H.G.yeni)?H.G.yeni:'';
    let r=codes.has(GC_REF)?GC_REF:'';if(!r){       // no Mimoza in the count: the active hospital with the most counted tables
      const act=new Set(h.filter(x=>x[2]).map(x=>x[0])),ok=k=>k!==y&&codes.has(k);
      const best=[...tot.entries()].filter(([k])=>ok(k)).sort((a,b)=>act.has(b[0])-act.has(a[0])||b[1][0]-a[1][0]||b[1][1]-a[1][1]);
      r=best.length?best[0][0]:''}
    return {y,r}}
  function stOf(r,y,ref){const S=H.S||{};if(!y)return '';if(!r.col||!S.date||!S.n||!S.n[r.t])return 'say';
    const c=S.n[r.t],ny=c[y]||0,nr=ref?c[ref]||0:0;
    return ny?(nr&&ny<nr/2?'az':'var'):nr?'eksik':'yok'}
  function draw(){
    const sec=$('#v-'+view);
    if(!H.G||!H.G.t||!H.G.t.length){sec.innerHTML='<p class="note">Geçiş verisi yok.</p>';return}
    const G=H.G,S=H.S||{},f=H.f,{y,r:ref}=pick(),W=writers(),A=G.a.map(a=>a[0]),col=a=>GC_P[Math.max(0,A.indexOf(a))%GC_P.length];
    const RL=ref===GC_REF?'Mimoza':'Referans',hs=hosps().h,hn=c=>{const x=hs.find(h=>h[0]===c);return x?`${x[0]} · ${x[1]}`:c};
    // the project's own schemas first; Tümü adds the other schemas' tables (CORE for CM): the order numbers count the shown tables
    const own=t=>!cfg.own||!gcBare(t).includes('.')||cfg.own.test(gcBare(t)),O=order();for(const r of O)r.no=null;
    const rows=O.filter(r=>f.all||own(r.t)).map(r=>Object.assign(r,{st:stOf(r,y,ref)})),oth=O.filter(r=>!own(r.t)).length;rows.forEach((r,i)=>r.no=i+1);
    const wr=r=>[...(W.get(gcBare(r.t))||W.get(gcShort(r.t))||[])];
    const txt=r=>[r.t,r.veri,r.giris,r.m,r.zn,...r.sk,...wr(r)].join(' ');
    const q=f.q.trim(),ok=r=>(f.auto||r.el)&&(!f.zr||r.z)&&(!f.d||r.st===f.d)&&(!q||qHit(q,txt(r)));
    const vis=rows.filter(r=>ok(r)&&(!f.a||r.a===f.a));
    const cnt=k=>rows.filter(r=>(f.auto||r.el)&&r.st===k).length,need=['var','az','eksik'].reduce((n,k)=>n+cnt(k),0);
    const c=(t,n)=>S.n&&S.n[t]&&n?S.n[t][n]||0:null;
    const num=v=>v==null?'<span class="n">—</span>':v.toLocaleString('tr-TR');
    const badge=(k,t)=>{if(!k)return '<span class="n">—</span>';const e=k==='say'&&(S.err||{})[t];return `<span class="kb gc-st" style="--stc:${GC_ST[k][1]}"${e?` title="${esc(e)}"`:''}><i></i>${GC_ST[k][0]}</span>`};
    const pbar=(a,b)=>`<span class="gc-pb" title="${a} / ${b}"><i style="width:${b?Math.round(100*a/b):0}%"></i></span>`;
    const info=infoI('gc-'+view,`<b>Durum</b><div>Yeni hastanenin satır sayısı referans hastaneyle karşılaştırılır.</div><div>Var: yeni hastanede satır var. Az: referansın yarısından az.
      Eksik: referansta var, yeni hastanede yok. Referansta yok: iki hastanede de satır yok. Sayılmadı: tabloda şube kolonu yok ya da sayım alınamadı.</div>
      <div>Sayım${S.env?` ${esc(S.env)} veritabanından`:''} günde bir kez alınır; yalnız satır sayısı okunur.</div><div>Sıra: önce aşama, aşama içinde başka tablonun başvurduğu tablo.</div><div>Zorunlu: satırı yoksa bir süreç çalışmaz.</div><div>Kullanılmayan tablolar aşamanın sonunda ayrı durur. Boş: ${esc(S.env||'')}'da satırı yok. Eski: son kaydı eski ya da adı yedek / eski kopya diyor. Kodda yok: kodda okuyan ya da yazan, veritabanında kullanan nesne yok. Zorunlu tablo yerinde kalır.</div>`,'Durum ve sıra');
    const scOk=r=>/script/i.test(r.giris||'')&&!!(S.c&&S.c[r.t]&&S.c[r.t].length);
    const scRow=(r,sp)=>{const k=r.a==='kullanici',x=gcScript(r,S.c[r.t],y,ref,k);
      const nt=x.copy?`Referans hastanenin${ref?` (${esc(hn(ref))})`:''} satırları yeni hastanenin koduyla kopyalanır.${y?'':' <code>:YENI_SUBE</code> yerine yeni hastanenin kodu yazılır.'}${ref?'':' <code>:REFERANS_SUBE</code> yerine örnek alınan hastanenin kodu yazılır.'}`
        :`Her kayıt için bir satır yazılır; <code>:KOLON</code> yerine değer girilir.${k?' Kullanıcı kayıtları referans hastaneden kopyalanmaz.':''}${y||!r.col?'':' <code>:YENI_SUBE</code> yerine yeni hastanenin kodu yazılır.'}`;
      return `<tr class="gc-sc"><td></td><td colspan="${sp}"><p class="gc-m">${nt} Script ${esc(S.env||'')} veritabanının kolon listesinden çıkarılır; değer içermez.</p>
        <div class="gc-sql"><button type="button" class="mx-cp" data-cp="${esc(r.t)}">Kopyala</button><pre>${esc(x.sql)}</pre></div>${gcCols(x.cols)}</td></tr>`};
    // a column without anything to show is left out: Yeni and Durum need the new hospital, Önce a table this one depends on
    const rc=r=>{if(!r.col)return '<span class="gc-m">şube kolonu yok</span>';const e=(S.err||{})[r.t];
      if(e)return `<span class="gc-m" title="${esc(e)}">${e==='Tablo okunamadı.'?`${esc(S.env||'')}'da yok`:'sayılamadı'}</span>`;
      const al=(S.a||{})[r.t],v=num(c(r.t,ref));return al?`<span title="${esc('Sayım '+al+' tablosundan')}">${v}</span>`:v};
    const tbl=list=>{if(!list.length)return '';const pp=list.some(r=>r.par.length);
      const cs=[['Sıra','no'],['Tablo','t'],['Girilecek veri','v'],['Giriş','g'],...(pp?[['Önce','p']]:[]),...(y?[['Yeni','y']]:[]),...(ref?[[RL,'r']]:[]),...(y?[['Durum','d']]:[])],sp=cs.length-1;
      return `<table class="gc-tb">${gcHead(cs.map(x=>x[0]),cs.map(x=>'c-'+x[1]))}<tbody>${list.map(r=>{const w=wr(r);
          return `<tr><td class="gc-n">${r.no}</td><td><code class="gc-t">${gcWb(r.t)}</code>${r.z?'<span class="kb gc-z">Zorunlu</span>':''}${r.el?'':'<span class="kb">şube kolonu</span>'}${r.nu?tdB(r.why):''}${r.m&&r.veri?`<div class="gc-m">${esc(r.m)}</div>`:''}</td>
          <td>${r.veri?esc(r.veri):r.m?`<span class="gc-m">${esc(r.m)}</span>`:'<span class="n">—</span>'}</td>
          <td>${r.giris?gcWb(r.giris):w.length?`<span class="gc-m">${esc(w.slice(0,3).join(', '))}${w.length>3?` +${w.length-3}`:''}</span>`:'<span class="n">—</span>'}${scOk(r)?`<button type="button" class="gc-sb${H.sc.has(r.t)?' on':''}" data-sc="${esc(r.t)}" aria-expanded="${H.sc.has(r.t)}">Örnek script</button>`:''}</td>
          ${pp?`<td>${r.par.length?r.par.map(p=>`<span class="gc-p" title="${esc(p.t)}">${p.no?`<b>${p.no}</b>`:''}${gcWb(gcShort(p.t))}</span>`).join(''):'<span class="n">—</span>'}</td>`:''}
          ${y?`<td class="gc-c">${r.col&&!(S.err||{})[r.t]?num(c(r.t,y)):'<span class="n">—</span>'}</td>`:''}${ref?`<td class="gc-c">${rc(r)}</td>`:''}
          ${y?`<td>${badge(r.st,r.t)}</td>`:''}</tr>${scOk(r)&&H.sc.has(r.t)?scRow(r,sp):''}${r.z&&r.zn?`<tr class="gc-sk gc-zr"><td></td><td colspan="${sp}"><b>Zorunlu:</b> ${esc(r.zn)}</td></tr>`:''}${r.sk.map(s=>`<tr class="gc-sk"><td></td><td colspan="${sp}">⚠ ${esc(s)}</td></tr>`).join('')}`}).join('')}</tbody></table>`};
    const stage=([a,title],k)=>{const rs=vis.filter(r=>r.a===a),nu=rs.filter(r=>r.nu),ek=(G.e||[]).filter(e=>(A.includes(e[0])?e[0]:A[A.length-1])===a&&(!f.zr||e[3])&&(!f.d||!y)&&(!q||qHit(q,e[1]+' '+e[2])));
      if(!rs.length&&!ek.length)return '';const all=rows.filter(r=>r.a===a&&(f.auto||r.el)),dn=all.filter(r=>r.st==='var').length,nd=all.filter(r=>['var','az','eksik'].includes(r.st)).length;
      const open=q||f.d||f.zr?true:H.open[a]??true,cc=col(a),zx=all.filter(r=>r.z&&r.st==='eksik').length;
      const tip=(h,t,l)=>` title="${esc([h,t,...(l||[])].join('\n'))}"`;
      return `<details class="sm-sec gc-k" data-k="${esc(a)}" style="--sc:${cc}"${open?' open':''}><summary><span class="gc-no">${k+1}</span><b>${esc(title)}</b>${all.length?`<span class="kb"${tip(`${all.length} tablo`,'Elle yazılan geçiş listesindeki tablolar ile kolon anlamlarında şube kolonu taşıyan, adına göre bu aşamaya ayrılan tablolar; kullanılmayanlar dahil.')}>${all.length} tablo</span>`:''}${ek.length?`<span class="kb"${tip(`${ek.length} ek adım`,'Geçiş listesine elle yazılan, tek bir tabloya bağlı olmayan iş (ayar, yenileme, başka sistemdeki tanım).')}>${ek.length} ek adım</span>`:''}${zx?`<span class="kb gc-z"${tip(`${zx} zorunlu eksik`,`Zorunlu işaretli tablolarda yeni hastanenin satır sayısı ${S.env||''} sayımında 0, referansınki 0'dan büyük.`)}>${zx} zorunlu eksik</span>`:''}${nu.length?`<span class="kb"${tip(`${nu.length} kullanılmayan`,`Boş: ${S.env||''}'da satır sayısı 0.`,[`Eski: kayıt / güncelleme tarihi kolonundaki en yeni tarih iki yıldan eski ya da adında yedek / eski kopya işareti var.`,'Kodda yok: kodda okuyan ya da yazan yer ve veritabanında tabloyu kullanan prosedür, paket ya da view yok.','Zorunlu tablo bu bölüme inmez.'])}>${nu.length} kullanılmayan</span>`:''}
        ${y&&nd?`${pbar(dn,nd)}<span class="n"${tip(`${dn} / ${nd} dolu`,`${S.env||''} sayımına göre sağdaki sayı referansta satırı olan tablolar, soldaki sayı bunlardan yeni hastanede de satırı olanlar.`)}>${dn} / ${nd} dolu</span>`:''}</summary>${open?`<div class="gc-b">${tbl(rs.filter(r=>!r.nu))}
        ${ek.length?`<h4 class="gc-h">Eklenmesi gerekenler</h4><ul class="gc-ek">${ek.map(e=>`<li><b>${esc(e[1])}</b>${e[3]?'<span class="kb gc-z">Zorunlu</span>':''}${e[2]?`<span>${esc(e[2])}</span>`:''}</li>`).join('')}</ul>`:''}
        ${nu.length?`<details class="gc-u" data-u="${esc(a)}"${q||(H.open['u:'+a]??false)?' open':''}><summary class="gc-h gc-hu">Kullanılmayan tablolar <span class="kb">${nu.length}</span></summary><p class="gc-m gc-hn">Satırı olmayan, son kaydı eski ya da kodda geçmeyen tablolar.</p>${tbl(nu)}</details>`:''}</div>`:''}</details>`};
    const stc=['','var','az','eksik','yok','say'],zt=rows.filter(r=>r.z&&(f.auto||r.el)),zx=zt.filter(r=>r.st==='eksik').length;
    // tables of the project's schemas with a hospital column that the list does not name (dictionary sweep), the ones with rows first
    const X=Object.entries(S.x||{}).map(([t,[k,n]])=>({t,k,n,h:Object.keys(n).length})).filter(x=>(f.all||own(x.t))&&(!q||qHit(q,x.t))).sort((a,b)=>(ref?(b.n[ref]||0)-(a.n[ref]||0):0)||b.h-a.h||a.t.localeCompare(b.t));
    // hospital lists written into the code (build: _fixed): the ones that name at least 40% of the active hospitals; a new hospital is added to them
    const act=hs.filter(h=>h[2]&&!['0','00','999','9999'].includes(h[0])).map(h=>h[0]),fx=(G.s||[]).map(([o,at,cs,m])=>{const c=new Set(cs),inA=act.filter(k=>c.has(k));
      return {o,at,cs,m,n:inA.length,miss:act.filter(k=>!c.has(k)),y:y?c.has(y):null}}).filter(x=>act.length&&x.n/act.length>=.4&&(!q||qHit(q,x.o+' '+x.m+' '+x.at))).sort((a,b)=>b.n-a.n||a.o.localeCompare(b.o));
    const fo2=H.open._s??true,small=(G.s||[]).length-fx.length;
    const fixed=fx.length&&!f.a&&!f.zr&&!f.d?`<details class="sm-sec gc-k gc-x" data-k="_s" style="--sc:#ffb74d"${fo2?' open':''}><summary><b>Kodda sabit şube listeleri</b><span class="kb" title="${esc(`${fx.length} liste\nKodda ve prosedürlerde şube kolonunun sabit kodlarla karşılaştırıldığı listeler (IN (…) ya da art arda ==). Aktif şubelerin en az %40'ını içerenler gösterilir; ${small} küçük liste yalnız birkaç şubeye özeldir.`)}">${fx.length} liste</span>${y?`<span class="kb gc-z">${fx.filter(x=>!x.y).length} listede yeni hastane yok</span>`:''}</summary>
      ${fo2?`<div class="gc-b"><p class="gc-m">Bu listelere yeni hastanenin kodu eklenmezse o işlem yeni hastanede çalışmaz.</p><table class="gc-tb gc-ft">${gcHead(['Yer','Ne yapar','Kapsam','Eksik aktif şubeler'])}<tbody>${fx.map(x=>`<tr><td><code class="gc-t">${gcWb(x.o.split('/').pop())}</code><div class="gc-m gc-bl">${gcWb(x.at)}</div></td><td>${x.m?esc(x.m):'<span class="n">—</span>'}${y?(x.y?'<div class="gc-m">Yeni hastane listede.</div>':'<div><span class="kb gc-z">Yeni hastane listede yok</span></div>'):''}</td>
        <td class="gc-c">${x.n} / ${act.length}<div class="gc-m gc-bl">%${Math.round(100*x.n/act.length)}</div></td><td>${x.miss.length?`<span class="gc-mc">${x.miss.map(k=>`<span title="${esc(hn(k))}">${esc(k)}</span>`).join(', ')}</span>`:'<span class="n">—</span>'}</td></tr>`).join('')}</tbody></table></div>`:''}</details>`:'';
    const xo=H.open._x??false;
    const sweep=X.length&&!f.a&&!f.zr&&!f.d?`<details class="sm-sec gc-k gc-x" data-k="_x" style="--sc:#90a4ae"${xo?' open':''}><summary><b>Listede olmayan şube tabloları</b><span class="kb">${X.length} tablo</span>${ref?`<span class="n">referansta satırı olan ${X.filter(x=>x.n[ref]).length}</span>`:''}</summary>
      ${xo?`<div class="gc-b"><p class="gc-m">Şube kolonu taşıyan, hasta kolonu taşımayan ve listede yer almayan tablolar.</p><table class="gc-tb gc-xt">${gcHead(['Tablo','Şube kolonu','Hastane',...(y?['Yeni']:[]),...(ref?[RL]:[])])}<tbody>${X.map(x=>`<tr><td><code class="gc-t">${gcWb(x.t)}</code></td><td><code class="gc-p">${esc(x.k)}</code></td><td class="gc-c">${x.h}</td>${y?`<td class="gc-c">${num(x.n[y]||0)}</td>`:''}${ref?`<td class="gc-c">${num(x.n[ref]||0)}</td>`:''}</tr>`).join('')}</tbody></table></div>`:''}</details>`:'';
    sec.innerHTML=`<div class="bar">      ${y?`<select id="${view}d" aria-label="Durum">${stc.map(k=>fo(k,k?`${GC_ST[k][0]} (${cnt(k)})`:'Bütün durumlar',f.d)).join('')}</select>`:''}
      <input type="text" id="${view}q" placeholder="Tablo, veri, ekran ya da sıkıntı ara…" value="${esc(f.q)}">
      <span class="fm-vw gc-as" role="group" aria-label="Aşama">${[['','Hepsi'],...G.a].map(([k,l])=>`<button type="button" data-ga="${esc(k)}" class="${f.a===k?'on':''}"${k?` style="--sc:${col(k)}"`:''}>${esc(l)} (${rows.filter(r=>(f.auto||r.el)&&(!k||r.a===k)).length})</button>`).join('')}</span>
      <label class="sm-meta"><input type="checkbox" id="${view}au"${f.auto?' checked':''}> Şube kolonundan bulunan tablolar</label>
      <label class="sm-meta"><input type="checkbox" id="${view}zr"${f.zr?' checked':''}> Yalnız zorunlular</label>
      ${oth?`<label class="sm-meta" title="Tümü&#10;Projenin kendi şemaları dışındaki tablolar da gösterilir (${esc([...new Set(O.filter(r=>!own(r.t)).map(r=>gcBare(r.t).split('.')[0]))].join(', '))})."><input type="checkbox" id="${view}al"${f.all?' checked':''}> Tümü (diğer şemalardan +${oth} tablo)</label>`:''}${clrBtn(view+'c')}</div>
      <p class="note gc-sum">${y?`<b>${esc(hn(y))}</b>${pbar(cnt('var'),need)}<b>${cnt('var')} / ${need}</b> tablo dolu${zt.length?` · zorunlu <b>${zt.filter(r=>r.st==='var').length} / ${zt.filter(r=>['var','az','eksik'].includes(r.st)).length}</b> dolu`:''}${zx?` <span class="kb gc-z">${zx} zorunlu tablo eksik</span>`:''}`:`${ref?`<b>${esc(hn(ref))}</b> satır sayıları`:'<b>Referans hastane yok</b>'}${zt.length?` · ${zt.length} zorunlu tablo`:''}`}
        ${y&&ref?` · referans ${esc(hn(ref))}`:''}${['az','eksik','yok','say'].filter(cnt).map(k=>` · ${GC_ST[k][0]} ${cnt(k)}`).join('')}
        ${S.date?` · sayım ${esc(S.env)} ${esc(S.date)}`:' · sayım verisi yok'}${info}</p>
      ${G.a.map(stage).join('')||'<p class="note">Uyan tablo yok.</p>'}${fixed}${sweep}`;
    typed(view+'q',v=>f.q=v);
    if(y)$('#'+view+'d').onchange=e=>{f.d=e.target.value;render()};
    $('#'+view+'au').onchange=e=>{f.auto=e.target.checked;render()};
    $('#'+view+'zr').onchange=e=>{f.zr=e.target.checked;render()};
    if(oth)$('#'+view+'al').onchange=e=>{f.all=e.target.checked;render()};
    $('#'+view+'c').onclick=()=>{Object.assign(f,{q:'',a:'',d:'',auto:true,zr:false,all:false});render()};
    sec.querySelectorAll('[data-ga]').forEach(b=>b.onclick=()=>{f.a=b.dataset.ga;render()});
    sec.querySelectorAll('[data-sc]').forEach(b=>b.onclick=()=>{const t=b.dataset.sc;H.sc.has(t)?H.sc.delete(t):H.sc.add(t);render()});
    sec.querySelectorAll('[data-cp]').forEach(b=>b.onclick=()=>{const p=b.parentNode.querySelector('pre');if(!p)return;copyText(p.textContent);b.textContent='Kopyalandı';setTimeout(()=>b.textContent='Kopyala',1500)});
    sec.querySelectorAll('details.gc-u').forEach(d=>d.ontoggle=()=>{H.open['u:'+d.dataset.u]=d.open});
    sec.querySelectorAll('details.gc-k').forEach(d=>d.ontoggle=()=>{const k=d.dataset.k;if((H.open[k]??k!=='_x')===d.open)return;H.open[k]=d.open;if(d.open&&!d.querySelector('.gc-b'))render()});
  }
  HOOK.state[view]=()=>({q:H.f.q,ga:H.f.a,gd:H.f.d,gx:H.f.auto?'':0,gz:H.f.zr?1:'',gt:H.f.all?1:''});
  HOOK.load[view]=(g)=>Object.assign(H.f,{q:g('q'),a:g('ga'),d:g('gd'),auto:g('gx')!=='0',zr:g('gz')==='1',all:g('gt')==='1'});
  HOOK.ck.push(add=>{if(!H.G||!H.G.t)return;const T=new Map(H.G.a);for(const r of H.G.t)add((cfg.ck||cfg.g)+' · Geçiş',r[0],T.get(r[1])||r[1],()=>{Object.assign(H.f,{q:r[0],a:'',d:'',auto:true,all:true});go(view)})});
  return H;
}
