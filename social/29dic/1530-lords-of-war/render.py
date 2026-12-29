import hashlib, io, pathlib, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps

out=pathlib.Path("social/29dic/1530-lords-of-war")
out.mkdir(parents=True,exist_ok=True)
original="https://upload.wikimedia.org/wikipedia/commons/4/41/Bill_Skarsg%C3%A5rd_%2842716999885%29_%28cropped%29.jpg"
fallback="https://www.anteprimanews.com/foto/notizie/crop-2ca0b81548203258b21e.webp"
try:
    with urllib.request.urlopen(urllib.request.Request(original,headers={"User-Agent":"AnteprimaNews editorial graphics/1.0 (https://www.anteprimanews.com/)"}),timeout=15) as r:
        raw=r.read(8000000)
    if hashlib.sha1(raw).hexdigest()!="4df050216e4eed5a8225a8c38064915329efadf9":
        raise ValueError("Original checksum differs")
    photo=ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    cover=ImageOps.fit(photo,(952,605),centering=(.5,.32))
except Exception:
    with urllib.request.urlopen(fallback,timeout=20) as r:
        raw=r.read(5000000)
    photo=ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    cover=ImageOps.fit(photo,(952,605),centering=(.5,.5))
ivory="#f2efe6"; black="#181813"; red="#c41930"; coral="#fa6676"; muted="#67665f"
serif="/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf"
sans="/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
bold="/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
if not pathlib.Path(serif).exists():
    serif="/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
    sans="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    bold="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def draw(d,x,y,s,size=42,face=sans,color=black):
    f=ImageFont.truetype(face,size)
    while max(d.textlength(line,font=f) for line in s.split("\n"))>1015-x and size>26:
        size-=1
        f=ImageFont.truetype(face,size)
    for line in s.split("\n"):
        box=d.textbbox((x,y),line,font=f,anchor="lt")
        if box[2]>1017 or box[3]>1220:
            raise ValueError("Text outside layout: "+line)
        d.text((x,y),line,font=f,fill=color,anchor="lt")
        y+=int(size*1.25)
    return y
def page(n,dark=False):
    bg,fg,accent=(black,ivory,coral) if dark else (ivory,black,red)
    im=Image.new("RGB",(1080,1350),bg); d=ImageDraw.Draw(im)
    d.text((64,56),"Anteprima.",font=ImageFont.truetype(serif,55),fill=fg,anchor="lt")
    d.text((762,71),"CINEMA",font=ImageFont.truetype(bold,30),fill=accent,anchor="lt")
    d.line((64,126,1016,126),fill=fg,width=2)
    d.line((64,1240,1016,1240),fill=fg,width=2)
    d.text((64,1262),"anteprimanews.com",font=ImageFont.truetype(sans,29),fill=fg,anchor="lt")
    d.text((980,1262),str(n)+"/4",font=ImageFont.truetype(bold,29),fill=fg,anchor="rt")
    return im,d,fg,accent
def save(im,n):
    p=out/f"{n:02}.jpg"
    im.save(p,quality=93,optimize=True,subsampling=0)
    with Image.open(p) as check:
        assert check.size==(1080,1350) and check.format=="JPEG"
        check.verify()
    print(p.name,hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
im,d,fg,accent=page(1)
im.paste(cover,(64,153))
draw(d,64,773,"BILL SKARSGÅRD, 2018 · FOTO D’ARCHIVIO",22,bold,muted)
draw(d,64,828,"Lords of War,\nCage contro Skarsgård",75,serif,fg)
draw(d,64,1055,"Padre e figlio, ora rivali",44,bold,accent)
draw(d,64,1130,"Il trailer italiano del sequel è online.",34,sans,fg)
save(im,1)
im,d,fg,accent=page(2,True)
draw(d,64,179,"Vent’anni dopo",96,serif,fg)
draw(d,64,365,"2005",125,bold,accent)
draw(d,64,535,"Lord of War",54,serif,fg)
draw(d,64,615,"Andrew Niccol raccontava l’ascesa\ndi Yuri Orlov, il trafficante d’armi\ninterpretato da Nicolas Cage.",42,sans,fg)
d.line((64,820,1016,820),fill="#8b8880",width=2)
draw(d,64,885,"2027",110,bold,accent)
draw(d,64,1040,"Cage e Niccol tornano per il sequel.",40,sans,fg)
save(im,2)
im,d,fg,accent=page(3)
draw(d,64,180,"Una guerra\nin famiglia",92,serif,fg)
draw(d,64,460,"Yuri Orlov",58,bold,accent)
draw(d,64,552,"Si è in gran parte ritirato dagli affari.\nVive in Svizzera.",43,sans,fg)
d.line((64,720,1016,720),fill="#b1ada1",width=2)
draw(d,64,775,"Anton Orlov",58,bold,accent)
draw(d,64,865,"Il figlio, interpretato da Skarsgård,\ncomanda un esercito privato e vuole\nscalzare il padre.",43,sans,fg)
save(im,3)
im,d,fg,accent=page(4,True)
draw(d,64,179,"Quando esce",96,serif,fg)
draw(d,64,405,"21 gennaio",104,bold,accent)
draw(d,64,550,"2027 · nelle sale italiane",45,sans,fg)
d.line((64,680,1016,680),fill="#8b8880",width=2)
draw(d,64,744,"Non solo una rivalità",63,serif,fg)
draw(d,64,846,"Il sequel sposta il racconto nel mondo\nsuccessivo all’11 settembre 2001,\nquando le compagnie militari private\nassumono un ruolo crescente.",42,sans,fg)
draw(d,64,1105,"Distribuzione italiana: Eagle Pictures.",34,sans,fg)
save(im,4)
