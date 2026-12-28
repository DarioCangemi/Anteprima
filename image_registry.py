"""Editorial photo registry: only exact Commons files and licensed portraits.
No generated photographs of real events, scraped publisher photos or assumed poster rights.
"""
import hashlib, html, io, json, os, re, time, unicodedata
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from PIL import Image, ImageOps

UA = "AnteprimaNewsBot/2.1 (https://www.anteprimanews.com; redazione@anteprimanews.com)"
COMMONS = "https://commons.wikimedia.org/w/api.php"
LICENSE = re.compile(r"CC BY(?:-SA)? [1-4]\.0|CC0(?: 1\.0)?|Public domain", re.I)
LICENSE_URL = re.compile(r"https?://creativecommons\.org/(?:licenses/by(?:-sa)?/[1-4]\.0|publicdomain/(?:zero|mark)/1\.0)(?:/.*)?$", re.I)
CATALOG = Path(__file__).with_name("image_catalog.json")
MAX_BYTES = 12_000_000
IMAGE_ROOT = Path("foto") / "notizie"
MAX_LOOKUPS = 20

def norm(s):
    return " ".join(re.sub(r"[^a-z0-9]+"," ", unicodedata.normalize("NFKD", str(s)).encode("ascii","ignore").decode().lower()).split())

def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ",str(s or ""))).split())

def safe_host(url, hosts):
    try:
        p = urlparse(url)
        return p.scheme == "https" and p.hostname in hosts and not p.username and not p.password and not p.port
    except (ValueError,TypeError):
        return False

def query(base, **params):
    req=Request(base+"?"+urlencode({"action":"query","format":"json","formatversion":2,**params}),headers={"User-Agent":UA})
    with urlopen(req, timeout=9) as res:
        if not safe_host(res.geturl(),{urlparse(base).hostname}):
            raise ValueError("Unexpected API redirect")
        return json.load(res)

def page(res):
    return (res.get("query",{}).get("pages") or [{}])[0]

def license_link(lic):
    low=lic.lower()
    if low.startswith("cc by"):
        kind="by-sa" if "-sa" in low else "by"
        return f"https://creativecommons.org/licenses/{kind}/{low[-3:]}/"
    if low.startswith("cc0"):
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    if low=="public domain":
        return "https://creativecommons.org/publicdomain/mark/1.0/"
    return None

def photo_info(filename, subject):
    if not filename or not re.search(r"\.(?:jpe?g|png|webp)$",filename,re.I):
        return None
    response=query(COMMONS,titles="File:"+filename,redirects=1,prop="imageinfo",
                   iiprop="url|size|mime|extmetadata",iiurlwidth=1280,
                   iiextmetadatafilter="Artist|Attribution|LicenseShortName|LicenseUrl|Restrictions|Copyrighted|ImageDescription")
    p=page(response)
    info=(p.get("imageinfo") or [{}])[0]
    meta=info.get("extmetadata",{})
    val=lambda k:plain((meta.get(k) or {}).get("value",""))
    lic=val("LicenseShortName")
    if not LICENSE.fullmatch(lic) or val("Restrictions") or not license_link(lic):
        return None
    author=val("Attribution") or val("Artist")
    if not author and not lic.lower() in {"public domain","cc0","cc0 1.0"}:
        return None
    source=info.get("descriptionurl","")
    thumb=info.get("thumburl") or info.get("url","")
    if not safe_host(source,{"commons.wikimedia.org"}) or not safe_host(thumb,{"upload.wikimedia.org","thumb.wikimedia.org"}):
        return None
    if info.get("mime") not in {"image/jpeg","image/png","image/webp"} or min(info.get("width",0),info.get("height",0))<450:
        return None
    link=val("LicenseUrl")
    if link.startswith("http:"): link="https:"+link[5:]
    if not LICENSE_URL.fullmatch(link): link=license_link(lic)
    return {"source":source,"remote":thumb,"license":lic,"license_url":link,"author":author or "Autore non indicato",
            "subject":subject,"file":p.get("title","File:"+filename)}

def exact_portrait(name):
    """Match exact title (ignoring disambiguation suffix), verify human via Wikidata P31=Q5."""
    if len(norm(name).split())<2: return None
    for lang in ("it","en"):
        p=page(query(f"https://{lang}.wikipedia.org/w/api.php",titles=name,redirects=1,
                     prop="pageprops",ppprop="wikibase_item|disambiguation"))
        if p.get("missing") or "disambiguation" in p.get("pageprops",{}) or norm(re.sub(r"\s*\([^)]*\)$","",p.get("title","")))!=norm(name):
            continue
        q=p.get("pageprops",{}).get("wikibase_item","")
        if not re.fullmatch(r"Q\d+",q): continue
        req=Request("https://www.wikidata.org/w/api.php?"+urlencode({"action":"wbgetentities","format":"json","ids":q,"props":"claims"}),headers={"User-Agent":UA})
        with urlopen(req,timeout=9) as r:
            if not safe_host(r.geturl(),{"www.wikidata.org"}): raise ValueError("Unexpected redirect")
            claims=json.load(r).get("entities",{}).get(q,{}).get("claims",{})
        def values(prop):
            return [x.get("mainsnak",{}).get("datavalue",{}).get("value") for x in claims.get(prop,[]) if x.get("rank")!="deprecated"]
        if not any(isinstance(v,dict) and v.get("id")=="Q5" for v in values("P31")): continue
        for file in values("P18")[:2]:
            if isinstance(file,str):
                result=photo_info(file,name)
                if result: return result
    return None

