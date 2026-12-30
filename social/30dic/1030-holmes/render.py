import io, hashlib, json, pathlib, urllib.request
from PIL import Image, ImageDraw, ImageFont, ImageOps
P = pathlib.Path("social/30dic/1030-holmes")
ivory="#f2f0e7"; black="#191914"; red="#c51e31"; lightred="#ff6673"; gray="#65645e"
serif="/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf"
sans="/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
bold="/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
def font(p,s): return ImageFont.truetype(p,s)
def txt(d,x,y,s,f,c,maxw=952):
    box=d.textbbox((x,y),s,font=f)
    if box[2]>x+maxw or box[3]>1220: raise ValueError("Text outside layout: "+s)
    d.text((x,y),s,font=f,fill=c)
def lines(d,x,y,ss,f,c,leading,maxw=952):
    for i,s in enumerate(ss): txt(d,x,y+i*leading,s,f,c,maxw)
def base(n,dark=False):
    bg=black if dark else ivory; fg=ivory if dark else black
    im=Image.new("RGB",(1080,1350),bg); d=ImageDraw.Draw(im)
    txt(d,64,43,"Anteprima.",font(serif,57),fg)
    txt(d,825,67,"CINEMA",font(bold,28),lightred if dark else red,maxw=190)
    d.line((64,126,1016,126),fill=fg,width=2)
    d.line((64,1240,1016,1240),fill=fg,width=2)
    d.text((64,1258),"anteprimanews.com",font=font(sans,29),fill=fg)
    d.text((944,1258),f"{n}/4",font=font(bold,29),fill=fg)
    return im,d,fg
url="https://upload.wikimedia.org/wikipedia/commons/4/47/Elizabeth_Holmes_2014_%28cropped_2%29.jpg"
req=urllib.request.Request(url,headers={"User-Agent":"AnteprimaNews/1.0 editorial CC image (anteprimanews.com)"})
with urllib.request.urlopen(req,timeout=40) as r: data=r.read(3000000)
photo=ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
assert photo.size==(593,791),photo.size
im,d,fg=base(1)
im.paste(photo.resize((520,694),Image.Resampling.LANCZOS),(64,154))
lines(d,618,207,["Elizabeth","Holmes,"],font(serif,65),fg,76,maxw=398)
lines(d,618,395,["34 giorni","prima","del carcere"],font(serif,56),red,65,maxw=398)
lines(d,618,660,["Il documentario","di Nathan Fielder","e Lance Oppenheim"],font(sans,32),fg,45,maxw=398)
txt(d,64,865,"ELIZABETH HOLMES, 2014 · FOTO D’ARCHIVIO",font(bold,25),gray)
txt(d,64,940,"You Can See Everything",font(serif,69),fg)
txt(d,64,1044,"Da oggi nelle sale francesi.",font(bold,42),red)
txt(d,64,1118,"30 dicembre 2026",font(sans,34),fg)
im.save(P/"01.jpg",quality=94,subsampling=0)
im,d,fg=base(2,True)
txt(d,64,173,"La premessa",font(serif,96),fg)
txt(d,64,342,"34",font(serif,260),lightred)
txt(d,432,506,"giorni",font(serif,104),fg,maxw=550)
lines(d,64,705,["Prima dell’incarcerazione, Holmes","invita una troupe a documentare","la sua vita privata."],font(sans,48),fg,68)
d.line((64,985,1016,985),fill="#85847c",width=2)
lines(d,64,1030,["La fondatrice di Theranos è stata","condannata per frode."],font(sans,40),fg,55)
im.save(P/"02.jpg",quality=94,subsampling=0)
im,d,fg=base(3)
lines(d,64,175,["Quando il reale","diventa finzione"],font(serif,88),fg,104)
d.line((64,420,1016,420),fill=red,width=5)
lines(d,64,486,["Nel film compare Amanda Seyfried,","che aveva già interpretato Holmes","nella serie The Dropout."],font(sans,46),fg,65)
lines(d,64,800,["Le ricostruzioni mettono in dubbio","l’attendibilità di ciò che vediamo","e il ruolo stesso di chi filma."],font(sans,46),fg,65)
txt(d,64,1120,"Il confine tra documento e messinscena.",font(bold,38),red)
im.save(P/"03.jpg",quality=94,subsampling=0)
im,d,fg=base(4,True)
lines(d,64,175,["Un film che","interroga lo sguardo"],font(serif,83),fg,100)
txt(d,64,435,"174",font(serif,180),lightred)
txt(d,405,533,"minuti",font(serif,83),fg,maxw=600)
lines(d,64,710,["Già presentato al Torino Film Festival","fuori concorso, il film arriva oggi","nelle sale francesi."],font(sans,46),fg,65)
d.line((64,960,1016,960),fill="#85847c",width=2)
lines(d,64,1010,["L’approfondimento completo","su anteprimanews.com."],font(sans,45),fg,58)
im.save(P/"04.jpg",quality=94,subsampling=0)
hashes={}
for j in range(1,5):
    f=P/f"{j:02}.jpg"
    with Image.open(f) as check: assert check.size==(1080,1350) and check.format=="JPEG"; check.verify()
    hashes[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
(P/"sha256.json").write_text(json.dumps(hashes,sort_keys=True))
print("Quattro tavole verificate",json.dumps(hashes))
