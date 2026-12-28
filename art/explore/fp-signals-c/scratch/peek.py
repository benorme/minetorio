"""My own looks: a junction with several of each, from above, at eye level, by day and night.
    python3 art/explore/fp-signals-c/scratch/peek.py [close] [junction] [far]"""
import sys; from pathlib import Path
R0=Path(__file__).resolve().parents[2]; sys.dont_write_bytecode=True; sys.path.insert(0,str(R0/"_shared2"))
import present as P, render as R
from PIL import Image
D=R0.parents[1]/"local/art-directions/fp-signals-c"
lib=P.load("fp-signals-c")
want=sys.argv[1:] or ["close","junction","far"]
S,C="rail-signal","rail-chain-signal"

def sheet(ims,name,wd=2100):
    x=y=rh=0; out=Image.new("RGB",(wd,12000),(185,188,190))
    for i in ims:
        i=i.convert("RGB")
        if x and x+i.width>wd: x=0;y+=rh+10;rh=0
        out.paste(i,(x,y)); x+=i.width+10; rh=max(rh,i.height)
    out.crop((0,0,wd,y+rh)).save(D/name); print(D/name)

def eye(pl,spec,w,h,night=False,reach=48):
    c=R.Canvas(w,h,(*P.SKY,255),persp=True); sw,sd=pl.size
    x,z,yaw,pitch,*ht=spec
    qs=P.group(lib,pl.items)+pl.extra+P.ground_quads(lib,pl.key+"e",pl.kind,-reach,-reach,sw+reach,sd+reach,dark=pl.dark)
    c.quads(lib,R.Eye(w,h,pos=(x*16,(ht[0] if ht else 1.6)*8,z*16),yaw=yaw,pitch=pitch,fov=70),qs)
    return c.night((40,40,60)) if night else c.image()

def topdown(pl,s,box,night=False):
    x0,z0,x1,z1=box
    c=R.Canvas(int((x1-x0)*16*s),int((z1-z0)*16*s)); cam=R.top(s).to(-x0*16*s,-z0*16*s)
    c.quads(lib,cam,P.ground_quads(lib,pl.key,pl.kind,0,0,*pl.size,dark=pl.dark)+pl.extra+P.group(lib,pl.items))
    return c.night((40,40,60)) if night else c.image(P.GRASS)

def isos(pl,k,box=None,night=False):
    im=pl.iso(k); return im.crop(box) if box else im

if "close" in want:
    its=[(S,(1+i*2,1),0,i,None) for i in range(3)]+[(C,(8+i*2,1),0,i,None) for i in range(3)]
    pl=P.Place(lib,"q",(15,4),lambda x,z:"grass",its,[(6.7,2)])
    ims=[pl.iso(4).resize((2100,int(2100*pl.iso(4).height/pl.iso(4).width)))]
    ims+=[eye(pl,(4.6,4.2,-22,10),1040,640),eye(pl,(10.6,4.4,5,10),1040,640),eye(pl,(8.6,-.9,150,12),1040,640),eye(pl,(9,3.4,62,14),1040,640)]
    qs=P.group(lib,pl.items); i2=R.render(lib,R.iso(3),qs)[0]
    ims+=[Image.composite(Image.new("RGB",i2.size,(0,0,0)),Image.new("RGB",i2.size,(185,188,190)),i2.getchannel("A")), topdown(pl,6,(0,.5,15,2.5))]
    sheet(ims,"peek-close.png")

# a junction: two lines north and south cross two east and west
J=[("straight-rail",(x,z),0,0,None) for x in (10,15) for z in range(0,24,2) if z not in (10,14)]
J+=[("straight-rail",(x,z),4,0,None) for z in (10,14) for x in range(0,28,2)]
sig=[ # northbound line x 15: signals on its right (east); southbound x 10: on its west
 (C,(17,17),0,0),(S,(17,8),0,1),(S,(17,3),0,2),(S,(17,21),0,0),
 (C,(9,8),8,2),(S,(9,17),8,0),(S,(9,21),8,1),(S,(9,3),8,0),
 # eastbound z 14: on its south; westbound z 10: on its north
 (C,(8,16),4,2),(S,(18,16),4,0),(S,(23,16),4,2),(S,(3,16),4,2),
 (C,(18,9),12,1),(S,(8,9),12,0),(S,(3,9),12,2),(C,(23,9),12,0)]
J+=[(n,at,d,s,None) for n,at,d,s in sig]+[("locomotive",(15,18),0,0,None),("cargo-wagon",(21,14),4,0,None),("locomotive",(2,10),12,0,None),("cargo-wagon",(8,10),12,0,None)]
if {"junction","far","picture"}&set(want):
    jl=P.Place(lib,"j",(28,24),lambda x,z:"stone" if 9<=x<18 or 9<=z<17 else "grass",J,[(20.2,17.6),(6.6,18.2)])
if "junction" in want:
    ims=[topdown(jl,2,(4,4,26,22)),topdown(jl,2,(4,4,26,22),True),jl.iso(2).resize((2100,int(2100*jl.iso(2).height/jl.iso(2).width)),Image.BOX)]
    for v in ((18.6,20.5,-28,4),(17.6,23.4,-6,3),(6.2,18.2,60,6),(16,21,0,-6,4.6),(20.5,8,250,5)):
        ims+=[eye(jl,v,1040,600),eye(jl,v,1040,600,True)]
    sheet(ims,"peek-junction.png")
if "far" in want:
    a=topdown(jl,1,(0,0,28,24)); b=topdown(jl,1,(0,0,28,24),True)
    c=topdown(jl,.5,(0,0,28,24)); d=topdown(jl,.5,(0,0,28,24),True)
    sheet([a,b,c,d,c.resize((c.width*3,c.height*3),0),d.resize((d.width*3,d.height*3),0),
           eye(jl,(-4,34,42,-22,12),1040,600),eye(jl,(-4,34,42,-22,12),1040,600,True)],"peek-far.png")
if "picture" in want:                                            # one tidy picture for the review sheet
    W,H,G=1395,760,10
    a=[eye(jl,v,W,H,n) for v,n in (((18.9,20.9,-30,3),False),((20.8,8.2,248,3),True))]
    b=[topdown(jl,3,(6,6.5,21.5,18)).resize((W,int(W*11.5/15.5)),Image.LANCZOS),topdown(jl,3,(6,6.5,21.5,18),True).resize((W,int(W*11.5/15.5)),Image.LANCZOS)]
    out=Image.new("RGB",(W*2+G,H+G+b[0].height),(185,188,190))
    for i in (0,1): out.paste(a[i],(i*(W+G),0)); out.paste(b[i],(i*(W+G),H+G))
    (D/"sheets").mkdir(exist_ok=True); out.save(D/"sheets/junction.png"); print(D/"sheets/junction.png",out.size)
