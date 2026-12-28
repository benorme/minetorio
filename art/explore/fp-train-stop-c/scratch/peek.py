"""Contact sheet: beside a train on the approved rail, from above, from the ground, at night.
   python3 peek.py [train slug]"""
import sys; from pathlib import Path
R0=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(R0/"_shared2"))
sys.dont_write_bytecode=True
import present as P, render as R
from PIL import Image
OUT=R0.parents[1]/"local/art-directions"
D=OUT/"fp-train-stop-c"
lib=R.Library(D/"models")
def place(sh,pos_x=14):
    items=[("straight-rail",(x,4),4,0,None) for x in range(0,24,2)]+[("locomotive",(9.5 if pos_x<12 else 3.4,4),4,0,None),*([("cargo-wagon",(3.5,4),4,0,None),("cargo-wagon",(-2,4),4,0,None)] if pos_x<12 else []),("train-stop",(pos_x,6),4,sh,None)]
    return P.Place(lib,"q%d%d"%(sh,pos_x),(24,12),lambda x,z:"stone" if 3<=z<=8 else "grass",items,[(pos_x+3.4,8.4),(pos_x+4.6,3.2)])
W,H=1000,640
def eye(pl,x,z,yaw,pitch,night=False,y=1.6):
    spec=dict(pos=(x*16,y*8,z*16),yaw=yaw,pitch=pitch,fov=70)
    lb=pl.lib; c=R.Canvas(W,H,(*P.SKY,255),persp=True); sw,sd=pl.size
    qs=P.group(lb,pl.items)+pl.extra+P.ground_quads(lb,pl.key+"e",pl.kind,-48,-48,sw+48,sd+48,dark=pl.dark)
    c.quads(lb,R.Eye(W,H,**spec),qs)
    return c.night(P.SKY) if night else c.image()
def top(pl,night=False,s=2):
    lb=pl.lib; cam=R.top(s); sw,sd=pl.size
    qs=P.ground_quads(lb,pl.key,pl.kind,0,0,sw,sd,dark=pl.dark)+P.group(lb,pl.items)
    x0,y0,x1,y1=R.bounds(cam,qs); c=R.Canvas(x1-x0,y1-y0).quads(lb,cam.to(-x0,-y0),qs)
    return c.night((90,120,60)) if night else c.image((90,120,60))
if __name__=="__main__":
    a,b=place(1),place(0,6)
    c=place(1,3)
    ims=[a.iso(2),eye(c,8.9,9.6,-62,10),eye(b,11.2,9.8,-62,10),eye(c,1.6,2.0,122,8),eye(a,9.0,5.0,82,2,y=2.9),eye(c,8.9,9.6,-62,10,True),eye(c,1.6,2.0,122,8,True),eye(a,22.5,11.6,-62,2),top(a),top(a,True)]
    wd=2030; x=y=rh=0; out=Image.new("RGB",(wd,9000),(185,188,190))
    for i in ims:
        if x+i.width>wd and x: x=0;y+=rh+10;rh=0
        out.paste(i.convert("RGB"),(x,y)); x+=i.width+10; rh=max(rh,i.height)
    out.crop((0,0,wd,y+rh)).save(D/"peek.png")
