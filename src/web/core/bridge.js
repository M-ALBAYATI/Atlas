// codemap map: CM <-> E-Nabız bridge. D.BR.cm (domains/medical/cm/code/bridge.py) and D.BR.en (domains/medical/enabiz/code/bridge.py) rows share one key per crossing point
// (an HTTP endpoint, an ENABIZ table or proc reached over the RAPORDB link, the old SOAP path); this view joins them on the key.
// Row: [key, kind, name, 'file:line', mode W/R/C/S, extra[]] - cm extra = CM web actions reaching it, en extra = its E-Nabız continuation.
const BR=D.BR=Object.assign({cm:[],en:[],mm:[],ad:[]},D.BR||{});     // each project's rows come with its data file (D.BR filled in place)
// one view, three viewpoints: in CM's tab CM is "this side", in E-Nabız's tab E-Nabız, in MM's tab MM; the other apps are "the other side"
const BRN={cm:'CM',en:'E-Nabız',mm:'MM',ad:'CM Admin'};let brMe='cm';
// the names with their genitive suffix (Turkish vowel harmony differs per name)
const BRG={cm:"CM'nin",en:"E-Nabız'ın",mm:"MM'nin",ad:"CM Admin'in"};
const brF={q:'',t:'',d:false,b:''};
const BRT={HTTP:'Uygulamalar arası bağlantı',URL:'Sayfa açma',PROC:'Veritabanı işlemi',TABLE:'Ortak tablo',EXT:'Eski yol (doğrudan bakanlığa)',SVC:'Dış kurum servisi',JOB:'Zamanlanmış iş'};
// JOB rows: [key, part, class, file:line, 'C', [], 0, how often, what it reaches, what it does, 'çalışıyor' | 'kapalı']
// the part of CM a row lives in ("Bölüm"): DB for PL/SQL (and rows taken from the CM graph), else the CM project; SVC rows carry it in r[1]
const brB=r=>{if(r[0].startsWith('SVC ')||r[0].startsWith('JOB ')||/^(Demo\.|DepoPlus)/.test(r[1]))return r[1];if(r[6]||/^KLN_DB/.test(r[3]))return 'DB';const p=String(r[3]).split('/');
  return p[0]==='CM'?(p[1]||'CM').replace('AtlasPlus.',''):p[0]==='ENabizFrontend'?'Angular':p[1]&&!/[:.]\d/.test(p[1])?p[1]:p[0]};
const BRM={W:['yazar','W'],R:['okur','R'],C:['çağırır',''],S:['karşılar','']};
let BRK=null;
function brKeys(){if(BRK)return BRK;const m=new Map(),add=(side,r)=>{if(!m.has(r[0]))m.set(r[0],{k:r[0],t:r[0].split(' ')[0],cm:[],en:[],mm:[],ad:[]});m.get(r[0])[side].push(r)};
  BR.cm.forEach(r=>add('cm',r));BR.en.forEach(r=>add('en',r));BR.mm.forEach(r=>add('mm',r));BR.ad.forEach(r=>add('ad',r));
  // E-Nabız reaching into CM (a CM table it reads, a CM proc it calls): the CM side comes from the CM graph itself - the procs writing
  // that table and the screen actions reaching them, or the screen actions calling that proc. Marked "CM grafiği" (r[6]=1).
  const scr=p=>acts.filter(a=>a.ps.includes(p)).map(a=>a.n),cmS=/^(KLINIK|KLINIK_ADM|KLINIK_AMH)\./;
  for(const x of m.values()){if(x.cm.length)continue;const name=x.k.slice(x.t.length+1);if(!cmS.test(name))continue;const bare=name.replace(cmS,'');
    if(x.t==='TABLE'){const ti=D.T.indexOf(bare),w=[],r=[];if(ti>=0)for(const p in D.pt)for(const [t,md] of D.pt[p])if(t===ti)(md==='W'?w:r).push(+p);
      for(const p of w.slice(0,8))x.cm.push([x.k,'proc',D.P[p],'Bu tabloya yazan prosedür','W',scr(p).slice(0,12),1]);
      if(!w.length)x.cm.push([x.k,'table',name,ti<0?'CM kodunda yok (view ya da yalnız DB)':`CM prosedürlerinde yazan yok · okuyan prosedür ${r.length}`,'R',[...new Set(r.flatMap(scr))].slice(0,12),1])}
    else if(x.t==='PROC'){const pi=D.P.indexOf(bare);x.cm.push([x.k,'proc',name,pi<0?'KLN_DB (CM ekranından çağrılmıyor)':'Bu prosedür','S',pi<0?[]:scr(pi).slice(0,12),1])}}
  return BRK=[...m.values()]}
// view: crossing points grouped by path (API call, page, table, proc, old path) and inside a path by subject (data package, log tables,
// CM tables E-Nabız reads ...); groups fold; the "Açıklamalar" switch adds one short sentence per row
const BRW=k=>({W:`${BRN[brMe]} yazar`,R:`${BRN[brMe]} okur`,C:`${BRN[brMe]} çağırır`,S:'karşı taraf çağırır'})[k]||k;
const brOpen={};
const brEnD=x=>x.en.flatMap(r=>r[5]);
const brPk=x=>{const t=brEnD(x).find(t=>/^veri paketi\s+\d+/i.test(t));if(t){const m=t.match(/^veri paketi\s+(\d+)\s*-?\s*(.*)$/i);return [+m[1],`Veri paketi ${m[1]}${m[2]?' · '+m[2]:''}`]}
  const m=x.k.match(/_(\d{3})(?:_|$)/);return m?[+m[1],`Veri paketi ${m[1]}`]:null};
function brSub(x){const name=x.k.slice(x.t.length+1);
  if(brMe!=='cm'&&(x.t==='TABLE'||x.t==='PROC'))return x.cm.some(r=>r[4]==='W')?[1,`${BRN[brMe]} yazar`]:x.cm.some(r=>r[4]==='C')?[2,`${BRN[brMe]} çağırır`]:[3,`${BRN[brMe]} okur / karşılar`];
  const mmS=/^(DEPOPLUS|MM_[A-Z]+)\./.test(name);
  if(x.t==='TABLE'&&mmS)return x.cm.some(r=>r[4]==='W')?[6,'MM tabloları: CM yazar']:[7,'MM tabloları: CM okur'];
  if(x.t==='PROC'&&mmS)return [4,'CM → MM prosedürü (DEPOPLUS)'];
  if(x.t==='TABLE'&&x.ad&&x.ad.length&&!x.en.some(r=>!x.ad.includes(r)))return [8,"CM Admin'in düzenlediği CM tanım tabloları"];
  if(x.t==='TABLE'){if(!/^ENABIZ\./.test(name))return [4,"E-Nabız'ın okuduğu CM ve diğer şema tabloları"];
    if(/LOG|HATA|TMP_|_TEMP|GONDERI/.test(name))return [3,'Log, hata ve gönderim tabloları'];
    if(!x.cm.length)return [5,'Yalnız E-Nabız kullanıyor'];
    return x.cm.some(r=>r[4]==='W')?[1,"CM yazar: E-Nabız'a gidecek veri"]:[2,'CM yalnız okur']}
  if(x.t==='PROC')return /^CM_/.test(name)?[2,"E-Nabız → CM prosedürü"]:x.cm.length?[1,'CM → E-Nabız prosedürü']:[3,'Yalnız E-Nabız kullanıyor'];
  if(x.t==='SVC'){const p=(x.cm[0]||[])[7]||'Diğer';return [{SGK:1,'Sağlık Bakanlığı':2,Emniyet:3,'e-İmza firması':4,'Oracle (ERP)':5,'DHG içi servis':6,'CM ExternalAPI (gelen)':7}[p]||5,p]}
  return [0,BRT[x.t]||x.t]}
