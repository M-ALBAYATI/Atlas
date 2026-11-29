// ---------- Pano: the scope's open items as a board, one column per stage. A card says which project, which item, who it is assigned to,
// its priority and for how many days it has been in that stage (jira_times.js: s = since when in the current status). The card is short:
// project and key (in the project's colour) on top, the title (two lines at most, the rest cut with "…"; the full title shows on hover:
// user's decision, 12.11.2026), the person, and on the last line the days (left) and the priority (right). In a column the
// longest wait comes first. The person filter keeps the items assigned to that person, the project filter one project's items. Done items have the last
// column, Approved and Declined items are left out (user's decision, 17.11.2026), Planning items too (not started: 12.11.2026), and Fail Test items (no Fail Test column: user's decision, 19.11.2026). The columns share the width of the screen.
const jpF={who:'',me:'',app:'',more:{}},JPN=15;
// Code Review and Unit Test share one column (user's decision, 19.11.2026); its days count from the day the item entered Code Review (jira_times.js cr)
const JP_JOIN=['Code Review','Unit Test'],jpCol=s=>JP_JOIN.includes(s)?JP_JOIN[0]:s;
// the card's header stays on one line (user's decision, 19.11.2026): on a narrow card the Jira link (↗) is left out and CM Admin is written short,
// on the narrowest the header is 11 px and E-Nabız is written short too (style.css @container jpk). [short name, from which width step]
const JP_SH={ad:['Admin',1],en:['Nabız',2]};     // more: the columns whose "+N madde" part is open; JPN: cards a column shows before it
// the Kişi list (user's decision, 17.11.2026): with a Jira login it starts with Bana atanan / Yer aldığım / Tümü (as Maddeler and Testler:
// jira_ekle.js jrKim; jpF.me), then each person (jpF.who). Without a login: Tümü and the people. Pano opens on Yer aldığım whatever the other
// tabs' default is (user's decision, 24.11.2026: jpMe)
const jpMe=()=>jpF.me||'gec';
function jrPano(){const sec=$('#v-jpano'),J=typeof JIRA!=='undefined'?JIRA:{items:[]},{scopes,scope}=jrScope(J),T=typeof JIRA_T!=='undefined'?JIRA_T:{},now=dayNow();
  const app=x=>[].concat(x.app)[0],kn=x=>+String(x.key).replace(/\D/g,''),pc=a=>(JRP[a]||['','var(--app)'])[1],
    days=x=>{const t=T[x.key]||{},d=(JP_JOIN.includes(x.status)&&t.cr)||t.s||t.c;return d?Math.max(0,Math.round((new Date(now)-new Date(d))/864e5)):null};
  const all=J.items.filter(x=>x.publish===scope&&!/^(Approved|Declined|To Do|Planning|Fail Test)$/i.test(x.status)),inP=all.filter(x=>!jpF.app||app(x)===jpF.app),wn={};
  for(const x of inP)if(x.assignee)wn[x.assignee]=(wn[x.assignee]||0)+1;
  // the person list: analysts, then developers, then testers, by name inside a role, each with how many items are assigned to them. A person's
  // role is the one they hold on most of the scope's items (the test team is always tester); a person with no role there comes last
  const rc={},RL=['Analist','Developer','Tester',''],RC=['var(--n2)','var(--n1)','var(--n3)',''];     // the roles' colours, as in Ekip: the list's rows and the person badge on a card
  for(const x of J.items)if(x.publish===scope){const ad=(n,r)=>{n=String(n||'').trim();if(n)(rc[n]=rc[n]||[0,0,0])[r]++},t=String(x.test||'');
    [].concat(x.analyst||[]).forEach(n=>ad(n,0));[].concat(x.dev||[]).forEach(n=>ad(n,1));if(t&&!/^Henüz/.test(t))ad(t.replace(/\s*\(.*$/,''),2)}
  const role=n=>typeof JT_TEST!=='undefined'&&JT_TEST.includes(n)?2:rc[n]?rc[n].indexOf(Math.max(...rc[n])):3,who=Object.keys(wn).sort((a,b)=>role(a)-role(b)||a.localeCompare(b,'tr'));
  if(jpF.who&&!who.includes(jpF.who))jpF.who='';
  const kim=typeof jrKimOk==='function',mine=x=>jpF.who?x.assignee===jpF.who:!kim||jrKimOk(x,jpMe()),km=m=>kim?op(inP.filter(x=>jrKimOk(x,m))):0;
  const its=inP.filter(mine),op=L=>L.filter(x=>!/^Done$/i.test(x.status)).length,cnt=a=>all.filter(x=>app(x)===a).length;
  // a column per stage that has an item in the scope (the columns stay when a person is picked); a status the stage list does not know comes last
  const ST=[...JRST.map(s=>s[0]),...new Set(all.map(x=>x.status))].map(jpCol).filter((s,i,L)=>L.indexOf(s)===i&&all.some(x=>jpCol(x.status)===s));
  // every badge says what it is on hover (short hints: the page is used with a mouse)
  const card=([x,d])=>{const a=app(x),t=T[x.key]||{},[,pl,pcl]=(typeof JYP!=='undefined'&&JYP[t.p])||[2,'Orta','#fbbf24'],jn=JP_JOIN.includes(x.status),sn=String((jn&&t.cr)||t.s||t.c||'').split('-').reverse().join('.'),sw=jn?`${JP_JOIN.join(' ve ')} aşamalarında`:`${esc(x.status)} aşamasında`;
    return `<div class="jp-k" style="--pc:${pc(a)}"><div class="jp-h"><span class="jp-hp"><b title="Maddenin projesi: ${esc((JRP[a]||[a])[0])}">${JP_SH[a]?`<span class="jp-pl t${JP_SH[a][1]}">${esc(JRP[a][0])}</span><span class="jp-ps t${JP_SH[a][1]}">${esc(JP_SH[a][0])}</span>`:esc((JRP[a]||[a])[0])}</b>${jrKey(x.key,` class="jp-hk" title="Maddeler sekmesinde açılır"`)}</span></div>
      <p title="${esc(x.title)}">${esc(x.title)}</p><div class="jp-f">${x.assignee?`<span class="jr-as" style="--kc:${RC[role(x.assignee)]||'var(--mute)'}" title="Maddenin atandığı kişi${RL[role(x.assignee)]?' ('+RL[role(x.assignee)]+')':''}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/></svg>${esc(x.assignee)}</span>`:'<span>Atanmamış</span>'}</div>
      <div class="jp-f">${d==null?'':`<span class="jp-d${d>30?' w3':d>14?' w2':''}" title="${d?`${sw} ${d} gündür bekliyor (${sn} tarihinden beri)${jn?`; şu an ${esc(x.status)}`:''}${d>30?'; 30 günden uzun':d>14?'; 14 günden uzun':''}`:`${esc(x.status)} aşamasına bugün geçti`}">${d?d+' gün':'bugün'}</span>`}<span class="jy-pr" style="--pc:${pcl}" title="Maddenin önceliği${t.p?` (Jira'da ${esc(t.p)})`:''}">${pl}</span></div>${typeof jpMv==='function'?jpMv(x):''}</div>`};
  const col=s=>{const L=its.filter(x=>jpCol(x.status)===s).map(x=>[x,days(x)]).sort((a,b)=>(b[1]??-1)-(a[1]??-1)||kn(b[0])-kn(a[0]));
    return `<div class="jp-c" style="--neon:${jrKc(s)}"><h3><b>${s===JP_JOIN[0]?JP_JOIN.map(esc).join(' <i class="jp-amp">&amp;</i> '):esc(s)}</b> <span>${L.length}</span></h3>${L.slice(0,JPN).map(card).join('')||'<p class="jp-n">Madde yok.</p>'}${L.length>JPN?`<details data-jpm="${esc(s)}"${jpF.more[s]?' open':''}><summary>+${L.length-JPN} madde</summary>${L.slice(JPN).map(card).join('')}</details>`:''}</div>`};
  sec.innerHTML=`<div class="bar"><select id="jpscope" aria-label="Kapsam">${scopes.slice().reverse().map(x=>fo(x,x,scope)).join('')}</select>
    <select id="jpwho" aria-label="Kişi">${(()=>{const L=kim&&jeLogin(),cur=jpF.who||(L?'@'+jrKim(jpMe()):'');
      return L?JR_KIM.map(([v,l])=>fo('@'+v,`${v==='tum'?'Kişi: Tümü':l} · ${km(v)}`,cur)).join(''):fo('','Kişi: Tümü',cur)})()}${who.map(w=>`<option value="${esc(w)}"${RC[role(w)]?` data-c="${RC[role(w)]}"`:''}${w===jpF.who?' selected':''}>${esc(`${w}${RL[role(w)]?' · '+RL[role(w)]:''} · ${wn[w]}`)}</option>`).join('')}</select>
    <select id="jpapp" aria-label="Proje">${fo('','Proje: Tümü',jpF.app)}${Object.entries(JRP).filter(([k])=>cnt(k)).map(([k,[n]])=>fo(k,`${n} (${cnt(k)})`,jpF.app)).join('')}</select>${jpF.who||jpF.me||jpF.app?clrBtn('jpclr'):''}
    <span class="jr-tot"><b>${op(its)}</b>${op(its)!==op(all)?` / ${op(all)}`:''} açık madde</span>${jrInfo('pano')}</div>
    ${all.length?`<div class="jp-b" style="--n:${ST.length}">${ST.map(col).join('')}</div>`:'<p class="note">Açık madde verisi yok.</p>'}`;
  $('#jpscope').onchange=e=>{jtF.scope=e.target.value;jpF.more={};render()};$('#jpwho').onchange=e=>{const v=e.target.value;if(v[0]==='@'){jpF.who='';jpF.me=v.slice(1);if(typeof jeSet==='function')jeSet(JE_KIM,jpF.me)}else jpF.who=v;render()};
  $('#jpapp').onchange=e=>{jpF.app=e.target.value;render()};if($('#jpclr'))$('#jpclr').onclick=()=>{jpF.who='';jpF.me='';jpF.app='';render()};
  sec.querySelectorAll('[data-jpm]').forEach(d=>d.ontoggle=()=>{jpF.more[d.dataset.jpm]=d.open});
  sec.querySelectorAll('.jp-k [data-jk]').forEach(a=>a.onclick=e=>{e.preventDefault();jrF.q=a.dataset.jk;jrF.ks=null;go('jira')})}
JR_INFO.pano=()=>jrCard('Pano',[
  ['Ne gösteriliyor','<div>Seçili kapsamın açık maddeleri, bulundukları aşamanın sütununda. Code Review ve Unit Test tek sütundadır. Done maddeler son sütundadır; Planning, Fail Test, Approved ve Declined maddeler yer almaz.</div>'],
  ['Kart',jrIr('Gün','maddenin o aşamaya geçtiği günden bugüne; Code Review & Unit Test sütununda Code Review aşamasına geçtiği günden')+jrIr('Renk','15 günden itibaren sarı, 31 günden itibaren kırmızı')+jrIr('Kişi','maddenin atandığı kişi')+jrIr('Öncelik','Jira\'daki öncelik')],
  ['Sıra','<div>Her sütunda en uzun süredir bekleyen madde üstte. Sütun ilk '+JPN+' maddeyi gösterir, kalanı altındaki satırla açılır.</div>']]);
GRP.jpano='jr';VIEWS.jpano=jrPano;SHORT['#pano']='jpano';
HOOK.state.jpano=()=>({sc:jtF.scope,w:jpF.who,km:jpF.me,ap:jpF.app});HOOK.load.jpano=g=>{jtF.scope=g('sc');jpF.who=g('w')||'';jpF.me=g('km')||'';jpF.app=JRP[g('ap')]?g('ap'):''};
