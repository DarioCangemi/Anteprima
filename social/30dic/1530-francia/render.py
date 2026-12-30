from PIL import Image, ImageDraw, ImageFont, ImageOps
from pathlib import Path
import subprocess, hashlib
P=Path('social/30dic/1530-francia')
photo=Path('foto/notizie/7c16581fcb2962047ec9.webp')
assert subprocess.check_output(['git','hash-object',str(photo)],text=True).strip()=='ded7c619f62cd6aa34ef7d6dd5be2ec86e7c5af0'
iv='#f2efe6'; ink='#191914'; red='#bf1b2c'; coral='#ef5260'
def font(size, serif=False, bold=False):
    fam='liberation2/LiberationSerif-Bold.ttf' if serif else ('dejavu/DejaVuSans-Bold.ttf' if bold else 'dejavu/DejaVuSans.ttf')
    return ImageFont.truetype('/usr/share/fonts/truetype/'+fam,size)
def page(i,dark=False):
    fg=iv if dark else ink
    im=Image.new('RGB',(1080,1350),ink if dark else iv); d=ImageDraw.Draw(im)
    d.text((64,45),'Anteprima.',font=font(54,True),fill=fg)
    d.text((760,69),'INDUSTRIA',font=font(27,bold=True),fill=coral if dark else red)
    d.line((64,127,1016,127),fill=fg,width=2)
    d.line((64,1240,1016,1240),fill=fg,width=2)
    d.text((64,1260),'anteprimanews.com',font=font(25),fill=fg)
    d.text((940,1260),f'{i}/4',font=font(25,bold=True),fill=fg)
    return im,d,fg
def txt(d,x,y,s,size,fg,serif=False,bold=False,spacing=12):
    f=font(size,serif,bold); box=d.multiline_textbbox((x,y),s,font=f,spacing=spacing)
    assert box[2]<=1017 and box[3]<=1225,(s,box)
    d.multiline_text((x,y),s,font=f,fill=fg,spacing=spacing)
def save(im,i):
    target=P/f'{i:02}.jpg'; im.save(target,quality=94,subsampling=0)
    with Image.open(target) as check: assert check.size==(1080,1350); check.verify()
im,d,fg=page(1)
with Image.open(photo) as src: im.paste(ImageOps.fit(src.convert('RGB'),(952,590)),(64,154))
txt(d,64,758,'SALA CINEMATOGRAFICA · FOTO DI CONTESTO',20,'#605e58',bold=True)
txt(d,64,810,'La Francia torna\nal cinema',77,fg,serif=True,spacing=0)
txt(d,64,1010,'189,8 milioni di ingressi',45,red,bold=True)
txt(d,64,1083,'Il miglior risultato dal 2019.',36,fg)
save(im,1)
im,d,fg=page(2,True)
txt(d,64,170,'Il ritorno\ndel pubblico',92,fg,serif=True,spacing=0)
txt(d,64,430,'Ingressi annuali (milioni)',35,fg)
for i,(year,v,label) in enumerate([('2025',159.7,'159,7'),('2026',189.8,'189,8')]):
    y=545+i*218
    txt(d,64,y,year,40,fg,bold=True)
    txt(d,765,y,label,40,fg,bold=True)
    d.rounded_rectangle((64,y+70,1016,y+128),radius=8,fill='#3c3b35')
    d.rounded_rectangle((64,y+70,64+int(952*v/189.8),y+128),radius=8,fill=coral if i else '#a9a69a')
txt(d,64,1030,'+18,9% sul 2025',57,coral,bold=True)
txt(d,64,1140,'Stime CNC, dati al 28 dicembre.',30,fg)
save(im,2)
im,d,fg=page(3)
txt(d,64,170,'I film francesi\nrestano centrali',82,fg,serif=True,spacing=1)
txt(d,64,446,'40,5%',126,red,bold=True)
txt(d,64,610,'La quota di mercato\ndelle produzioni nazionali.',42,fg)
d.line((64,790,1016,790),fill='#b5b0a5',width=2)
txt(d,64,845,'76 milioni',94,red,bold=True)
txt(d,64,990,'Gli ingressi per i film francesi.',39,fg)
txt(d,64,1140,'Fonte: CNC · 30 dicembre 2026',29,fg)
save(im,3)
im,d,fg=page(4,True)
txt(d,64,175,'Chi ha riportato\nil pubblico in sala?',76,fg,serif=True,spacing=4)
txt(d,64,435,'01',57,coral,bold=True)
txt(d,64,510,'Spider-Man: Brand New Day',55,fg,serif=True)
d.line((64,635,1016,635),fill='#77756b',width=2)
txt(d,64,680,'02',57,coral,bold=True)
txt(d,64,755,'L’Odissea',65,fg,serif=True)
d.line((64,900,1016,900),fill='#77756b',width=2)
txt(d,64,965,'Due grandi produzioni in vetta,\nma il cinema nazionale vale\noltre quattro biglietti su dieci.',39,fg,spacing=12)
save(im,4)
(P/'sha256.txt').write_text(''.join(f'{hashlib.sha256((P/f"{i:02}.jpg").read_bytes()).hexdigest()}  {i:02}.jpg\n' for i in range(1,5)))