// HTTP / URL rows carry the path with the value's own name (r[7]: /api/incidentdisaster/{patientRegistryId}/send261); the key keeps {}
const brDisp=x=>(x.t==='HTTP'||x.t==='URL')&&(x.cm.find(r=>typeof r[7]==='string'&&r[7].includes('/'))||[])[7]||x.k.slice(x.t.length+1);
const brVals=x=>(x.t==='HTTP'||x.t==='URL')?[...new Set(x.cm.flatMap(r=>typeof r[7]==='string'?[...r[7].matchAll(/\{(\w+)\}/g)].map(m=>m[1]):[]))]:[];
// a job's description in parts, each with its own small coloured heading: the text is cut at its markers
// ("Ne işe yarar:" / "Ne işe yarardı:" / "Kapalı:" / "Kapatan:"); how often, where it runs and where it goes come from their own fields
const BRDH={'Ne yapar':'do','Ne işe yarar':'why','Ne işe yarardı':'why','Kapalı':'off','Kapatan':'who','Sıklık':'when','Çalıştığı yer':'where','Gittiği yer':'to'};
function brJobHtml(r){const parts=[],re=/\s*(Ne işe yarardı|Ne işe yarar|Kapalı|Kapatan):\s*/g;let last=0,head='Ne yapar',m;const t=String(r[9]||'');
  while((m=re.exec(t))){parts.push([head,t.slice(last,m.index)]);head=m[1];last=re.lastIndex}parts.push([head,t.slice(last)]);
  const blk=([h,v])=>v&&v.trim()?`<div class="br-dp br-dp-${BRDH[h]||'do'}"><span>${esc(h)}</span><p>${esc((v=v.trim().replace(/\.$/,''),v.charAt(0).toLocaleUpperCase('tr')+v.slice(1)))}.</p></div>`:'';
  const facts=[['Sıklık',r[7]],['Çalıştığı yer',r[1]],['Gittiği yer',r[8]]].filter(([,v])=>v&&v!=='—');
  return `<div class="br-dd">${parts.map(blk).join('')}<div class="br-df">${facts.map(([h,v])=>`<div class="br-dp br-dp-${BRDH[h]}"><span>${esc(h)}</span><p>${esc(v)}</p></div>`).join('')}</div></div>`}
// a service's calls one by one when its rows carry r[9] {k: configuration key, u: address, v: verb, p: added to the address, t: token, b: body}
const brCall=r=>r[9]&&typeof r[9]==='object'&&'u' in r[9];
const brSvOpen={};     // row sections opened by their own arrow
const brCallMap={};
// i.H (CM): the call's own headers [[name, value]] with secrets as {{variables}}; i.ct its body type. Without them MM's default: one token header, JSON body.
function brReq(i){const url=i.u+(i.p||''),hd=i.h==='utsToken'?['utsToken','{{utsToken}}']:['Authorization','Bearer {{token}}'],ct=i.ct||(i.j?'application/json':'');
  const header=i.H?i.H.map(([k,v])=>({key:k,value:v})):[{key:hd[0],value:hd[1]}];
  if(i.j&&ct&&!header.some(h=>/^content-type$/i.test(h.key)))header.push({key:'Content-Type',value:ct});
  const lang=/xml/.test(ct)?'xml':/json/.test(ct)?'json':'text';
  return {name:i.n||url,request:{method:i.v||'GET',header,...(i.j?{body:{mode:'raw',raw:i.j,options:{raw:{language:lang}}}}:{}),url:{raw:url}}}}
