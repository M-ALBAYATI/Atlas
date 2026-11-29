// theme: Koyu (default) or Açık (acik.css), kept in this browser. Runs in the page head, after the styles and before the first paint.
// Category colours (stage, priority, type, kind …) come from the code and the rules as light tones made for the dark ground. On the
// light ground a rule that writes text in such a colour gets the dark tone of the same hue (--a-tl). The layer is built once from the
// page's own rules, so a new rule needs no twin; :where() keeps its weight equal to the rule it follows.
const TEMA_K='atlas-tema';
const TEMA_NOTR=/^--(ink|mute|app|appd|bg|panel|line|pj|pjd|th|link|band|bandm|band2|tb|a-|mc-|ec-|gn-)/;   // theme's own variables: already set per theme
const TEMA_ATLA=/data-theme|xlight|\.acik|\.ptop|\.ptools|\.pbrand|\.ptabs\.l1|\.ptxt|\.jg-|\.jc-term|\.xmenu|\.xbar|#add-pop|#jx-lb|#tver/;   // the band and the boxes that stay dark
function temaOku(){try{return localStorage.getItem(TEMA_K)==='acik'?'acik':'koyu'}catch(e){return 'koyu'}}
function temaAcikRenk(c){const m=c.match(/^rgba?\((\d+),\s*(\d+),\s*(\d+)/);if(!m)return false;const a=m.slice(1,4).map(Number);
  const [r,g,b]=a.map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});
  return .2126*r+.7152*g+.0722*b>.18&&Math.max(...a)-Math.min(...a)>40}     // too light for 4.5:1 on white, and a colour (white and greys are left to acik.css)
// no neon in the light theme: a shadow part with no offset and a blur is a glow and goes; rings (no blur), offset and inset shadows stay.
// Returns null when the rule has no glow to drop.
function temaParlamasiz(v){if(!v||v==='none')return null;const p=[];let d=0,s='';for(const ch of v){if(ch==='(')d++;else if(ch===')')d--;if(ch===','&&!d){p.push(s.trim());s=''}else s+=ch}p.push(s.trim());
  const kalan=p.filter(x=>{if(/^inset\b|\binset$/.test(x))return true;const n=x.replace(/(color-mix|rgba?|hsla?|oklch|color|var)\([^()]*(\([^()]*\)[^()]*)*\)/g,'').match(/-?[\d.]+(px)?/g)||[];
    return !(n.length>=3&&parseFloat(n[0])===0&&parseFloat(n[1])===0&&parseFloat(n[2])>0)});
  return kalan.length===p.length?null:(kalan.join(',')||'none')}
function temaSecici(sel){const p=[];let d=0,s='';for(const ch of sel){if(ch==='('||ch==='[')d++;else if(ch===')'||ch===']')d--;if(ch===','&&!d){p.push(s);s=''}else s+=ch}p.push(s);
  return p.map(x=>':where(html.acik) '+x.trim()).join(',')}
function temaKatman(){const eski=document.getElementById('tema-k'),out=[];
  const walk=rs=>{for(const r of rs){if(!r.selectorText){if(r.cssRules&&!r.media)walk(r.cssRules);continue}
    const sel=r.selectorText;if(TEMA_ATLA.test(sel)&&!/\.ptop|\.pbrand|\.ptabs/.test(sel))continue;
    const d=[],imp=p=>r.style.getPropertyPriority(p)?'!important':'';
    const c=r.style.getPropertyValue('color').trim();
    if(c&&!TEMA_ATLA.test(sel)){const v=c.match(/^var\((--[\w-]+)/);if(v?!TEMA_NOTR.test(v[1]):temaAcikRenk(c))d.push('color:oklch(from '+c+' var(--a-tl) c h)'+imp('color'))}
    const sh=temaParlamasiz(r.style.getPropertyValue('box-shadow'));if(sh!==null)d.push('box-shadow:'+sh+imp('box-shadow'));
    if(/drop-shadow/.test(r.style.getPropertyValue('filter')))d.push('filter:none'+imp('filter'));
    const ts=r.style.getPropertyValue('text-shadow');if(ts&&ts!=='none')d.push('text-shadow:none'+imp('text-shadow'));
    if(d.length)out.push(temaSecici(sel)+'{'+d.join(';')+'}')}};
  for(const ss of document.styleSheets){if(ss.ownerNode&&ss.ownerNode.id==='tema-k')continue;try{walk(ss.cssRules)}catch(e){}}
  const css=out.join('\n'),st=eski||document.createElement('style');st.id='tema-k';if(st.textContent!==css)st.textContent=css;
  const yer=document.body||document.head;if(st.parentNode!==yer||st.nextElementSibling)yer.appendChild(st)}     // last, so it follows the rule it darkens (same weight)
function temaDugme(){const b=document.getElementById('ttema');if(!b)return;const ad=document.documentElement.classList.contains('acik')?'Koyu tema':'Açık tema';b.title=ad;b.setAttribute('aria-label',ad)}
function temaUygula(t){const de=document.documentElement;de.dataset.theme=t==='acik'?'light':'dark';de.classList.toggle('acik',t==='acik');if(t==='acik')temaKatman();temaDugme()}
function temaSec(t){try{localStorage.setItem(TEMA_K,t)}catch(e){}temaUygula(t)}
function temaDegis(){temaSec(document.documentElement.classList.contains('acik')?'koyu':'acik')}
// the head sees only the shared styles: the layer is built again when the page is whole and whenever a style block is added later
const temaAcik=()=>document.documentElement.classList.contains('acik');
document.addEventListener('DOMContentLoaded',()=>{if(temaAcik())temaKatman();temaDugme()});
new MutationObserver(ms=>{if(temaAcik()&&ms.some(m=>[...m.addedNodes].some(n=>n.nodeName==='STYLE'?n.id!=='tema-k':n.nodeType===1&&!!n.querySelector('style'))))temaKatman()}).observe(document.documentElement,{childList:true,subtree:true});
{const q=new URLSearchParams(location.search).get('tema');if(q==='acik'||q==='koyu')temaSec(q);else temaUygula(temaOku())}
