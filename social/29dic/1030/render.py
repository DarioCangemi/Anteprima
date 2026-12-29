import math, random, subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
out=Path(sys.argv[1] if len(sys.argv)>1 else '.'); out.mkdir(parents=True,exist_ok=True)
W,H,FPS=720,1280,24
iv=(244,234,216); red=(216,65,58)
ser='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'; sans='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
fonts={k:ImageFont.truetype(f,s) for k,f,s in [('brand',bold,24),('small',sans,21),('title',ser,49),('body',sans,27),('tag',bold,22)]}
rng=np.random.default_rng(42); yy,xx=np.mgrid[:H,:W]; X=xx-360; Y=yy-560; R=np.sqrt(X*X+Y*Y); A=np.arctan2(Y,X)
noise=rng.normal(0,1,(H,W)); vign=np.clip(1-0.60*np.sqrt(((xx-360)/550)**2+((yy-580)/950)**2),0.2,1)
base=np.stack([12+noise*1.6,15+noise*1.6,22+noise*1.6],-1); base*=vign[:,:,None]
space=Image.fromarray(np.uint8(np.clip(base,0,255))); d=ImageDraw.Draw(space); random.seed(17)
for i in range(150):
 x=random.randint(20,700); y=random.randint(250,900); b=random.randint(38,140); d.ellipse((x,y,x+1,y+1),fill=(b,b,b))
r=226; z=np.sqrt(np.clip(1-(R/r)**2,0,1)); light=np.clip(0.52*z-0.34*X/r-0.23*Y/r+0.38,0,1)
tex=12*np.sin(X/17+np.sin(Y/24)*2)+8*np.cos(Y/10+np.sin(X/29))+noise*7
for cx,cy,rad in [(-70,-45,52),(74,30,39),(-105,90,25),(53,-100,24),(118,-55,19),(-14,62,18)]:
 dist=np.sqrt((X-cx)**2+(Y-cy)**2);tex-=25*np.exp(-(dist/(rad*.75))**2);tex+=12*np.exp(-((dist-rad)/(rad*.15))**2)
val=np.clip((162+tex)*light+28,0,230); moon=np.stack([val*1.09,val*1.04,val*.94],-1)
sp=np.asarray(space).copy(); mask=R<=r; sp[mask]=np.uint8(np.clip(moon[mask],0,255)); moonim=Image.fromarray(sp)
base=np.stack([26+noise*2,22+noise*2,19+noise*2],-1);base*=vign[:,:,None]; vinyl=Image.fromarray(np.uint8(np.clip(base,0,255)))
grooves=12+4*np.sin(R*1.9)+3*np.sin(R*.53)+22*np.maximum(0,np.cos(2*A+R*.009))**11+noise*1.6
v=np.stack([grooves*1.10,grooves*1.03,grooves],-1); va=np.asarray(vinyl).copy();va[mask]=np.uint8(np.clip(v[mask],0,255));vinyl=Image.fromarray(va);d=ImageDraw.Draw(vinyl);d.ellipse((360-r,560-r,360+r,560+r),outline=(93,81,68),width=2)
label=Image.new('RGBA',(178,178)); d=ImageDraw.Draw(label);d.ellipse((1,1,176,176),fill=(174,54,46),outline=(226,183,148),width=2);d.ellipse((15,15,162,162),outline=(222,137,111),width=1);d.text((89,52),'A / 01',font=fonts['tag'],anchor='mm',fill=iv);d.line((32,115,146,115),fill=iv,width=1);d.ellipse((84,84,94,94),fill=(16,15,14))
def frame(t):
 ismoon=t<2.1 or 5.2<=t<6.45
 im=(moonim if ismoon else vinyl).copy()
 if not ismoon: im.paste(label.rotate(-t*200,resample=Image.Resampling.BICUBIC),(271,471),label.rotate(-t*200,resample=Image.Resampling.BICUBIC))
 d=ImageDraw.Draw(im);d.rectangle((48,126,56,155),fill=red);d.text((70,140),'ANTEPRIMA',font=fonts['brand'],fill=iv,anchor='lm');d.text((666,140),'DENTRO LA SCENA',font=fonts['small'],fill=iv,anchor='rm');d.line((48,177,672,177),fill=(82,73,64),width=1)
 if t<5.2: top=['Guarda il centro.','Non il resto.']; low='Due immagini. Un taglio.'
 elif t<8.5: top=['La forma resta.','Il mondo cambia.'];low='MATCH CUT  /  raccordo grafico'
 elif t<12.5: top=['Kubrick fece lo stesso','con osso e astronave.'];low='2001: ODISSEA NELLO SPAZIO  ·  1968'
 else: top=['Un taglio può','raccontare secoli.'];low='Segui Dentro la scena.'
 for i,s in enumerate(top):d.text((48,211+i*58),s,font=fonts['title'],fill=iv)
 d.line((48,880,672,880),fill=(113,94,81),width=1);d.text((48,910),low,font=fonts['body'] if len(low)<38 else fonts['small'],fill=iv);d.rectangle((48,967,672,970),fill=(68,59,53));d.rectangle((48,967,48+int(624*t/15),970),fill=red)
 return im
rate=44100; tt=np.arange(rate*15)/rate; audio=.022*np.sin(2*np.pi*110*tt)+.012*np.sin(2*np.pi*164.81*tt)
for at in [0,2.1,5.2,6.45,8.5,12.5]:
 q=tt-at; env=np.where(q>=0,np.exp(-np.maximum(q,0)*5)*(1-np.exp(-np.maximum(q,0)*100)),0);audio+=.08*env*(np.sin(2*np.pi*440*q)+.25*np.sin(2*np.pi*660*q))
audio*=np.minimum(1,tt*5)*np.minimum(1,(15-tt)*4)
with wave.open(str(out/'sound.wav'),'wb') as w:w.setparams((1,2,rate,0,'NONE','not compressed'));w.writeframes(np.int16(np.clip(audio,-1,1)*32767).tobytes())
cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',str(out/'sound.wav'),'-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','96k','-movflags','+faststart','-shortest',str(out/'Match-cut.mp4')]
p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
for n in range(15*FPS):p.stdin.write(frame(n/FPS).tobytes())
p.stdin.close();assert p.wait()==0
frame(0).save(out/'cover.jpg',quality=94);frame(3).save(out/'preview-vinyl.jpg',quality=90);frame(10).save(out/'preview-text.jpg',quality=90)
