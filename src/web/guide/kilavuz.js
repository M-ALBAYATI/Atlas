(function(){
'use strict';
const $=s=>document.querySelector(s);
const el=(t,c,h)=>{const e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const low=s=>String(s).replace(/İ/g,'i').replace(/I/g,'ı').toLowerCase();
const txt=h=>String(h).replace(/<[^>]+>/g,'');
const DZ=KV.dizin,ROL={dr:'Doktor',hm:'Hemşire',ort:'Ortak'},YAS={'<18':'18 yaş altı','>=18':'18 yaş ve üstü'};
const F={rol:'',servis:'',yas:''};
const ic=$('#ic'),yan=$('#yan');
let acan=null;

function yukle(keys,f){
  const eksik=keys.filter(k=>!KV.veri[k]);
  if(!eksik.length)return f();
  let n=eksik.length;
  eksik.forEach(k=>{
    const ilk=!KV.bekle[k];
    (KV.bekle[k]=KV.bekle[k]||[]).push(()=>{acan=null;if(!--n)f()});
    if(ilk){const s=document.createElement('script');s.src='veri/'+k+'.js?v='+(DZ.v||'');s.onerror=()=>{ic.innerHTML='<p class="bos">Kılavuz verisi yüklenemedi.</p>'};document.head.appendChild(s)}
  });
}
const sayfa=pk=>{const d=DZ.sayfa[pk];return d&&KV.veri[d.g]?KV.veri[d.g].sayfalar.find(p=>p.k===pk):null};
const gorseller=p=>p.bloklar.filter(b=>b.t==='gorsel');

function uyar(s,rol){
  if(F.rol&&rol&&rol!=='ort'&&rol!==F.rol)return false;
  if(!s)return true;
  if(F.servis&&s.servis&&!s.servis.includes(F.servis))return false;
  if(F.yas&&s.yas&&s.yas!==F.yas)return false;
  return true;
}
const rolVar=s=>!F.rol||!s.rol||s.rol.includes('ort')||s.rol.includes(F.rol);
const kalan=b=>b.ogeler.filter(e=>uyar(e.sart||b.sart,e.rol)).length;
function sartCip(s){
  if(!s)return '';
  let h='';
  (s.servis||[]).forEach(v=>{h+='<span class="cip sart">Servis: '+esc(v)+'</span>'});
  if(s.yas)h+='<span class="cip sart">'+YAS[s.yas]+'</span>';
  if(s.yetki)h+='<span class="cip sart">Yetki: '+esc(s.yetki)+'</span>';
  return h;
}
function acanlar(){
  if(acan)return acan;
  acan={};
  Object.keys(KV.veri).forEach(g=>KV.veri[g].sayfalar.forEach(p=>gorseller(p).forEach((b,gi)=>b.ogeler.forEach(e=>{
    if(e.ac)(acan[e.ac]=acan[e.ac]||[]).push({pk:p.k,ad:p.ad,gi:gi,no:e.no,oge:e.ad});
  }))));
  return acan;
}

function yanCiz(pk){
  const d=DZ.sayfa[pk],g=d&&DZ.kilavuz.find(x=>x.k===d.g);
  let h='';
  if(DZ.kilavuz.length>1)h+='<label class="eks">Ekran<select id="ekran" aria-label="Ekran seç">'+(g?'':'<option value="">Ekran seç</option>')+
    DZ.kilavuz.map(x=>'<option value="'+esc(x.k)+'"'+(g&&x.k===g.k?' selected':'')+'>'+esc(x.ad)+'</option>').join('')+'</select></label>';
  if(g){
    h+='<a class="ek'+(pk===g.k?' on':'')+'" href="#'+g.k+'">'+esc(g.ad)+'</a>';
    const w=Object.keys(DZ.sayfa).filter(k=>DZ.sayfa[k].g===g.k&&k!==g.k&&uyar(DZ.sayfa[k].sart)&&rolVar(DZ.sayfa[k]));
    if(w.length)h+='<h4>Açtığı pencereler<span>'+w.length+'</span></h4>';
    w.forEach(k=>{const s=DZ.sayfa[k];h+='<a'+(pk===k?' class="on"':'')+' href="#'+k+'">'+esc(s.ad)+(s.sart?'<i title="Şarta bağlı"></i>':'')+'</a>'});
  }else{
    h+='<h4>Ekranlar</h4>';
    DZ.kilavuz.forEach(x=>{h+='<a class="ek" href="#'+x.k+'">'+esc(x.ad)+'</a>'});
  }
  yan.innerHTML=h;
  const sec=yan.querySelector('#ekran');
  if(sec)sec.onchange=()=>{if(sec.value)location.hash=sec.value};
  const on=yan.querySelector('a.on');
  if(on&&on.scrollIntoView)on.scrollIntoView({block:'nearest'});
}

// bir öğenin liste satırı ve görseldeki çerçevesi; kutu: çerçevenin yerleştiği alan [x,y,w,h] (görselin tamamı ya da bir bölgesi)
function satir(e,gi,b,lis,res,kutu,kaydir){
  const hedef=e.ac&&DZ.sayfa[e.ac];
  const ic='<span class="no">'+e.no+'</span><div><div class="oa">'+esc(e.ad)+
    '<span class="cip '+e.rol+'">'+ROL[e.rol]+'</span>'+sartCip(e.sart)+'</div><div class="om">'+e.metin+'</div>'+
    (hedef?'<a class="git" href="#'+e.ac+'">'+esc(hedef.ad)+' sayfasına git →</a>':'')+'</div>';
  const li=el('li','og '+e.rol,ic);
  li.id='o'+gi+'-'+e.no;li._ic=ic;
  if(e.k&&kutu){
    const k=el('div','nk'+(b.temiz?' cz':''),b.temiz?'<b>'+e.no+'</b>':'');
    k.style.cssText='left:'+((e.k[0]-kutu[0])/kutu[2]*100)+'%;top:'+((e.k[1]-kutu[1])/kutu[3]*100)+'%;width:'+(e.k[2]/kutu[2]*100)+'%;height:'+(e.k[3]/kutu[3]*100)+'%';
    res.appendChild(k);li._k=k;
    li.onmouseenter=()=>{k.classList.add('on');if(kaydir)kaydir(k)};
    li.onmouseleave=()=>k.classList.remove('on');
    k.onmouseenter=()=>{li.classList.add('on');ipAc(k,li);const L=li.parentElement,y=li.offsetTop;if(acik()&&L.scrollHeight>L.clientHeight+4&&(y<L.scrollTop||y+li.offsetHeight>L.scrollTop+L.clientHeight))L.scrollTop=Math.max(0,y-L.clientHeight/3)};
    k.onmouseleave=()=>{li.classList.remove('on');ipKapa()};
    k.onclick=()=>{if(acik())vur(li);else if(hedef)location.hash=e.ac};
  }
  lis.appendChild(li);
}
// açıklama kartı: açıklamalar kapalıyken çerçevenin altında (sığmazsa üstünde) durur; fare karta geçince açık kalır
const acik=()=>document.body.classList.contains('acik');
const ip=el('div','');ip.id='ip';ip.hidden=true;document.body.appendChild(ip);
let ipS=0;
function ipAc(k,li){
  if(acik())return;
  clearTimeout(ipS);
  ip.className=li.className.replace(/(on|vur)/g,'');ip.innerHTML=li._ic;ip.hidden=false;
  const r=k.getBoundingClientRect(),w=ip.offsetWidth,h=ip.offsetHeight;
  let x=Math.min(Math.max(8,r.left),innerWidth-w-8),y=r.bottom+8;
  if(y+h>innerHeight-8&&r.top-h-8>52)y=r.top-h-8;
  ip.style.left=x+'px';ip.style.top=y+'px';
}
function ipKapa(){clearTimeout(ipS);ipS=setTimeout(()=>{ip.hidden=true},180)}
ip.onmouseenter=()=>clearTimeout(ipS);ip.onmouseleave=ipKapa;
window.addEventListener('scroll',()=>{ip.hidden=true},{passive:true});

// bölge bölge: ekranın küçük genel görünümü, altında her bölgenin büyütülmüş kesiti ve o bölgenin öğeleri
function bolgeCiz(p,b,gi){
  const s=el('section','gr');s.id='g'+gi;
  const src='source/'+DZ.sayfa[p.k].g+'/'+b.dosya,W=b.boyut[0],H=b.boyut[1];
  s.appendChild(el('div','grb','<h3>'+esc(b.ad)+sartCip(b.sart)+'</h3>'));
  const gb=el('div','gbk'),gres=el('div','res'),gim=el('img');
  gim.src=src;gim.alt=b.ad;gim.width=W;gim.height=H;gim.loading='lazy';gres.appendChild(gim);gb.appendChild(gres);
  if(b.bolgeler.length>1)s.appendChild(gb);
  b.bolgeler.forEach((r,ri)=>{
    const og=b.ogeler.filter(e=>e.bolge===ri&&uyar(e.sart||b.sart,e.rol));
    const c=el('a','bkc','<span>'+esc(r.ad)+'</span>');c.href='#'+p.k;
    c.style.cssText='left:'+(r.k[0]/W*100)+'%;top:'+(r.k[1]/H*100)+'%;width:'+(r.k[2]/W*100)+'%;height:'+(r.k[3]/H*100)+'%';
    const bs=el('div','bl');bs.id='g'+gi+'b'+ri;
    c.onclick=ev=>{ev.preventDefault();bs.scrollIntoView({block:'start'})};gres.appendChild(c);
    if(b.bolgeler.length>1)bs.appendChild(el('h4','',esc(r.ad)+'<span class="cip tur">'+og.length+' öğe</span>'));
    const bi=el('div','bi'),kes=el('div','kes'),im=el('img'),lis=el('ol','lis');
    kes.style.aspectRatio=r.k[2]+' / '+r.k[3];
    kes.style.setProperty('--dw',Math.round(r.k[2]*1.35)+'px');
    im.src=src;im.alt=r.ad;im.loading='lazy';
    im.style.cssText='width:'+(W/r.k[2]*100)+'%;left:'+(-r.k[0]/r.k[2]*100)+'%;top:'+(-r.k[1]/r.k[3]*100)+'%';
    kes.appendChild(im);bi.appendChild(kes);bi.appendChild(lis);bs.appendChild(bi);
    og.forEach(e=>satir(e,gi,b,lis,kes,r.k,null));
    if(!og.length)lis.appendChild(el('li','bos','Seçili süzgeçte bu bölgede öğe yok.'));
    s.appendChild(bs);
  });
  return s;
}

function gorselCiz(p,b,gi){
  if(b.bolgeler&&b.bolgeler.length&&b.boyut)return bolgeCiz(p,b,gi);
  const s=el('section','gr');s.id='g'+gi;
  const og=b.ogeler.filter(e=>uyar(e.sart||b.sart,e.rol));
  s.appendChild(el('div','grb','<span class="sira">'+(gi+1)+'</span><h3>'+esc(b.ad)+(og.length?'<span class="cip tur">'+og.length+' öğe</span>':'')+sartCip(b.sart)+'</h3><button type="button">Görseli büyüt</button>'));
  const yy=el('div','yy'),sol=el('div','sol'),res=el('div','res'),lis=el('ol','lis');
  const img=el('img');img.src='source/'+DZ.sayfa[p.k].g+'/'+b.dosya;img.alt=b.ad;img.loading='lazy';
  if(b.boyut){img.width=b.boyut[0];img.height=b.boyut[1];sol.style.setProperty('--dw',Math.round(b.boyut[0]*1.2)+'px')}
  res.appendChild(img);sol.appendChild(res);yy.appendChild(sol);yy.appendChild(lis);s.appendChild(yy);
  const dug=s.querySelector('button');
  dug.onclick=()=>{dug.textContent=s.classList.toggle('gen')?'Görseli küçült':'Görseli büyüt'};
  let grp=null;
  const kaydir=k=>{const y=k.offsetTop,a=sol.scrollTop,bh=sol.clientHeight;if(sol.scrollHeight>bh&&(y<a||y+k.offsetHeight>a+bh))sol.scrollTop=Math.max(0,y-bh/3)};
  og.forEach(e=>{
    if((e.grup||'')!==(grp||'')){grp=e.grup||'';if(grp)lis.appendChild(el('li','grp',esc(grp)))}
    satir(e,gi,b,lis,res,b.boyut?[0,0,b.boyut[0],b.boyut[1]]:null,kaydir);
  });
  if(!og.length)lis.appendChild(el('li','bos','Seçili süzgeçte bu görselde öğe yok.'));
  if(!b.boyut||og.some(e=>!e.k))s.classList.add('lk');
  return s;
}
function vur(li){const k=li._k;(acik()||!k?li:k).scrollIntoView({block:'center'});li.classList.remove('vur');void li.offsetWidth;li.classList.add('vur');if(k){k.classList.add('on');setTimeout(()=>k.classList.remove('on'),2600);if(!acik())setTimeout(()=>ipAc(k,li),350)}}

function ciz(pk,hedef){
  const d=DZ.sayfa[pk];
  if(!d){ic.innerHTML='<p class="bos">Bu adreste sayfa yok.</p>';yanCiz('');return}
  ic.innerHTML='<p class="bos">Veri yükleniyor.</p>';
  yukle([d.g],()=>{
    const p=sayfa(pk),g=KV.veri[d.g];
    ic.innerHTML='';yanCiz(pk);document.title=p.ad+' · Ekran kılavuzu';
    if(pk!==g.k)ic.appendChild(el('div','iz','<a href="#'+g.k+'">'+esc(g.ad)+'</a> › '+esc(p.ad)));
    ic.appendChild(el('h1','',esc(p.ad)+'<span class="cip tur">'+(p.tur==='ekran'?'Ekran':'Pencere')+'</span>'+sartCip(p.sart)));
    const a=(acanlar()[pk]||[]);
    if(a.length)ic.appendChild(el('div','acan','Açıldığı yer:'+a.map(x=>'<a href="#'+x.pk+':'+x.gi+'-'+x.no+'">'+esc(x.ad)+' · '+x.no+' '+esc(x.oge)+'</a>').join('')));
    const suz=F.rol||F.servis||F.yas,gs=gorseller(p);
    if(suz&&gs.some(b=>b.ogeler.length)&&!gs.some(b=>uyar(b.sart)&&kalan(b))){
      const k=el('div','bosk','<span>'+(F.rol&&!F.servis&&!F.yas?'Bu '+(p.tur==='ekran'?'ekranda':'pencerede')+' '+ROL[F.rol]+' rolüne ait öğe yok.':'Seçili süzgeçte bu '+(p.tur==='ekran'?'ekranda':'pencerede')+' öğe yok.')+'</span><button type="button">Süzgeçleri kaldır</button>');
      k.querySelector('button').onclick=()=>$('#temizle').click();
      ic.appendChild(k);window.scrollTo(0,0);return;
    }
    let gi=0;
    p.bloklar.forEach(b=>{
      if(b.t==='bas'){if(uyar(b.sart))ic.appendChild(el('h2','',esc(b.ad)))}
      else if(b.t==='p')ic.appendChild(el('p','',b.h));
      else if(b.t==='tablo')ic.appendChild(el('table','','<tr>'+b.bas.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr>'+b.sat.map(r=>'<tr>'+r.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')));
      else if(b.t==='gorsel'){if(uyar(b.sart)&&(!suz||!b.ogeler.length||kalan(b)))ic.appendChild(gorselCiz(p,b,gi));gi++}
    });
    if(!gorseller(p).length&&p.tur==='pencere')ic.appendChild(el('p','bos','Bu pencerenin görseli yok.'));
    window.scrollTo(0,0);
    if(hedef){const li=document.getElementById('o'+hedef);if(li)setTimeout(()=>vur(li),80)}
  });
}

function araCiz(q){
  yukle(DZ.kilavuz.map(g=>g.k),()=>{
    const n=low(q),son=[];
    Object.keys(KV.veri).forEach(g=>KV.veri[g].sayfalar.forEach(p=>{
      if(low(p.ad).includes(n))son.push({h:'#'+p.k,ad:p.ad,alt:p.tur==='ekran'?'Ekran':'Pencere'});
      gorseller(p).forEach((b,gi)=>b.ogeler.forEach(e=>{
        if(low(e.ad).includes(n)||low(txt(e.metin)).includes(n))son.push({h:'#'+p.k+':'+gi+'-'+e.no,ad:e.ad,alt:p.ad+' · '+e.no+' · '+txt(e.metin)});
      }));
    }));
    yanCiz('');
    ic.innerHTML='<h1>Arama: '+esc(q)+'<span class="cip tur">'+son.length+' sonuç</span></h1>';
    if(!son.length)ic.appendChild(el('p','bos','Aramaya uyan düğme ya da pencere yok.'));
    son.slice(0,80).forEach(s=>{const a=el('a','son',esc(s.ad)+'<small>'+esc(s.alt)+'</small>');a.href=s.h;a.onclick=()=>{$('#ara').value=''};ic.appendChild(a)});
  });
}

function yol(){
  const h=decodeURIComponent(location.hash.slice(1)),i=h.indexOf(':');
  const pk=i<0?h:h.slice(0,i);
  ciz(pk||DZ.kilavuz[0].k,i<0?'':h.slice(i+1));
}
function suzgec(){
  F.rol=$('#f-rol').value;F.servis=$('#f-servis').value;F.yas=$('#f-yas').value;
  ['rol','servis','yas'].forEach(k=>$('#f-'+k).classList.toggle('sec',!!F[k]));
  $('#temizle').hidden=!(F.rol||F.servis||F.yas);ustOlc();
  const q=$('#ara').value.trim();
  if(q.length>1)araCiz(q);else yol();
}

$('#marka').innerHTML='<b>'+esc(DZ.baslik)+'</b> · Ekran kılavuzu';
(DZ.servis||[]).forEach(s=>{const o=el('option','',esc(s));o.value=s;$('#f-servis').appendChild(o)});
['rol','servis','yas'].forEach(k=>{$('#f-'+k).onchange=suzgec});
let kayit='';try{kayit=localStorage.getItem('kv-acik')||''}catch(e){}
$('#acik').checked=kayit==='1';document.body.classList.toggle('acik',kayit==='1');
$('#acik').onchange=()=>{const a=$('#acik').checked;document.body.classList.toggle('acik',a);ip.hidden=true;try{localStorage.setItem('kv-acik',a?'1':'0')}catch(e){}};
let yk='';try{yk=localStorage.getItem('kv-yan')||''}catch(e){}
document.body.classList.toggle('yank',yk==='0');
$('#yanac').onclick=()=>{const k=document.body.classList.toggle('yank');try{localStorage.setItem('kv-yan',k?'0':'1')}catch(e){}};
$('#temizle').onclick=()=>{['rol','servis','yas'].forEach(k=>{$('#f-'+k).value=''});suzgec()};
const ustOlc=()=>document.documentElement.style.setProperty('--uh',$('.ust').offsetHeight+'px');ustOlc();window.addEventListener('resize',ustOlc);if(window.ResizeObserver)new ResizeObserver(ustOlc).observe($('.ust'));
let bek=0;
$('#ara').oninput=()=>{clearTimeout(bek);bek=setTimeout(()=>{const q=$('#ara').value.trim();if(q.length>1)araCiz(q);else yol()},180)};
window.addEventListener('hashchange',()=>{$('#ara').value='';yol()});
if(!DZ.kilavuz.length)ic.innerHTML='<p class="bos">Kılavuz verisi yok.</p>';else yol();
})();
