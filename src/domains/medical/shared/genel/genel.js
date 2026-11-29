// Genel: hospital-wide counts read from PREPROD (core/tools/genel.py state, every day at 17:00 on the server): when the hospitals are busy,
// the monthly volume, the health of the integrations. Data: GENEL (genel/data/genel_state.js, group gn), read while drawing; null = never read.
let GN=null;const gnF={src:'',sube:'',per:'g',es:'e',ks:'a',ak:'a',bs:'',bh:'',hp:'a',yv:'',yd:'',pb:''};
onData('gn',()=>{GN=typeof GENEL!=='undefined'?GENEL:null});
const GN_DAY=['Pzt','Sal','Çar','Per','Cum','Cmt','Paz'],GN_DAYL=['Pazartesi','Salı','Çarşamba','Perşembe','Cuma','Cumartesi','Pazar'];
const GN_MON=['Oca','Şub','Mar','Nis','May','Haz','Tem','Ağu','Eyl','Eki','Kas','Ara'];
const GN_Y=[['muayene','Muayene'],['order','Order'],['form','Form']];
// what each figure is counted from, in plain words: written under the charts ("Neye göre")
const GN_YB={muayene:'Polikliniğe ayaktan geliş: hasta kabulünde açılan her geliş, açıldığı saatte bir kayıt sayılır.',
  order:'Hekimin girdiği her istem (ilaç, tetkik, konsültasyon, diyet …), kaydedildiği saatte bir kayıt sayılır.',
  form:'Doldurulan her tıbbi form, kaydedildiği saatte bir kayıt sayılır (silinen form da sayılır).'};
const gnNb=rows=>`<div class="gn-nb"><b>Neye göre</b>${rows.map(([l,t])=>`<div><span>${esc(l)}</span>${t}</div>`).join('')}</div>`;
const GN_A=[['muayene','Muayene','Polikliniğe ayaktan geliş sayısı: hasta kabulünde açılan her geliş bir sayılır, geliş tarihine göre.'],
  ['yatis','Yatış','Yatışlı geliş sayısı: her yatış kabulü bir sayılır, yatış tarihine göre.'],
  ['ameliyat','Ameliyat','Yapılan ameliyat seansı sayısı: ameliyat kaydı girilmiş her randevu bir sayılır, ameliyat tarihine göre. Kaydı girilmeyen (yapılmayan, iptal edilen) randevu sayılmaz.'],
  ['recete','Reçete',"Medula'ya gönderilen e-reçete sayısı: her e-reçete numarası bir kez sayılır (reçetedeki ilaç sayısı değil), gönderim tarihine göre."],
  ['lab','Laboratuvar istemi','Numunesi alınan istem sayısı: numune numarası verilmiş her istem bir sayılır, istem tarihine göre.']];
const GN_E=[['enabiz','E-Nabız','E-Nabız gönderimleri (gönderim kaydının durumu).'],['uts','ÜTS','ÜTS kullanım bildirimleri. Sınıf III olmayan ürünler sayılmaz.'],
  ['its','İTS','İTS bildirim satırları (sonuç kodu 00000 başarılı).'],['erp','ERP','ERP\'ye giden transfer talebi, satın alma talebi ve tedarikçi iadesi. Silinen talep sayılmaz.'],
  ['medula','Medula e-reçete',"Medula'ya gönderilen e-reçete kayıtları (sonuç kodu 0000 başarılı)."]];
// what sent / failed / waiting mean for each integration (core/tools/genel.py ENT), written under its chart
const GN_EK={enabiz:['E-Nabız kaydı kabul etti; gönderim tamamlandı.','E-Nabız kaydı reddetti ya da gönderim başarısız oldu.','Gönderim sırada ya da sürüyor.'],
  uts:['ÜTS kullanım bildirimi tamamlandı (iptal bildirimi de).','ÜTS bildirimi reddetti, eski doğrudan gönderim hata aldı ya da havuzda yeterli stok yok.',"Bildirim gönderildi, ÜTS'den sonuç bekleniyor."],
  its:['İTS bildirimi başarılı döndü (sonuç kodu 00000).',"İTS başka bir sonuç koduyla reddetti ya da bildirim İTS'ye gönderilemedi.","Bildirim için İTS'den henüz sonuç gelmedi."],
  medula:["Medula e-reçeteyi kabul etti (sonuç kodu 0000).","Medula başka bir sonuç koduyla döndü; kodlar aşağıdaki listededir.","Gönderildi, Medula'dan sonuç kodu yazılmadı."],
  erp:['ERP talebi ya da iadeyi aldı.',"ERP'ye gönderilemedi ya da ERP hata döndü; ekranda “ERP'ye Gönderilemedi” yazar.","Kayıt açıldı, ERP'ye gönderim sonucu yazılmadı."]};
const GN_EP={kullanim:'Kullanım bildirimi',bildirim:'Bildirim',gonderim:'Gönderim',ikmal:'Transfer talebi',recete:'E-reçete',satinalma:'Satın alma talebi',iade:'Tedarikçi iadesi'};
const GN_S=[['b','Başarılı'],['h','Hatalı'],['w','Bekleyen']];
const gnN=v=>(v||0).toLocaleString('tr'),gnPct=(a,b)=>b?'%'+(100*a/b).toLocaleString('tr',{maximumFractionDigits:a&&100*a/b<1?1:0}):'–';
const gnHr=h=>String(h).padStart(2,'0')+':00',gnMon=m=>{const [y,mo]=m.split('-');return GN_MON[+mo-1]+' '+y.slice(2)};
const gnK=(v,l,i,w)=>`<div class="jy-k gn-k${w?' jy-kw':''}" style="--pc:var(--app)"><b>${v}</b><span>${l}${i?infoI('gn-'+l,`<div class="tpt"><b>${esc(l)}</b></div>${i}`,'Nasıl hesaplanır'):''}</span></div>`;
function gnNone(sec){sec.innerHTML='<p class="note">Genel istatistik verisi yok.</p>'}
function gnBar(sec,ctl,info){const d=GN;return `<div class="bar">${ctl}<span class="sp"></span><span class="gn-rd"${d.snap?` data-tt="PREPROD canlının kopyasıdır; veri ${esc(d.snap)} itibarıyladır."`:''}>Son okuma: ${esc(d.date)} · ${esc(d.env)}${d.snap?` (kopya ${esc(d.snap.slice(11))})`:''}</span>${infoI('gn-src-'+view,info)}${gnAnBanner()}</div>`}
// a part read in an earlier round (this round could not read it) says when
// a section read on another day than the last read (a read of the same day is one load in parts, not a failed part), or with periods
// the incremental read has not reached yet (k: genel.py fills them run by run)
const gnOld=(o,l)=>{if(!o||!o.d)return '';const old=o.d.slice(0,10)!==GN.date.slice(0,10),k=+o.k||0;if(!old&&!k)return '';
  return `<p class="gn-old">${l?esc(l)+': ':old?'Bu bölüm ':'Bu bölümün '}${old?`${esc(o.d)} okumasındandır; son okumada okunamadı.`:''}${old&&k?' ':''}${k?`${k} dönem henüz okunmadı; sonraki okumalarda tamamlanır.`:''}</p>`};

// Entegrasyon uyarısı: the last 7 days' error rate is over twice the 30 days' and at least 10 records failed in those 7 days -> [rate 7, rate 30]
function gnAlert(g,days){const s=ds=>ds.reduce((a,d)=>{const v=(g||{})[d]||[0,0,0];return [a[0]+v[0],a[1]+v[1]]},[0,0]),w=s(days.slice(-7)),m=s(days);
  const r7=w[0]+w[1]?100*w[1]/(w[0]+w[1]):0,r30=m[0]+m[1]?100*m[1]/(m[0]+m[1]):0;return w[1]>=10&&r7>2*r30?[r7,r30]:null}
// Dikkat: the unusual days of the integrations. Each series (a source's total from GENEL.ent, each type from GENEL.gun) is checked on the last
// 7 complete days: the count against the same weekday of the weeks before (a Sunday is always low), the error rate against the 7 days
// before. A source's last complete day is the day before its newest record (the read day is not over; a PREPROD copy may end earlier).
const GN_GS=[['enabiz','E-Nabız','Paket'],['its','İTS','Bildirim'],['uts','ÜTS','İşlem tipi'],['erplog','ERP servisleri','Servis']];
const GN_TN={its:{GOODS_RECEIVE:'Mal alım',SARF:'Sarf',CONSUME_CANCEL:'Sarf iptali',DEAKTIVASYON:'Deaktivasyon',GOODS_RETURN:'Mal iade',TRANSFER:'Transfer',NAKIL_CANCEL:'Transfer iptali',
    SATIS:'Satış',SATIS_CANCEL:'Satış iptali',SHIPMENT_NOTIFICATION:'Sevkiyat bildirimi',HASTANE_GOODS_CONSUME:'Hastane mal sarfı'},
  erplog:{SupplyRequest:'Transfer talebi',PurchaseRequest:'Satın alma talebi',CreateMaterialMovement:'Muhtelif işlemler',ShipmentRequest:'Sevkiyat',
    ShipmentIntegration:'Sevkiyat (işlem özeti)',eWayBillRequest:'e-İrsaliye',WaybillIntegration:'e-İrsaliye (işlem özeti)',eTakeDeliveryRequest:'Teslim alma',SupplierReturn:'Tedarikçi iadesi',
    SupplierCorrection:'Teslim alma düzeltmesi',ProductSupplyRequestDetailCancel:'Transfer talebi satır iptali',ProductPurchaseRequestDetailCancel:'Satın alma talebi satır iptali',
    UpdateSupplyStatuRequest:'Transfer talebi durum sorgusu',UpdateShipmentStatuRequest:'Sevkiyat durum sorgusu',UpdateStatuPurchaseRequest:'Satın alma durum sorgusu',
    InventoryOnhandBalances:'Eldeki stok sorgusu',GetPOFormPdf:'Sipariş formu (PDF)',GetViewWaybill:'İrsaliye (PDF)'}};
function gnTn(s,k){if(k==='')return 'Tür boş';if(s==='enabiz')return k+' · '+((((GN.ek||{}).enabiz||{}).ad||{})[k]||'Paket');if(s==='uts')return 'Tip '+k;return (GN_TN[s]||{})[k]||String(k)}
const gnAdd=(d,n)=>{const t=gnDay(d);t.setDate(t.getDate()+n);return gnIso(t)};
const GN_ERPS=['SupplyRequest','PurchaseRequest','ProductSupplyRequestDetailCancel','ProductPurchaseRequestDetailCancel','ShipmentRequest','eWayBillRequest','eTakeDeliveryRequest','SupplierReturn','SupplierCorrection','CreateMaterialMovement'];
const GN_DIKV={vol:'Hacim',err:'Hata oranı'};
// ERP calls that only look something up (status, PDF, stock on hand) follow the users' clicks, not a process: they are left out
const GN_ERPQ=/^(Update\w*Statu\w*|Get\w+|\w*PDF\w*|InventoryOnhandBalances)$/i;
let GN_AN=null;
function gnAn(){if(GN_AN&&GN_AN.at===GN.date)return GN_AN;const F=[],S=[],E=GN.ent||{},G=GN.gun||{};
  const today=gnIso(gnDay(GN.date.slice(6,10)+'-'+GN.date.slice(3,5)+'-'+GN.date.slice(0,2)));
  const add=(src,sl,tl,g,erp,win)=>{const ds=Object.keys(g).filter(d=>{const v=g[d];return v[0]+v[1]+v[2]}).sort();if(!ds.length)return;
    S.push({src,sl,tl,g,erp,lo:gnAdd(today,-win),last:ds[ds.length-1]})};
  for(const [k,l] of GN_E)if(E[k]&&E[k].g)add(k,l,'Toplam',E[k].g,0,29);
  for(const [k,l] of GN_GS){const o=G[k];if(!o)continue;const by={},tot={};
    for(const [d,t,b,h,w] of o.r||[]){if(k==='erplog'&&GN_ERPQ.test(t))continue;const x=(by[t]=by[t]||{});x[d]=[b,h,w];const y=(tot[d]=tot[d]||[0,0,0]);y[0]+=b;y[1]+=h;y[2]+=w}
    const ec=k==='erplog'&&!o.u;     // an older read counted calls (its third figure is the Start rows); per document the three add up
    if(k==='erplog')add(k,l,'Toplam',tot,ec,36);
    for(const t of Object.keys(by))add(k,l,gnTn(k,t),by[t],ec,36)}
  const lastOf={};for(const s of S)if(!lastOf[s.src]||s.last>lastOf[s.src])lastOf[s.src]=s.last;
  for(const s of S){const end=gnAdd(lastOf[s.src],-1),lo=s.lo,v=d=>s.g[d]||[0,0,0],n=d=>{const x=v(d);return s.erp?Math.max(x[2],x[0]+x[1]):x[0]+x[1]+x[2]};
    s.end=end;
    for(let i=0;i<7;i++){const d=gnAdd(end,-i);if(d<lo)break;
      const wk=[7,14,21,28].map(j=>gnAdd(d,-j)).filter(x=>x>=lo);
      if(wk.length>=2){const base=wk.reduce((a,x)=>a+n(x),0)/wk.length,c=n(d);
        if(base>=30&&(c<=base/2||c>=base*2))F.push({d,s,k:'vol',v:c,b:base,f:base?c/base:0,up:c>base})}
      const pv=[...Array(7)].map((_,j)=>gnAdd(d,-j-1)).filter(x=>x>=lo);
      if(pv.length>=4){const sb=pv.reduce((a,x)=>[a[0]+v(x)[0],a[1]+v(x)[1]],[0,0]),br=sb[0]+sb[1]?100*sb[1]/(sb[0]+sb[1]):0,x=v(d),r=x[0]+x[1]?100*x[1]/(x[0]+x[1]):0;
        if(x[1]>=10&&(br?r>=2*br&&r-br>=2:r>=5))F.push({d,s,k:'err',v:r,b:br,f:br?r/br:0,up:true,h:x[1]})}}}
  F.sort((a,b)=>a.d<b.d?1:a.d>b.d?-1:a.s.sl.localeCompare(b.s.sl,'tr')||(a.s.tl==='Toplam'?-1:b.s.tl==='Toplam'?1:a.s.tl.localeCompare(b.s.tl,'tr')));
  const miss=[...GN_E.filter(([k])=>!E[k]).map(([,l])=>l),...GN_GS.filter(([k])=>!G[k]).map(([,l])=>l+' türleri')];
  return GN_AN={at:GN.date,F,S,miss}}
// the days of a source with an unusual value -> tooltip line (the stacked daily chart marks them)
function gnAnDays(src){const o={};for(const f of gnAn().F)if(f.s.src===src)(o[f.d]=o[f.d]||[]).push(gnAnTx(f));return o}
function gnAnTx(f){const t=f.s.tl==='Toplam'?'':f.s.tl+': ';
  return f.k==='err'?`${t}hata oranı ${gnPf(f.v)} (önceki 7 gün ${gnPf(f.b)})`:f.v===0?`${t}kayıt yok (olağan ${gnN(Math.round(f.b))})`:`${t}${gnN(f.v)} kayıt (olağan ${gnN(Math.round(f.b))})`}
function gnAnBanner(){if(!GN||view==='gdik')return '';const F=gnAn().F;if(!F.length)return '';const dn=new Set(F.map(f=>f.d)).size;
  return `<button type="button" class="gn-anc" onclick="go('gdik')" data-tt="Son 7 günün ${dn} gününde olağan dışı değer var; Dikkat sekmesinde listelenir."><i></i>${F.length} olağan dışı değer · 7 gün</button>`}
