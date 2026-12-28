"""Close crops: near.py shape out.png  -> iso from four corners x5, east side and south side elevations."""
import sys; from pathlib import Path
R0=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(R0/"_shared2")); sys.dont_write_bytecode=True
import render as R
from PIL import Image
D=R0.parents[1]/"local/art-directions/fp-train-stop-c"
lib=R.Library(D/"models"); out=[]
def shot(cam,sh,d=0,mask=False):
    q=R.placed(lib.mesh("train-stop",sh),2,2,(0,0),d); i=R.render(lib,cam,q)[0]
    bg=Image.new("RGB",i.size,(185,188,190))
    return Image.composite(Image.new("RGB",i.size),bg,i.getchannel("A")) if mask else (bg.paste(i,(0,0),i) or bg)
k=6
side=lambda s:R.Ortho((0,0,-s),(0,-s,0),(1,0,0))        # from the east
west=lambda s:R.Ortho((0,0,s),(0,-s,0),(-1,0,0))
out=[shot(R.iso(k),0),shot(R.iso(k),1),shot(R.iso(k),1,8),shot(side(k*2),0),shot(side(k*2),1),shot(west(k*2),1),shot(west(k*2),0),shot(R.iso(3),0,0,True),shot(side(6),0,0,True),shot(R.top(6),0),shot(R.top(6),0,0,True)]
wd=2400;x=y=rh=0;im=Image.new("RGB",(wd,9000),(185,188,190))
for i in out:
    if x and x+i.width>wd: x=0;y+=rh+16;rh=0
    im.paste(i,(x,y)); x+=i.width+16; rh=max(rh,i.height)
im.crop((0,0,wd,y+rh)).save(D/"near.png")
