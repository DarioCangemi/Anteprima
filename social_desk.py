"""Public-content-only assisted X publishing desk. No credentials or automatic API writes."""
import json
from datetime import timedelta
from html import escape

PAGE = "redazione-social.html"
TEMPLATE = r"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive"><title>Redazione social | Anteprima News</title>
<link rel="icon" href="/foto/anteprima-icon.png"><style>
:root{--ink:#20201e;--muted:#6b675f;--red:#a4212d;--bg:#f7f5ef;--panel:#fffdf8;--line:#d5d0c5;--green:#226044;--font:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--font)}a{color:inherit}button,input,select{font:inherit}button,a,input,select{outline-offset:3px}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--red)}
.wrap{max-width:1060px;margin:auto;padding:0 24px}header{border-top:5px solid var(--red);border-bottom:1px solid var(--line);background:var(--panel)}.top{display:flex;align-items:center;justify-content:space-between;gap:14px;padding-block:20px;flex-wrap:wrap}.brand{font:bold 2.15rem/1 Georgia,serif;text-decoration:none;letter-spacing:-.06em}.brand span{color:var(--red)}.top a:last-child{font-size:.82rem;color:var(--muted)}
main{padding-top:30px!important;padding-bottom:38px!important}h1{font:bold clamp(2rem,4vw,3rem)/1.08 Georgia,serif;letter-spacing:-.035em;margin:0 0 10px}.intro{max-width:780px;color:var(--muted);margin:0 0 19px}.summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-block:1px solid var(--line);margin:22px 0}.summary div{padding:14px 12px;border-right:1px solid var(--line)}.summary div:first-child{padding-left:0}.summary div:last-child{border:0}.summary b{display:block;font:700 2rem/1 Georgia,serif;font-variant-numeric:tabular-nums;margin:4px 0 0}.summary span{font-size:.8rem;color:var(--muted)}.toolbar{display:flex;align-items:end;gap:10px;flex-wrap:wrap;margin:15px 0 10px}.toolbar label{font-size:.75rem;font-weight:650;color:var(--muted);display:grid;gap:4px}.toolbar .search{flex:1;min-width:180px}.toolbar input,.toolbar select{width:100%;border:1px solid var(--line);background:var(--panel);padding:10px;border-radius:4px;color:var(--ink);min-height:44px}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:8px 14px;border:1px solid var(--line);border-radius:4px;background:var(--panel);color:var(--ink);text-decoration:none;font-size:.85rem;font-weight:650;cursor:pointer}.primary{background:#20201e;color:white;border-color:#20201e}.red{background:var(--red);color:white;border-color:var(--red)}.btn:hover{border-color:var(--red)}.btn:disabled{opacity:.5;cursor:default}.status{font-size:.8rem;color:var(--muted);margin:10px 0 16px}.row{display:grid;grid-template-columns:144px minmax(0,1fr);gap:20px;padding:22px 0;border-top:1px solid var(--line)}.visual{aspect-ratio:16/10;width:100%;object-fit:contain;background:#ebe6dc;border:1px solid var(--line);display:block}.placeholder{font:700 1.8rem Georgia,serif;color:var(--muted);display:grid;place-items:center}.meta{display:flex;gap:10px;flex-wrap:wrap;align-items:center;font-size:.72rem;color:var(--muted);margin:0 0 6px}.category{color:var(--red);font-weight:750;text-transform:uppercase;letter-spacing:.065em}.state{color:var(--green);font-weight:700}.row h2{font:bold 1.36rem/1.2 Georgia,serif;margin:0 0 10px;overflow-wrap:anywhere}.row h2 a{text-decoration:none}.row h2 a:hover{text-decoration:underline}.post{margin:0 0 10px;padding:10px 13px;background:var(--panel);border-left:2px solid var(--line);font-size:.85rem;white-space:pre-wrap;overflow-wrap:anywhere}.action{display:flex;gap:8px;flex-wrap:wrap}.empty{padding:36px 0;border-top:1px solid var(--line);color:var(--muted)}.footnote{color:var(--muted);font-size:.8rem;border-top:1px solid var(--line);margin:25px 0 0;padding-top:14px}.done .post{opacity:.68}
@media(max-width:600px){.wrap{padding-inline:16px}.summary span{font-size:.7rem}.row{grid-template-columns:90px minmax(0,1fr);gap:12px;padding:18px 0}.row h2{font-size:1.15rem}.toolbar label{flex:1}.toolbar .search{flex-basis:100%}.action .btn{flex:1;min-width:100px;font-size:.77rem;padding:8px}.top .brand{font-size:1.75rem}}
@media(max-width:380px){.row{grid-template-columns:1fr}.visual{max-width:130px}}
</style></head><body>
<header><div class="wrap top"><a class="brand" href="/">Anteprima<span>.</span></a><a href="https://x.com/Anteprimanews_" target="_blank" rel="noopener noreferrer">@Anteprimanews_ su X ↗</a></div></header>
<main class="wrap"><h1>Redazione social</h1><p class="intro">Le notizie pubblicate negli ultimi sette giorni, pronte per X. Apri il post precompilato, pubblicalo dall'account ufficiale e conferma qui quando è online. Nessuna pubblicazione automatica a pagamento.</p>
<div class="summary"><div><span>Notizie in coda</span><b id="total">—</b></div><div><span>Da pubblicare</span><b id="pending">—</b></div><div><span>Confermate</span><b id="done">—</b></div></div>
<div class="toolbar"><label class="search">Cerca notizia<input id="search" type="search" placeholder="Titolo o sezione"></label><label>Periodo<select id="period"><option value="48">Ultime 48 ore</option><option value="24">Ultime 24 ore</option><option value="168">Ultimi 7 giorni</option></select></label><label>Stato<select id="filter"><option value="pending">Da pubblicare</option><option value="done">Confermate</option><option value="all">Tutte</option></select></label><button class="btn red" id="next" type="button">Apri prossimo su X</button><button class="btn" id="refresh" type="button">Aggiorna</button></div>
<p class="status" id="status" aria-live="polite"></p><div id="rows"></div>
<p class="footnote">La pagina mostra soltanto articoli già pubblici. Non è un'area amministrativa protetta. Le conferme sono salvate solo nel browser corrente; non sono sincronizzate con X o con altri dispositivi. La scheda su X è determinata dalla piattaforma e dai metadati dell'articolo: l'immagine qui mostrata non viene caricata come allegato.</p>
<noscript>Per usare la coda editoriale, attiva JavaScript.</noscript>
</main><script type="application/json" id="queue-data">__DATA__</script>
<script>
(()=>{"use strict";
const $=id=>document.getElementById(id), KEY="anteprima-x-confirmed-v1";
let persistent=true, completed={};try{const saved=JSON.parse(localStorage.getItem(KEY)||"{}");if(saved&&typeof saved==="object"&&!Array.isArray(saved))completed=saved;localStorage.setItem(KEY,JSON.stringify(completed));}catch(e){persistent=false;}
let data=JSON.parse($("queue-data").textContent),message="",busy=false;
const ago=()=>Date.now(),datefmt=iso=>new Intl.DateTimeFormat("it-IT",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Rome"}).format(new Date(iso));
const el=(tag,cls,text)=>{const a=document.createElement(tag);if(cls)a.className=cls;if(text!==undefined)a.textContent=text;return a;};
const btn=(label,cls)=>{let b=el("button","btn "+(cls||""),label);b.type="button";return b;};
const safeLink=(label,url,cls)=>{const a=el("a",cls,label);a.href=url;a.target="_blank";a.rel="noopener noreferrer";return a;};
const intent=r=>"https://twitter.com/intent/tweet?"+new URLSearchParams({text:r.copy,url:r.url}).toString();
const post=r=>r.copy+"\n\n"+r.url;
const isDone=r=>Object.prototype.hasOwnProperty.call(completed,r.url);
function save(){try{localStorage.setItem(KEY,JSON.stringify(completed));}catch(e){persistent=false;}}
function current(){let n=Number($("period").value)*3600000, now=ago(),q=$("search").value.trim().toLocaleLowerCase("it");return data.items.filter(r=>{let age=now-Date.parse(r.published);return age>=0&&age<=n&&(!q||(r.title+" "+r.section).toLocaleLowerCase("it").includes(q));});}
function status(){const suffix=persistent?"":" · Salvataggio locale non disponibile: le conferme si perderanno al ricaricamento.";let s="Ultimo aggiornamento del sito: "+datefmt(data.generated)+" · Aggiornamento automatico ogni 2 minuti.";if(message)s+=" "+message;$("status").textContent=s+suffix;}
function render(){const all=current(), pending=all.filter(r=>!isDone(r)), done=all.filter(isDone), mode=$("filter").value; $("total").textContent=all.length;$("pending").textContent=pending.length;$("done").textContent=done.length;$("next").disabled=pending.length===0;const display=mode==="done"?done:mode==="all"?all:pending;let root=$("rows");root.replaceChildren();if(!display.length){root.append(el("p","empty",mode==="done"?"Nessuna notizia confermata in questo periodo.":"Non ci sono notizie da mostrare con questi filtri."));status();return;}
for(const r of display){const d=isDone(r),section=el("article","row"+(d?" done":""));let visual;if(r.image){visual=el("img","visual");visual.src=r.image;visual.alt="Immagine dell’articolo";visual.loading="lazy";visual.addEventListener("error",()=>{const p=el("div","visual placeholder","A.");visual.replaceWith(p);});}else visual=el("div","visual placeholder","A.");section.append(visual);
let info=el("div"),meta=el("div","meta");meta.append(el("span","category",r.section),el("time","",datefmt(r.published)));if(d)meta.append(el("span","state","Confermata"));info.append(meta);const h=el("h2");h.append(safeLink(r.title,r.url));info.append(h,el("p","post",post(r)));const actions=el("div","action"),open=safeLink("Apri su X",intent(r),"btn primary");actions.append(open);
const copy=btn("Copia testo");copy.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(post(r));copy.textContent="Copiato";}catch(e){message="Copia automatica non disponibile; seleziona il testo del post.";status();}});actions.append(copy);
const confirm=btn(d?"Annulla conferma":"Segna pubblicata");confirm.addEventListener("click",()=>{if(d){delete completed[r.url];message="Conferma rimossa.";}else{completed[r.url]=new Date().toISOString();message="Segnata come pubblicata in questo browser.";}save();render();});actions.append(confirm);info.append(actions);section.append(info);root.append(section);}
status();}
async function refresh(){if(busy)return;busy=true;$("refresh").disabled=true;try{const response=await fetch(location.pathname,{cache:"no-store",credentials:"same-origin"});if(!response.ok)throw Error();const doc=new DOMParser().parseFromString(await response.text(),"text/html"),node=doc.getElementById("queue-data");if(!node)throw Error();const next=JSON.parse(node.textContent);if(!Array.isArray(next.items)||!next.generated)throw Error();data=next;message="Coda aggiornata.";render();}catch(e){message="Aggiornamento non riuscito: la coda precedente resta disponibile.";status();}finally{busy=false;$("refresh").disabled=false;}}
$("next").addEventListener("click",()=>{const r=current().find(a=>!isDone(a));if(r)window.open(intent(r),"_blank","noopener,noreferrer");});
$("refresh").addEventListener("click",refresh);for(const id of ["search","period","filter"])$(id).addEventListener(id==="search"?"input":"change",render);
window.addEventListener("storage",e=>{if(e.key===KEY){try{completed=JSON.parse(e.newValue||"{}");render();}catch(err){}}});
render();setInterval(refresh,120000);
})();
</script></body></html>"""


def render(rows, now, categories, local_url, image, site):
    """rows is the website's confirmed, dated publication list. No unpublished fields."""
    seen=set()
    items=[]
    for published,a in rows:
        if published<now-timedelta(days=7) or published>now or a.get("sponsor"):
            continue
        url=site+local_url(a)
        if url in seen:
            continue
        seen.add(url)
        title=" ".join(a["title"].split())
        copy=title if len(title)<=180 else title[:179].rstrip()+"…"
        summary=" ".join(str(a.get("summary") or "").split())
        if len(summary)>300 or summary.casefold()==title.casefold():
            summary=""
        items.append({"title":title,"copy":copy,"summary":summary,"url":url,"published":published.isoformat(),
                      "section":categories.get(a["section"],a["section"]),"image":image(a) or ""})
    payload=json.dumps({"generated":now.isoformat(),"items":items},ensure_ascii=False,separators=(",",":"))
    payload=payload.replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e")
    return TEMPLATE.replace("__DATA__",payload)
