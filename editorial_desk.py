"""Owner-only editorial publishing via GitHub's article form.
No API keys, no remote uploads, no model access. Issue inputs are data, never shell.
"""
from pathlib import Path
from datetime import datetime
import hashlib
import json
import os
import re
import unicodedata
import sys
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlparse

ROOT = Path("redazione")
OWNER = "DarioCangemi"
REPO = "DarioCangemi/Anteprima"
PREFIX = "[PUBBLICA] "
SECTIONS = {"Cinema": "cinema", "Serie TV e streaming": "tv", "Industria": "industria",
            "Visioni": "visioni", "Attualità e spettacolo": "attualita"}
FIELDS = ("Sezione", "Sommario", "Firma", "Argomenti", "Foto", "Crediti foto", "Conferma di pubblicazione", "Testo")

def fields_from_body(body):
    """Parse ordered issue-form headings; article text may contain Markdown headings."""
    body = body.replace("\r\n", "\n")
    pos = 0
    result = {}
    for i, field in enumerate(FIELDS):
        m = re.search(r"(?m)^### "+re.escape(field)+r"\s*$", body[pos:])
        if not m: raise ValueError(f"Campo mancante: {field}")
        start = pos + m.end()
        if i+1==len(FIELDS):
            value=body[start:].strip()
            pos=len(body)
        else:
            nxt=re.search(r"(?m)^### "+re.escape(FIELDS[i+1])+r"\s*$",body[start:])
            if not nxt: raise ValueError("Modulo incompleto: "+FIELDS[i+1])
            pos=start+nxt.start()
            value=body[start:pos].strip()
        result[field]="" if value.strip() in {"_No response_","_Nessuna risposta_"} else value
    return result

def slugify_manual(title):
    t=unicodedata.normalize("NFKD",title.lower())
    return re.sub(r"[^a-z0-9]+","-",t.encode("ascii","ignore").decode()).strip("-")[:70].rstrip("-") or "articolo"

def valid_timestamp(value):
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None: raise ValueError("Data priva di fuso orario")
    return dt.isoformat()