const gnDw=d=>{const t=gnDay(d);return `${t.getDate()} ${GN_MON[t.getMonth()]} ${GN_DAY[(t.getDay()+6)%7]}`};
function gnDik(){const sec=$('#v-gdik');if(!GN){gnNone(sec);return}
  const {F,S,miss}=gnAn();
  if(!S.length){sec.innerHTML=gnBar(sec,'','')+'<p class="note">Günlük entegrasyon verisi yok.</p>';return}
  const dn=new Set(F.map(f=>f.d)).size,ends=[...new Set(S.map(s=>s.end))].sort(),src=new Set(F.map(f=>f.s.sl)).size;
  const kp=gnK(gnN(F.length),'olağan dışı değer · 7 gün','<div>Son 7 tamamlanmış günde olağan dışı bulunan değer sayısı (bir gün birden çok türde olabilir).</div>')
    +gnK(gnN(dn),'gün','<div>Olağan dışı değeri olan gün sayısı.</div>')+gnK(gnN(src),'kaynak','<div>Olağan dışı değeri olan entegrasyon sayısı.</div>')
    +gnK(gnN(S.length),'izlenen seri','<div>Her kaynağın toplamı ve her türü ayrı bir seridir.</div>');
  const row=f=>`<tr style="--hv:var(--${f.k==='err'?'gn-h':f.up?'app':'gn-w'})"><td>${gnDw(f.d)}</td><td>${esc(f.s.sl)}</td><td>${esc(f.s.tl)}</td>
    <td><span class="gn-ank ${f.k==='err'?'h':f.up?'u':'w'}">${f.k==='err'?'Hata arttı':f.v===0?'Kayıt yok':f.up?'Hacim arttı':'Hacim düştü'}</span></td>
    <td class="num">${f.k==='err'?gnPf(f.v)+` <span class="mute">(${gnN(f.h)} hatalı)</span>`:gnN(f.v)}</td><td class="num">${f.k==='err'?gnPf(f.b):gnN(Math.round(f.b))}</td>
    <td class="num">${f.k==='err'?(f.b?(f.f).toLocaleString('tr',{maximumFractionDigits:1})+' kat':'–'):(f.up?'+':'')+Math.round(100*(f.v-f.b)/f.b)+'%'}</td></tr>`;
  sec.innerHTML=gnBar(sec,'',`<div>Son 7 tamamlanmış gün (${ends.length?gnDw(gnAdd(ends[ends.length-1],-6))+' – '+gnDw(ends[ends.length-1]):''}); okumanın yapıldığı gün sürdüğü için sayılmaz.</div>`)
    +`<div class="jy-ks">${kp}</div>`
    +(F.length?`<div class="card gn-c gn-anw"><table class="jy-t gn-ant"><thead><tr><th>Gün</th><th>Kaynak</th><th>Tür</th><th>Ne oldu</th><th class="num">Değer</th><th class="num">Olağan</th><th class="num">Fark</th></tr></thead><tbody>${F.map(row).join('')}</tbody></table></div>`
      :'<p class="note">Son 7 günde olağan dışı değer yok.</p>')
    +(miss.length?`<p class="gn-ft">Okunamayan: ${miss.map(esc).join(', ')}.</p>`:'')
    +gnNb([['Hacim','Günün kayıt sayısı, aynı haftanın gününün önceki 4 haftadaki ortalamasıyla karşılaştırılır (pazar günleri hep düşüktür). Yarısına inmişse "Hacim düştü", iki katına çıkmışsa "Hacim arttı" yazar; olağan değer 30 kayıttan azsa bakılmaz.'],
      ['Hata oranı','Hatalı / (başarılı + hatalı). Günün oranı önceki 7 günün oranının iki katından fazlaysa, aradaki fark en az 2 puansa ve günde en az 10 hatalı kayıt varsa "Hata arttı" yazar.'],
      ['Seri','Her entegrasyonun toplamı ve her türü ayrı bakılır: E-Nabız paketleri, İTS bildirim türleri, ÜTS işlem tipleri, ERP servisleri (teslim alma, iade, düzeltme, talep, sevkiyat, muhtelif işlem …).'],
      ['ERP servisleri',"ERP'ye yapılan her süreç çağrısı (talep, sevkiyat, teslim alma, iade, düzeltme, muhtelif işlem, iptal); başarılı ve hatalı, ERP'nin dönen cevabına göredir. Durum sorgusu, PDF ve stok sorgusu sayılmaz."],
      ['Gün','Son tamamlanmış gün, kaynağın en yeni kaydından önceki gündür: okumanın yapıldığı gün sürer, PREPROD canlının daha eski bir kopyası olabilir.']])}
// Yönetici: four figures for a manager. Drug administration on time (GENEL.yon, genel.py YON: a dose given within 30 minutes of its
// planned time is on time, the nurse screen's late limit; earlier is early, later is late), the integrations' error rate in the 48 hours
// after a release against the 7 days before (JIRA_REL, Jira's data file), the unusual days (Dikkat) and the hospitals side by side.
const GN_RELI={cm:[['medula','Medula e-reçete']],en:[['enabiz','E-Nabız']],mm:[['uts','ÜTS'],['its','İTS'],['erp','ERP']]};
const GN_APPN={cm:'CM',en:'E-Nabız',mm:'MM',ad:'CM Admin'};
const gnIlS=r=>{const [z,e,g,f]=r.map(Number),n=z+e+g+f;return {z,e,g,f,n,zp:n?100*z/n:0,gp:n?100*g/n:0,ep:n?100*e/n:0,fp:n?100*f/n:0}};
function gnRelFx(){if(typeof JIRA_REL==='undefined')return null;const E=GN.ent||{},today=gnIso(gnDay(GN.date.slice(6,10)+'-'+GN.date.slice(3,5)+'-'+GN.date.slice(0,2)));
  const lo=gnAdd(today,-29),R=[];
  for(const [app,ks] of Object.entries(GN_RELI)){const by={};
    for(const r of JIRA_REL[app]||[]){const d=String(r[1]),h=+String(r[4]||'00').slice(0,2);(by[d]=by[d]||{d,late:false,l:[]}).l.push((r[3]?r[3]+' ':'')+'#'+r[0]);if(h>=18)by[d].late=true}
    for(const x of Object.values(by)){const a0=x.late?gnAdd(x.d,1):x.d,after=[a0,gnAdd(a0,1)],before=[...Array(7)].map((_,i)=>gnAdd(x.d,-1-i));
      if(before[6]<lo||after[1]>=today)continue;
      for(const [k,l] of ks){const g=(E[k]||{}).g;if(!g)continue;const s=ds=>ds.reduce((a,d)=>{const v=g[d]||[0,0,0];return [a[0]+v[0],a[1]+v[1]]},[0,0]);
        const b=s(before),a=s(after),rb=b[0]+b[1]?100*b[1]/(b[0]+b[1]):0,ra=a[0]+a[1]?100*a[1]/(a[0]+a[1]):0;
        R.push({app,d:x.d,l:x.l,k:l,rb,ra,h:a[1],up:a[1]>=10&&ra>=1.5*rb&&ra-rb>=1})}}}
  return R.sort((a,b)=>a.d<b.d?1:a.d>b.d?-1:0)}
const gnCls=(v,good,mid,hi)=>hi?(v>=good?'b':v>=mid?'w':'h'):(v<=good?'b':v<=mid?'w':'h');
function gnYon(){const sec=$('#v-gyon');if(!GN){gnNone(sec);return}
  const Y=GN.yon||{},HN=Object.fromEntries((GN.h||[]).map(([c,n,a])=>[String(c),[n,a]]));
  const IS=(Y.ilac_sube||{}).r||[],tot=gnIlS(IS.reduce((a,r)=>a.map((x,i)=>x+(+r[i+1]||0)),[0,0,0,0])),FX=gnRelFx(),AN=gnAn().F;
  const fxUp=FX?FX.filter(r=>r.up):[],fxN=FX?new Set(FX.map(r=>r.app+r.d)).size:0,fxB=new Set(fxUp.map(r=>r.app+r.d)).size;
  const kp=(IS.length?gnK(gnPf(tot.zp),'ilaç zamanında · 30 gün',`<div>Son 30 günde planlanan ${gnN(tot.n)} ilaç uygulamasının ${gnN(tot.z)} tanesi planlanan saatin ±30 dakikası içinde yapıldı.</div>`)
      +gnK(gnPf(tot.gp),'geç uygulama',`<div>Planlanan saatten 30 dakikadan sonra yapılan: ${gnN(tot.g)}.</div>`)+gnK(gnPf(tot.fp),'uygulanmadı',`<div>Uygulanmadı olarak işaretlenen: ${gnN(tot.f)}.</div>`):'')
    +(FX?gnK(`${fxB} / ${fxN}`,'yayında hata arttı · 30 gün','<div>Son 30 gündeki yayınlardan, sonraki 48 saatte ilgili entegrasyonun hata oranı belirgin artanların sayısı.</div>'):'')
    +gnK(gnN(AN.length),'olağan dışı değer · 7 gün','<div>Dikkat sekmesindeki olağan dışı değer sayısı.</div>');
  let cards='';
  const IA=(Y.ilac_ay||{}).r||[];
  if(IA.length){const ms=gnMs(),by={};for(const [,m,...c] of IA){const t=(by[m]=by[m]||[0,0,0,0]);c.forEach((x,i)=>t[i]+=+x||0)}
    const L=ms.map(m=>[m,by[m]?gnIlS(by[m]).zp:0,null]),[pk,v]=L[10];
    cards+=gnCard('ilz','İlaç uygulaması zamanında','Planlanan ilaç uygulamalarının planlanan saatin ±30 dakikası içinde yapılanların oranı, plan tarihine göre; bütün şubeler.',
      gnArea(L,1,{f:gnPf,l:'Zamanında',t:i=>{const q=by[L[i][0]];if(!q)return '';const s=gnIlS(q);return `\nErken ${gnPf(s.ep)} · Geç ${gnPf(s.gp)} · Uygulanmadı ${gnPf(s.fp)}\n${gnN(s.n)} planlı uygulama`}}),`${gnPer(pk)}: <b>${gnPf(v)}</b>`)}
  const SV=((Y.ilac_servis||{}).r||[]).map(([k,ad,...c])=>[k,ad,gnIlS(c)]).filter(([k,,s])=>k!==''&&k!=null&&s.n>=50).sort((a,b)=>a[2].zp-b[2].zp).slice(0,15);
  if(SV.length)cards+=gnCard('ils','Bölümlere göre zamanında uygulama','Son 30 günde en çok ilaç uygulaması planlanan bölümler (order\'ı veren bölüm); zamanında oranı en düşük 15 bölüm (en az 50 planlı uygulama).',
    gnRank(SV.map(([k,ad,s])=>[ad||'Bölüm '+k,s.zp,null,'geç '+gnPf(s.gp)]),gnPf),'son 30 gün');
  if(FX&&FX.length)cards+=gnCard('rel','Yayının etkisi','Son 30 gündeki yayınlardan sonraki 48 saatte ilgili entegrasyonun hata oranı, yayından önceki 7 günle karşılaştırılır (akşam 18:00\'den sonraki yayında 48 saat ertesi gün başlar).',
    `<div class="gn-rf">${[...FX.filter(r=>r.up),...FX.filter(r=>!r.up)].slice(0,10).map(r=>`<div class="gn-hfr"><span class="gn-hfn" data-tt="${esc(r.l.join(', '))}">${gnDw(r.d)} · ${esc(GN_APPN[r.app]||r.app)} → ${esc(r.k)}</span><span class="gn-hfp">önce ${gnPf(r.rb)}</span><span class="gn-hfp">sonra ${gnPf(r.ra)}</span><span class="gn-ank ${r.up?'h':'b'}">${r.up?'Hata arttı':'Değişmedi'}</span></div>`).join('')}</div>`,
    `${fxN} yayın · <b>${fxB}</b> yayında hata arttı`,FX.length>10?`Hata artanlar üstte; ${FX.length} karşılaştırmanın 10'u gösteriliyor.`:'');
  else if(!FX)cards+=gnCard('rel','Yayının etkisi','Yayın listesi Jira verisiyle gelir.','<p class="note">Yayın verisi yükleniyor.</p>','');
  // hospitals side by side
  const S={},put=(rows,f)=>{for(const r of rows||[]){const c=String(r[0]);if(!c||c==='null')continue;f((S[c]=S[c]||{}),r)}};
  put(IS,(o,r)=>o.il=gnIlS(r.slice(1)));put((Y.uts_sube||{}).r,(o,r)=>o.uts=r.slice(1).map(Number));put((Y.its_sube||{}).r,(o,r)=>o.its=r.slice(1).map(Number));
  const col=[['İlaç zamanında',o=>o.il&&o.il.n>=50?[o.il.zp,gnCls(o.il.zp,85,70,1),`${gnN(o.il.z)} / ${gnN(o.il.n)} planlı uygulama`]:null],
    ['Geç uygulama',o=>o.il&&o.il.n>=50?[o.il.gp,gnCls(o.il.gp,10,20),`${gnN(o.il.g)} geç`]:null],
    ['Uygulanmadı',o=>o.il&&o.il.n>=50?[o.il.fp,gnCls(o.il.fp,2,5),`${gnN(o.il.f)} uygulanmadı`]:null],
    ['ÜTS hatası',o=>o.uts&&o.uts[0]+o.uts[1]>=30?[100*o.uts[1]/(o.uts[0]+o.uts[1]),gnCls(100*o.uts[1]/(o.uts[0]+o.uts[1]),2,5),`${gnN(o.uts[1])} hatalı / ${gnN(o.uts[0]+o.uts[1])}`]:null],
    ['İTS hatası',o=>o.its&&o.its[0]+o.its[1]>=30?[100*o.its[1]/(o.its[0]+o.its[1]),gnCls(100*o.its[1]/(o.its[0]+o.its[1]),2,5),`${gnN(o.its[1])} hatalı / ${gnN(o.its[0]+o.its[1])}`]:null]];
  const rows=Object.entries(S).map(([c,o])=>[c,o,col.map(([,f])=>f(o))]).filter(([c,,v])=>v.some(Boolean)&&(!HN[c]||HN[c][1]!==0))
    .sort((a,b)=>b[2].filter(x=>x&&x[1]==='h').length-a[2].filter(x=>x&&x[1]==='h').length||(a[2][0]?a[2][0][0]:999)-(b[2][0]?b[2][0][0]:999));
  const heat=rows.length?`<div class="card gn-c gn-anw"><div class="gn-ht"><b>Şubeler</b>${infoI('gn-sb','<div>Son 30 gün. Renk: yeşil iyi, sarı orta, kırmızı kötü (İlaç zamanında %85 / %70; geç %10 / %20; uygulanmadı %2 / %5; ÜTS ve İTS hatası %2 / %5). Az kaydı olan hücre boş kalır. Kötü hücresi en çok olan şube üstte.</div>')}<span class="gn-v">${rows.length} şube · son 30 gün</span></div>
    <table class="jy-t gn-sbt"><thead><tr><th>Şube</th>${col.map(([l])=>`<th class="num">${l}</th>`).join('')}</tr></thead><tbody>${rows.map(([c,,v])=>`<tr><td>${esc((HN[c]||[])[0]||'Şube '+c)}</td>${v.map(x=>x?`<td class="num"><span class="gn-ank ${x[1]}" data-tt="${esc(x[2])}">${gnPf(x[0])}</span></td>`:'<td class="num mute"><span class="gn-nil">–</span></td>').join('')}</tr>`).join('')}</tbody></table></div>`:'';
  if(!kp&&!cards&&!heat){gnEmpty(sec,'Yönetici');return}
  sec.innerHTML=gnBar(sec,'','<div>İlaç uygulaması ve şubeler son 30 gün (bugün sayılmaz); ilaç eğilimi son 12 ay; yayının etkisi son 30 gündeki yayınlar.</div>')
    +[['ilac_ay','İlaç eğilimi'],['ilac_sube','İlaç uygulaması (şube)'],['ilac_servis','İlaç uygulaması (servis)'],['uts_sube','ÜTS (şube)'],['its_sube','İTS (şube)']].map(([k,l])=>gnOld(Y[k],l)).join('')
    +`<div class="jy-ks">${kp}</div><div class="gn-g gn-g2">${cards}</div>${heat}`
    +gnNb([['Zamanında','Hemşirenin uygulamayı kaydettiği saat, planlanan saatin 30 dakika öncesi ile 30 dakika sonrası arasındaysa. Hemşire ekranı da 30 dakikadan sonra "gecikmiş" gösterir. Gerektiğinde verilen ilaçlar sayılmaz.'],
      ['Oran','Zamanında, erken, geç ve uygulanmadı birlikte 100 eder; henüz sonuçlanmayan planlı uygulama sayılmaz.'],
      ['Yayının etkisi','CM yayını Medula e-reçeteyle, E-Nabız yayını E-Nabız gönderimiyle, MM yayını ÜTS, İTS ve ERP ile karşılaştırılır. Sonraki 48 saatte en az 10 hatalı kayıt varsa ve oran yayından önceki 7 günün 1,5 katına ve en az 1 puan üstüne çıktıysa "Hata arttı" yazar.'],
      ['Şube','İlaç uygulamasında order\'ın şubesi, ÜTS ve İTS\'te bildirimin şubesi. Kapalı şubeler listelenmez.']])}
