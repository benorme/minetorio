import sys; from pathlib import Path
R0=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(R0/"_shared2"))
import present as P, render as R
from PIL import Image, ImageOps
D=R0.parents[1]/"local/art-directions/fp-rail-furniture"
lib=R.Library(D/"models")
items=[("straight-rail",(x,4),4,0,None) for x in range(0,24,2)]+[("locomotive",(10,4),4,0,None),("cargo-wagon",(5,4),4,0,None),("train-stop",(14,6),4,1,None),("rail-signal",(19,6),4,0,None),("rail-chain-signal",(21,6),4,1,None),("rail-signal",(3,6),4,2,None)]
pl=P.Place(lib,"q",(24,12),lambda x,z:"grass",items,[(17.5,7.2)])
W,H=1000,640
ims=[pl.iso(2)]
for x,z,yaw,pitch in ((11.5,8.6,75,8),(18.2,9.5,-20,8),(24,8,-72,8),(14.5,7.7,90,8)):
    ims.append(pl.eye(dict(pos=(x*16,1.6*8,z*16),yaw=yaw,pitch=pitch,fov=70),W,H))
its=[("rail-signal",(i*2,0),0,i,None) for i in range(3)]+[("rail-chain-signal",(6+i*2,0),0,i,None) for i in range(3)]+[("train-stop",(13,0),0,0,None),("train-stop",(16,0),0,1,None)]
q=P.Place(lib,"r",(19,3),lambda x,z:"grass",its,[]); a=q.iso(2); ims.append(a)
qs=[]
for n,at,d,s,_ in its: qs+=R.placed(lib.mesh(n,s),*lib.footprint(n),at,d)
f=R.render(lib,R.Ortho((2,0,0),(0,-2,0),(0,0,1)),qs)[0]; t=R.render(lib,R.top(2),qs)[0]
i2=R.render(lib,R.iso(2),qs)[0]
ims+=[t,f,Image.composite(Image.new("RGB",i2.size,(0,0,0)),Image.new("RGB",i2.size,(185,188,190)),i2.getchannel("A"))]
ims=[(Image.alpha_composite(Image.new("RGBA",i.size,(185,188,190,255)),i) if i.mode=="RGBA" else i).convert("RGB") for i in ims]
wd=max(2016,ims[0].width); y=0; out=Image.new("RGB",(wd,9000),(185,188,190))
x=0;rh=0
for i in ims:
    if x+i.width>wd: x=0;y+=rh+10;rh=0
    out.paste(i,(x,y)); x+=i.width+10; rh=max(rh,i.height)
out.crop((0,0,wd,y+rh)).save(D/"peek.png")
