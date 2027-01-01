"""Public editorial aggregates; private analytics remain in the local browser."""
import json
from datetime import timedelta
from collections import Counter

PAGE = "dashboard.html"
STYLE = """*{box-sizing:border-box}body{margin:0;background:#f7f5ef;color:#242321;font:15px/1.5 system-ui,sans-serif}main{max-width:1120px;margin:auto;padding:24px}header{border-bottom:3px solid #252321;padding:16px 0;margin-bottom:26px}header a{color:inherit;text-decoration:none;font:900 28px Georgia,serif}header small{display:block;color:#9e2929;font-weight:700;letter-spacing:.08em;text-transform:uppercase}h1,h2{font-family:Georgia,serif}h1{font-size:clamp(28px,5vw,43px);margin:0 0 8px}h2{font-size:23px;margin:0 0 16px}.muted{color:#625e56;font-size:13px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}.card{background:#fff;border:1px solid #ded9ce;padding:18px;margin:16px 0}.grid .card{margin:0}.big{font:700 35px Georgia,serif;display:block}.row{display:flex;flex-wrap:wrap;gap:12px;align-items:end}label{display:block;font-weight:650}input,select,textarea{width:100%;border:1px solid #bdb8ae;border-radius:4px;padding:10px;font:inherit;background:white;color:#242321}textarea{min-height:110px;resize:vertical}button,.button{background:#a52229;color:white;border:0;border-radius:4px;padding:10px 14px;font:600 14px system-ui;cursor:pointer;text-decoration:none;display:inline-block}button.secondary,.button.secondary{background:#fff;color:#292724;border:1px solid #bdb8ae}a{color:#a52229}table{border-collapse:collapse;width:100%}td,th{padding:9px 5px;text-align:left;border-bottom:1px solid #ded9ce}th{font-size:12px;color:#625e56}footer{margin-top:24px;border-top:1px solid #ded9ce;padding-top:12px}.bar{height:6px;background:#a52229;margin-top:3px}.notice{border-left:3px solid #a52229;padding:8px 14px;background:#f2e9df}.status{min-height:24px;color:#655b50} @media(max-width:500px){main{padding:14px}.card{padding:13px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.big{font-size:28px}.formgrid{grid-template-columns:1fr!important}}"""
def shell(title,body,script="",payload=None):
    data = "" if payload is None else '<script type="application/json" id="payload">'+json.dumps(payload,ensure_ascii=False).replace("<","\\u003c")+'</script>'
    return '<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow,noarchive"><title>'+title+' | Anteprima News</title><style>'+STYLE+'</style><main><header><a href="/">ANTEPRIMA NEWS</a><small>Redazione</small></header>'+body+'<footer class="muted"><a href="/">Homepage</a> · <a href="/dashboard.html">Dashboard</a> · <a href="/pannello-redazionale.html">Pannello redazionale</a> · <a href="/redazione-social.html">Coda social</a></footer></main>'+data+'<script>'+script+'</script></html>'

def snapshot(dated, now, sections, image, lead):
    rows=[(d.astimezone(now.tzinfo),a) for d,a in dated if d<=now]
    days=[(now.date()-timedelta(days=i)).isoformat() for i in range(6,-1,-1)]
    week=[a for d,a in rows if d.date().isoformat() in days]
    today=[a for d,a in rows if d.date()==now.date()]
    return {"updated":now.isoformat(),"today":len(today),"week":len(week),"total":len(rows),
            "days":[[day,sum(d.date().isoformat()==day for d,a in rows)] for day in days],
            "sections":[[label,sum(a["section"]==key for a in week)] for key,label in sections.items()],
            "photo":sum(bool(image(a)) for a in week),"manual":sum(bool(a.get("own")) and a.get("editorial_origin")!="fallback" for a in week),
            "fallback":sum(a.get("editorial_origin")=="fallback" for a in week),
            "automatic":sum(not a.get("own") and a.get("editorial_origin")!="fallback" for a in week),
            "lead":None if not lead else {"title":lead["title"],"published":lead["published"]}}