// Publish saatleri: the DevOps releases (JIRA_REL, Jira's data file, loaded when the switch is turned on) of the 13 weeks before the read day,
// per weekday x hour; a release before 06:00 is listed under the day before (pub_releases.py), so it moves back to its own day here
function gnRel(){if(typeof JIRA_REL==='undefined')return null;const R=Array.from({length:7},()=>[...Array(24)].map(()=>({n:0,a:{}})));R.n=0;
  const end=new Date(+GN.date.slice(6,10),+GN.date.slice(3,5)-1,+GN.date.slice(0,2)),from=new Date(end-91*864e5);
  for(const [app,rows] of Object.entries(JIRA_REL))for(const r of rows||[]){const hm=String(r[4]||'');if(!/^\d\d:\d\d$/.test(hm))continue;
    const [y,m,d]=String(r[1]).split('-').map(Number),h=+hm.slice(0,2),t=new Date(y,m-1,d+(h<6?1:0));if(t<from||t>=end)continue;
    const c=R[(t.getDay()+6)%7][h];c.n++;c.a[app]=(c.a[app]||0)+1;R.n++}
  return R}
const gnRelT=r=>Object.entries(r.a).map(([a,n])=>`${(typeof XAPP!=='undefined'&&XAPP[a])||a.toUpperCase()} ${n}`).join(', ');

// Yoğunluk: when records are made, the last 13 weeks. Three ways to look at it, the viewer picks: an hourly profile (weekdays as an area,
// Saturday and Sunday as dashed lines), hourly bars for one day, the weekday x hour heat map. The pick is kept in this browser per Jira login.
const GN_YV=[['pr','Saatlik profil'],['cb','Saat çubukları'],['hm','Isı haritası']];
const gnYvKey=()=>{let u='';try{const L=typeof jeLogin==='function'&&jeLogin();u=L&&L.u?String(L.u).toLowerCase():''}catch(e){}return 'atlas-gn-yv'+(u?':'+u:'')};
const gnYvGet=()=>{try{const v=localStorage.getItem(gnYvKey());return GN_YV.some(([k])=>k===v)?v:''}catch(e){return ''}};
const gnYvSet=v=>{try{localStorage.setItem(gnYvKey(),v)}catch(e){}};
function gnHours(S,pub,cls,rel){const W=1100,H=250,P=[22,10,22,52],mx=Math.max(1,...S.flatMap(s=>s.v))*1.1,x=h=>P[3]+(h+.5)*(W-P[1]-P[3])/24,bw=(W-P[1]-P[3])/24,
    y=v=>P[0]+(H-P[0]-P[2])*(1-v/mx),tk=[0,.5,1].map(f=>Math.round(mx/1.1*f));
  const grid=tk.map(t=>`<line class="gr" x1="${P[3]}" x2="${W-P[1]}" y1="${y(t)}" y2="${y(t)}"/><text class="ax" x="${P[3]-6}" y="${y(t)+4}" text-anchor="end">${gnAx(t)}</text>`).join('')
    +[0,3,6,9,12,15,18,21].map(h=>`<text class="ax" x="${x(h)}" y="${H-6}" text-anchor="middle">${String(h).padStart(2,'0')}</text>`).join('');
  const band=pub?`<rect class="pb" x="${P[3]+pub[0]*bw}" y="${P[0]}" width="${2*bw}" height="${H-P[0]-P[2]}"/>`:'';
  const tip=h=>`${gnHr(h)}–${gnHr((h+1)%24)}\n`+S.map(s=>`${s.l}: ${gnN(Math.round(s.v[h]))}`).join('\n')+(pub&&(h===pub[0]||h===(pub[0]+1)%24)?'\nPublish için uygun saat':'')+(rel&&rel[h].n?`\nSon 13 haftada bu saatte ${rel[h].n} publish (${gnRelT(rel[h])})`:'');
  const rl=rel?rel.map((r,h)=>r.n?`<line class="rl" x1="${x(h)}" x2="${x(h)}" y1="${P[0]-4}" y2="${H-P[2]}"/><circle class="rd" cx="${x(h)}" cy="${P[0]-9}" r="8"/><text class="rn" x="${x(h)}" y="${P[0]-5}" text-anchor="middle">${r.n}</text>`:'').join(''):'';
  const hit=[...Array(24)].map((_,h)=>`<line class="hl" x1="${x(h)}" x2="${x(h)}" y1="${P[0]}" y2="${H-P[2]}"/><rect class="hit" x="${x(h)-bw/2}" y="${P[0]}" width="${bw}" height="${H-P[0]-P[2]}" data-tt="${tip(h)}"/>`).join('');
  const top=S[0].v.indexOf(Math.max(...S[0].v));
  let body='';
  if(cls==='cb')body=S[0].v.map((v,h)=>{const yy=y(v),hh=Math.max(0,H-P[2]-yy),r=Math.min(3,hh/2),x0=x(h)-bw/2+2,w=bw-4;
    return `<path class="${pub&&(h===pub[0]||h===(pub[0]+1)%24)?'bp':'bc'}" d="M${x0},${H-P[2]}V${yy+r}q0,-${r} ${r},-${r}h${w-2*r}q${r},0 ${r},${r}V${H-P[2]}Z"/>`}).join('');
  else{const pts=v=>v.map((n,h)=>`${x(h).toFixed(1)},${y(n).toFixed(1)}`).join(' ');
    body=`<polygon class="fl" points="${x(0)},${y(0)} ${pts(S[0].v)} ${x(23)},${y(0)}"/>`+S.slice(1).map((s,i)=>`<polyline class="py${i?' p2':''}" points="${pts(s.v)}"/>`).join('')+`<polyline class="ln" points="${pts(S[0].v)}"/>`}
  const lab=rel&&rel[top].n?`<circle class="pt" cx="${x(top)}" cy="${y(S[0].v[top])}" r="4"/>`:`<circle class="pt" cx="${x(top)}" cy="${y(S[0].v[top])}" r="4"/><text class="vl" x="${x(top)}" y="${y(S[0].v[top])-9}" text-anchor="middle">en yoğun ${gnHr(top)}</text>`;
  return `<svg class="gn-ar gn-hr" viewBox="0 0 ${W} ${H}" role="img">${band}${grid}${body}${rl}${lab}${hit}</svg>`}
function gnYog(){const sec=$('#v-gyog');if(!GN){gnNone(sec);return}
  const Y=GN.yogun||{},keys=GN_Y.filter(([k])=>Y[k]),src=keys.some(([k])=>k===gnF.src)?gnF.src:'';
  if(!keys.length){sec.innerHTML=gnBar(sec,'','')+'<p class="note">Yoğunluk verisi yok.</p>';return}
  if(!gnF.yv)gnF.yv=gnYvGet()||'pr';const yv=gnF.yv;
  const M=Array.from({length:7},()=>Array(24).fill(0));for(const [k] of keys)if(!src||src===k)for(const [g,h,n] of Y[k].n||[])if(M[g])M[g][h]+=n;
  const tot=M.flat().reduce((a,b)=>a+b,0),mx=Math.max(1,...M.flat()),wk=GN_DAY.map((_,g)=>g<5);
  let top=[0,0],low=[0,8];for(let g=0;g<7;g++)for(let h=0;h<24;h++){if(M[g][h]>M[top[0]][top[1]])top=[g,h];if(wk[g]&&h>=8&&h<18&&M[g][h]<M[low[0]][low[1]])low=[g,h]}
  // the quietest two weekday hours between 08:00 and 00:00: the time for a publish (user's choice, 24.11.2026: not in the night)
  const ev=[...Array(15)].map((_,i)=>8+i);let pub=null;
  for(const h of ev){const h2=h+1;const s=[0,1,2,3,4].reduce((a,g)=>a+M[g][h]+M[g][h2],0);if(!pub||s<pub[1])pub=[h,s]}
  const hourSum=h=>M.reduce((a,r)=>a+r[h],0),daySum=g=>M[g].reduce((a,b)=>a+b,0);
  const nm=src?GN_Y.find(([k])=>k===src)[1].toLocaleLowerCase('tr'):'kayıt';
  // one day's hour, on average: 13 weeks, and five days for the weekday line
  const avg=gs=>[...Array(24)].map((_,h)=>gs.reduce((a,g)=>a+M[g][h],0)/(13*gs.length));
  const dsel=gnF.yd==null||gnF.yd===''?'hi':String(gnF.yd),dsG=dsel==='hi'?[0,1,2,3,4]:[+dsel],dsL=dsel==='hi'?'Hafta içi ortalama gün':GN_DAYL[+dsel];
  let chart='',leg=[];
  const sw=b=>`<svg class="gn-sw" viewBox="0 0 22 12" aria-hidden="true">${b}</svg>`,pbSw=sw('<rect class="pb" x="0" y="0" width="22" height="12"/>');
  const R=gnF.pb?gnRel():null,relH=gs=>R&&[...Array(24)].map((_,h)=>{const o={n:0,a:{}};for(const g of gs){const c=R[g][h];o.n+=c.n;for(const a in c.a)o.a[a]=(o.a[a]||0)+c.a[a]}return o});
  if(yv==='pr'){chart=`<div class="card gn-c"><div class="gn-ht"><b>Bir günün saatleri</b><span class="gn-v">saat başına ortalama ${nm}</span></div>${gnHours([{l:'Hafta içi',v:avg([0,1,2,3,4])},{l:'Cumartesi',v:avg([5])},{l:'Pazar',v:avg([6])}],pub,'pr',relH&&relH([0,1,2,3,4,5,6]))}</div>`;
    leg=[[sw('<rect class="fl" x="0" y="5" width="22" height="7"/><line class="ln" x1="1" x2="21" y1="5" y2="5"/>'),'hafta içi ortalama gün'],[sw('<line class="py" x1="1" x2="21" y1="6" y2="6"/>'),'cumartesi'],[sw('<line class="py p2" x1="1" x2="21" y1="6" y2="6"/>'),'pazar'],[pbSw,'publish için uygun iki saat']]}
  else if(yv==='cb'){chart=`<div class="card gn-c"><div class="gn-ht"><b>${dsL}</b><span class="fm-vw gn-dsel" role="group" aria-label="Gün">${[['hi','Hafta içi'],...GN_DAY.map((d,g)=>[String(g),d])].map(([k,l])=>`<button type="button" data-gnd="${k}"${dsel===k?' class="on"':''}>${l}</button>`).join('')}</span><span class="gn-v">saat başına ortalama ${nm}</span></div>${gnHours([{l:dsL,v:avg(dsG)}],pub,'cb',relH&&relH(dsG))}</div>`;
    leg=[[sw('<rect class="bc" x="2" y="1" width="18" height="11" rx="2"/>'),'saat başına ortalama '+nm],[sw('<rect class="bp" x="2" y="1" width="18" height="11" rx="2"/>'),'publish için uygun iki saat (hafta içi)']]}
  else{// every day's busiest hour and its quietest working hour (08:00 to 18:00; first on a tie), the week's busiest and quietest day
    const pk=M.map(r=>{let a=0,b=8;r.forEach((v,h)=>{if(v>r[a])a=h;if(h>=8&&h<18&&v<r[b])b=h});return [a,b]}),DS=M.map((_,g)=>daySum(g)),dHi=DS.indexOf(Math.max(...DS)),dLo=DS.indexOf(Math.min(...DS));
    const cell=(g,h)=>{const n=M[g][h],f=n/mx,r=R&&R[g][h],m=tot?(pk[g][0]===h?'hi':pk[g][1]===h?'lo':''):'',cl=[r&&r.n?'gn-rc':'',m?'gn-pk':''].filter(Boolean).join(' ');
      return `<td${cl?` class="${cl}"`:''} style="--f:${(f?.08+.92*f:0).toFixed(3)}" data-tt="${GN_DAYL[g]} ${gnHr(h)}–${gnHr((h+1)%24)}\n${gnN(n)} ${nm} (13 hafta toplamı)\nHaftalık ortalama ${gnN(Math.round(n/13))}${m?`\n${m==='hi'?'Günün en yoğun saati':'Günün en rahat mesai saati (08:00–18:00)'}`:''}${r&&r.n?`\nSon 13 haftada ${r.n} publish (${gnRelT(r)})`:''}">${m?`<span class="gn-pkm ${m}" aria-hidden="true">${m==='hi'?'▲':'▼'}</span>`:''}${r&&r.n?`<b>${r.n}</b>`:''}</td>`};
    chart=`<div class="card gn-c"><div class="gn-ht"><b>Gün × saat</b>${tot?`<span class="gn-v">en yoğun gün <b>${GN_DAYL[dHi]}</b> · en rahat gün <b>${GN_DAYL[dLo]}</b></span>`:''}<span class="gn-lg" aria-hidden="true">az<i></i>çok</span></div><div class="gn-hw"><table class="gn-heat" aria-label="Gün ve saate göre kayıt sayısı"><thead><tr><th></th>${[...Array(24)].map((_,h)=>`<th>${h%3?'':String(h).padStart(2,'0')}</th>`).join('')}<th class="gn-sm">Gün</th></tr></thead>
     <tbody>${M.map((r,g)=>`<tr><th>${GN_DAY[g]}</th>${r.map((_,h)=>cell(g,h)).join('')}<td class="gn-sm${tot&&(g===dHi||g===dLo)?' gn-pkd':''}"${tot&&g===dHi?' data-tt="Haftanın en yoğun günü"':tot&&g===dLo?' data-tt="Haftanın en rahat günü"':''}>${tot&&g===dHi?'<span class="gn-pkm hi" aria-hidden="true">▲</span> ':tot&&g===dLo?'<span class="gn-pkm lo" aria-hidden="true">▼</span> ':''}${gnN(Math.round(daySum(g)/13))}</td></tr>`).join('')}
     <tr class="gn-tot"><th>Saat</th>${[...Array(24)].map((_,h)=>`<td data-tt="${gnHr(h)} saatinin haftalık ortalaması: ${gnN(Math.round(hourSum(h)/13))}"><i style="height:${Math.round(100*hourSum(h)/Math.max(1,...[...Array(24)].map((_,x)=>hourSum(x))))}%"></i></td>`).join('')}<td></td></tr></tbody></table></div>
     <p class="gn-ft">Hücre: 13 haftanın toplamı. Sağdaki sütun günün haftalık ortalaması, alttaki çubuk saatin toplamı. ▲ günün en yoğun saati, ▼ 08:00–18:00 arasındaki en rahat saati; sağdaki sütunda haftanın en yoğun ve en rahat günü.</p></div>`;
    leg=[['<span class="gn-lg"><i></i></span>','koyu: daha çok '+nm],['<span class="gn-pkm hi">▲</span>','günün en yoğun saati'],['<span class="gn-pkm lo">▼</span>','günün en rahat mesai saati']]}
  if(R&&R.n)leg.push([yv==='hm'?'<span class="gn-rcs"></span>':gnSw('<circle class="rd" cx="11" cy="6" r="5.5"/>'),`son 13 haftada çıkılan publish (${R.n})`]);
  else if(R)leg.push(['','Son 13 haftada publish yok.']);
  else if(gnF.pb)leg.push(['','Publish verisi yükleniyor.']);
  const ctl=`<span class="fm-vw" role="group" aria-label="Görünüm">${GN_YV.map(([k,l])=>`<button type="button" data-gnv="${k}"${yv===k?' class="on"':''}>${l}</button>`).join('')}</span>
    <span class="fm-vw" role="group" aria-label="Kayıt">${[['','Tümü'],...keys].map(([k,l])=>`<button type="button" data-gns="${k}"${src===k?' class="on"':''}>${l}</button>`).join('')}</span><label class="fm-sw"><input type="checkbox" id="gnpb"${gnF.pb?' checked':''}><span class="tr"></span>Publish saatleri</label>${gsBox(leg)}`;
  sec.innerHTML=gnBar(sec,ctl,'<div>Son 13 haftada (dünden geriye 91 gün) kaydın oluşturulduğu gün ve saat. Muayene: ayaktan geliş saati. Order: istem kaydı. Form: tıbbi form kaydı.</div><div>Saatlik profil ve saat çubukları bir günün o saatindeki ortalama kaydı gösterir (13 haftanın ortalaması; hafta içi beş günün ortalamasıdır). Seçilen görünüm bu tarayıcıda Jira girişine göre hatırlanır.</div>')
   +`<div class="jy-ks">${gnK(GN_DAYL[top[0]]+' '+gnHr(top[1]),'en yoğun saat','<div>13 haftada en çok kaydın oluştuğu gün ve saat.</div>',1)}${gnK(GN_DAYL[low[0]]+' '+gnHr(low[1]),'en sakin mesai saati','<div>Hafta içi 08:00–18:00 arasında en az kaydın oluştuğu saat.</div>',1)}${pub?gnK(`${gnHr(pub[0])}–${gnHr((pub[0]+2)%24)}`,'publish için uygun','<div>Hafta içi 08:00 ile 00:00 arasında en az kaydın oluştuğu iki saat (beş günün toplamı).</div>',1):''}${gnK(gnN(Math.round(tot/13)),'haftalık ortalama','<div>Seçili kayıtların 13 haftalık toplamının haftalık ortalaması.</div>')}</div>
   ${keys.map(([k])=>gnOld(Y[k])).join('')}${chart}
   ${gnNb([...keys.filter(([k])=>!src||src===k).map(([k,l])=>[l,esc(GN_YB[k])]),['Dönem','Son 13 hafta: dünden geriye 91 gün. Bugün sayılmaz.'],
     ['Ortalama','Grafikteki sayı, bir günün o saatinde ortalama kaç kayıt oluştuğudur: 13 haftanın toplamı 13 ile bölünür; hafta içi çizgisi pazartesi–cuma beş günün ortalamasıdır.'],
     ['En yoğun / en sakin','En yoğun: 13 haftada en çok kaydın oluştuğu gün ve saat. En sakin mesai saati: hafta içi 08:00–18:00 arasında en az kaydın oluştuğu saat.'],
     ['Publish için uygun','Hafta içi 08:00 ile 00:00 arasında, beş günün toplamında en az kaydın oluştuğu art arda iki saat.'],
     ['Publish saatleri','Anahtar açıkken son 13 haftada çıkılan release\'ler (DevOps; CM, MM, E-Nabız, CM Admin) çıkıldıkları gün ve saatte işaretlenir. Kaynak Jira > Genel Bakış > Publish ile aynıdır.']])}`;
  sec.querySelectorAll('[data-gns]').forEach(b=>b.onclick=()=>{gnF.src=b.dataset.gns;render()});
  sec.querySelectorAll('[data-gnv]').forEach(b=>b.onclick=()=>{gnF.yv=b.dataset.gnv;gnYvSet(gnF.yv);render()});
  sec.querySelectorAll('[data-gnd]').forEach(b=>b.onclick=()=>{gnF.yd=b.dataset.gnd;render()});
  $('#gnpb').onchange=e=>{gnF.pb=e.target.checked?'1':'';if(gnF.pb&&typeof JIRA_REL==='undefined'&&typeof dataLoad==='function')dataLoad('jr').then(()=>{if(view==='gyog')render()},()=>{});render()}}