def write_issue(event, actor, repository, root=ROOT, photo_dir=Path("foto")):
    issue=event.get("issue") or {}
    if (repository.casefold()!=REPO.casefold() or actor.casefold()!=OWNER.casefold()
            or issue.get("user",{}).get("login","").casefold()!=OWNER.casefold()
            or event.get("action") not in {"opened","edited"}):
        raise PermissionError("Pubblicazione riservata al titolare.")
    number=issue.get("number")
    if type(number) is not int or number<1: raise ValueError("Numero articolo non valido")
    raw_title=issue.get("title","")
    if not raw_title.startswith(PREFIX): raise ValueError("Manca il prefisso [PUBBLICA]")
    title=raw_title[len(PREFIX):].strip()
    f=fields_from_body(issue.get("body") or "")
    summary=f["Sommario"].strip()
    body=re.sub(r"\n[ \t]*\n","\n\n",f["Testo"].strip())
    if not 5<=len(title)<=150 or not 15<=len(summary)<=400 or not 20<=len(body)<=58000:
        raise ValueError("Controlla titolo, sommario e testo.")
    section=SECTIONS.get(f["Sezione"])
    if not section: raise ValueError("Sezione non riconosciuta")
    if not re.search(r"(?mi)^\s*-\s*\[x\]\s+Confermo",f["Conferma di pubblicazione"]):
        raise ValueError("Manca la conferma di pubblicazione")
    photo=f["Foto"].removeprefix("foto/").strip()
    credit=f["Crediti foto"].strip()
    if photo and (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,150}\.(?i:jpg|jpeg|png|webp)",photo) or not (photo_dir/photo).is_file() or not credit):
        raise ValueError("Foto non trovata o crediti mancanti: carica prima il file in foto/ e indica autore/titolarità")
    author=f["Firma"].strip() or "Dario Cangemi"
    if len(author)>100 or "\n" in author: raise ValueError("Firma non valida")
    tags=[t.strip() for t in f["Argomenti"].split(",") if 2<=len(t.strip())<=40][:5]
    uid=hashlib.sha1(f"own:issue:{number}".encode()).hexdigest()
    filename=root/f"articolo-{number}.json"
    prev=json.loads(filename.read_text(encoding="utf-8")) if filename.is_file() else {}
    stamp=valid_timestamp(issue.get("updated_at") or issue["created_at"])
    if prev.get("modified") and datetime.fromisoformat(prev["modified"])>=datetime.fromisoformat(stamp):
        return prev
    slug=prev.get("slug") or f"{slugify_manual(title)}-{uid[:6]}"
    item={"id":uid,"title":title,"section":section,"summary":summary,"body":body,
          "source":author,"own":True,"slug":slug,"tags":tags,"priority":5,
          "photo":photo or None,"photo_credit":credit if photo else None,
          "date":prev.get("date") or valid_timestamp(issue["created_at"]),
          "modified":stamp,
          "url":f"https://www.anteprimanews.com/notizie/{slug}.html","manual_issue":number}
    root.mkdir(exist_ok=True,parents=True)
    filename.write_text(json.dumps(item,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("[redazione] articolo "+str(number)+" pronto: "+item["url"])
    return item

def read_articles(root=ROOT):
    out=[]
    for p in sorted(root.glob("articolo-*.json")):
        try:
            a=json.loads(p.read_text(encoding="utf-8"))
            if not a.get("own") or not a.get("manual_issue") or a.get("section") not in SECTIONS.values(): raise ValueError("record non valido")
            if not re.fullmatch(r"[a-z0-9-]+",a["slug"]): raise ValueError("slug non valido")
            out.append(a)
        except (ValueError, KeyError, TypeError) as e:
            # Fail closed: never let a malformed record silently wipe a published article.
            raise ValueError(f"Articolo redazionale non valido: {p.name}") from e
    return out

def reconcile(issues,root=ROOT,photo_dir=Path("foto")):
    """Recover owner-authored publication requests if an event run was skipped."""
    count=0
    for issue in issues:
        if issue.get("pull_request") or issue.get("user",{}).get("login","").casefold()!=OWNER.casefold() or not issue.get("title","").startswith(PREFIX):
            continue
        try:
            # GitHub's API supplies the authenticated owner identity and timestamps.
            # Existing records cannot be overwritten by older events.
            write_issue({"action":"edited","issue":issue},OWNER,REPO,root,photo_dir)
            count+=1
        except (ValueError, KeyError) as e:
            print("[redazione] richiesta #"+str(issue.get("number"))+" non valida: "+str(e))
    return count

def poll_owner():
    token=os.environ.get("GH_TOKEN")
    repo=os.environ.get("GITHUB_REPOSITORY","")
    if not token or repo.casefold()!=REPO.casefold(): return
    base=os.environ.get("GITHUB_API_URL","https://api.github.com").rstrip("/")
    # The runner supplies GITHUB_API_URL; never use an address from article content.
    if urlparse(base).scheme!="https": raise ValueError("API GitHub non HTTPS")
    url=f"{base}/repos/{REPO}/issues?"+urlencode({"state":"all","creator":OWNER,"sort":"updated","direction":"desc","per_page":100})
    req=Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"AnteprimaEditorialDesk"})
    try:
        with urlopen(req,timeout=15) as response:
            if urlparse(response.geturl()).netloc!=urlparse(base).netloc: raise ValueError("Redirect inatteso")
            items=json.load(response)
        if isinstance(items,list): print("[redazione] richieste del titolare controllate: "+str(reconcile(items)))
    except Exception as e:
        print("[redazione] recupero richieste temporaneamente non disponibile: "+type(e).__name__)

if __name__=="__main__":
    if "--reconcile" in sys.argv:
        poll_owner()
    else:
        with open(os.environ["GITHUB_EVENT_PATH"],encoding="utf-8") as file:
            write_issue(json.load(file),os.environ["GITHUB_ACTOR"],os.environ["GITHUB_REPOSITORY"])