DASH = """<h1>Dashboard editoriale</h1><p class="muted" id="updated"></p><div class="grid" id="kpi"></div>
<section class="card"><h2>Notizia di apertura</h2><p id="lead"></p><p class="muted" id="leadtime"></p></section>
<div class="grid"><section class="card"><h2>Pubblicazioni · 7 giorni</h2><table><tbody id="days"></tbody></table><p class="muted">Conteggio per data editoriale verificata, non per orario di esecuzione del sistema.</p></section><section class="card"><h2>Distribuzione per sezione</h2><table><tbody id="sections"></tbody></table><p id="quality"></p><p id="origins" class="muted"></p></section></div>
<section class="card"><h2>Traffico e community</h2><p class="notice">Nessun collegamento live ai servizi analytics. Inserisci soltanto valori verificati: restano in questo browser, non sul sito. Celle vuote = dato non disponibile.</p>
<div class="row"><label>Data di rilevazione<input id="date" type="date"></label><label>Periodo misurato<select id="period"><option value="day">Giorno</option><option value="24h">Ultime 24 ore</option><option value="total">Totale profilo / cumulativo</option></select></label></div><div class="grid" id="fields" style="margin:14px 0"></div><div class="row"><button id="save">Salva rilevazione</button><button class="secondary" id="export">Esporta CSV</button></div><p class="status" id="status" role="status"></p><table><thead><tr><th>Data / periodo</th><th>Valori registrati</th></tr></thead><tbody id="history"></tbody></table></section>
<p class="muted">Questa pagina non è protetta da login: espone soltanto aggregati di articoli pubblici. Non inserire dati personali o riservati.</p>"""
DASH_JS = r"""
const $=id=>document.getElementById(id), d=JSON.parse($('payload').textContent);
const put=(el,s)=>el.textContent=s;
const itDate=s=>new Date(s).toLocaleString('it-IT',{timeZone:'Europe/Rome'});
put($('updated'),'Ultimo riepilogo editoriale: '+itDate(d.updated));
for(const [label,value] of [['Oggi',d.today],['Ultimi 7 giorni',d.week],['Articoli con data verificata',d.total],['Con foto valida (7 giorni)',d.photo]]){const c=document.createElement('div');c.className='card';const b=document.createElement('span');b.className='big';put(b,value);c.append(b,document.createTextNode(label));$('kpi').append(c)}
put($('lead'),d.lead?d.lead.title:'Nessuna apertura disponibile');put($('leadtime'),d.lead?'Data editoriale: '+itDate(d.lead.published):'');
for(const [id,arr] of [['days',d.days],['sections',d.sections]]){for(const [k,v] of arr){const tr=document.createElement('tr'),a=document.createElement('td'),b=document.createElement('td');put(a,k);put(b,v);tr.append(a,b);$(id).append(tr)}}
put($('quality'),'Foto valida: '+d.photo+' su '+d.week+' articoli.');
put($('origins'),'Automatici: '+d.automatic+' · Recupero: '+d.fallback+' · Redazionali propri: '+d.manual);
const fields=[['visits','Cloudflare · visite'],['views','Cloudflare · visualizzazioni'],['clicks','Search Console · clic'],['impressions','Search Console · impressioni'],['ig','Instagram · follower'],['fb','Facebook · follower'],['yt','YouTube · iscritti'],['x','X · follower']];
let history={};let durable=true;const key='anteprima-kpi-v1';try{history=JSON.parse(localStorage.getItem(key)||'{}')||{}}catch(e){durable=false}
$('date').value=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Rome'}).format(new Date());
for(const [id,label] of fields){const l=document.createElement('label'),x=document.createElement('input');put(l,label);x.id=id;x.type='number';x.min='0';x.step='1';x.placeholder='Non disponibile';l.append(x);$('fields').append(l)}
const rowkey=()=>$('date').value+'|'+$('period').value;
function refresh(){const r=history[rowkey()]||{};for(const [id] of fields)$(id).value=r[id]??''; $('history').replaceChildren();for(const [date,v] of Object.entries(history).sort().reverse()){const tr=document.createElement('tr'),a=document.createElement('td'),b=document.createElement('td');put(a,date.replace('|',' · '));put(b,fields.filter(([k])=>v[k]!=null).map(([k,l])=>l+': '+v[k]).join(' · ')||'Nessun dato');tr.append(a,b);$('history').append(tr)}}
$('date').onchange=$('period').onchange=refresh;
$('save').onclick=()=>{if(!$('date').value){put($('status'),'Seleziona una data.');return}const r={};for(const [id] of fields){const x=$(id);if(!x.checkValidity()){put($('status'),'Usa solo numeri interi non negativi.');return}if(x.value!=='')r[id]=Number(x.value)}if(Object.keys(r).length)history[rowkey()]=r;else delete history[rowkey()];try{localStorage.setItem(key,JSON.stringify(history));}catch(e){durable=false}put($('status'),durable?'Rilevazione salvata in questo browser.':'Memoria locale non disponibile: esporta il CSV prima di chiudere.');refresh()};
$('export').onclick=()=>{const csv=[['data','periodo',...fields.map(([id])=>id)].join(','),...Object.entries(history).sort().map(([k,r])=>[...k.split('|'),...fields.map(([id])=>r[id]??'')].join(','))].join('\n');const u=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=u;a.download='anteprima-metriche.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};refresh();
"""
def render(dated,now,sections,image,lead):
    return shell("Dashboard editoriale",DASH,DASH_JS,snapshot(dated,now,sections,image,lead))