// Hacim: the last 12 months or 52 weeks as an area, the same period a year before as a grey dashed line; one small chart per measure
// (their scales differ), a hospital picker. The period still running is drawn dashed and left out of the figures.
const GN_MONL=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
const gnIso=t=>`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`;
const gnDay=k=>{const [y,m,d]=k.split('-');return new Date(+y,+m-1,+d||1,12)};
function gnPer(k,long){if(k.length<=7)return long?GN_MONL[+k.slice(5)-1]+' '+k.slice(0,4):gnMon(k);
  const t=gnDay(k);if(!long)return `${t.getDate()} ${GN_MON[t.getMonth()]}`;
  const e=new Date(+t+6*864e5);return `${t.getDate()}${t.getMonth()!==e.getMonth()?' '+GN_MON[t.getMonth()]:''}–${e.getDate()} ${GN_MON[e.getMonth()]} ${e.getFullYear()} haftası`}
const gnAx=t=>t>=1e6?(t/1e6).toLocaleString('tr',{maximumFractionDigits:1})+' M':t>=1e4?Math.round(t/1e3)+' B':gnN(t);
function gnArea(L,part,o={}){const W=520,H=160,P=[14,28,22,46],n=L.length,mx=Math.max(o.f?1e-9:1,...L.flatMap(r=>[r[1],r[2]||0]))*1.08,F=o.f||gnN,AX=o.f||gnAx,
    x=i=>P[3]+(n<2?0:i*(W-P[1]-P[3])/(n-1)),y=v=>P[0]+(H-P[0]-P[2])*(1-v/mx),pt=(i,v)=>`${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  const cur=L.map(([,v],i)=>pt(i,v)),full=part?cur.slice(0,-1):cur,prv=L.map(([,,p],i)=>p==null?null:pt(i,p)).filter(Boolean),
    step=n>20?8:2,w=(W-P[1]-P[3])/Math.max(1,n-1),tk=[0,.5,1].map(f=>o.f?mx/1.08*f:Math.round(mx/1.08*f));
  return `<svg class="gn-ar" viewBox="0 0 ${W} ${H}" role="img">${tk.map(t=>`<line class="gr" x1="${P[3]}" x2="${W-P[1]}" y1="${y(t)}" y2="${y(t)}"/><text class="ax" x="${P[3]-6}" y="${y(t)+4}" text-anchor="end">${AX(t)}</text>`).join('')}
    ${L.map(([k],i)=>(n-1-i)%step===0?`<text class="ax" x="${x(i)}" y="${H-6}" text-anchor="middle">${gnPer(k)}</text>`:'').join('')}
    ${full.length>1?`<polygon class="fl" points="${x(0)},${y(0)} ${full.join(' ')} ${x(full.length-1)},${y(0)}"/>`:''}
    ${prv.length>1?`<polyline class="py" points="${prv.join(' ')}"/>`:''}
    <polyline class="ln" points="${full.join(' ')}"/>${part&&n>1?`<polyline class="ln part" points="${cur.slice(-2).join(' ')}"/>`:''}
    <circle class="pt" cx="${x(n-1)}" cy="${y(L[n-1][1])}" r="4"/>
    ${L.map(([k,v,p],i)=>{const run=part&&i===n-1,ch=p&&!run?Math.round(100*(v-p)/p):null;
      return `<line class="hl" x1="${x(i)}" x2="${x(i)}" y1="${P[0]}" y2="${H-P[2]}"/><circle class="hv" cx="${x(i)}" cy="${y(v)}" r="4"/><rect class="hit" x="${x(i)-w/2}" y="${P[0]}" width="${w}" height="${H-P[0]-P[2]}" data-tt="${gnPer(k,1)}${run?' (sürüyor)':''}\n${o.l||'Bu yıl'} ${F(v)}${o.t?o.t(i):''}${p!=null?`\nGeçen yıl ${gnN(p)}${ch!=null?` · ${ch>0?'+':''}${ch}%`:''}`:''}"/>`}).join('')}</svg>`}
const gnSw=b=>`<svg class="gn-sw" viewBox="0 0 22 12" aria-hidden="true">${b}</svg>`;
function gnHac(){const sec=$('#v-ghac');if(!GN){gnNone(sec);return}
  const A=GN.ay||{},keys=GN_A.filter(([k])=>A[k]),wk=gnF.hp==='h'&&keys.some(([k])=>A[k].w),src=wk?'w':'n',nm=wk?'hafta':'ay',sf=wk?['sı','nın','sına']:['ı','ın','ına'];
  if(!keys.length){sec.innerHTML=gnBar(sec,'','')+'<p class="note">Hacim verisi yok.</p>';return}
  const HN=Object.fromEntries((GN.h||[]).map(([c,n])=>[c,n])),used=new Set();for(const [k] of keys)for(const o of Object.values(A[k][src]||{}))for(const c in o)if(c)used.add(c);
  const subs=[...used].sort((a,b)=>(HN[a]||a).localeCompare(HN[b]||b,'tr')),sube=used.has(gnF.sube)?gnF.sube:'';
  // the periods: the last 12 months or 52 weeks up to the read day, each with the same period a year before
  const rd=new Date(+GN.date.slice(6,10),+GN.date.slice(3,5)-1,+GN.date.slice(0,2),12),per=[];
  if(wk){const mo=new Date(rd-((rd.getDay()+6)%7)*864e5);for(let i=51;i>=0;i--){const t=new Date(mo-i*7*864e5);per.push([gnIso(t),gnIso(new Date(t-364*864e5))])}}
  else for(let i=11;i>=0;i--){const t=new Date(rd.getFullYear(),rd.getMonth()-i,1),q=new Date(t.getFullYear()-1,t.getMonth(),1);per.push([gnIso(t).slice(0,7),gnIso(q).slice(0,7)])}
  const first=k=>Object.keys(A[k][src]||{}).sort()[0]||'9';
  const val=(k,p)=>{const o=(A[k][src]||{})[p];if(!o)return p<first(k)?null:0;return sube?o[sube]||0:Object.values(o).reduce((a,b)=>a+b,0)};
  const ser=k=>per.map(([p,q])=>[p,val(k,p)||0,val(k,q)]),fi=per.length-2;
  const ctl=`<span class="fm-vw" role="group" aria-label="Dönem"><button type="button" data-gnh="h"${wk?' class="on"':''}>Hafta</button><button type="button" data-gnh="a"${wk?'':' class="on"'}>Ay</button></span>
    <select id="gnsube" aria-label="Şube">${fo('','Tüm şubeler',sube)}${subs.map(c=>fo(c,(HN[c]||'Şube '+c),sube)).join('')}</select>
    ${gsBox([[gnSw('<rect class="fl" x="0" y="5" width="22" height="7"/><line class="ln" x1="1" x2="21" y1="5" y2="5"/>'),'bu yıl'],[gnSw('<line class="py" x1="1" x2="21" y1="6" y2="6"/>'),`geçen yılın aynı ${nm}${sf[0]}`],[gnSw('<line class="ln part" x1="1" x2="21" y1="6" y2="6"/>'),`süren ${nm}, henüz bitmedi`]])}`;
  const cards=keys.map(([k,l,i])=>{const L=ser(k),has=L.some(([,v])=>v),[pk,fv,pv]=L[fi],ch=pv?Math.round(100*(fv-pv)/pv):null;
    return `<div class="card gn-c"><div class="gn-ht"><b>${l}</b>${infoI('gn-a-'+k,`<div>${i}</div>`)}<span class="gn-v">${gnPer(pk)}: <b>${gnN(fv)}</b>${ch!=null?` <i class="gn-ch ${ch<0?'dn':'up'}" data-tt="Geçen yılın aynı ${nm}${sf[2]} göre (${gnN(pv)})">${ch>0?'+':''}${ch}%</i>`:''}</span></div>
      ${has?gnArea(L,1):`<p class="note">${sube?'Bu şube için '+l.toLocaleLowerCase('tr')+' sayısı yok.':'Veri yok.'}</p>`}<p class="gn-ft">${esc(i)}</p>${gnOld(A[k])}</div>`}).join('');
  const kp=keys.filter(([k])=>['muayene','yatis','ameliyat'].includes(k)).map(([k,l])=>{const [pk,v]=ser(k)[fi];return gnK(gnN(v),l.toLocaleLowerCase('tr')+' · '+gnPer(pk),`<div>Son tamamlanan ${nm}${sf[1]} ${l.toLocaleLowerCase('tr')} sayısı${sube?' (seçili şube)':''}.</div>`)}).join('');
  sec.innerHTML=gnBar(sec,ctl,`<div>${wk?'Haftalık toplamlar, son 52 hafta (pazartesiden pazara).':'Aylık toplamlar, son 12 ay.'} Gri kesik çizgi geçen yılın aynı dönemidir. İçinde bulunulan dönem sürdüğü için kesik çizilir ve sayılara girmez.</div><div>Şube kırılımı kaydın şube kodundandır; şube kodu yazılmayan kayıtlar yalnız "Tüm şubeler"de sayılır.</div>`)
    +`<div class="jy-ks">${kp}</div><div class="gn-g">${cards}</div>`
    +gnNb([['Dönem',wk?'Hafta pazartesiden pazara; kaydın tarihi hangi haftadaysa o haftaya sayılır. Son 52 hafta gösterilir.':'Kaydın tarihi hangi aydaysa o aya sayılır. Son 12 ay gösterilir.'],
      ['Geçen yıl',wk?'Gri kesik çizgi, 52 hafta önceki haftadır (aynı haftanın geçen yılki karşılığı).':'Gri kesik çizgi, geçen yılın aynı ayıdır.'],
      ['Süren dönem',`İçinde bulunulan ${nm} henüz bitmediği için kesik çizilir; kart başlığındaki sayı ve yüzde son tamamlanan ${wk?'haftaya':'aya'} göredir.`],
      ['Şube','Şube seçilince kaydın kendi şube kodu kullanılır; şube kodu yazılmamış kayıtlar yalnız "Tüm şubeler"de sayılır.']]);
  $('#gnsube').onchange=e=>{gnF.sube=e.target.value;render()};sec.querySelectorAll('[data-gnh]').forEach(b=>b.onclick=()=>{gnF.hp=b.dataset.gnh;render()})}

// Entegrasyon: sent / failed / waiting per day (30) or month (12), one chart per integration
function gnStack(rows,an={}){const W=520,H=150,P=[12,8,22,46],n=rows.length,tot=r=>r[1][0]+r[1][1]+r[1][2],mx=Math.max(1,...rows.map(tot)),
    bw=(W-P[1]-P[3])/Math.max(1,n),y=v=>(H-P[0]-P[2])*v/mx;
  return `<svg class="gn-st" viewBox="0 0 ${W} ${H}" role="img"><line class="gr" x1="${P[3]}" x2="${W-P[1]}" y1="${H-P[2]}" y2="${H-P[2]}"/>
    <text class="ax" x="${P[3]-6}" y="${P[0]+4}" text-anchor="end">${gnN(mx)}</text>
    ${rows.map(([d,v],i)=>{let yy=H-P[2];const x=P[3]+i*bw+1,w=Math.max(1,bw-2),t=v[0]+v[1]+v[2];
      const seg=[0,1,2].map(j=>{const h=y(v[j]);if(!h)return '';yy-=h;return `<rect class="gk-${'bhw'[j]}" x="${x}" y="${yy}" width="${w}" height="${Math.max(0,h-(yy>P[0]?1:0))}"/>`}).join('');
      const lab=d.length>7?`${+d.slice(8)} ${GN_MON[+d.slice(5,7)-1]}`:gnMon(d);
      return seg+((n>14?i%5===(n-1)%5:1)?`<text class="ax" x="${x+w/2}" y="${H-6}" text-anchor="middle">${lab}</text>`:'')
        +(an[d]?`<circle class="gn-an" cx="${x+w/2}" cy="${Math.max(5,yy-6)}" r="4"/>`:'')
        +`<rect class="hit" x="${P[3]+i*bw}" y="${P[0]}" width="${bw}" height="${H-P[0]-P[2]}" data-tt="${lab}\nBaşarılı ${gnN(v[0])}\nHatalı ${gnN(v[1])} (${gnPct(v[1],v[0]+v[1])})\nBekleyen ${gnN(v[2])}\nToplam ${gnN(t)}${an[d]?'\nOlağan dışı: '+esc(an[d].join('; ')):''}"/>`}).join('')}</svg>`}
// Hangfire (GENEL.hf, genel.py _hangfire): one card per dashboard, the runs of the last days and below only the jobs with a problem.
// A job's period comes from its cron; it is "Durmuş" when its last run is older than twice the period (and a quarter hour).
const GN_HF=[['mm','MM ÜTS servisi'],['enabiz','E-Nabız'],['cm','CM entegrasyonu']];
function gnCronP(c){let f=String(c||'').trim().split(/\s+/);if(f.length>5)f=f.slice(1);if(f.length<5)return 1440;const [mi,h,dom,,dow]=f,st=x=>{const m=/^\*\/(\d+)$/.exec(x);return m?+m[1]:0};
  if(mi==='*')return 1;if(h==='*')return st(mi)||Math.max(1,Math.round(60/mi.split(',').length));if(st(h))return 60*st(h);
  if(dow!=='*'&&dow!=='?'&&!/^[0-6]-[0-6]$/.test(dow))return 10080;if(dom!=='*'&&dom!=='?')return 43200;if(h.includes(','))return Math.round(1440/h.split(',').length);if(h.includes('-'))return 60;return 1440}
const gnPerTx=p=>p<60?p+' dk':p===60?'saatlik':p<1440?Math.round(p/60)+' saat':p===1440?'günlük':p===10080?'haftalık':p>=43200?'aylık':Math.round(p/1440)+' gün';
function gnAgo(t,now){if(!t)return '–';const s=now-t;if(s<3600)return Math.max(1,Math.round(s/60))+' dk önce';if(s<86400)return Math.round(s/3600)+' saat önce';
  if(s<86400*30)return Math.round(s/86400)+' gün önce';const d=new Date(t*1e3);return `${String(d.getDate()).padStart(2,'0')}.${String(d.getMonth()+1).padStart(2,'0')}.${d.getFullYear()}`}
function gnHfSt(j,now){const [,,cron,next,last,st]=j,p=gnCronP(cron);
  if(next===-1)return ['h','Zamanlanamıyor',0,p];if(!last)return ['w','Hiç çalışmadı',2,p];if(st==='failed')return ['h','Hata',1,p];
  if(now-last>(2*p+15)*60)return ['w','Durmuş',3,p];return null}
function gnHf(){const H=GN.hf;if(!H||!H.a)return '';const now=H.t;
  const none=GN_HF.filter(([k])=>!H.a[k]).map(([,l])=>l);
  const cards=GN_HF.filter(([k])=>H.a[k]).map(([k,l])=>{const o=H.a[k];
    if(!o.d)return `<div class="card gn-c gn-x"><div class="gn-ht"><b>${l}</b></div><p class="note">Pano okunamadı.</p></div>`;
    const rows=(o.g||[]).map(([d,b,h])=>[d,[b,h,0]]),ok=rows.reduce((a,r)=>a+r[1][0],0),bad=rows.reduce((a,r)=>a+r[1][1],0);
    const J=o.j||[],P=J.map(j=>[j,gnHfSt(j,now)]).filter(([,s])=>s).sort((a,b)=>a[1][2]-b[1][2]||(a[0][4]||0)-(b[0][4]||0));
    const pr=P.slice(0,10).map(([j,[c,t,,p]])=>`<div class="gn-hfr"><span class="gn-hfn" data-tt="${esc(j[1])}">${esc(j[0])}</span><span class="gn-hfp">${gnPerTx(p)}</span><span class="gn-hfl" data-tt="Son çalışma">${gnAgo(j[4],now)}</span><span class="gn-ank ${c}">${t}</span></div>`).join('');
    return `<div class="card gn-c"><div class="gn-ht"><b>${l}</b>${P.length?`<span class="gn-al">${P.length} sorunlu job</span>`:''}<span class="gn-v">${rows.length} gün: <b>${gnN(ok+bad)}</b> çalışma · hata ${gnPct(bad,ok+bad)}</span></div>
      ${ok+bad?gnStack(rows):'<p class="note">Bu dönemde çalışma yok.</p>'}
      ${P.length?`<div class="gn-hfl0">${pr}</div>${P.length>10?`<p class="gn-ft">İlk 10 sorunlu job; toplam ${P.length}.</p>`:''}`:'<p class="gn-ft">Bütün job\'lar zamanında çalışıyor.</p>'}
      <p class="gn-ft">${gnN(J.length)} tekrarlayan job · ${gnN((o.m||{}).servers||0)} sunucu · bekleyen ${gnN((o.m||{}).enqueued||0)} · hatalı listede ${gnN((o.m||{}).failed||0)}${o.e?` · <b>Son okuma yapılamadı; ${esc(o.d)} okuması gösteriliyor.</b>`:` · okuma ${esc(o.d)}`}</p></div>`}).join('');
  return `<div class="gn-g">${cards}</div>${none.length?`<p class="gn-ft">${esc(none.join(', '))}: pano adresi tanımlı değil.</p>`:''}`}
function gnEnt(){const sec=$('#v-gent');if(!GN){gnNone(sec);return}
  const E=GN.ent||{},per=gnF.per==='a'?'a':'g',err=GN.err||{};
  const days=[],end=new Date(GN.date.slice(6,10)+'-'+GN.date.slice(3,5)+'-'+GN.date.slice(0,2)+'T12:00:00');
  for(let i=29;i>=0;i--){const t=new Date(end-i*864e5);days.push(`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`)}
  const mons=[];for(let i=11;i>=0;i--){const t=new Date(end.getFullYear(),end.getMonth()-i,1);mons.push(`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}`)}
  const sum=o=>Object.values(o||{}).reduce((a,v)=>[a[0]+v[0],a[1]+v[1],a[2]+v[2]],[0,0,0]);
  const TB=[['e','Entegrasyonlar'],['p','Paketler ve kodlar'],['h','Hangfire']],es=TB.some(([k])=>k===gnF.es)?gnF.es:'e';
  const ctl=`<span class="fm-vw jy-tabs" role="tablist" aria-label="Bölüm">${TB.map(([k,l])=>`<button type="button" role="tab" data-gne="${k}"${es===k?' class="on" aria-selected="true"':''}>${l}</button>`).join('')}</span>`
    +(es==='e'?`<span class="fm-vw" role="group" aria-label="Dönem"><button type="button" data-gnp="g"${per==='g'?' class="on"':''}>Günlük · 30 gün</button><button type="button" data-gnp="a"${per==='a'?' class="on"':''}>Aylık · 12 ay</button></span>
    <span class="gn-key">${GN_S.map(([s,l])=>`<span><i class="gk-${s}"></i>${l}</span>`).join('')}</span>`:'');
  const read=GN_E.filter(([k])=>E[k]),T=read.map(([k])=>sum(E[k].g)),all=T.reduce((a,v)=>[a[0]+v[0],a[1]+v[1],a[2]+v[2]],[0,0,0]);
  const kp=gnK(gnPct(all[1],all[0]+all[1]),'hata oranı · 30 gün','<div>Okunan entegrasyonların son 30 gündeki hatalı kaydının, sonuçlanan (başarılı + hatalı) kayda oranı.</div>')
    +read.map(([k,l],i)=>gnK(gnPct(T[i][1],T[i][0]+T[i][1]),l+' hata oranı',`<div>${esc(l)}: son 30 günde ${gnN(T[i][1])} hatalı, ${gnN(T[i][0])} başarılı kayıt.</div>`)).join('')
    +gnK(gnN(all[2]),'bekleyen kayıt','<div>Son 30 günde oluşan ve henüz sonuçlanmayan kayıt.</div>');
  const MK=((GN.ek||{}).medula||{}).kod||[],mt=MK.reduce((a,r)=>a+r[1],0);
  const pD=gnDays('enabiz'),EP=(GN.ek||{}).enabiz||{},PK=(EP.paket||[]).map(([k,b,h,w])=>[k,b+h+w,h,b]).sort((a,b)=>b[1]-a[1]),pt=PK.reduce((a,r)=>a+r[1],0);
  const pkc=PK.length?gnCard('enp','E-Nabız paketleri',"Son 30 günde E-Nabız'a gönderilen kayıtlar, paket türüne (veri seti) göre; her satırda hata oranı = hatalı / (başarılı + hatalı)."+(EP.t?' Aynı kayıt tekrar gönderilse de bir kez sayılır: bir denemesi başarılıysa başarılı, hiçbiri başarılı değilse hatalı.':'')+" Satırın altındaki küçük grafik günlük hatalı kayıt sayısıdır; son gün en sağdadır.",
    gnRank(PK.slice(0,20).map(([k,n,h,b])=>[k+' · '+((EP.ad||{})[k]||'Paket'),n,null,gnPct(h,b+h)+' hata',pD.by[k]?gnSpark(pD.D,pD.by[k],'kayıt'):''])),'30 gün: <b>'+gnN(pt)+'</b> kayıt',
    (PK.length>20?`İlk 20 paket; toplam ${PK.length} paket türü. `:'')+gnSparkNote(pD.L,'kayıt')):'';
  const eD=gnDays('erplog'),eby=eD.by;
  const eu=((GN.gun||{}).erplog||{}).u?'belge':'çağrı';
  const ES=GN_ERPS.filter(t=>eby[t]&&eby[t].n[0]+eby[t].n[1]).map(t=>{const x=eby[t],n=x.n[0]+x.n[1];return [GN_TN.erplog[t]||t,n,null,gnPct(x.n[1],n)+' hata',gnSpark(eD.D,x,eu)]}),et=ES.reduce((a,r)=>a+r[1],0);
  const erc=ES.length?gnCard('erps','ERP servisleri',eu==='belge'
      ?"Son 30 günde MM'in ERP'ye gönderdiği belgeler, iş akışı sırasıyla; adlar DepoPlus sözlüğündeki gibidir. Aynı belge bir gün içinde tekrar gönderilse de bir kez sayılır: o gün bir denemesi başarılıysa başarılı, hiçbiri başarılı değilse hatalıdır. Hata oranı = hatalı / (başarılı + hatalı). Sorgulama ve PDF çağrıları gösterilmez. Satırın altındaki küçük grafik günlük hatalı belge sayısıdır; son gün en sağdadır."
      :"Son 30 günde MM'in ERP'ye yaptığı çağrılar, iş akışı sırasıyla; adlar DepoPlus sözlüğündeki gibidir. Her deneme ayrı sayılır. Çağrı = sonucu dönen (başarılı + hatalı); hata oranı = hatalı / çağrı. Sorgulama ve PDF çağrıları gösterilmez. Satırın altındaki küçük grafik günlük hatalı çağrı sayısıdır; son gün en sağdadır.",
    gnRank(ES),'30 gün: <b>'+gnN(et)+'</b> '+eu,gnSparkNote(eD.L,eu)):'';
  const al=Object.fromEntries(read.map(([k])=>[k,gnAlert(E[k].g,days)]).filter(([,a])=>a));
  const cards=GN_E.map(([k,l,i])=>{const o=E[k];
    if(!o)return `<div class="card gn-c gn-x"><div class="gn-ht"><b>${l}</b>${infoI('gn-e-'+k,`<div>${i}</div>`)}</div><p class="note">${err[k]==='Tablo bulunamadı.'?'Gönderim tablosu bu veritabanında yok; okunamadı.':'Okunamadı.'}</p></div>`;
    const keys=per==='g'?days:mons,rows=keys.map(d=>[d,(o[per]||{})[d]||[0,0,0]]),t=sum(Object.fromEntries(rows));
    const parts=Object.entries(o.p||{}).filter(([,v])=>v[0]+v[1]+v[2]);
    const a=al[k];
    return `<div class="card gn-c"><div class="gn-ht"><b>${l}</b>${infoI('gn-e-'+k,`<div>${i}${o.t?' Aynı kayıt tekrar gönderilse de bir kez sayılır (gün içinde bir denemesi başarılıysa başarılı).':''}</div>`)}${a?`<span class="gn-al" data-tt="Son 7 günün hata oranı ${gnPf(a[0])}, son 30 günün ${gnPf(a[1])}.">Hata arttı</span>`:''}<span class="gn-v">${per==='g'?'30 gün':'12 ay'}: <b>${gnN(t[0]+t[1]+t[2])}</b> kayıt · <span data-tt="Hata oranı = hatalı / (başarılı + hatalı); bekleyen kayıt orana girmez.">hata oranı <b class="${t[1]?'gn-h':''}">${gnPct(t[1],t[0]+t[1])}</b></span></span></div>
      ${t[0]+t[1]+t[2]?gnStack(rows,per==='g'?gnAnDays(k):{}):'<p class="note">Bu dönemde kayıt yok.</p>'}
      <div class="gn-ek">${GN_S.map(([st,l],j)=>`<span class="gn-ekr"><i class="gk-${st}"></i><b>${l}</b>${esc((GN_EK[k]||[])[j]||'')}</span>`).join('')}</div>
      ${parts.length>1?`<p class="gn-ft">${parts.map(([p,v])=>`${esc(GN_EP[p]||p)}: ${gnN(v[0]+v[1]+v[2])} kayıt, ${gnN(v[1])} hatalı`).join(' · ')} (30 gün)</p>`:''}${gnOld(o)}</div>`}).join('');
  const mkc=MK.length?gnCard('medk','Medula sonuç kodları',"Son 30 günde Medula'ya gönderilen e-reçete kayıtları, Medula'nın döndüğü sonuç koduna göre.",gnRank(MK.slice().sort((a,b)=>b[1]-a[1]).map(([c,n])=>[c==='-'?'Sonuç kodu yok':String(c)!==''&&+c===0?'0000 · başarılı':c,n,null,gnPct(n,mt)])),'30 gün: <b>'+gnN(mt)+'</b> kayıt','Kodun açıklaması Medula\'nın kod listesindedir; Medula\'nın döndüğü serbest açıklama okunmaz.'):'';
  const hf=es==='h'?gnHf():'';
  const body=es==='e'?`<div class="jy-ks">${kp}</div>${Object.keys(al).length?`<p class="gn-alr"><b>Hata arttı:</b> ${Object.keys(al).map(k=>esc(GN_E.find(([x])=>x===k)[1])).join(', ')}. Son 7 günün hata oranı son 30 günün iki katından fazla.</p>`:''}<div class="gn-g">${cards}</div>`
    +gnNb([['Hata arttı','Son 7 günün hata oranı son 30 günün iki katından fazlaysa ve son 7 günde en az 10 hatalı kayıt varsa kartta yazar.'],['Hata oranı','Hatalı / (başarılı + hatalı). Bekleyen kayıt orana girmez.']])
    :es==='p'?(pkc||erc||mkc?`<div class="gn-g gn-g2">${pkc&&(erc||mkc)?`${pkc}<div class="gn-gc">${erc}${mkc}</div>`:pkc+erc+mkc}</div>`:'<p class="note">Paket ve sonuç kodu verisi yok.</p>')
    :(hf||'<p class="note">Hangfire verisi yok.</p>')+(hf?gnNb([['Durmuş','Tekrarlayan job\'ın son çalışması, periyodunun (cron) iki katından ve 15 dakikadan daha eski.'],['Zamanlanamıyor','Hangfire job\'ın bir sonraki çalışmasını hesaplayamıyor (ör. tanımsız saat dilimi); job kendiliğinden çalışmaz.'],['Hata','Job\'ın son çalışması hata ile bitti.'],['Hiç çalışmadı','Job tanımlı ama hiç çalıştırılmamış.']]):'');
  const inf=es==='e'?'<div>Kaydın oluştuğu güne göre: başarılı (gönderildi, kabul edildi), hatalı (reddedildi ya da gönderilemedi), bekleyen (henüz sonuç yok).</div><div>Hata oranı = hatalı / (başarılı + hatalı).</div>'
    :es==='p'?'<div>Son 30 gün: E-Nabız paket türleri, ERP servis çağrıları ve Medula sonuç kodları.</div>':'<div>MM ÜTS servisi, E-Nabız ve CM entegrasyon servisinin Hangfire panosundan okunur: son günlerin başarılı ve hatalı çalışma sayısı ile tekrarlayan job listesi. Hata metni okunmaz.</div>';
  sec.innerHTML=gnBar(sec,ctl,inf)+body;
  sec.querySelectorAll('[data-gne]').forEach(b=>b.onclick=()=>{gnF.es=b.dataset.gne;render()});
  sec.querySelectorAll('[data-gnp]').forEach(b=>b.onclick=()=>{gnF.per=b.dataset.gnp;render()})}

// Kalite, Kapasite, Kullanım: the extra counts (GENEL.ek, core/tools/genel.py EK). Months are the last 12 up to the read day; the running one
// is drawn dashed, the figures beside a title are the last complete month.
const gnMs=()=>{const e=new Date(+GN.date.slice(6,10),+GN.date.slice(3,5)-1,1,12),r=[];for(let i=11;i>=0;i--)r.push(gnIso(new Date(e.getFullYear(),e.getMonth()-i,1,12)).slice(0,7));return r};
const gnMap=rows=>Object.fromEntries((rows||[]).map(r=>[r[0],r]));
const gnNm=(ad,k)=>{const m=(ad||[]).find(r=>String(r[0])===String(k));return m&&m[1]&&m[1]!=='.'?String(m[1]):''};
const gnPf=v=>'%'+(+v||0).toLocaleString('tr',{maximumFractionDigits:v<10?1:0});
const gnGun=v=>(+v||0).toLocaleString('tr',{maximumFractionDigits:1})+' gün',gnDk=v=>gnN(Math.round(+v||0))+' dk';
const gnChg=(v,p,t)=>p?(c=>`<i class="gn-ch ${c<0?'dn':'up'}" data-tt="${esc(t)} (${gnN(p)})">${c>0?'+':''}${c}%</i>`)(Math.round(100*(v-p)/p)):'';
function gnCard(id,t,i,body,v,foot){return `<div class="card gn-c"><div class="gn-ht"><b>${t}</b>${i?infoI('gn-c-'+id,`<div>${i}</div>`):''}${v?`<span class="gn-v">${v}</span>`:''}</div>${body}${foot?`<p class="gn-ft">${foot}</p>`:''}</div>`}
// a ranked list: [[name, value, value before (or null), side text]], bars to the largest value; F formats the value
function gnRank(rows,F=gnN,ct='Önceki döneme göre'){const mx=Math.max(1,...rows.map(r=>+r[1]||0));
  return `<div class="gn-rk">${rows.map(([l,v,p,s,x])=>`<div class="gn-rr"><span class="gn-rl">${esc(l)}</span><span class="gn-rb"><i style="width:${Math.max(1,Math.round(100*(+v||0)/mx))}%"></i></span><b>${F(v)}</b><span class="gn-rs">${s?esc(s):''}${p!=null?gnChg(v,p,ct):''}</span></div>${x||''}`).join('')}</div>`}
// a row's daily failures under it (ERP services): one bar a day, the last day solid; red when the last day is at least twice the mean of the days before
// a source of GENEL.gun -> the 30 days up to its last day and, per type, {n: [succeeded, failed] in them, day: [succeeded, failed]}
function gnDays(src){const R=((GN.gun||{})[src]||{}).r||[],L=R.reduce((a,r)=>r[0]>a?r[0]:a,''),D=L?[...Array(30)].map((_,i)=>gnAdd(L,i-29)):[],by={};
  for(const [d,t,b,h] of R)if(d>=D[0]){const x=(by[t]=by[t]||{n:[0,0]});x.n[0]+=b;x.n[1]+=h;x[d]=[b,h]}
  return {L,D,by}}
function gnSpark(D,x,u){const H=D.map(d=>(x[d]||[0,0])[1]),mx=Math.max(1,...H),n=D.length,w=300/n,last=H[n-1],pv=H.slice(0,-1),avg=pv.reduce((a,v)=>a+v,0)/Math.max(1,pv.length),up=last>=5&&last>=2*avg;
  const bars=H.map((h,i)=>{const c=x[D[i]]||[0,0],y=h?Math.max(2,Math.round(16*h/mx)):0;return `<g><title>${gnDw(D[i])}: ${gnN(c[0]+c[1])} ${u||'kayıt'}, ${gnN(h)} hatalı</title><rect x="${i*w}" y="0" width="${w}" height="18" fill="transparent"/>${y?`<rect class="${i===n-1?'l':''}" x="${i*w+1}" y="${18-y}" width="${w-2}" height="${y}" rx="1"/>`:''}</g>`}).join('');
  return `<div class="gn-rx${up?' up':''}"><span></span><svg viewBox="0 0 300 18" preserveAspectRatio="none" aria-hidden="true"><line x1="0" y1="17.5" x2="300" y2="17.5"/>${bars}</svg><span class="gn-rxs" data-tt="Önceki 29 günün ortalaması: ${gnN(Math.round(avg))} hatalı">son gün ${gnN(last)} hatalı${up?' ↑':''}</span></div>`}
const gnSparkNote=(l,u)=>l?`Grafik: günlük hatalı ${u||'kayıt'}; son gün ${gnDw(l)}. Son gün önceki 29 günün ortalamasının iki katını geçince kırmızıdır.`:'';
function gnSer(rows,ms,f){const M=gnMap(rows);return ms.map(m=>[m,M[m]?f(M[m]):0,null])}
const gnEmpty=(sec,t)=>{sec.innerHTML=gnBar(sec,'','')+`<p class="note">${t} verisi yok.</p>`};

// a reason list beside its rate chart: the first nine and the rest as one row, so both cards keep about the same height
const gnFold=(R,t,n=10)=>{if(R.length<=n)return R;const o=R.slice(n-1).reduce((a,r)=>a+r[1],0);return [...R.slice(0,n-1),[`Diğer ${R.length-n+1} neden`,o,null,gnPct(o,t)]]};
function gnKal(){const sec=$('#v-gkal');if(!GN){gnNone(sec);return}
  const X=GN.ek||{},ms=gnMs(),fi=10,I=X.ilac,A=X.aml;if(!I&&!A){gnEmpty(sec,'Kalite');return}
  let kp='',cards='';
  if(I){const M=gnMap(I.ay),L=gnSer(I.ay,ms,r=>r[2]?100*r[1]/r[2]:0),[pk,v]=L[fi],r=M[pk]||[pk,0,0];
    kp+=gnK(gnPf(v),'ilaç order reddi · '+gnPer(pk),`<div>${gnPer(pk,1)}: ${gnN(r[2])} ilaç order satırından ${gnN(r[1])} tanesi reddedildi.</div>`);
    cards+=gnCard('ilac','İlaç order red oranı','Reddedilen ilaç order satırının bütün ilaç order satırlarına oranı, order tarihine göre.',
      gnArea(L,1,{f:gnPf,l:'Red oranı',t:i=>{const q=M[L[i][0]];return q?`\n${gnN(q[1])} red / ${gnN(q[2])} satır`:''}}),`${gnPer(pk)}: <b>${gnPf(v)}</b>`);
    const N=(I.neden||[]).filter(q=>q[1]).sort((a,b)=>b[1]-a[1]),t=N.reduce((a,q)=>a+q[1],0);
    cards+=gnCard('ilacn','Red nedenleri','Son 12 ayda reddedilen ilaç order satırları, red sırasında seçilen nedene göre.',
      N.length?gnRank(gnFold(N.map(([k,n])=>[gnNm(I.ad,k)||(k===''?'Neden seçilmedi':'Kod '+k),n,null,gnPct(n,t)]),t)):'<p class="note">Son 12 ayda reddedilen ilaç order yok.</p>',`12 ay: <b>${gnN(t)}</b> red`)+gnOld(I)}
  if(A){const M=gnMap(A.ay),L=gnSer(A.ay,ms,r=>r[1]?100*r[2]/r[1]:0),[pk,v]=L[fi],r=M[pk]||[pk,0,0];
    kp+=gnK(gnPf(v),'ameliyat iptali · '+gnPer(pk),`<div>${gnPer(pk,1)}: ${gnN(r[1])} ameliyat randevusundan ${gnN(r[2])} tanesi iptal nedeniyle kapandı.</div>`);
    cards+=gnCard('aml','Ameliyat iptal oranı','İptal nedeni girilen ameliyat randevusunun bütün ameliyat randevularına oranı, ameliyat tarihine göre.',
      gnArea(L,1,{f:gnPf,l:'İptal oranı',t:i=>{const q=M[L[i][0]];return q?`\n${gnN(q[2])} iptal / ${gnN(q[1])} randevu`:''}}),`${gnPer(pk)}: <b>${gnPf(v)}</b>`);
    const N=(A.neden||[]).filter(q=>q[1]).sort((a,b)=>b[1]-a[1]),t=N.reduce((a,q)=>a+q[1],0);
    cards+=gnCard('amln','İptal nedenleri','Son 12 ayda iptal edilen ameliyat randevuları, seçilen iptal nedenine göre.',
      N.length?gnRank(gnFold(N.map(([k,n])=>[gnNm(A.ad,k)||'Kod '+k,n,null,gnPct(n,t)]),t)):'<p class="note">Son 12 ayda iptal nedeni girilen ameliyat yok.</p>',`12 ay: <b>${gnN(t)}</b> iptal`)+gnOld(A)}
  sec.innerHTML=gnBar(sec,'','<div>Aylık oranlar, son 12 ay. İçinde bulunulan ay sürdüğü için kesik çizilir; başlıktaki sayı son tamamlanan aya göredir.</div>')
    +`<div class="jy-ks">${kp}</div><div class="gn-g gn-g2">${cards}</div>`
    +gnNb([['İlaç order reddi','Hekimin girdiği ilaç orderının her satırı (ilaç) bir sayılır. Eczane ya da hemşire satırı reddettiyse red sayılır. Oran = reddedilen satır / bütün satırlar.'],
      ['Red nedeni','Satır reddedilirken seçilen neden. "Neden seçilmedi" nedeni boş bırakılan satırlardır.'],
      ['Ameliyat iptali','Her ameliyat randevusu bir sayılır. İptal nedeni girilen randevu iptal sayılır. Oran = iptal / bütün randevular. Nedenin serbest açıklaması okunmaz.'],
      ['Dönem','Kaydın tarihi hangi aydaysa o aya sayılır. Son 12 ay gösterilir.']])}

function gnKap(){const sec=$('#v-gkap');if(!GN){gnNone(sec);return}
  const X=GN.ek||{},ms=gnMs(),fi=10,Y=X.yatis,A=X.aml,S=X.servis;if(!Y&&!A&&!S){gnEmpty(sec,'Kapasite');return}
  let kp='',wide='';const C={a:'',y:'',y2:'',s:''};
  if(Y){const M=gnMap(Y.ay),L=gnSer(Y.ay,ms,r=>r[2]),[pk,v]=L[fi],r=M[pk]||[pk,0,0];
    kp+=gnK(gnGun(v),'ortalama yatış süresi · '+gnPer(pk),`<div>${gnPer(pk,1)} içinde taburcu olan ${gnN(r[1])} yatışın ortalama süresi.</div>`);
    C.y+=gnCard('yat','Ortalama yatış süresi','Taburcu olan yatışların ortalama süresi (yatıştan çıkışa gün), çıkış tarihine göre.',
      gnArea(L,1,{f:gnGun,l:'Ortalama',t:i=>{const q=M[L[i][0]];return q?`\n${gnN(q[1])} taburcu`:''}}),`${gnPer(pk)}: <b>${gnGun(v)}</b>`);
    const R=(Y.servis||[]).filter(q=>q[2]);
    C.y2+=gnCard('yats','Servislere göre yatış süresi','Son 12 ayda en çok taburcu olan 20 servis; çubuk ortalama yatış süresidir.',
      R.length?gnRank(R.map(([k,n,c,o])=>[n||'Servis '+k,o,null,gnN(c)+' yatış']),gnGun):'<p class="note">Veri yok.</p>','son 12 ay')+gnOld(Y)}
  if(A){const M=gnMap(A.ay),L=gnSer(A.ay,ms,r=>r[3]||0),[pk,v]=L[fi];
    kp+=gnK(gnDk(v),'ortalama ameliyat süresi · '+gnPer(pk),'<div>Başlangıç ve bitiş saati girilen ameliyatların ortalama süresi.</div>');
    C.y+=gnCard('amls','Ortalama ameliyat süresi','Başlangıç ve bitiş saati girilen ameliyatların ortalama süresi (dakika), ameliyat tarihine göre.',
      gnArea(L,1,{f:gnDk,l:'Ortalama'}),`${gnPer(pk)}: <b>${gnDk(v)}</b>`);
    if((A.saat||[]).length){const H=Array.from({length:7},()=>Array(24).fill(0));for(const [g,h,n] of A.saat)if(H[g])H[g][h]+=n;
      const avg=gs=>[...Array(24)].map((_,h)=>gs.reduce((a,g)=>a+H[g][h],0)/(13*gs.length)),tot=H.flat().reduce((a,b)=>a+b,0);
      kp+=gnK(gnN(Math.round(tot/13)),'haftalık ameliyat başlangıcı','<div>Son 13 haftada başlangıç saati girilen ameliyatların haftalık ortalaması.</div>');
      wide=`<div class="card gn-c"><div class="gn-ht"><b>Ameliyat başlangıç saatleri</b>${infoI('gn-c-amlh','<div>Son 13 haftada ameliyatın başladığı saat (başlangıç saati girilenler). Salonların hangi saatlerde dolduğunu gösterir.</div>')}<span class="gn-v">saat başına ortalama ameliyat</span></div>${gnHours([{l:'Hafta içi',v:avg([0,1,2,3,4])},{l:'Cumartesi',v:avg([5])},{l:'Pazar',v:avg([6])}],null,'pr')}
        ${gsBox([[gnSw('<rect class="fl" x="0" y="5" width="22" height="7"/><line class="ln" x1="1" x2="21" y1="5" y2="5"/>'),'hafta içi ortalama gün'],[gnSw('<line class="py" x1="1" x2="21" y1="6" y2="6"/>'),'cumartesi'],[gnSw('<line class="py p2" x1="1" x2="21" y1="6" y2="6"/>'),'pazar']])}</div>`}
    C.y+=gnOld(A)}
  if(S){const R=(S.muayene||[]).filter(q=>q[2]);
    C.s+=gnCard('srv','Servis sıralaması','Son 30 günde en çok ayaktan muayene açılan 20 servis; yanında önceki 30 güne göre değişim.',
      R.length?gnRank(R.map(([k,n,c,p])=>[n||'Servis '+k,c,p,'']),gnN,'Önceki 30 güne göre'):'<p class="note">Veri yok.</p>','son 30 gün · muayene')+gnOld(S)}
  const AM=(GN.ay||{}).muayene;
  if(AM&&AM.n){const HN=Object.fromEntries((GN.h||[]).map(([c,n])=>[c,n])),pk=ms[fi],pp=ms[fi-1],a=AM.n[pk]||{},b=AM.n[pp]||{};
    const R=Object.entries(a).filter(([c,n])=>c&&n).sort((x,y)=>y[1]-x[1]).slice(0,20);
    if(R.length)C.s+=gnCard('sube','Şube sıralaması',`${gnPer(pk,1)} içinde ayaktan muayene sayısı en yüksek 20 şube; yanında bir önceki aya göre değişim.`,
      gnRank(R.map(([c,n])=>[HN[c]||'Şube '+c,n,b[c]||null,'']),gnN,'Önceki aya göre'),gnPer(pk)+' · muayene')}
  C.y+=C.y2;
  const TB=[['a','Ameliyat saatleri'],['y','Süreler'],['s','Muayene sıralaması']].filter(([k])=>C[k]||(k==='a'&&wide)),ks=TB.some(([k])=>k===gnF.ks)?gnF.ks:(TB[0]||['a'])[0];
  const ctl=`<span class="fm-vw jy-tabs" role="tablist" aria-label="Bölüm">${TB.map(([k,l])=>`<button type="button" role="tab" data-gnk="${k}"${ks===k?' class="on" aria-selected="true"':''}>${l}</button>`).join('')}</span>`;
  const NB={a:[['Başlangıç saati','Son 13 hafta (dünden geriye 91 gün); grafikteki sayı bir günün o saatinde ortalama kaç ameliyatın başladığıdır.']],
    y:[['Yatış süresi','Yatış kabulünden çıkışa geçen gün. Yalnız taburcu olan yatış sayılır ve çıkış ayına yazılır; yatan hasta sayılmaz.'],
      ['Ameliyat süresi','Ameliyatın girilen başlangıç ve bitiş saati arası. Saati girilmeyen ya da bir günden uzun görünen kayıt sayılmaz.']],
    s:[['Servis sıralaması','Ayaktan muayenenin açıldığı servis; son 30 gün ile ondan önceki 30 gün karşılaştırılır. Bugün sayılmaz.'],
      ['Şube sıralaması','Hacim sekmesindeki muayene sayısıdır (kaydın şube kodu); son tamamlanan ay bir önceki ayla karşılaştırılır.']]};
  sec.innerHTML=gnBar(sec,ctl,'<div>Yatış ve ameliyat süreleri aylıktır (son 12 ay); ameliyat başlangıç saatleri son 13 hafta; servis sıralaması son 30 gün, şube sıralaması son tamamlanan aydır.</div>')
    +`<div class="jy-ks">${kp}</div>${ks==='a'?wide:''}${C[ks]?`<div class="gn-g gn-g2">${C[ks]}</div>`:''}`+gnNb(NB[ks]);
  sec.querySelectorAll('[data-gnk]').forEach(b=>b.onclick=()=>{gnF.ks=b.dataset.gnk;render()})}

function gnKul(){const sec=$('#v-gkul');if(!GN){gnNone(sec);return}
  const X=GN.ek||{},ms=gnMs(),fi=10,F=X.form,O=X.order;if(!F&&!O){gnEmpty(sec,'Kullanım');return}
  let kp='',cards='';
  if(O){const pk=ms[fi],pp=ms[fi-1],by={};for(const [m,k,n] of O.ay||[])(by[m]=by[m]||{})[k]=n;
    const tot=m=>Object.values(by[m]||{}).reduce((a,b)=>a+b,0),L=ms.map(m=>[m,tot(m),null]),a=by[pk]||{},b=by[pp]||{},t=tot(pk);
    kp+=gnK(gnN(t),'order · '+gnPer(pk),`<div>${gnPer(pk,1)} içinde girilen order sayısı (bütün türler).</div>`);
    cards+=gnCard('ord','Order sayısı','Girilen order sayısı, bütün türler, order tarihine göre.',gnArea(L,1,{l:'Order'}),`${gnPer(pk)}: <b>${gnN(t)}</b>`);
    const R=Object.entries(a).filter(([,n])=>n).sort((x,y)=>y[1]-x[1]);
    cards+=gnCard('ordt','Order türleri',`${gnPer(pk,1)} içinde order türlerinin payı; yanında bir önceki aya göre değişim.`,
      R.length?gnRank(R.map(([k,n])=>[gnNm(O.ad,k)||'Tür '+k,n,b[k]||null,gnPct(n,t)]),gnN,'Önceki aya göre'):'<p class="note">Veri yok.</p>',gnPer(pk))+gnOld(O)}
  if(F){const R=(F.top||[]).filter(q=>q[2]),t=R.reduce((a,q)=>a+q[2],0);
    kp+=gnK(gnN(t),'en çok doldurulan 20 form · 30 gün','<div>Son 30 günde en çok doldurulan 20 formun toplam kayıt sayısı.</div>');
    cards+=gnCard('frm','En çok doldurulan formlar','Son 30 günde en çok kaydedilen 20 tıbbi form; yanında önceki 30 güne göre değişim.',
      R.length?gnRank(R.map(([k,n,c,p])=>[n||'Form '+k,c,p,'']),gnN,'Önceki 30 güne göre'):'<p class="note">Veri yok.</p>','son 30 gün')+gnOld(F)}
  sec.innerHTML=gnBar(sec,'','<div>Order sayısı aylıktır (son 12 ay); formlar son 30 gündür.</div>')
    +`<div class="jy-ks">${kp}</div><div class="gn-g">${cards}</div>`
    +gnNb([['Order','Hekimin girdiği her istem bir sayılır (içindeki satır sayısı değil). Tür, istemin ana türüdür (ilaç, form, tetkik, vital, diyet …).'],
      ['Form','Kaydedilen her tıbbi form bir sayılır; ad, formun menüdeki adıdır. Son 30 gün ile ondan önceki 30 gün karşılaştırılır. Bugün sayılmaz.'],
      ['Dönem','Kaydın tarihi hangi aydaysa o aya sayılır. İçinde bulunulan ay sürdüğü için kesik çizilir.']])}

// Yoğun birimler (GENEL.birim, genel.py BIRIM): the busiest ten hospitals of the last 30 days by the chosen measure, and the chosen
// hospital's services. Only counts; no staff column is read and nothing is shown per person (user's decision, 21.11.2026).
const GN_BM=[['muayene','Muayene'],['yatis','Yatış'],['order','Order'],['ilac','İlaç uygulaması','İlaç uyg.'],['ameliyat','Ameliyat']];
const gnBth=(k,l,s,on)=>`<th class="num${on?' gn-cs':''}"${s?` data-tt="${l}"`:''}>${s||l}</th>`;
function gnBir(){const sec=$('#v-gbir');if(!GN){gnNone(sec);return}
  const B=GN.birim||{},HN=Object.fromEntries((GN.h||[]).map(([c,n,a])=>[String(c),[n,a]])),M=GN_BM.filter(([k])=>B['sube_'+k]);
  if(!M.length){gnEmpty(sec,'Yoğun birimler');return}
  const bs=M.some(([k])=>k===gnF.bs)?gnF.bs:M[0][0],S={},T={};
  for(const [k] of M)for(const [c,n] of B['sube_'+k].r||[]){const h=String(c??'');if(!h||h==='null'||(HN[h]&&HN[h][1]===0))continue;(S[h]=S[h]||{})[k]=n;T[k]=(T[k]||0)+n}
  const top=Object.entries(S).sort((a,b)=>(b[1][bs]||0)-(a[1][bs]||0)).slice(0,10),bh=top.some(([c])=>c===gnF.bh)?gnF.bh:(top[0]||[''])[0];
  const hn=c=>esc((HN[c]||[])[0]||'Şube '+c),sh=top.reduce((a,[,o])=>a+(o[bs]||0),0);
  const ctl=`<span class="fm-vw" role="group" aria-label="Sıralama">${M.map(([k,l])=>`<button type="button" data-gbs="${k}"${bs===k?' class="on"':''}>${l}</button>`).join('')}</span>`;
  const tab=`<div class="card gn-c gn-anw"><div class="gn-ht"><b>En yoğun 10 şube</b>${infoI('gn-bir1','<div>Son 30 gün (bugün sayılmaz). Sıralama yukarıda seçilen ölçüye göredir; bir şubeye tıklayınca servisleri aşağıda açılır. Kapalı şubeler listelenmez.</div>')}<span class="gn-v">ilk 10 şubenin ${M.find(([k])=>k===bs)[1].toLocaleLowerCase('tr')} payı: <b>${gnPct(sh,T[bs]||0)}</b></span></div>
    <table class="jy-t gn-sbt gn-bt"><thead><tr><th>Şube</th>${M.map(([k,l,s])=>gnBth(k,l,s,k===bs)).join('')}</tr></thead><tbody>${top.map(([c,o])=>`<tr data-gbh="${esc(c)}"${c===bh?' class="gn-sel"':''}><td>${hn(c)}</td>${M.map(([k])=>`<td class="num${k===bs?' gn-cs':''}">${o[k]!=null?gnN(o[k]):'–'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  // the chosen hospital's services: every measure that has services, sorted by the chosen one (else by visits)
  const SM=M.filter(([k])=>B['servis_'+k]),V={};
  for(const [k] of SM)for(const [c,s,ad,n] of B['servis_'+k].r||[]){if(String(c)!==bh||s==null||s===''||s==='null')continue;const o=(V[s]=V[s]||{ad:ad||'Servis '+s});o[k]=n}
  const ss=SM.some(([k])=>k===bs)?bs:(SM[0]||[''])[0],SV=Object.values(V).sort((a,b)=>(b[ss]||0)-(a[ss]||0)).slice(0,20);
  const svc=SM.length?`<div class="card gn-c gn-anw"><div class="gn-ht"><b>${bh?hn(bh):''} · servisler</b>${infoI('gn-bir2','<div>Seçilen şubenin servisleri, son 30 gün. Muayene ve yatışta kaydın servisi, ilaç uygulamasında order\'ı veren bölümdür. Her ölçüde şubenin en yoğun 30 servisi okunur; listede olmayan değer "–" görünür.</div>')}<span class="gn-v">${SV.length} servis · ${(SM.find(([k])=>k===ss)||['',''])[1].toLocaleLowerCase('tr')} sırasıyla</span></div>
    ${SV.length?`<table class="jy-t gn-sbt"><thead><tr><th>Servis</th>${SM.map(([k,l,s])=>gnBth(k,l,s,k===ss)).join('')}</tr></thead><tbody>${SV.map(o=>`<tr><td>${esc(o.ad)}</td>${SM.map(([k])=>`<td class="num${k===ss?' gn-cs':''}">${o[k]!=null?gnN(o[k]):'–'}</td>`).join('')}</tr>`).join('')}</tbody></table>`:'<p class="note">Bu şube için servis verisi yok.</p>'}</div>`:'';
  sec.innerHTML=gnBar(sec,ctl,'<div>Son 30 gün (bugün sayılmaz): şube başına muayene, yatış, order, ilaç uygulaması ve ameliyat sayısı; seçilen şubenin servisleri.</div><div>Yalnız sayı okunur; kişi bazında bir değer yoktur.</div>')
    +GN_BM.map(([k,l])=>gnOld(B['sube_'+k],l)).join('')
    +`<div class="gn-g gn-g2 gn-bg">${tab}${svc}</div>`
    +gnNb([['Muayene','Polikliniğe ayaktan geliş, geliş tarihine göre.'],['Yatış','Yatış gelişi, yatış tarihine göre.'],['Order','Hekimin girdiği her istem (ilaç, tetkik, konsültasyon, diyet …).'],
      ['İlaç uygulaması','Hemşirenin "uygulandı" olarak kaydettiği planlı ilaç uygulaması; gerektiğinde verilenler sayılmaz.'],['Ameliyat','Ameliyat kaydı açılan randevu, randevu tarihine göre.'],
      ['Servis','Order ve ameliyatta servis kırılımı okunmaz; servis tablosunda yalnız muayene, yatış ve ilaç uygulaması vardır.']]);
  sec.querySelectorAll('[data-gbs]').forEach(b=>b.onclick=()=>{gnF.bs=b.dataset.gbs;render()});
  sec.querySelectorAll('tr[data-gbh]').forEach(r=>r.onclick=()=>{gnF.bh=r.dataset.gbh;render()})}

// Hasta akışı (GENEL.akis, genel.py AKIS; 24.11.2026): emergency arrivals and wait, inpatients at midnight against active beds, discharges
// before noon, the first-24-hour assessments, epikriz, critical laboratory alerts, MM transfer requests. Per hospital, the days read
// (PREPROD from 17.11.2026, up to 30 days). Only counts; nothing per person.
const gnAkH=()=>{const HN=Object.fromEntries((GN.h||[]).map(([c,n,a])=>[String(c),[n,a]]));
  return {nm:c=>(HN[String(c)]||[])[0]||'Şube '+c,ok:c=>{const s=String(c??'');return s&&s!=='null'&&!(HN[s]&&HN[s][1]===0)}}};
function gnAkis(){const sec=$('#v-gakis');if(!GN){gnNone(sec);return}
  const A=GN.akis||{},H=gnAkH(),sum=(rows,i)=>(rows||[]).reduce((a,r)=>a+(+r[i]||0),0);
  if(!AKIS_K.some(k=>A[k])){gnEmpty(sec,'Hasta akışı');return}
  const K={a:'',y:'',k:'',t:''},C={a:'',y:'',k:'',t:''};let wide='',tbl='';const ft=o=>`${(o.g||[]).length} gün`;
  const rk=(rows,F,n=15)=>gnRank(rows.slice(0,n),F);
  if(A.acil){const o=A.acil,R=(o.r||[]).filter(r=>H.ok(r[0])),days=Math.max(1,(o.g||[]).length),n=sum(R,1),m=sum(R,2),t=sum(R,3);
    K.a+=gnK(gnN(Math.round(n/days)),'acil geliş · gün',`<div>Son ${days} günde Acil Servis'e ${gnN(n)} geliş; günlük ortalama.</div>`)
      +gnK(m?gnDk(t/m):'–','acilde muayeneye bekleme',`<div>Gelişten ilk muayene formuna (Fizik Muayene ya da Hekim İzlem) geçen ortalama süre; ${gnN(m)} gelişte form açıldı.</div>`);
    const V=Array(24).fill(0);for(const [h,s,c] of o.saat||[])if(H.ok(h)&&V[s]!=null)V[s]+=c/days;
    wide+=`<div class="card gn-c"><div class="gn-ht"><b>Acil servise geliş saatleri</b>${infoI('gn-c-acs','<div>Acil Servis\'e (servis 23) her geliş, geliş saatine göre; bütün şubeler, okunan günlerin ortalaması.</div>')}<span class="gn-v">saat başına ortalama geliş · ${ft(o)}</span></div>${gnHours([{l:'Günlük ortalama',v:V}],null,'pr')}</div>`;
    const B=R.filter(r=>r[2]>=10).map(r=>[H.nm(r[0]),r[3]/r[2],null,`${gnN(r[1])} geliş · form ${gnPct(r[2],r[1])}`]).sort((a,b)=>b[1]-a[1]);
    C.a+=gnCard('acb','Acilde muayeneye bekleme','Gelişten ilk muayene formuna geçen ortalama süre, şube başına (en az 10 gelişte form açılan şubeler); en uzun bekleme üstte. Yanında gelişlerin kaçında form açıldığı.',
      B.length?rk(B,gnDk):'<p class="note">Veri yok.</p>',ft(o))+gnOld(o,'Acil')}
  if(A.yatak){const o=A.yatak,G=o.g||[],L=G.reduce((a,r)=>r[0]>a?r[0]:a,''),BD=Object.fromEntries((o.b||[]).map(([h,n])=>[String(h),n]));
    const R=G.filter(r=>r[0]===L&&H.ok(r[1])&&BD[String(r[1])]).map(r=>[H.nm(r[1]),100*r[2]/BD[String(r[1])],null,`${gnN(r[2])} / ${gnN(BD[String(r[1])])} yatak`]).sort((a,b)=>b[1]-a[1]);
    const on=R.length?G.filter(r=>r[0]===L&&BD[String(r[1])]&&H.ok(r[1])).reduce((a,r)=>[a[0]+r[2],a[1]+BD[String(r[1])]],[0,0]):[0,0];
    if(R.length)K.y+=gnK(gnPct(on[0],on[1]),'yatak doluluğu · '+gnDw(L),`<div>${gnDw(L)} 00:00'da yatan ${gnN(on[0])} hasta, ${gnN(on[1])} aktif yatak.</div>`);
    C.y+=gnCard('yat','Yatak doluluğu',`${L?gnDw(L)+' ':''}00:00'da yatan hasta sayısının şubenin aktif yatak sayısına oranı; en dolu şube üstte.`,
      R.length?rk(R,gnPf):'<p class="note">Veri yok.</p>',L?gnDw(L)+' 00:00':'')+gnOld(o,'Yatak')}
  if(A.taburcu){const o=A.taburcu,R=(o.r||[]).filter(r=>H.ok(r[0])&&r[1]>=10),n=sum(R,1),b=sum(R,2);
    K.y+=gnK(gnPct(b,n),'öğleden önce taburcu',`<div>Son ${(o.g||[]).length} günde ${gnN(n)} taburcunun ${gnN(b)} tanesi saat 12:00'den önce.</div>`);
    C.y+=gnCard('tab','Öğleden önce taburcu','Yatıştan çıkışı saat 12:00\'den önce olanların bütün taburculara oranı, şube başına (en az 10 taburcu); en düşük oran üstte.',
      R.length?rk(R.map(r=>[H.nm(r[0]),100*r[2]/r[1],null,gnN(r[1])+' taburcu']).sort((a,b)=>a[1]-b[1]),gnPf):'<p class="note">Veri yok.</p>',ft(o));
    const S=(o.s||[]).filter(r=>r[2]>=10);
    if(S.length)C.y+=gnCard('tabs','Servislere göre öğleden önce taburcu','En çok taburcu olan 20 servis (bütün şubeler); en düşük oran üstte.',
      gnRank(S.map(([k,ad,c,x])=>[ad||'Servis '+k,100*x/c,null,gnN(c)+' taburcu']).sort((a,b)=>a[1]-b[1]),gnPf),ft(o));
    C.y+=gnOld(o,'Taburcu')}
  if(A.deger){const o=A.deger,R=(o.r||[]).filter(r=>H.ok(r[0])&&r[1]>=5).sort((a,b)=>(a[2]+a[3]+a[4])/a[1]-(b[2]+b[3]+b[4])/b[1]),n=sum(R,1);
    const C=[['Düşme riski',2],['Bası yarası',3],['Hemşire ilk değ.',4,'Hemşire İlk Değerlendirme (ağrı skoru bu formdadır)']];
    K.k+=gnK(gnPct(sum(R,2),n),'24 saatte düşme riski',`<div>Son ${(o.g||[]).length} günde yatan ${gnN(n)} hastanın ${gnN(sum(R,2))} tanesinde düşme riski formu ilk 24 saatte dolduruldu.</div>`);
    tbl=`<div class="card gn-c gn-anw"><div class="gn-ht"><b>Yatışta ilk 24 saatte değerlendirme</b>${infoI('gn-c-deg','<div>Yatışın ilk 24 saatinde formu doldurulan yatışların oranı: İtaki ve Harizmi düşme riski, basınç yaralanması riski, hemşire ilk değerlendirme (ağrı skoru bu formdadır). Renk: yeşil %90 ve üstü, sarı %70 ve üstü, kırmızı altı. En az 5 yatışı olan şubeler; en düşük oranlar üstte.</div>')}<span class="gn-v">${R.length} şube · ${ft(o)}</span></div>
      <table class="jy-t gn-sbt"><thead><tr><th>Şube</th><th class="num">Yatış</th>${C.map(([l,,t])=>`<th class="num"${t?` data-tt="${t}"`:''}>${l}</th>`).join('')}</tr></thead><tbody>${R.map(r=>`<tr><td>${esc(H.nm(r[0]))}</td><td class="num">${gnN(r[1])}</td>${C.map(([,i])=>{const p=100*r[i]/r[1];return `<td class="num"><span class="gn-ank ${gnCls(p,90,70,1)}" data-tt="${gnN(r[i])} / ${gnN(r[1])} yatış">${gnPf(p)}</span></td>`}).join('')}</tr>`).join('')}</tbody></table></div>`+gnOld(o,'Değerlendirme')}
  if(A.epikriz){const o=A.epikriz,R=(o.r||[]).filter(r=>H.ok(r[0])&&r[1]>=10),n=sum(R,1),m=sum(R,2);
    K.y+=gnK(gnPct(m,n),'24 saatte epikriz',`<div>Son ${(o.g||[]).length} günde ${gnN(n)} taburcunun ${gnN(m)} tanesinin epikrizi taburcudan en geç 24 saat sonra yazılmıştı.</div>`);
    C.y+=gnCard('epi','Epikriz','Epikrizi taburcudan en geç 24 saat sonra yazılmış (taburcudan önce yazılanlar dahil) taburcuların oranı, şube başına (en az 10 taburcu); en düşük oran üstte.',
      R.length?rk(R.map(r=>[H.nm(r[0]),100*r[2]/r[1],null,gnN(r[1])+' taburcu']).sort((a,b)=>a[1]-b[1]),gnPf):'<p class="note">Veri yok.</p>',ft(o))+gnOld(o,'Epikriz')}
  if(A.kritik){const o=A.kritik,R=(o.r||[]).filter(r=>H.ok(r[0])&&r[1]>=5),n=sum(R,1),b=sum(R,2),bt=sum(R,3);
    K.k+=gnK(b?gnDk(bt/b):'–','kritik değer hekime bildirim',`<div>Son ${(o.g||[]).length} günde ${gnN(n)} kritik laboratuvar uyarısının ${gnN(b)} tanesi hekime bildirildi; uyarıdan bildirime ortalama süre.</div>`);
    C.k+=gnCard('krt','Kritik laboratuvar değeri','Kritik laboratuvar uyarısından hekime bildirime geçen ortalama süre, şube başına (en az 5 uyarı); en uzun süre üstte. Yanında uyarı sayısı ve hekimin raporu açmasına kadar geçen ortalama süre.',
      R.length?rk(R.filter(r=>r[2]).map(r=>[H.nm(r[0]),r[3]/r[2],null,`${gnN(r[1])} uyarı · açılış ${r[4]?gnDk(r[5]/r[4]):'–'}`]).sort((a,b)=>b[1]-a[1]),gnDk):'<p class="note">Veri yok.</p>',ft(o))+gnOld(o,'Kritik değer')}
  if(A.transfer){const o=A.transfer,R=(o.r||[]).filter(r=>H.ok(r[0])&&r[2]>=3),W=(o.bek||[]).filter(r=>r[3]),wb=W.reduce((a,r)=>a+r[3],0),wo=W.reduce((a,r)=>a+(+r[4]||0),0);
    const sa=v=>(+v||0).toLocaleString('tr',{maximumFractionDigits:1})+' saat';
    K.t+=gnK(gnN(wb),'sevkiyat bekleyen transfer talebi',`<div>Şu an sevkiyat bekleyen ${gnN(wb)} transfer talebinin ${gnN(wo)} tanesi 7 günden eski.</div>`);
    C.t+=gnCard('trs','Transfer talebinden sevkiyata','MM transfer talebinden ilk e-irsaliyenin sevk zamanına geçen ortalama süre, talebi açan şube başına (en az 3 sevk edilen talep); en uzun süre üstte.',
      R.length?rk(R.map(r=>[H.nm(r[0]),r[3]/r[2],null,`${gnN(r[1])} talep · sevk ${gnPct(r[2],r[1])}`]).sort((a,b)=>b[1]-a[1]),sa):'<p class="note">Veri yok.</p>',ft(o));
    C.t+=gnCard('trb','Sevkiyat bekleyen talepler','Şu an "Sevkiyat Bekliyor" durumundaki transfer talepleri, sevk edecek depo başına (en çok bekleyen 15 depo). Yanında 7 günden eski olanlar.',
      W.length?rk(W.map(r=>[r[1]||'Depo '+r[0],r[3],null,r[4]?gnN(r[4])+' tanesi 7 günden eski':'']),gnN):'<p class="note">Bekleyen talep yok.</p>','şu an')+gnOld(o,'Transfer')}
  const TB=[['a','Acil'],['y','Yatış'],['k','Klinik'],['t','Transfer']].filter(([k])=>K[k]||C[k]||(k==='a'&&wide)||(k==='k'&&tbl)),ak=TB.some(([k])=>k===gnF.ak)?gnF.ak:(TB[0]||['a'])[0];
  const ctl=`<span class="fm-vw jy-tabs" role="tablist" aria-label="Bölüm">${TB.map(([k,l])=>`<button type="button" role="tab" data-gak="${k}"${ak===k?' class="on" aria-selected="true"':''}>${l}</button>`).join('')}</span>`;
  const NB={a:[['Acil','Acil Servis (servis 23) kaydıyla açılan her geliş. Bekleme: gelişten sonraki 24 saatte açılan ilk Fizik Muayene ya da Hekim İzlem formuna kadar geçen süre; form açılmayan geliş beklemeye girmez.'],
      ['Okunmayan','Triaj rengi için güvenilir kaynak bulunamadı; gösterilmez.']],
    y:[['Doluluk','Günün 00:00\'ında yatışı açık hasta sayısı / şubenin şu anki aktif yatak sayısı (hizmet dışı yataklar sayılmaz). Bir yıldan uzun açık görünen yatış sayılmaz. Servis bazında yatak bilgisi olmadığı için şube bazındadır.'],
      ['Taburcu','Yatışın çıkış saati 12:00\'den önceyse öğleden önce sayılır; servis, yatış kaydının servisidir.'],
      ['Epikriz','Rapor türü epikriz olan etkin sonuç; yatıştan taburcudan sonraki 24 saate kadar yazılmış olanlar sayılır.']],
    k:[['Değerlendirme','Yatış başına: formun yatıştan sonraki ilk 24 saatte (ya da yatıştan önce, aynı geliş içinde) doldurulmuş olması.'],
      ['Kritik değer','Laboratuvar raporu için açılan kritik değer uyarısı. Bildirim: uyarının hekime iletildiği zaman; açılış: hekimin raporu açtığı zaman.'],
      ['Okunmayan','Konsültasyon cevap süresi için güvenilir kaynak bulunamadı; gösterilmez.']],
    t:[['Transfer talebi','MM transfer talebi, açıldığı gün; sevk zamanı talebin ilk e-irsaliyesinin fiili sevk tarihi ve saatidir. Silinen talep sayılmaz. Bekleyen talepler okunduğu andır.']]};
  sec.innerHTML=gnBar(sec,ctl,'<div>Günlük sayımlar şube başına; okunan günler (17.11.2026\'dan, en çok 30 gün, bugün sayılmaz). Doluluk son günün 00:00 sayımı, bekleyen transfer talepleri okunduğu andır.</div><div>Yalnız sayı ve süre okunur; kişi bazında bir değer yoktur.</div>')
    +`<div class="jy-ks">${K[ak]}</div>${ak==='a'?wide:''}${C[ak]?`<div class="gn-g gn-g2">${C[ak]}</div>`:''}${ak==='k'?tbl:''}`+gnNb(NB[ak]);
  sec.querySelectorAll('[data-gak]').forEach(b=>b.onclick=()=>{gnF.ak=b.dataset.gak;render()})}
const AKIS_K=['acil','yatak','taburcu','deger','epikriz','kritik','transfer'];
app('gn',{views:{gyon:[gnYon],gakis:[gnAkis],gdik:[gnDik],gyog:[gnYog],ghac:[gnHac],gbir:[gnBir],gent:[gnEnt],gkal:[gnKal],gkap:[gnKap],gkul:[gnKul]},hash:{'#genel':'gyog'},hdr:()=>({hide:true,title:'Genel',sub:'',L:{},ly:[]})});
DATA_VDEP.gyon=['jr'];     // Yönetici: the releases (JIRA_REL) come with Jira's data file
HOOK.state.ghac=()=>({s:gnF.sube,h:gnF.hp});HOOK.load.ghac=g=>{gnF.sube=g('s')||'';gnF.hp=g('h')||'a'};
HOOK.state.gent=()=>({p:gnF.per,s:gnF.es});HOOK.load.gent=g=>{gnF.per=g('p')||'g';gnF.es=g('s')||'e'};
HOOK.state.gbir=()=>({s:gnF.bs,h:gnF.bh});HOOK.load.gbir=g=>{gnF.bs=g('s')||'';gnF.bh=g('h')||''};
HOOK.state.gkap=()=>({s:gnF.ks});HOOK.load.gkap=g=>{gnF.ks=g('s')||'a'};
HOOK.state.gyog=()=>({k:gnF.src,y:gnF.yv,d:gnF.yd,p:gnF.pb});HOOK.load.gyog=g=>{gnF.src=g('k')||'';gnF.yv=g('y')||'';gnF.yd=g('d')||'';gnF.pb=g('p')||''};