def localize(info):
    # Stable filename, immutable local optimized asset; source and licence remain on article.
    digest=hashlib.sha256(info["source"].encode()).hexdigest()[:20]
    path=IMAGE_ROOT/(digest+".webp")
    if not path.is_file():
        req=Request(info["remote"],headers={"User-Agent":UA})
        with urlopen(req,timeout=14) as r:
            if not safe_host(r.geturl(),{"upload.wikimedia.org","thumb.wikimedia.org"}): raise ValueError("Unexpected image redirect")
            if r.headers.get_content_type() not in {"image/jpeg","image/png","image/webp"}: raise ValueError("Unexpected MIME")
            raw=r.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise ValueError("Image too large")
        with Image.open(io.BytesIO(raw)) as im:
            if im.width*im.height>45_000_000 or min(im.size)<450: raise ValueError("Image size unsuitable")
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1440,1440),Image.Resampling.LANCZOS)
            path.parent.mkdir(parents=True,exist_ok=True)
            temp=path.with_suffix(".tmp")
            im.save(temp,format="WEBP",quality=84,method=4)
            os.replace(temp,path)
    out={k:v for k,v in info.items() if k!="remote"}
    out["path"]="/"+path.as_posix()
    return out

def valid(asset):
    return (isinstance(asset,dict) and bool(re.fullmatch(r"/foto/notizie/[a-f0-9]{20}\.webp",str(asset.get("path",""))))
            and Path(asset["path"][1:]).is_file() and bool(LICENSE.fullmatch(str(asset.get("license",""))))
            and bool(LICENSE_URL.fullmatch(str(asset.get("license_url",""))))
            and safe_host(asset.get("source",""),{"commons.wikimedia.org"})
            and bool(asset.get("subject")) and bool(asset.get("author")))

def enrich(data, limit=MAX_LOOKUPS, log=print, now=None):
    """Retry negatives with expiry. New articles plus recent archive; capped network time/work."""
    now=now or datetime.now(timezone.utc)
    catalog={norm(k):v for k,v in json.loads(CATALOG.read_text()).items()}
    cache=data.setdefault("image_registry_v2",{})
    last=time.monotonic()
    work=0
    arts=sorted(data.get("articles",[]),key=lambda a:a.get("published",""),reverse=True)[:90]
    for a in arts:
        if time.monotonic()-last>250: break
        if a.get("own"): continue
        text=norm(" ".join([a.get("title",""),a.get("summary",""),a.get("body","")]))
        tags=[t for t in (a.get("tags") or []) if isinstance(t,str) and len(norm(t).split())>=2 and " "+norm(t)+" " in " "+text+" "]
        # Human portraits named in the headline first, then hand-checked catalogue.
        tags.sort(key=lambda t:(norm(t) in catalog, " "+norm(t)+" " in " "+norm(a.get("title",""))+" "),reverse=True)
        existing=a.get("news_image")
        if valid(existing):
            tags=[t for t in tags if catalog.get(norm(t),{}).get("replace_existing")
                  and norm(existing.get("file",""))!=norm("File:"+catalog[norm(t)]["file"])]
        for tag in tags:
            k=norm(tag)
            selected=catalog.get(k)
            entry=cache.get(k,{})
            # A newly hand-checked catalogue entry may replace a stale negative lookup.
            catalog_file=selected["file"] if selected else None
            if selected and entry.get("catalog_file")!=catalog_file:
                entry={}
            if valid(entry.get("asset")):
                a["news_image"]=entry["asset"]; break
            if entry.get("retry_after","")>now.isoformat(): continue
            if work>=limit or time.monotonic()-last>250: break
            work+=1
            try:
                info=photo_info(selected["file"],selected["subject"]) if selected else exact_portrait(tag)
                if info:
                    asset=localize(info)
                    if valid(asset):
                        cache[k]={"asset":asset,"catalog_file":catalog_file}
                        a["news_image"]=asset
                        log("[foto] "+tag+" — foto d'archivio verificata")
                        break
                delay=timedelta(days=5)
            except Exception as e:
                log("[foto] temporaneamente non disponibile: "+tag+" ("+type(e).__name__+")")
                delay=timedelta(hours=3)
            cache[k]={"retry_after":(now+delay).isoformat(),"catalog_file":catalog_file}
    log("[foto] verifiche "+str(work)+"; fotografie locali negli ultimi 90 articoli: "+str(sum(valid(a.get("news_image")) for a in arts)))