EDITOR = """<h1>Pannello redazionale</h1><p class="notice">Versione iniziale: scrittura e revisione locale. Le bozze non sono inviate né pubblicate. Solo il titolare può pubblicare attraverso il flusso esistente. Su un dispositivo condiviso scarica la bozza e svuota i campi.</p>
<div class="card"><form id="article"><label>Titolo<input id="title" maxlength="150" required></label><p class="muted" id="titleCount"></p><label>Sommario / descrizione SEO<textarea id="summary" maxlength="400" required></textarea></label><p class="muted" id="summaryCount"></p>
<div class="grid formgrid"><label>Sezione<select id="section"><option>Cinema</option><option>Serie TV e streaming</option><option>Industria</option><option>Attualità e spettacolo</option></select></label><label>Firma<input id="author" maxlength="100"></label></div>
<p><label>Argomenti (fino a 5, separati da virgola)<input id="tags"></label></p>
<label>Testo dell'articolo<textarea id="body" style="min-height:320px" maxlength="58000" required placeholder="Usa una riga vuota tra i paragrafi e ## per i titoletti."></textarea></label><p class="muted" id="words"></p>
<div class="grid formgrid"><label>Nome file foto già presente in foto/<input id="photo" placeholder="nome-foto.jpg"></label><label>Crediti e titolarità della foto<input id="credit"></label></div><p class="muted">Usare soltanto immagini autentiche e autorizzate. Nessun caricamento effettuato da questo pannello.</p>
<label><input type="checkbox" id="checked" style="width:auto"> Ho verificato fonti, nomi, citazioni e diritti delle immagini.</label>
<div class="row" style="margin-top:16px"><button type="button" id="save">Salva bozza locale</button><button type="button" class="secondary" id="download">Scarica bozza JSON</button><button type="button" class="secondary" id="copy">Copia testo per il titolare</button><button type="button" class="secondary" id="clear">Svuota bozza</button></div><p class="status" id="status" role="status"></p><label>Importa bozza JSON<input id="import" type="file" accept=".json,application/json"></label></form></div>
<section class="card"><h2>Anteprima ricerca Google</h2><p class="muted">Simulazione indicativa, non un'anteprima garantita da Google. Il sito usa titolo e sommario come metadati.</p><div style="max-width:640px"><small>anteprimanews.com</small><div style="color:#19469c;font-size:20px;overflow-wrap:anywhere" id="seoTitle"></div><p id="seoDesc" style="overflow-wrap:anywhere"></p></div></section>
<section class="card"><h2>Revisione e pubblicazione</h2><p>Invia il file scaricato al titolare tramite un canale privato. Il modulo GitHub è riservato a Dario: il repository e le issue sono pubblici. Non inviare bozze riservate attraverso quel modulo.</p><a class="button secondary" href="https://github.com/DarioCangemi/Anteprima/issues/new?template=articolo.yml" target="_blank" rel="noopener noreferrer">Modulo di pubblicazione del titolare</a></section>"""
EDITOR_JS = r"""
const $=id=>document.getElementById(id), ids=['title','summary','section','author','tags','body','photo','credit'],key='anteprima-draft-v1';
const read=()=>Object.fromEntries([...ids.map(id=>[id,$(id).value]),['checked',$('checked').checked]]);
const status=s=>$('status').textContent=s;
function update(){const r=read();$('seoTitle').textContent=r.title||'Titolo dell’articolo';$('seoDesc').textContent=r.summary||'Sommario dell’articolo';$('titleCount').textContent=r.title.length+' caratteri · riferimento SEO: circa 50–60';$('summaryCount').textContent=r.summary.length+' caratteri · riferimento SEO: circa 150–160';$('words').textContent=(r.body.trim()?r.body.trim().split(/\s+/).length:0)+' parole';}
function fill(v){for(const id of ids){if(typeof v[id]==='string')$(id).value=v[id].slice(0,$(id).maxLength>0?$(id).maxLength:58000)}if(!$('section').value)$('section').selectedIndex=0;$('checked').checked=v.checked===true;update()}
try{const old=JSON.parse(localStorage.getItem(key)||'null');if(old)fill(old)}catch(e){}update();$('article').oninput=update;
$('article').onsubmit=e=>e.preventDefault();
$('save').onclick=()=>{try{localStorage.setItem(key,JSON.stringify(read()));status('Bozza salvata in questo browser.')}catch(e){status('Memoria locale non disponibile. Scarica il file JSON.')}};
$('download').onclick=()=>{const u=URL.createObjectURL(new Blob([JSON.stringify({version:1,...read()},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download='anteprima-bozza.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);status('Bozza esportata, da inviare in privato.')};
$('import').onchange=async()=>{const f=$('import').files[0];if(!f)return;try{if(f.size>500000)throw Error();const v=JSON.parse(await f.text());if(v.version!==1||typeof v.title!=='string'||typeof v.body!=='string')throw Error();$('article').reset();fill(v);status('Bozza importata. Controlla i campi prima di salvarla.')}catch(e){status('File non valido.')}finally{$('import').value=''}};
$('clear').onclick=()=>{if(!confirm('Eliminare la bozza locale e i campi?'))return;$('article').reset();try{localStorage.removeItem(key)}catch(e){}update();status('Bozza svuotata.')};
$('copy').onclick=async()=>{const r=read();if(r.title.trim().length<5||r.summary.trim().length<15||r.body.trim().length<20||!r.checked||(r.photo&&!r.credit)){status('Completa titolo, sommario, testo, crediti e verifica prima della consegna.');return}const out='Titolo: '+r.title+'\nSezione: '+r.section+'\nSommario: '+r.summary+'\nFirma: '+r.author+'\nArgomenti: '+r.tags+'\nFoto: '+r.photo+'\nCrediti foto: '+r.credit+'\n\n'+r.body;try{await navigator.clipboard.writeText(out);status('Testo copiato. Invialo al titolare in privato.')}catch(e){status('Copia non disponibile: scarica il JSON.')}};
"""
def render_editor():
    return shell("Pannello redazionale",EDITOR,EDITOR_JS)