// the Postman variables a call (or a group) uses: {{token}}, {{ussSifre}} …
const brVars=list=>[...new Set(list.flatMap(i=>[...JSON.stringify(brReq(i)).matchAll(/\{\{(\w+)\}\}/g)].map(m=>m[1])))];
function brCurl(i){const q=s=>`'${s.replace(/'/g,`'\\''`)}'`,r=brReq(i).request;
  return [`curl -X ${r.method} ${q(r.url.raw)}`,...r.header.map(h=>`  -H ${q(h.key+': '+h.value)}`),...(i.j?[`  --data-raw ${q(i.j)}`]:[])].join(' \\\n')}
function brPostman(name,list){const vs=brVars(list),app=BRN[brMe]||'MM',c={info:{name:app+' · '+name,schema:'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'},variable:vs.map(k=>({key:k,value:''})),item:list.map(brReq)};
  const a=document.createElement('a');a.download=(app+' '+name).replace(/[^\wçğıöşüÇĞİÖŞÜ.-]+/g,'_')+'.postman_collection.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(c,null,2)],{type:'application/json'}));document.body.appendChild(a);a.click();a.remove();
  toast(`Postman koleksiyonu indirildi${vs.length?` · değişkenler: ${vs.join(', ')}`:''}`)}
function brCallBtns(sec){
  sec.querySelectorAll('[data-cu]').forEach(b=>b.onclick=e=>{e.preventDefault();const t=brCurl(brCallMap[b.dataset.cu]);
    copyText(t).then(()=>toast('cURL kopyalandı.'),()=>prompt('cURL:',t))});
  sec.querySelectorAll('[data-cp]').forEach(b=>b.onclick=e=>{e.preventDefault();const i=brCallMap[b.dataset.cp];brPostman(i.n||'çağrı',[i])});
  sec.querySelectorAll('[data-cpa]').forEach(b=>b.onclick=e=>{e.preventDefault();brPostman(b.dataset.nm,brCallMap[b.dataset.cpa])})}
// code boxes: light colouring after esc() - JSON keys / strings / numbers, XML tags / attributes
const brHl=t=>/^\s*&lt;/m.test(t)&&!/^\s*[{\[]/m.test(t)
  ?t.replace(/&lt;!--[\s\S]*?--&gt;/g,m=>`<i class="hx-c">${m}</i>`).replace(/(&lt;\/?)([\w:.-]+)((?:\s+[\w:.-]+=(?:&quot;.*?&quot;|"[^"]*"))*)\s*(\/?&gt;)/g,(m,a,n,at,b)=>`<i class="hx-p">${a}</i><i class="hx-t">${n}</i>${at.replace(/([\w:.-]+)=(&quot;.*?&quot;|"[^"]*")/g,'<i class="hx-a">$1</i>=<i class="hx-s">$2</i>')}<i class="hx-p">${b}</i>`)
  :t.replace(/(&quot;(?:[^&]|&(?!quot;))*?&quot;)(\s*:)?|\b(-?\d+(?:\.\d+)?|true|false|null)\b/g,(m,str,col,num)=>str?`<i class="${col?'hx-k':'hx-s'}">${str}</i>${col||''}`:`<i class="hx-n">${num}</i>`);
// a row's details as folded sections, each under its own coloured arrow, all closed (like an item's sections in Maddeler);
// k = row key, the open ones are remembered in brSvOpen by "<row key>|<section>"
const brFold=(k,h,c,inner)=>inner?`<details class="br-f br-f-${c}" data-sk="${esc(k+'|'+h)}"${brSvOpen[k+'|'+h]?' open':''}><summary>${esc(h)}</summary>${inner}</details>`:'';
function brSvcHtml(x){const P=v=>v?`<p>${esc(v)}</p>`:'',C=v=>`<pre class="br-pre">${brHl(esc(v))}</pre>`;
  // E-Nabız (domains/medical/enabiz/code/bridge.py) gives r[9] as text: how it connects, then "Kimlik:", "Giden body:", "Gelen cevap:" (both as code), "Dikkat:" parts; same text on every row of a service, shown once
  const tx=x.cm.find(r=>typeof r[9]==='string'&&r[9]);if(tx){const parts=[],re=/\s*(Kimlik|Giden body|Gelen cevap|Dikkat):\s*/g,t=tx[9];let last=0,head='Nasıl bağlanır',m;
    while((m=re.exec(t))){parts.push([head,t.slice(last,m.index)]);head=m[1];last=re.lastIndex}parts.push([head,t.slice(last)]);
    const cls={'Nasıl bağlanır':'do','Kimlik':'who','Giden body':'to','Gelen cevap':'why','Dikkat':'off'};
    return parts.filter(([h,v])=>v.trim()&&/^(Giden body|Gelen cevap)$/.test(h)).map(([h,v])=>brFold(x.k,h==='Giden body'?'Giden istek (request)':'Gelen cevap (response)',cls[h],C(v.trim()))).join('')}
  // MM (domains/medical/mm/code/bridge.py) gives r[9] as {k,v,u,p,t,b} per call: one section per call
  const blk=(h,c,v,st,w)=>v?`<div class="br-dp br-dp-${c}"${w?` style="flex-basis:100%"`:''}><span>${h}</span><p${st?` style="${st}"`:''}>${esc(v)}</p></div>`:'';
  const calls=x.cm.filter(brCall);
  brCallMap[x.k+'|*']=calls.filter(r=>r[9].v).map(r=>r[9]);
  return brFold(x.k,'Açıklama','gen',P(brDesc(x)))+(calls.length?`<div class="br-calls"><div class="br-calls-h">Servis çağrıları <b>${calls.length}</b>${brCallMap[x.k+'|*'].length?`<button type="button" class="br-pm" data-cpa="${esc(x.k+'|*')}" data-nm="${esc(x.k.replace(/^\w+\s+/,''))}">Hepsini Postman'e indir</button>`:''}</div>${calls.map(r=>{const i=r[9],sk=x.k+'|'+(i.n||r[2]);brCallMap[sk]=i;const
      ep=(i.u+(i.p||'')).split('?')[0].split('/').filter(Boolean).pop()||'',tk=(i.t||'').match(/TOKEN_TYPE = '(\w+)'|(UTS_TOKEN)|(token üretir)/),
      tkl=i.tk&&i.tk!=='yok'?i.tk:tk?tk[1]||(tk[2]?'ÜTS':'giriş'):'',vs=brVars([i]);
    // CM rows (i.H) say where the host comes from (i.hs) and list their headers; MM rows keep their "Ayar" / "Adres (UAT)" pair
    return `<details class="br-f br-call" data-sk="${esc(sk)}"${brSvOpen[sk]?' open':''}><summary><span class="br-vb br-vb-${(i.v||'URL').toLowerCase()}">${i.v||'URL'}</span><span class="br-cn">${esc(i.n||r[2])}</span><span class="br-ce">${esc(ep)}</span>${tkl?`<span class="br-ct">${esc(tkl)}</span>`:''}${i.v?`<span class="br-tools" title="${vs.length?`Değişkenler: ${vs.map(v=>`{{${v}}}`).join(' ')}`:'Değişken yok'}"><button type="button" class="br-pm" data-cu="${esc(sk)}">cURL kopyala</button><button type="button" class="br-pm" data-cp="${esc(sk)}">Postman'e indir</button></span>`:''}</summary><div class="br-df">${blk('Kod','do',`${r[2]} · ${r[3].split('/').pop()}`)}${i.hs?blk('Host nereden','who',i.hs):blk('Ayar','who',i.k||'ayar yok, kodda sabit adres')}${blk(i.k&&!i.hs?'Adres (UAT)':'Adres','to',`${i.v?i.v+' ':''}${i.u}${i.p||''}`,'word-break:break-all',1)}${i.H?blk('Header','why',i.H.length?i.H.map(([k,v])=>`${k}: ${v}`).join('\n'):'özel header yok','white-space:pre-line;word-break:break-all',1):''}${blk(i.H?'Token / kimlik':'Token','when',i.t,'white-space:pre-line;line-height:1.6',1)}${i.b?`<div class="br-dp br-dp-where" style="flex-basis:100%"><span>Body <i class="br-m">${i.H?'alan: değerin geldiği yer (ekran, DB tablosu.kolonu / paketi, oturum, sabit)':`alan: kaydedildiği tablo.kolon ← değerin geldiği yer. "DB → ekran" ekrana DB'den yüklenip geri gönderilen değer, "kullanıcı" elle girilen ya da seçilen`}</i></span><pre class="br-body">${esc(i.b).split('\n').map(l=>l.replace(/^(\s*)([\w.]+)(:\s)(?!\[\{|\{)(.+?)(,?)$/,'$1<b>$2</b>$3<em>$4</em>$5').replace(/<em>.*<\/em>/,x=>x.replace(/\b([TV]_[A-Z0-9_]+\.[A-Z0-9_]+)/g,'<u>$1</u>').replace(/\bekrandan\b/g,'<s>ekrandan</s>')).replace(/^(\s*)([\w.]+)(,?)$/,'$1<b>$2</b>$3')).join('\n')}</pre></div>`:''}${i.H&&i.j?`<div class="br-dp br-dp-to" style="flex-basis:100%"><span>Örnek ${/xml/.test(i.ct||'')?'XML':/json/.test(i.ct||'application/json')?'JSON':'gövde'}</span><pre class="br-pre">${brHl(esc(i.j))}</pre></div>`:''}</div></details>`}).join('')}</div>`:'')}
// analyst view: every card says in one plain sentence which screen leads where and what happens; code names (files, guards, paths,
// actions) are left out; the card's İçerik table keeps the real link, tables and procedures. Screen names come from the UI map (NV: view / component -> title) and acts[].v.
// what each outside service is for and whether it is in use (read from the code: where it is called and for what), in the analyst's words
const BRSVN={"Sağlık-Net (SOAP, SKRS)": ["Hastane verilerini (muayene, tetkik, gebelik vb.) e-Nabız gönderimi olarak Bakanlığa iletir", "Var, kullanılıyor", "E-Nabız gönderimi canlıda çalışıyor"], "USS (Ulusal Sağlık Sistemi)": ["Bakanlıktan hastanın aşı ve gebelik geçmişini, mükerrer tetkik kontrolünü ve ambulans hasta bilgisini sorgular", "Var, kullanılıyor", "Muayene, gebelik ekranları ve E-Nabız aşı takvimi"], "Bakanlık kimlik servisi (OGN token)": ["Teletıp sorgusu ve e-Rapor girişi için Bakanlık oturumu açar", "Var, kullanılıyor", "Muayene ekranındaki Teletıp sorgusu"], "e-Nabız portalı (bakanlık)": ["Hekimin muayene ve riskli gebelik ekranından hastanın e-Nabız kaydını açmasını sağlar", "Var, kullanılıyor", "Muayene ve gebelik ekranlarındaki e-Nabız butonu"], "Teletıp": ["Radyoloji istenirken hastanın başka kurumda çekilmiş aynı tetkiki var mı bakar, raporunu gösterir", "Var, kullanılıyor", "Muayene ekranından çağrılıyor"], "e-Rapor": ["Hekimi Bakanlık e-Rapor sistemine (doğum, gebelik ve diğer resmi raporlar) giriş yapmış olarak açar", "Var, kullanılıyor", "CM e-Rapor menüsü ve E-Nabız resmi işlemler"], "Reçetem": ["Renkli (kırmızı, yeşil vb.) reçete yazmak için hekimi Bakanlık Reçetem sistemine yönlendirir", "Var, kullanılıyor", "Reçete ekranları ve E-Nabız resmi işlemler"], "HSYS (Halk Sağlığı Yönetim Sistemi)": ["Hekimi Bakanlığın HSYS aşı ekranına giriş yapmış olarak açar", "Var, kullanılıyor", "CM e-Rapor ve hızlı erişim menüsündeki HSYS bağlantısı"], "ATS (Aşı Takip Sistemi)": ["Aşı yapılmadan önce aşının kullanılabilirliğini sorgular, yapılan aşıyı ve iptalini bildirir", "Var, kullanılıyor", "E-Nabız aşı ekranı"], "SKRS (Sağlık Kodlama Referans Sunucusu, REST)": ["Bakanlık kod listelerini (ilaç, tetkik, olay/afet, bulaşıcı hastalık) çekip sistemdeki listeleri günceller", "Var, kullanılıyor", "Zamanlanmış güncelleme ve olay/afet, bulaşıcı hastalık ekranları"], "Medula e-Reçete (web)": ["Hekimin ilaç raporunu e-imzayla SGK'ya kaydetmesi, onaylaması, silmesi; raporda ilaç, etkin madde ve teşhis listelerinin getirilmesi", "Var, kullanılıyor", "İlaç raporu ekranında canlı adres kullanılıyor"], "Medula Eczane / e-Reçete servisi": ["Hekimin yazdığı e-reçeteyi SGK'ya gönderme, sorgulama, silme; reçeteye tanı ve açıklama ekleme", "Var, kullanılıyor", "E-reçete imzalanınca gönderiliyor"], "Medula (diğer / test)": ["Tıbbi malzeme, fizik tedavi ve solunum raporlarını SGK'ya gönderip silme; kemik iliği bağışında hasta kabul sorgusu", "Var, kullanılıyor", "Rapor ekranlarında canlı adres; ayarlarda test adresleri de var"], "Medula SAHİS": ["İşitme testi (odyometri) sonucunu SGK'ya kaydetme ve nadir hastalık ekranında tıbbi malzeme listesini getirme", "Var, kullanılıyor", "Odyometri raporu ve nadir hastalık ekranından çağrılıyor"], "Medula Hastane (provizyon, fatura, rapor)": ["Hekim ekranındaki \"Medula'ya gönder\" ile raporu ve gözlük reçetesini veritabanı üzerinden SGK'ya gönderme", "Var, kullanılıyor", "Medula gönder ve gözlük reçetesi ekranlarından çağrılıyor"], "SGK DVO / biyometrik doğrulama": ["Yurt dışı yardım hakkı sorgusunun tanımında geçer; ayrı servis değil", "Kodda var ama kullanılmıyor", "Hiçbir ekran çağırmıyor"], "Medula Sağlık Ödeme": ["Tıbbi malzeme rapor ve reçete işlemleri; Medula SAHİS üzerinden gider", "Var, kullanılıyor", "Medula SAHİS ekranları"], "Medula Optik": ["Hekimin yazdığı gözlük reçetesini e-imzayla SGK'ya gönderme, sorgulama ve silme", "Var, kullanılıyor", "Gözlük reçetesi imzalanınca gönderiliyor"], "KBS Kimlik Bildirim Sistemi": ["Yatış ve taburcu sonrasında kullanıcıyı uyarıp Emniyet kimlik bildirim sitesini açar; sistemden veri gönderilmez", "Yalnız eski masaüstü uygulamasında", ""], "Surat e-Sağlık": ["E-Nabız gönderiminde Bakanlıktan güncel olay/afet (OHAL) bilgisini sorgulamak için kullanılır", "Var, kullanılıyor", "Bakanlık kod servisi"], "Ayyıldız e-imza": ["Kartsız (sunucuda) e-imza: hekimin imza sertifikası başvurusu, durum sorgusu ve belgelerin imzalanması", "Var, kullanılıyor", ""], "Diyalogo": ["Hasta faturasını e-Arşiv olarak gönderme, iptal etme ve fatura PDF'ini alma", "Var, kullanılıyor", "Yalnız eski masaüstü uygulamada"], "Vademecum ilaç bilgisi": ["Reçete, eczane ve rapor ekranlarında seçilen ilacın bilgi kartını gösterir", "Var, kullanılıyor", ""], "Biznet mSign e-imza": ["Akıllı kartla e-imza: e-reçete, Medula raporları ve rapor PDF'lerini imzalama", "Var, kullanılıyor", ""], "Onaylarım yerel imza": ["E-imza firması Seneka olan hekimlerin belgeleri bilgisayarlarındaki imza aracıyla imzalaması", "Var, kullanılıyor", "Yalnız Seneka kullanan hekimlerde"], "ÜTS (Ürün Takip Sistemi)": ["Hastaya kullanılan tıbbi malzemeyi Bakanlığa bildirme, bildirimi iptal etme ve alma bildirimi", "Var, kullanılıyor", ""], "ornek İlaç / Tıbbi Cihaz": ["Tedarikçiye yapılan ilaç ve tıbbi cihaz iadelerini ornek'a otomatik gönderir", "Var, kullanılıyor", "10 dakikada bir otomatik çalışır, ekranı yok"], "ornek e-İrsaliye": ["Tedarikçiye iade/düzeltmede e-İrsaliye oluşturma, irsaliye durumunu ve PDF'ini görme", "Var, kullanılıyor", ""], "Oracle Integration Cloud (OIC)": ["Depo işlemlerini ERP'ye aktarır: satın alma talebi, sevk, mal kabul, tedarikçiye iade/düzeltme, sarf", "Var, kullanılıyor", ""], "Oracle Fusion ERP (REST)": ["ERP'den stok sorgulama, tedarik/satın alma talebi gönderme-iptal ve sipariş formu PDF'i alma", "Var, kullanılıyor", ""], "OBS (Ölüm Bildirim Sistemi)": ["Hastanın ölüm bildirimini Bakanlığın OBS sistemine giriş yapmış olarak açar, varsa bildirimi gösterir", "Var, kullanılıyor", "Ölüm bildirimi formundan"], "ICD-11 kodlama (Bakanlık)": ["Hekimin tanıyı Bakanlığın ICD-11 kodlama aracında seçmesi için oturum açar", "Pilot", "Yalnız koddaki pilot hekimlerde açık"], "MDAdvisor (yapay zekâ öneri)": ["Muayene metinlerinden tanı ve tetkik önerisi getirir", "Var, kullanılıyor", "Yalnız ayardaki servislerde"], "Medikte (sesle yazma)": ["Hekimin ses kaydını metne çevirip forma yazar", "Var, kullanılıyor", ""], "SepsisAI": ["Yoğun bakım hastası için sepsis riski tahmini", "Var, kullanılıyor", "Yoğun bakım ekranı"], "Medical Copilot": ["Ses kaydını metne çevirir, metinden sayfadaki form alanlarını doldurmayı önerir", "Var, kullanılıyor", ""], "CloudPeer HSM e-imza": ["Sunucudaki HSM ile (kartsız) e-imza: rapor PDF'i ve XML imzalama", "Var, kullanılıyor", ""], "CM EF API (Reçetem, iç servis)": ["CM'nin kendi EF API'si: Reçetem oturumunu açar, gelişin e-Nabız takip no'sunu verir", "Var, kullanılıyor", "DHG içi, dış kurum değil"]};
const BRAB={cm:"CM'den",en:"E-Nabız'dan",mm:"MM'den",ad:"CM Admin'den"},BRDA={cm:"CM'ye",en:"E-Nabız'a",mm:"MM'ye",ad:"CM Admin'e"},BRLO={cm:"CM'de",en:"E-Nabız'da",mm:"MM'de",ad:"CM Admin'de"};
const brKy=s=>String(s).replace(/^.*?Views\//,'').replace(/\.cshtml$/,'').replace(/^.*\/([\w-]+)\.component\.ts$/,(m,f)=>f.replace(/-/g,'')+'component').toLowerCase();
const brHum=s=>String(s).replace(/([a-zğüşıöç0-9])([A-Z])/g,'$1 $2').replace(/_/g,' ').trim();
let BRAD=null;
for(const g of ['cm','en','mm','ad',DATA_BASE])onData(g,()=>{BRK=null;BRAD=null});     // a project's rows or the UI map came in: the joined lists are made again
function brAdIx(){if(BRAD)return BRAD;const m=new Map(),eng=t=>/^[A-Za-z0-9 ]+$/.test(t);
  for(const pr of Object.values((typeof NV!=='undefined'&&NV.presets)||{}))for(const d of pr.n||[]){const t=d[0];if(!t)continue;
    for(const v of [d[4],...(Array.isArray(d[16])?d[16]:[])])if(typeof v==='string'&&v){const k=brKy(v);if(!m.has(k)||eng(m.get(k))&&!eng(t))m.set(k,t)}}
  for(const [c,t] of (D.EN&&D.EN.C)||[])if(!m.has(c.toLowerCase()))m.set(c.toLowerCase(),t);
  return BRAD=m}
// screens the UI map does not reach: their area's name (Pharmacy -> Eczane) instead of the code name
const BRAR={Ehr:'Tıbbi kart',Pharmacy:'Eczane',Nurse:'Hemşire',Maternity:'Gebelik',Examination:'Muayene',ItemAdmin:'Malzeme tanımları',Report:'Raporlar',
  Erp:'Depo',Charge:'Şarj',Debit:'Zimmet',Discharge:'Taburcu',StockCard:'Stok kartı',Warehouse:'Depo tanımları',Item:'Ürün tanımları',StationCharge:'İstasyon şarjı',
  UTS:'ÜTS',Core:'Genel',ENabiz:'E-Nabız mesajları',Kitchen:'Mutfak',Chemotherapy:'Kemoterapi',Operation:'Ameliyathane',Agenda:'Ajanda',Patient:'Hasta',Medula:'Medula',Lab:'Laboratuvar',Radiology:'Radyoloji',Account:'Giriş'};
const BRAD_EL={'Views/Examination/_ExaResume.cshtml':'Muayene özeti','Views/Ehr/Examination/ProfileForm.cshtml':'Profil formu','EhrController.PostDisasterInfo':'Olay Afet Bildirimi','EhrController.DeleteDisasterInfo':'Olay Afet Bildirimi','MaternityController.SendNewMaternityToEnabiz':'Gebelik bildirimi'};
function brScr(s){s=String(s||'').replace(/^DepoPlus\.Web:/,'').replace(/^ekran:\s*/,'').trim();if(!s||/^API:|\(\)$/.test(s))return '';if(/^job:/.test(s))return 'Zamanlanmış iş';
  if(BRAD_EL[s])return BRAD_EL[s];const ix=brAdIx();if(/\.cshtml$/.test(s)&&BRAD_EL['Views/'+s.replace(/^.*?Views\//,'')])return BRAD_EL['Views/'+s.replace(/^.*?Views\//,'')];
  if(/^\w+Controller\.\w+$/.test(s)){const a=typeof acts!=='undefined'?acts.find(x=>x.n===s):null,[c,y]=s.split('.'),cc=c.replace(/Controller$/,'');
    for(const v of [...(a?a.v:[]),`Views/${cc}/${y}`]){const t=ix.get(brKy(v));if(t)return t}
    return BRAR[cc]||brHum(cc)}
  const t=ix.get(brKy(s))||ix.get(s.toLowerCase());if(t)return t;
  if(/\.cshtml$|\/|Component$/.test(s)){const q=s.replace(/\.cshtml$/,'').replace(/^.*?Views\//,'').split('/').filter(Boolean);
    return q.map(x=>BRAR[x]).find(Boolean)||brHum(q.pop().replace(/^_+|Component$/g,''))}
  return s}
// a row's screens: its extras that name a screen (not "paket …", "tablo …", "ayar …" notes); a view row with none gives its own file
const BRNS=/^(WCF |paket |veri paketi|tablo |ayar |adres|Bakanlığa|AllowAnonymous|generic|elle |MM tablosu|yazan |okuyan |\+\d|\d+ API|ExternalAPI|DepoPlus \/)/i;
function brScrOf(rows){const o=[];for(const r of rows){const xs=(r[5]||[]).filter(t=>t&&!BRNS.test(t));
    if(xs.length)xs.forEach(t=>o.push(brScr(t)));else if(/\.cshtml$/.test(r[2]))o.push(brScr(r[2]))}
  const seen=new Set();return o.filter(t=>{const k=String(t).toLocaleLowerCase('tr');if(!t||seen.has(k))return false;seen.add(k);return true})}
const brList=(xs,n=2)=>xs.slice(0,n).join(', ')+(xs.length>n?` ve ${xs.length-n} ekran daha`:'');
// the table's plain name: E-Nabız package tables by their package, others from their column data comment, else from the name
function brTb(full){const i=full.indexOf('.'),sch=i>0?full.slice(0,i):'',tb=i>0?full.slice(i+1):full;
  const e=typeof ENCOL!=='undefined'?(ENCOL.T||[]).find(r=>r[0]===tb&&(!sch||sch==='ENABIZ')):null;if(e&&e[3])return `${e[3]} (${e[2]})`+((ENCOL.T||[]).filter(r=>r[2]===e[2]).length>1?' · '+brCap(tb.replace(/^E_NABIZ_/,'').replace(/_\d{3}$/,'')):'');
  const col=/^(MM_|DEPOPLUS)/.test(sch)?(typeof MMCOL!=='undefined'?MMCOL:null):sch==='KLINIK_ADM'?(typeof ADCOL!=='undefined'?ADCOL:null):/^CM_/.test(sch)?(typeof CMCOL!=='undefined'?CMCOL:null):null;
  const c=col&&(col.T||[]).find(r=>r[0]===full||r[0]===tb);if(c&&c[1]&&/[a-zğüşıöç]/.test(c[1])&&c[1].length<60)return c[1];
  return brCap(tb.replace(/^(E_NABIZ_|T_|V_)/,'').replace(/_\d{3}$/,''))}
const brCap=t=>{const w=String(t).toLowerCase().replace(/_/g,' ').trim();return w.charAt(0).toLocaleUpperCase('tr')+w.slice(1)};
function brPr(full){const n=full.split('.').pop(),pk=n.match(/PREPARE_(\d{3})/);
  if(pk){const e=typeof ENCOL!=='undefined'?(ENCOL.T||[]).find(r=>+r[2]===+pk[1]):null;return `${pk[1]} veri paketi hazırlanır${e&&e[3]?` (${e[3]})`:''}`}
  const m=n.match(/^(GET|INSERT|SAVE|ADD|UPDATE|DELETE|SET|CHECK)_(.+)$/);
  return m?{GET:'bilgi alınır',CHECK:'kontrol yapılır',UPDATE:'kayıt güncellenir',DELETE:'kayıt silinir'}[m[1]]||'kayıt yapılır':'işlem çalışır'}
// who starts the crossing and what happens: {fa: caller apps, fs: caller screens, w: what happens (after the arrow), ta: target, tn: target names}
function brPlain(x){const me=brMe,oth=Object.keys(BRN).filter(k=>k!==me&&x.o&&(x.o[k]||[]).length),name=x.k.slice(x.t.length+1);
  const serve=x.cm.length&&x.cm.every(r=>r[4]==='S'),ca=serve?oth:[me],ta=serve?[me]:oth,cr=serve?x.en:x.cm,tr=serve?x.cm:x.en;
  const fs=brScrOf(cr),t0=ta[0]||'',pk=brPk(x),pkn=pk?pk[1].replace(/^Veri paketi /,'').replace(' · ',' '):'';
  const out={fa:ca.map(k=>BRN[k]),fs,w:'',ta:ta.map(k=>BRN[k]),tn:[]};
  switch(x.t){
    case 'URL':{const pg=brScrOf(tr)[0]||brHum(name.replace(/\/\{\}$/,'').split('/').pop().replace(/-/g,' '));
      out.w=`${BRLO[t0]||''} "${pg}" sayfası açılır`;out.tn=[pg];break}
    case 'HTTP':{const seg=name.split(' ').pop().replace(/\/\{\}/g,'').split('/').pop()||'',meth=name.split(' ')[0];
      out.w=/delete|remove|cancel|iptal/i.test(seg)||meth==='DELETE'?`${BRAB[t0]||''} silinir`:/^(get|list|search|check|query)/i.test(seg)||meth==='GET'?`${BRAB[t0]||''} bilgi alınır`:`${BRDA[t0]||''} gönderilir`;
      if(pkn)out.w+=` (${pkn})`;out.tn=pkn?[pkn]:brScrOf(tr).slice(0,3);break}
    case 'PROC':out.w=`${(/^bilgi alınır/.test(brPr(name))?BRAB:BRLO)[t0]||''} ${brPr(name)}`;out.tn=[brPr(name)];break;
    case 'SVC':{const pv=(x.cm[0]||[])[7]||'';out.fa=[BRN[me]];out.fs=brScrOf(x.cm);out.ta=[pv];out.w=(BRSVN[x.k.slice(4)]||[])[0]||`${pv}: ${x.k.slice(4)}`;out.tn=[x.k.slice(4)];break}
    case 'TABLE':{const tn=brTb(name),ap=[[me,x.cm],...oth.map(k=>[k,x.o[k]])].filter(([,rs])=>rs.length);
      const w=ap.filter(([,rs])=>rs.some(r=>r[4]==='W')).map(([k])=>BRN[k]),r=ap.filter(([,rs])=>!rs.some(r=>r[4]==='W')).map(([k])=>BRN[k]);
      out.fa=w.length?w:ap.map(([k])=>BRN[k]);out.fs=brScrOf(ap.filter(([,rs])=>rs.some(r=>r[4]==='W')).flatMap(([,rs])=>rs));
      out.w=[w.length&&`${w.join(', ')} yazar`,r.length&&`${r.join(', ')} okur`].filter(Boolean).join(' · ')+(brEnD(x).some(t=>/Bakanlığa iletir/.test(t))?' · bakanlığa gider':'');
      out.ta=[];out.tn=[tn];out.tb=tn;break}
    default:out.w="veri E-Nabız'a uğramadan doğrudan bakanlığa gider (eski yol)";out.ta=['Sağlık Bakanlığı']}
  return out}
function brSum(x){const p=brPlain(x);if(x.t==='TABLE')return `${p.tb}: ${p.w}`;if(x.t==='SVC')p.w=`${p.ta[0]}: ${x.k.slice(4)}`;
  return `${p.fa.join(', ')}${p.fs.length?': '+brList(p.fs):''} → ${p.w}`.replace(/\s+/g,' ').trim()}
function brDescTech(x){if(x.t==='JOB'){const r=x.cm[0];return `${r[9]} Sıklık: ${r[7]}. Çalıştığı yer: ${r[1]}.`}
  if(brMe!=='cm'&&x.t!=='SVC'){const me=BRN[brMe],o=x.en.map(r=>r[2]),sv=[...new Set(x.cm.map(r=>r[2]))];
    return `${me}: ${sv.slice(0,3).join(', ')}${sv.length>3?` ve ${sv.length-3} kod daha`:''} (${[...new Set(x.cm.map(r=>BRW(r[4])))].join(', ')}).${o.length?` Karşı tarafta: ${[...new Set(o)].slice(0,3).join(', ')}.`:' Karşı tarafta kod bulunamadı.'}`}
  const name=x.k.slice(x.t.length+1),en0=x.en[0],pk=(brPk(x)||[0,''])[1],tb=(brEnD(x).find(t=>/^tablo /i.test(t))||'').replace(/^tablo /i,'');
  const s=[...new Set(x.cm.flatMap(r=>r[5]))].map(a=>a.replace(/Controller\./,'.')),sc=s.length?s.slice(0,3).join(', ')+(s.length>3?` ve ${s.length-3} ekran daha`:''):'';
  const w=x.cm.some(r=>r[4]==='W'),rd=x.cm.some(r=>r[4]==='R'),np=new Set(x.cm.map(r=>r[2])).size;
  switch(x.t){
    case 'HTTP':if(x.cm.every(r=>r[4]==='S'))return `CM ExternalAPI bu ucu sunar; çağıran: ${[...new Set(x.en.map(r=>r[2]))].slice(0,3).join(', ')||'?'}${brVals(x).length?`; yoldaki değer: ${brVals(x).join(', ')}`:''}.`;
      return `${sc?sc+' ekranından':'CM'} E-Nabız API'si çağrılır${en0?` (${en0[2]})`:''}${brVals(x).length?`; yoldaki değer: ${brVals(x).join(', ')}`:''}${pk?`; ${pk}`:''}${tb?`; E-Nabız bunu ${tb} tablosuna işler`:''}.`;
    case 'URL':return `CM'deki ${[...new Set(x.cm.map(r=>r[2].split('/').pop().replace(/\.cshtml$/,'')))].join(', ')} ekranı E-Nabız'ın "${en0?en0[2]:name}" sayfasını yeni pencerede açar${brVals(x).length?` (yoldaki değer: ${brVals(x).join(' / ')})`:''}; kullanıcı E-Nabız'a otomatik giriş yapar.`;
    case 'TABLE':if(!/^ENABIZ\./.test(name))return `${[['en',x.en.filter(r=>!(x.ad||[]).includes(r)&&!(x.mm||[]).includes(r))],['ad',x.ad||[]],['mm',x.mm||[]]].filter(([,rs])=>rs.length)
        .map(([k,rs])=>`${BRN[k]} bu tabloyu ${rs.some(r=>r[4]==='W')?'yazar':'okur'}`).join(', ')||'Başka uygulama bu tabloyu kullanır'}.${x.cm.length?` CM'de ${w?'yazan':'okuyan'} ${np} prosedür var${sc?`; ekranlar: ${sc}`:''}.`:' CM tarafında kodu yok (başka şema).'}`;
      if(/^(DEPOPLUS|MM_[A-Z]+)\./.test(name))return `CM ${np} prosedürle bu MM tablosuna ${w&&rd?'yazar ve okur':w?'yazar':'okur'}${sc?`; tetikleyen ekranlar: ${sc}`:''}.${x.en.length?` MM'de: ${[...new Set(x.en.map(r=>r[2]))].slice(0,2).join(', ')}.`:''}`;
      return `CM ${np} prosedürle bu E-Nabız tablosuna DB link (@RAPORDB) üzerinden ${w&&rd?'yazar ve okur':w?'yazar':'okur'}${sc?`; tetikleyen ekranlar: ${sc}`:''}.${x.en.length?` E-Nabız'da: ${pk||en0[2]}.`:" E-Nabız uygulamasında bu tabloyu kullanan kod yok (yalnız DB'de)."}`;
    case 'PROC':if(/^(DEPOPLUS|MM_[A-Z]+)\./.test(name))return `CM, MM veritabanındaki bu prosedürü çağırır${np?` (${np} CM prosedüründen)`:''}${sc?`; ekranlar: ${sc}`:''}.`;
      return /^CM_/.test(name)?`E-Nabız bu CM prosedürünü çağırır${sc?`; CM'de ${sc} ekranları da kullanır`:''}.`:`CM, E-Nabız veritabanındaki bu prosedürü çağırır${np?` (${np} CM prosedüründen)`:''}${sc?`; ekranlar: ${sc}`:''}.`;
    case 'SVC':{const bs=[...new Set(x.cm.map(brB))],h=[...new Set(x.cm.map(r=>r[8]))];
      return `${BRN[brMe]} bu DHG dışı servise ${bs.join(', ')} bölümünden bağlanır (${x.cm.length} yerde)${sc?`; ekranlar: ${sc}`:''}. Sağlayıcı: ${(x.cm[0]||[])[7]||'?'} · adres: ${h.join(', ')}.`}
    default:return 'Eski Windows servisi E-Nabız sistemine uğramadan veriyi doğrudan bakanlığa (SOAP) gönderir.'}}
// the card's content for the analyst: the link / address with the values it carries, what the other side does with it
// (package, table, ministry), the tables and procedures by their real names; code names keep a Turkish gloss
const BRPV={patientid:'hasta no',patientno:'hasta no',hastakayitid:'hasta kayıt (geliş) no',patientregistrationid:'hasta kayıt (geliş) no',patientregistryid:'hasta kayıt (geliş) no',
  username:'kullanıcı adı',facilitycode:'şube kodu',episode:'geliş no',episodeno:'geliş no',id:'kayıt no',role:'rol',prescriptionid:'reçete no',itemid:'ürün no',
  msvscode:'MSVS kodu',labreportid:'lab rapor no',ipadress:'IP adresi',keyno:'soru (KEYNO)',syscode:'SYS takip kodu',draftno:'taslak no',skrscodeid:'SKRS kodu',
  transmissionid:'gönderim no',warehouseid:'depo no',requestid:'istek no',servicecode:'hizmet kodu',configid:'ayar no'};
function brParams(x){const seen=new Map();
  for(const r of [...x.cm,...x.en])for(const v of [r[7],r[2],...(r[5]||[])])if(typeof v==='string'){
    for(const m of v.matchAll(/\{(\w+)\}/g))if(!seen.has(m[1].toLowerCase()))seen.set(m[1].toLowerCase(),[m[1],'yol']);
    const g=v.match(/\(\?([\w&]+)\)/);if(g)g[1].split('&').forEach(q=>{if(!seen.has(q.toLowerCase()))seen.set(q.toLowerCase(),[q,'adres sonu'])})}
  return [...seen.values()]}
function brContent(x){const name=x.k.slice(x.t.length+1),L=[],C=t=>`<code>${esc(t)}</code>`,row=(h,v)=>v&&L.push(`<tr><th>${esc(h)}</th><td>${v}</td></tr>`);
  const path=[...x.cm,...x.en].map(r=>r[7]).find(v=>typeof v==='string'&&v.includes('/'))||name,ps=brParams(x);
  const q=ps.filter(p=>p[1]==='adres sonu').map(p=>p[0]);
  if(x.t==='URL')row('Link',C(path.replace(/^\S+\s/,'')+(q.length?'?'+q.map(k=>`${k}=…`).join('&'):'')));
  if(x.t==='HTTP')row('Adres',C(path));
  if(ps.length){const g=new Map();for(const [k] of ps){const m=BRPV[k.toLowerCase()]||brHum(k).toLowerCase();if(!g.has(m))g.set(m,[]);g.get(m).push(k)}
    row(x.t==='URL'?'Linkte giden bilgi':'Giden bilgi',[...g].map(([m,ks])=>`${esc(m)} <span class="br-cf">${ks.map(esc).join(' / ')}</span>`).join('<br>'))}
  const scr=[...x.cm,...x.en].filter(r=>/\.cshtml$/.test(r[2])).map(r=>`${esc(brScr(r[2]))} <span class="br-cf">${esc(r[2].replace(/^.*?Views\//,''))}</span>`);
  if(scr.length)row(x.t==='URL'?'Linkin olduğu ekran':'Ekran',[...new Set(scr)].join('<br>'));
  const ex=[...x.cm,...x.en].flatMap(r=>r[5]||[]),pk=ex.filter(t=>/^(veri )?paket\s+\d+/i.test(t)).map(t=>t.replace(/^(veri )?paket\s+/i,'').replace(/\s*-\s*/,' · ')),tb=ex.filter(t=>/^tablo /i.test(t)).map(t=>t.replace(/^tablo /i,''));
  if(pk.length)row('Veri paketi',[...new Set(pk)].map(esc).join(', '));
  if(tb.length)row("E-Nabız'da yazdığı tablo",[...new Set(tb)].map(C).join(' '));
  if(ex.some(t=>/Bakanlığa iletir/.test(t)))row('Sonra',"E-Nabız veriyi Sağlık Bakanlığı'na (SYS) iletir");
  if(x.t==='TABLE'){row('Tablo',C(name));
    const by=m=>[...new Set([...x.cm,...x.en].filter(r=>r[1]!=='table'&&r[2]!==name&&(r[4]===m||m==='R'&&r[4]!=='W')).map(r=>String(r[2]).replace(/^(CM Admin|MM|E-Nabız) · /,'')))];
    const w=by('W'),r=by('R');if(w.length)row('Yazan',w.slice(0,6).map(C).join(' ')+(w.length>6?` +${w.length-6}`:''));if(r.length)row('Okuyan',r.slice(0,6).map(C).join(' ')+(r.length>6?` +${r.length-6}`:''))}
  if(x.t==='PROC'){row('Prosedür',C(name));const c=[...new Set(x.cm.concat(x.en).filter(r=>r[4]==='C'&&!name.endsWith(r[2])).map(r=>r[2]))];if(c.length)row('Çağıran',c.slice(0,6).map(C).join(' ')+(c.length>6?` +${c.length-6}`:''))}
  if(x.t==='SVC'){const d=BRSVN[x.k.slice(4)];if(d)row('Durum',esc(d[1]+(d[2]?' · '+d[2]:'')));const h=[...new Set(x.cm.map(r=>r[8]).filter(Boolean))];
    if(h.length)row('Adres',h.map(u=>`<a href="https://${esc(u)}" target="_blank" rel="noopener noreferrer"><code>${esc(u)}</code></a> <span class="br-cf">${/test|demo/i.test(u)?'test':'canlı'}</span>`).join('<br>'))}
  return L.length?`<div class="br-cts"><table>${L.join('')}</table></div>`:''}
function brDesc(x){if(x.t==='JOB')return brDescTech(x);
  const add=[x.t==='URL'&&"Sayfa yeni pencerede açılır, kullanıcı otomatik giriş yapar.",
    brVals(x).some(v=>/patient|hasta|regist/i.test(v))&&'Seçili hastanın bilgisiyle çalışır.',
    brEnD(x).some(t=>/Bakanlığa iletir/.test(t))&&"Veri E-Nabız üzerinden Sağlık Bakanlığı'na iletilir.",
    x.t==='TABLE'&&/LOG|HATA/.test(x.k)&&'Hata ya da gönderim kaydı tutan tablo.'].filter(Boolean);
  return add.join(' ')}
function bridge(){
  brMe=grpOf(view);const me=BRN[brMe],others=Object.keys(BRN).filter(k=>k!==brMe),jobV=/^job/.test(view),isT=x=>jobV?x.t==='JOB':x.t!=='JOB';
  const sec=$('#v-br'),q=lc(brF.q.trim()),all=brKeys().map(x=>brMe==='cm'?{...x,o:x,en:[...x.en,...x.mm,...x.ad]}:{...x,o:x,cm:x[brMe],en:others.flatMap(k=>x[k])}),inV=x=>x.cm.length&&(x.en.length||x.t==='SVC'||x.t==='EXT'||x.t==='JOB'||brMe==='cm'&&x.cm.some(r=>r[4]!=='S'));      // only crossings CM takes part in (E-Nabız's own endpoints stay out)
  // search looks at everything a card shows: names, files, screens, provider / host and the opened parts (connection, body, answer, description)
  const rTx=r=>[r[2],r[3],r[5].join(' '),r[7],r[8],r[9]&&typeof r[9]==='object'?JSON.stringify(r[9]):r[9],r[10]].filter(v=>v!=null&&v!=='').join(' ');
  const hit=x=>!q||qHit(q,x.k+' '+x.cm.map(rTx).join(' ')+' '+x.en.map(rTx).join(' ')+' '+(()=>{try{return brDesc(x)+' '+brDescTech(x)}catch(_){return ''}})());
  // "Bölüm" filter keeps only that part's CM rows (a crossing with none left drops out)
  const byB=x=>brF.b?{...x,cm:x.cm.filter(r=>brB(r)===brF.b)}:x;
  const keys=all.map(byB).filter(x=>isT(x)&&(jobV||!brF.t||x.t===brF.t)&&(!brF.b||x.cm.length)&&inV(x)&&hit(x));
  const cnt=t=>all.map(byB).filter(x=>x.t===t&&(!brF.b||x.cm.length)&&inV(x)).length;
  const bc=new Map();for(const x of all)if((!brF.t||x.t===brF.t)&&inV(x))for(const b of new Set(x.cm.map(brB)))bc.set(b,(bc.get(b)||0)+1);
  const bl=[...bc].sort((a,b)=>(a[0]==='DB')-(b[0]==='DB')||b[1]-a[1]);
  const tip=rs=>rs.map(r=>`${r[2]} (${(BRM[r[4]]||[r[4]])[0]}) — ${r[3]}`).join('\n');
  const left=x=>{if(!x.cm.length)return '<span class="none">—</span>';
    const s=[...new Set(x.cm.flatMap(r=>r[5]))],code=[...new Set(x.cm.map(r=>r[2]))];
    const sc=s.slice(0,5).map(a=>`<span class="br-a" data-act="${esc(a)}">${esc(a.replace(/Controller\./,'.'))}</span>`).join('')+(s.length>5?`<span class="br-x">+${s.length-5}</span>`:'');
    const short=c=>/\.cshtml$/.test(c)?c.split('/').pop().replace(/\.cshtml$/,''):c;      // no screen action: the code itself (a view file, a proc)
    const bs=[...new Set(x.cm.map(brB))].map(b=>`<span class="br-b">${esc(b)}</span>`).join('');
    return `${bs}${sc||code.slice(0,3).map(c=>`<span class="br-x">${esc(cut(short(c),40))}</span>`).join('')+(code.length>3?`<span class="br-x">+${code.length-3}</span>`:'')}<span class="br-m" title="${esc(tip(x.cm))}">${code.length} ${me} kodu${x.cm.some(r=>r[6])?' (CM grafiği)':''}</span>`};
  const mid=x=>{if(x.t==='JOB'){const r=x.cm[0];return `<b>${esc(x.k.slice(4))}</b><span class="br-m">${esc(r[7]||'')}</span>`}
    const name=x.k.slice(x.t.length+1),e=x.t==='TABLE'&&EN?EN.E.findIndex(y=>y[1]===name):-1,m=[...new Set(x.cm.map(r=>r[4]))];
    return `<b${e>=0?` class="br-ent" data-ent="${e}" title="E-Nabız Entity / Tablo sekmesinde"`:''}>${esc(brDisp(x)).replace(/\//g,'/<wbr>')}</b><span class="br-m">${m.map(BRW).join(' · ')}</span>`};
  const right=x=>{if(x.t==='JOB')return `<span class="br-x br-e">${esc(x.cm[0][8]||'—')}</span>`;
    if(x.t==='SVC'){const r=x.cm[0]||[],h=[...new Set(x.cm.map(r=>r[8]))];
      return `<span class="br-x br-e">${esc(r[7]||'')}</span>${h.slice(0,2).map(t=>`<span class="br-x">${esc(t)}</span>`).join('')}${h.length>2?`<span class="br-m">+${h.length-2}</span>`:''}`}
    if(!x.en.length)return `<span class="none">${x.t==='EXT'?'E-Nabız sistemine uğramaz':'—'}</span>`;
    const r=x.en[0],d=r[5].slice(0,2);
    return `<span class="br-x br-e" title="${esc(tip(x.en)+'\n'+r[5].join('\n'))}">${esc(cut(r[2],40))}</span>${d.map(t=>`<span class="br-x">${esc(cut(t,38))}</span>`).join('')}${x.en.length>1?`<span class="br-m">+${x.en.length-1}</span>`:''}`};
  // every row's details fold under coloured arrows, all closed: a service with connection info gets one section per part,
  // the other rows one "Açıklama" section; Zamanlanmış işler keep their Açıklamalar switch
  const svc=x=>x.cm.some(brCall)||x.t==='SVC'&&x.cm.some(r=>typeof r[9]==='string'&&r[9]);
  const det=x=>jobV?(brF.d?`<div class="br-d">${brJobHtml(x.cm[0])}</div>`:''):`<div class="br-d br-fs">${svc(x)?brSvcHtml(x):brFold(x.k,'Açıklama','gen',`<p>${esc(brDesc(x))}</p>`)}</div>`;
  const brJobWhy=r=>{const t=String(r[9]||''),g=k=>{const m=t.match(new RegExp(k+':\\s*([\\s\\S]*?)(?=\\s*(?:Ne işe yarardı|Ne işe yarar|Kapalı|Kapatan):|$)'));return m?m[1].trim().replace(/\.$/,''):''};
    const w=g('Ne işe yarar')||g('Ne işe yarardı');return {w:w?w.charAt(0).toLocaleUpperCase('tr')+w.slice(1):'',off:g('Kapalı')}};
  const BRCLK='<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 4.5V8l2.4 1.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';
  const jobRow=x=>{const r=x.cm[0],j=brJobWhy(r),to=r[8]&&r[8]!=='—'?r[8]:'';return `<div class="br-row br-job"><div class="br-jn">${esc(x.k.slice(4))}</div>`
    +`<div class="br-jw">${esc(j.w)}${j.w?'.':''}${to?`<span class="br-jt">→ ${esc(to)}</span>`:''}</div>`
    +`<div class="br-jf"><span class="br-jfp" title="${esc(r[7]||'')}">${BRCLK}${esc(String(r[7]||'—').replace(/\s*\(.*$/,''))}</span></div></div>`};
  const row0=x=>`<div class="br-row"><div class="br-c">${left(x)}</div><div class="br-k">${mid(x)}</div><div class="br-c">${right(x)}</div>${det(x)}</div>`;
  // every crossing (API, page, service, procedure, table) is a closed card like a Jira item: arrow, kind or provider, name, how it is used, the other side in short;
  // the arrow opens its three labelled parts (this side, crossing, other side) and the sections below them. Jobs keep the plain row.
  const BRTAG={HTTP:'Bağlantı',URL:'Sayfa açma',TABLE:'Tablo',PROC:'İşlem',EXT:'Eski yol'},hl=[brMe==='cm'?'CM ekranları':me+' tarafı','Geçiş noktası',brMe==='cm'?'E-Nabız / karşı taraf':'Karşı taraf'];
  const chips=xs=>xs.slice(0,6).map(t=>`<span class="br-x">${esc(cut(t,48))}</span>`).join('')+(xs.length>6?`<span class="br-m">+${xs.length-6}</span>`:'');
  const plainBox=x=>{const p=brPlain(x);return [`${p.fa.map(a=>`<b class="br-ap">${esc(a)}</b>`).join(' ')}${chips(p.fs)}`,`<span class="br-wt">${esc(p.w)}</span>`,
    `${p.ta.map(a=>`<b class="br-ap">${esc(a)}</b>`).join(' ')}${chips(p.tn)}`]};
  const row=x=>{if(jobV)return jobRow(x);const k='r:'+x.k,sv=x.t==='SVC';
    return `<details class="sm-sec br-card" data-k="${esc(k)}"${isOpen(k,false)?' open':''}><summary><span class="jr-pre">${esc(sv?(x.cm[0]||[])[7]||'?':BRTAG[x.t]||x.t)}</span><b>${esc(brSum(x))}</b></summary>`
      +`<div class="br-in">${plainBox(x).map((v,i)=>`<div class="br-ip br-ip${i}"><span class="br-il">${['Nereden',x.t==='SVC'?'Ne işe yarar':'Ne olur','Nereye'][i]}</span><div class="br-c">${v}</div></div>`).join('')}</div>`
      +brContent(x)+`<div class="br-d br-fs">${x.cm.some(brCall)||x.t==='SVC'&&x.cm.some(r=>typeof r[9]==='string'&&r[9])?brSvcHtml(x):brDesc(x)?`<p class="br-ds">${esc(brDesc(x))}</p>`:''}</div></details>`};
  const sum=xs=>String(xs.length);
  // path -> subject -> rows; a group remembers whether it was opened or closed (search opens everything)
  // order: calls and pages first, then outside services, procedures, tables last
  const ord={HTTP:0,URL:1,SVC:2,EXT:3,PROC:4,TABLE:5,JOB:6},T=new Map();
  for(const x of keys){if(!T.has(x.t))T.set(x.t,new Map());const [n,l]=brSub(x),G=T.get(x.t);if(!G.has(l))G.set(l,{n,xs:[]});G.get(l).xs.push(x)}
  const isOpen=(k,def)=>q?true:k in brOpen?brOpen[k]:def;
  let html='';
  for(const t of [...T.keys()].sort((a,b)=>ord[a]-ord[b])){const G=[...T.get(t)].sort((a,b)=>a[1].n-b[1].n||a[0].localeCompare(b[0])),xs=G.flatMap(g=>g[1].xs),kt='t:'+t;
    // a single kind (the jobs tab) needs no heading: its rows stand alone (the wrapper keeps the colours)
    // jobs: the running ones first, closed / not running ones (r[10] = 'kapalı') in their own group below
    if(jobV){const all2=G.flatMap(g=>g[1].xs),off=x=>/kapal|çalışm/i.test(x.cm[0][10]||'');
      for(const [l,xs2] of [['Çalışan',all2.filter(x=>!off(x))],['Kapalı / çalışmayan',all2.filter(off)]])if(xs2.length)
        html+=`<div class="br-sec" data-t="${t}"><div class="br-jh">${l} <span class="br-m">${xs2.length}</span></div>${xs2.map(row).join('')}</div>`;continue}
    html+=`<details class="br-sec" data-t="${t}" data-k="${esc(kt)}"${isOpen(kt,true)?' open':''}><summary><b>${esc(BRT[t]||t)}</b><span class="br-m">${sum(xs)}</span></summary>`;
    for(const [l,g] of G){g.xs.sort((a,b)=>b.cm.filter(r=>r[4]==='W').length-a.cm.filter(r=>r[4]==='W').length||b.cm.length-a.cm.length||a.k.localeCompare(b.k));
      if(G.length===1){html+=g.xs.map(row).join('');continue}
      const ks='s:'+t+':'+l;
      html+=`<details class="br-sub" data-k="${esc(ks)}"${isOpen(ks,g.xs.length<=8)?' open':''}><summary>${esc(l)}<span class="br-m">${sum(g.xs)}</span></summary>${g.xs.map(row).join('')}</details>`}
    html+='</details>'}
  sec.innerHTML=`<div class="bar"><input type="text" id="brq" placeholder="Tablo, uç, prosedür ya da ekran ara…" value="${esc(brF.q)}">
    ${jobV?'':`<span class="fm-vw" role="group" aria-label="Yol">${[['','Hepsi'],['HTTP','Bağlantı'],['URL','Sayfa açma'],['SVC','Dış kurum'],['EXT','Eski yol'],['PROC','İşlem'],['TABLE','Tablo']].map(([t,l])=>`<button type="button" data-brt="${t}" class="${brF.t===t?'on':''}">${l}${t?` (${cnt(t)})`:''}</button>`).join('')}</span>`}
    ${jobV?'':`<select id="brb">${fo('','Bölüm: hepsi',brF.b)}${bl.map(([b,n])=>fo(b,`Bölüm: ${b} (${n})`,brF.b)).join('')}</select>`}
    ${jobV?'':'<button type="button" class="lnk" id="brx">Grupları aç / kapat</button>'}<span class="br-info" role="button" aria-label="Açıklama" tabindex="0" title="${esc(jobV?`Zamanlanmış işler (${me}): ne zaman çalıştığı ve ne işe yaradığı.`:`${BRG[brMe]} dışarıyla bağlantıları: hangi ekrandan nereye gidildiği ve ne olduğu.`)}">ⓘ</span></div>
    ${jobV&&html?'<div class="br-h br-jhd"><span>İş</span><span>Ne işe yarar · gittiği yer</span><span style="text-align:right">Sıklık</span></div>':''}${html||`<p class="note">${jobV?'Zamanlanmış iş verisi yok.':BR[brMe]&&BR[brMe].length?'Uyan geçiş noktası yok.':'Dış bağlantı verisi yok.'}</p>`}`;
  typed('brq',v=>brF.q=v);
  sec.querySelectorAll('[data-brt]').forEach(b=>b.onclick=()=>{brF.t=b.dataset.brt;render()});
  if($('#brd'))$('#brd').onchange=e=>{brF.d=e.target.checked;render()};if($('#brb'))$('#brb').onchange=e=>{brF.b=e.target.value;render()};
  // while searching, the folded parts that hold the match open too (before the toggle handlers, so it is not remembered)
  if(q)sec.querySelectorAll('details.br-f').forEach(d=>{if(qHit(q,[...d.children].filter(c=>c.tagName!=='SUMMARY').map(c=>c.textContent).join(' ')))d.open=true});
  sec.querySelectorAll('details[data-k]').forEach(d=>d.ontoggle=()=>{brOpen[d.dataset.k]=d.open});
  sec.querySelectorAll('details.br-f').forEach(d=>d.ontoggle=()=>{if(!q)brSvOpen[d.dataset.sk]=d.open});brCallBtns(sec);
  if($('#brx'))$('#brx').onclick=()=>{const ds=[...sec.querySelectorAll('details.br-sub')],o=!ds.some(d=>d.open);ds.forEach(d=>{d.open=o;brOpen[d.dataset.k]=o})};
  sec.querySelectorAll('[data-act]').forEach(s=>s.onclick=()=>{const a=acts.find(x=>x.n===s.dataset.act);if(!a)return;Object.assign(scrF,{all:false,proc:'',tab:'',mode:''});selCtrl=a.c;actFilter=a.n.split('.').slice(1).join('.');scrPin=null;(selScr=null,go('scr'));scrollTo(0,0)});
  sec.querySelectorAll('[data-ent]').forEach(s=>s.onclick=()=>{enSel=+s.dataset.ent;enMode='ent';go('ent');scrollTo(0,0)});
}
// the same view in every application's "Dış bağlantılar" tab, each from its own side
for(const [v,g] of [['brc','cm'],['bre','en'],['brm','mm'],['bra','ad'],['jobc','cm'],['jobe','en'],['jobm','mm'],['joba','ad']]){VIEWS[v]=bridge;GRP[v]=g;SECV[v]='br';DATA_VDEP[v]=['cm','en','mm','ad'];     // a row names the other side's tables from that project's column data
  
  HOOK.state[v]=()=>({q:brF.q,t:brF.t,d:brF.d,b:brF.b});HOOK.load[v]=(g2,n2,b2)=>{Object.assign(brF,{q:g2('q'),t:g2('t'),d:b2('d'),b:g2('b')})}}
Object.assign(SHORT,{'#kopru':'brc'});
HOOK.ck.push(add=>brKeys().filter(x=>x.cm.length||x.t==='URL').forEach(x=>add('Dış bağlantı',x.k.slice(x.t.length+1),`${BRT[x.t]||x.t} · ${['cm','en','mm','ad'].filter(k=>(x[k]||[]).length).map(k=>`${BRN[k]} ${x[k].length}`).join(' · ')}`,()=>{Object.assign(brF,{q:x.k.slice(x.t.length+1),t:''});go('brc')})));
