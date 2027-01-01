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
MAX_LOOKUPS = 40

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
                   iiprop="url|size|mime|extmetadata",iiurlwidth=1600,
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
    if info.get("mime") not in {"image/jpeg","image/png","image/webp"} or info.get("width",0)<1000 or info.get("height",0)<600:
        return None
    link=val("LicenseUrl")
    if link.startswith("http:"): link="https:"+link[5:]
    if not LICENSE_URL.fullmatch(link): link=license_link(lic)
    return {"source":source,"remote":thumb,"license":lic,"license_url":link,"author":author or "Autore non indicato",
            "subject":subject,"file":p.get("title","File:"+filename),"width":info["width"],"height":info["height"]}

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
        options=[]
        for file in values("P18")[:3]:
            if isinstance(file,str):
                result=photo_info(file,name)
                if result:
                    options.append(result)
                    if result["width"]/result["height"]>=1.2: return result
        if options: return max(options,key=lambda x:x["width"]/x["height"])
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
            if im.width*im.height>45_000_000 or im.width<1000 or im.height<600: raise ValueError("Image size unsuitable")
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1600,1600),Image.Resampling.LANCZOS)
            path.parent.mkdir(parents=True,exist_ok=True)
            temp=path.with_suffix(".tmp")
            im.save(temp,format="WEBP",quality=87,method=4)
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
    """Cover the whole archive. Reserve part of each run for older stories.
    Cached photos apply throughout the archive, even when network budget is exhausted.
    """
    now=now or datetime.now(timezone.utc)
    catalog={norm(k):v for k,v in json.loads(CATALOG.read_text()).items()}
    cache=data.setdefault("image_registry_v2",{})
    arts=sorted(data.get("articles",[])+data.get("publication_queue",[]),key=lambda a:a.get("published",""),reverse=True)
    stats={"work":0}
    cached_names=[k for k,entry in cache.items() if len(k.split())>=2 and valid(entry.get("asset"))]
    def candidates(a):
        # Owner-supplied photos are authoritative; owner articles without one use the same search.
        if a.get("own") and a.get("photo") and Path("foto",a["photo"]).is_file(): return []
        title=" "+norm(a.get("title",""))+" "
        body=" "+norm(" ".join([a.get("title",""),a.get("summary",""),a.get("body","")]))+" "
        tags=[t for t in (a.get("tags") or []) if isinstance(t,str) and len(norm(t).split())>=2 and " "+norm(t)+" " in body]
        # Curated names and works can also be found in past headlines without tags.
        for k, item in catalog.items():
            if " "+k+" " in title and not any(norm(t)==k for t in tags):
                tags.append(item.get("tag") or k)
        # Reuse already verified portraits if the exact subject appears in an older headline.
        for k in cached_names:
            if " "+k+" " in title and not any(norm(t)==k for t in tags):
                tags.append(k)
        tags.sort(key=lambda t:(" "+norm(t)+" " in title,norm(t) in catalog),reverse=True)
        existing=a.get("news_image")
        if valid(existing):
            # A person mentioned only in the body must not block a verified
            # photo of the subject actually named in the headline.
            subject=" "+norm(existing.get("subject",""))+" "
            headline_tags={norm(t) for t in tags if " "+norm(t)+" " in title}
            headline_match=any(" "+k+" " in subject for k in headline_tags)
            def upgrade(t):
                k=norm(t)
                choice=catalog.get(k,{})
                if choice.get("replace_existing") and norm(existing.get("file",""))!=norm("File:"+choice["file"]):
                    return not headline_match or k in headline_tags or " "+k+" " in subject
                return not headline_match and k in headline_tags and " "+k+" " not in subject
            tags=[t for t in tags if upgrade(t)]
        return tags
    def resolve(a, allow_network, stop, max_work, curated_only=False):
        for tag in candidates(a):
            k=norm(tag)
            selected=catalog.get(k)
            if curated_only and not selected: continue
            entry=cache.get(k,{})
            catalog_file=selected["file"] if selected else None
            if selected and entry.get("catalog_file")!=catalog_file: entry={}
            if valid(entry.get("asset")):
                a["news_image"]=entry["asset"]; return
            if entry.get("retry_after","")>now.isoformat(): continue
            if not allow_network or stats["work"]>=max_work or time.monotonic()>=stop: continue
            stats["work"]+=1
            try:
                info=photo_info(selected["file"],selected["subject"]) if selected else exact_portrait(tag)
                if info and (not selected or not selected.get("prefer_landscape") or info.get("width",0)>=1.2*info.get("height",1)):
                    asset=localize(info)
                    if valid(asset):
                        cache[k]={"asset":asset,"catalog_file":catalog_file}
                        a["news_image"]=asset
                        log("[foto] "+tag+" — foto d'archivio verificata")
                        return
                delay=timedelta(days=5)
            except Exception as e:
                log("[foto] temporaneamente non disponibile: "+tag+" ("+type(e).__name__+")")
                delay=timedelta(hours=3)
            cache[k]={"retry_after":(now+delay).isoformat(),"catalog_file":catalog_file}
    def scan(group,stop,max_work):
        for a in group:
            if stats["work"]>=max_work or time.monotonic()>=stop: break
            resolve(a,True,stop,max_work)
    start=time.monotonic()
    for a in arts: resolve(a,False,0,0)
    # Prioritize the hand-checked catalogue across historical and current articles,
    # then reserve independent discovery windows for recent and archival stories.
    for a in arts:
        if stats["work"]>=max(1,limit//3) or time.monotonic()>=start+60: break
        resolve(a,True,start+60,max(1,limit//3) if limit else 0,curated_only=True)
    for a in arts: resolve(a,False,0,0)
    # Recent news gets about a third of requests; older pages get the rest.
    recent=arts[:90]
    archive=arts[90:]
    if archive:
        scan(recent,start+125,max(1,2*limit//3) if limit else 0)
        # Round-robin window across all older pages, not only the most recent 90.
        cursor=int(data.get("image_archive_cursor",0))%len(archive)
        ordered=archive[cursor:]+archive[:cursor]
        for offset,a in enumerate(ordered):
            if stats["work"]>=limit or time.monotonic()>=start+230: break
            resolve(a,True,start+230,limit)
            data["image_archive_cursor"]=(cursor+offset+1)%len(archive)
    else:
        scan(recent,start+230,limit)
    for a in arts: resolve(a,False,0,0)
    covered=sum(valid(a.get("news_image")) for a in arts)
    older=sum(valid(a.get("news_image")) for a in archive)
    log(f"[foto] verifiche {stats['work']}; fotografie locali {covered}/{len(arts)}; archivio oltre 90: {older}/{len(archive)}")


# Real, independently licensed context photographs. These never claim to depict
# the event or the new show, and are replaced as soon as a subject photo is found.
CONTEXT_FILES = {
    "piemonte": ("Torino Mole Antonelliana Vista panoramica 01.jpg","Panorama di Torino dalla Mole Antonelliana, 2020"),
    "sancarlo": ("Interior of Teatro San Carlo (Naples)-6.jpg","Interno del Teatro di San Carlo di Napoli, 2023"),
    "paganini": ("Il violino di Paganini.jpg","Il violino di Niccolò Paganini a Palazzo Doria-Tursi, Genova, 2017"),
    "broadway": ("Times Square,New York CC-BY-SA.jpg","Times Square, nel quartiere teatrale di Broadway a New York, 2010"),
    "potter": ("Warner Bros Studio Tour London.jpg","Warner Bros. Studio Tour dedicato a Harry Potter, Londra, 2023"),
    "boxoffice": ("Paris arthouse cinema seats.jpg","Poltrone di una sala cinematografica a Parigi"),
    "cinema": ("Sala cine.jpg","Interno di una sala cinematografica"),
    "industria": ("Distribution cinema 1.jpg","Spettatori in coda per acquistare biglietti al cinema"),
    "tv": ("Television studio HTV.jpg","Telecamera in uno studio televisivo"),
    "attualita": ("Locarno Film Festival.jpg","Piazza Grande durante il festival cinematografico di Locarno"),
    "gundam": ("GUNDAM FACTORY YOKOHAMA 2023.jpg","Ingresso del Gundam Factory Yokohama, 2023"),
    "musikverein": ("Musikverein Goldener Saal.jpg","Sala dorata del Musikverein di Vienna, fotografia del 2004"),
    "losfeliz": ("Los Feliz Theatre.jpg","Los Feliz 3 Theatre, Vermont Avenue, Los Angeles, 2022"),
    "netflixhq": ("100 Winchester Circle (cropped).jpg","Sede Netflix a Los Gatos, fotografia del 2019"),
    "tassosorrento": ("Piazza S. Antonino - Sorrento - Teatro Tasso (7557722448).jpg","Teatro Tasso in piazza Sant’Antonino, Sorrento, 2012"),
    "mic": ("Collegio Romano.jpg","Palazzo del Collegio Romano, sede del Ministero della Cultura a Roma, 2019"),
}

SPECIFIC_CONTEXT_KEYS={"potter","boxoffice","gundam","sancarlo","paganini","broadway","piemonte"}
TARGETED_CONTEXT_KEYS={"sancarlo","paganini","broadway","piemonte","musikverein","losfeliz","netflixhq","tassosorrento","mic"}
SPECIFIC_CONTEXT_KEYS |= TARGETED_CONTEXT_KEYS

def context_keys(a):
    title=norm(a.get("title",""))
    if "capodanno al teatro tasso" in title:
        yield "tassosorrento"; return
    if a.get("section")=="industria" and "fondo cinema" in title and "riparto" in title and "50 milioni" in title:
        yield "mic"; return
    if "los feliz 3" in title:
        yield "losfeliz"; return
    if "concerto di capodanno di vienna" in title:
        yield "musikverein"; return
    if a.get("section")=="industria" and re.search(r"\bnetflix\b",title) and re.search(r"\b(?:borsa|azioni|bilancio|ricavi|wall street|trimestrale)\b",title):
        yield "netflixhq"; return
    if re.search(r"\b(?:teatro (?:di )?san carlo|san carlo macciardi|san carlo apre)\b",title):
        yield "sancarlo"; return
    if "piemonte film tv fund" in title:
        yield "piemonte"
    if "premio paganini" in title:
        yield "paganini"; return
    if "broadway" in title:
        yield "broadway"; return
    if "harry potter" in title: yield "potter"
    if re.search(r"\b(?:box office|incassi|incasso|botteghino)\b",title): yield "boxoffice"
    # Studio/palinsesto context is explicitly labeled, not presented as a frame.
    if re.search(r"\bgundam\b",title): yield "gundam"
    section=a.get("section","cinema")
    # Avoid an unrelated festival or theatre image presented as the news.
    if section=="attualita":
        if "locarno" in title: yield "attualita"
        elif re.search(r"\b(?:tv|rai|mediaset|televisione|televisivo|palinsesto|ascolti)\b",title): yield "tv"
        elif re.search(r"\b(?:cinema|film|festival cinematografico)\b",title): yield "cinema"
    elif section=="industria":
        yield "industria"
        # If the industry-specific image fails licence/network checks, allow a
        # clearly credited cinema-context photo rather than leaving current stories bare.
        yield "cinema"
    elif section in {"cinema","tv"}: yield section

def fill_context(data, log=print, now=None):
    """Provide licensed landscape context only where current stories lack a subject image."""
    now=now or datetime.now(timezone.utc)
    bank=data.setdefault("context_registry",{})
    def get(key):
        if key not in CONTEXT_FILES: return None
        file,subject=CONTEXT_FILES[key]
        entry=bank.get(key,{})
        if valid(entry.get("asset")): return entry["asset"]
        if entry.get("retry_after","")>now.isoformat(): return None
        try:
            info=photo_info(file,subject)
            if info and info["width"]>=1.2*info["height"]:
                asset=localize(info)
                if valid(asset):
                    asset={**asset,"context":True}
                    bank[key]={"asset":asset}
                    log("[foto contesto] "+subject)
                    return asset
        except Exception as e:
            log("[foto contesto] non disponibile "+key+" ("+type(e).__name__+")")
        bank[key]={"retry_after":(now+timedelta(hours=1)).isoformat()}
        return None
    recent=[]
    for a in data.get("articles",[])+data.get("publication_queue",[]):
        if valid(a.get("news_image")): continue
        if a.get("photo") and Path("foto",a["photo"]).is_file(): continue
        try: stamp=datetime.fromisoformat(a["published"])
        except (ValueError,TypeError,KeyError): continue
        if stamp.tzinfo is None: stamp=stamp.replace(tzinfo=timezone.utc)
        # Historical gaps may get a licensed topic-specific image, never an unrelated generic festival photo.
        if now-timedelta(hours=48)<=stamp<=now+timedelta(minutes=10):
            recent.append((a,False))
        elif any(k in SPECIFIC_CONTEXT_KEYS for k in context_keys(a)):
            recent.append((a,True))
    for a,archived in recent:
        keys=list(context_keys(a))
        existing=a.get("context_image")
        if valid(existing):
            if not keys or keys[0] not in TARGETED_CONTEXT_KEYS or norm(existing.get("file",""))==norm("File:"+CONTEXT_FILES[keys[0]][0]): continue
            # Replace only with a newly license-verified picture of the specific subject.
        for key in keys:
            if archived and key not in SPECIFIC_CONTEXT_KEYS: continue
            asset=get(key)
            if asset:
                a["context_image"]=asset
                break
    log(f"[foto contesto] coperte {sum(valid(a.get('context_image')) for a,_ in recent)}/{len(recent)} notizie idonee senza foto specifica")
