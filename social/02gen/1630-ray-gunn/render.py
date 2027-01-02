from PIL import Image, ImageDraw, ImageFont, ImageOps
from pathlib import Path
import hashlib, json
p=Path("social/02gen/1630-ray-gunn")
src=Path("foto/notizie/d3f37d9720d8a9447778.webp")
raw=src.read_bytes()
assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="2630752cb8dbae567f63a5c359383fdf3a875672"
pic=Image.open(src).convert("RGB")
W,H=1080,1350
ink="#181615"; cream="#F5EBDD"; rose="#8B3443"; soft="#C7BBAA"; darkrose="#D68C99"
def font(size, serif=True, bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVu"+("Serif" if serif else "Sans")+("-Bold" if bold else "")+".ttf",size)
def tx(d,xy,s,size,color,serif=True,bold=False):
    f=font(size,serif,bold)
    assert d.textlength(s,font=f)<=W-xy[0]-64,(s,d.textlength(s,font=f))
    d.text(xy,s,fill=color,font=f,anchor="lt")
def lines(d,x,y,arr,size,color,serif=True,step=None):
    for i,s in enumerate(arr): tx(d,(x,y+i*(step or size+16)),s,size,color,serif)
def make(i,light=False):
    bg,fg=(cream,ink) if light else (ink,cream)
    im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im)
    tx(d,(68,42),"Anteprima",42,fg)
    d.ellipse((304,76,319,91),fill=rose if light else darkrose)
    tx(d,(770,54),"STREAMING",25,rose if light else darkrose,False,True)
    d.line((68,116,1012,116),fill=soft,width=2)
    tx(d,(964,1285),f"{i}/4",23,ink if light else soft,False)
    return im,d,fg
def save(im,i):
    im.save(p/f"{i:02}.jpg",quality=94,subsampling=0,optimize=True)
im,d,fg=make(1)
im.paste(ImageOps.fit(pic,(1080,790),centering=(.5,.5)),(0,125))
tx(d,(68,934),"Brad Bird, Los Angeles 2012 · foto d’archivio",22,soft,False)
lines(d,68,991,["Ray Gunn, il noir animato","raddoppia su Netflix"],61,cream,step=79)
tx(d,(68,1190),"11 milioni di visualizzazioni in una settimana",31,cream,False)
save(im,1)
im,d,fg=make(2,True)
tx(d,(68,175),"IL DATO",26,rose,False,True)
tx(d,(68,305),"11",275,ink)
tx(d,(78,630),"milioni di visualizzazioni",54,ink)
d.rectangle((78,755,1000,766),fill=rose)
lines(d,78,830,["Dal 21 al 27 dicembre 2026,","nella seconda settimana, il film","ha più che raddoppiato il debutto."],39,ink,False,step=65)
tx(d,(78,1185),"Fonte: classifica settimanale Netflix",23,rose,False)
save(im,2)
im,d,fg=make(3)
tx(d,(68,180),"LA CLASSIFICA",26,darkrose,False,True)
lines(d,68,260,["Quarto tra i film","in lingua inglese"],69,cream,step=90)
for j,(label,val) in enumerate([("Cliff Booth","20,9 M"),("Il Grinch","20,7 M"),("Give Me Some Sugah","19,9 M"),("Ray Gunn","11,0 M")]):
    y=545+j*150
    if j==3: d.rectangle((60,y-23,1018,y+93),fill=rose)
    tx(d,(80,y),label,38,cream,False)
    tx(d,(815,y),val,37,cream,False)
    if j!=3: d.line((80,y+90,1000,y+90),fill="#514944",width=2)
save(im,3)
im,d,fg=make(4,True)
tx(d,(68,175),"IL FILM",26,rose,False,True)
lines(d,68,280,["Un detective,","un futuro rétro"],76,ink,step=100)
d.line((68,535,1012,535),fill=rose,width=4)
lines(d,68,610,["Brad Bird torna all’animazione","con un noir fantascientifico.","Sam Rockwell e Scarlett Johansson","prestano le voci ai protagonisti."],40,ink,False,step=67)
tx(d,(68,1000),"67 Paesi",90,rose)
tx(d,(68,1124),"nella Top 10 settimanale",42,ink,False)
save(im,4)
dig={}
preview=Image.new("RGB",(720,900),ink)
for i in range(1,5):
    q=p/f"{i:02}.jpg"
    with Image.open(q) as im:
        assert im.size==(1080,1350) and im.format=="JPEG"
        preview.paste(im.resize((360,450),Image.Resampling.LANCZOS),(((i-1)%2)*360,((i-1)//2)*450))
    dig[q.name]=hashlib.sha256(q.read_bytes()).hexdigest()
preview.save(p/"preview.jpg",quality=88)
(p/"sha256.json").write_text(json.dumps(dig,sort_keys=True))
