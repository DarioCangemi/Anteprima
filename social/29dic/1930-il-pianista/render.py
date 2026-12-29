import hashlib, pathlib
from PIL import Image, ImageDraw, ImageFont, ImageOps
out=pathlib.Path("social/29dic/1930-il-pianista")
out.mkdir(parents=True,exist_ok=True)
raw=pathlib.Path("foto/notizie/f52b5a5a02ccdf52e0c8.webp").read_bytes()
assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()=="c27ac97212295ec160cb721a30d6bcc64206781a"
import io
photo=ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
cover=ImageOps.fit(photo,(952,605),centering=(.5,.4))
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
draw(d,64,773,"ADRIEN BRODY, BERLINALE 2023 · FOTO D’ARCHIVIO",22,bold,muted)
draw(d,64,828,"Il pianista torna\nal cinema in 4K",80,serif,fg)
draw(d,64,1055,"27 gennaio 2027",46,bold,accent)
draw(d,64,1130,"Per il Giorno della Memoria.",35,sans,fg)
save(im,1)
im,d,fg,accent=page(2,True)
draw(d,64,180,"Una storia vera",94,serif,fg)
draw(d,64,355,"Varsavia",72,bold,accent)
draw(d,64,470,"Władysław Szpilman, pianista e\ncompositore ebreo polacco, sopravvive\nall’occupazione nazista della città.",44,sans,fg)
d.line((64,720,1016,720),fill="#8b8880",width=2)
draw(d,64,790,"2002",105,bold,accent)
draw(d,64,935,"Il film di Roman Polański vince\nla Palma d’oro a Cannes.",46,sans,fg)
save(im,2)
im,d,fg,accent=page(3)
draw(d,64,180,"Dal negativo\noriginale",90,serif,fg)
draw(d,64,465,"35 mm",115,bold,accent)
draw(d,64,635,"Il restauro in 4K parte dal negativo\noriginale della pellicola.",45,sans,fg)
d.line((64,820,1016,820),fill="#b1ada1",width=2)
draw(d,64,875,"STUDIOCANAL e DI Factory",43,bold,fg)
draw(d,64,970,"Supervisione di Paweł Edelman,\ndirettore della fotografia del film.",43,sans,fg)
save(im,3)
im,d,fg,accent=page(4,True)
draw(d,64,180,"Cinema e memoria",82,serif,fg)
draw(d,64,365,"27 gennaio",100,bold,accent)
draw(d,64,520,"Ritorno nelle sale italiane.",46,sans,fg)
d.line((64,650,1016,650),fill="#8b8880",width=2)
draw(d,64,720,"Anche per le scuole",66,serif,fg)
draw(d,64,845,"Sono previste proiezioni mattutine\ndedicate agli studenti, per affrontare\nla memoria della Shoah attraverso\nil cinema.",43,sans,fg)
save(im,4)
