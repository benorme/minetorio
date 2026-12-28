import sys, shutil
sys.dont_write_bytecode=True
sys.path.insert(0,"art/explore/_shared2")
import present as P
from PIL import Image
S=P.OUT/"fp-splitters"
for k in ("fast","turbo"):
    for f in (P.OUT/"fp-belt-tiers/models").glob(k+"-transport-belt*"): shutil.copyfile(f,S/"models"/f.name)
lib=P.load("fp-splitters")
ks=["","fast-","express-","turbo-"]
it=[]
for i,k in enumerate(ks):
    x=1+3*i
    for z in range(5):
        if z!=2:
            it+=[(k+"transport-belt",(x+j,z+1),0,0,None) for j in (0,1)]
    it.append((k+"splitter",(x,3),0,0,None))
pl=P.Place(lib,"look",(13,7),lambda x,z:"grass",it,[(3.5,5)])
a=pl.iso(2)
b=pl.eye(dict(pos=(3.4*16,1.6*8,6.6*16),yaw=20,pitch=-12),1300,700)
c=pl.eye(dict(pos=(6.5*16,5.0*16,7.5*16),yaw=0,pitch=-52),1300,700)
W=max(a.width,2610)
im=Image.new("RGB",(W,a.height+710)); im.paste(a.convert("RGB"),(0,0)); im.paste(b.convert("RGB"),(0,a.height+10)); im.paste(c.convert("RGB"),(1310,a.height+10))
im.save(S/"sheets/with-belts.png"); print(im.size)
for f in S.glob("models/fast-transport*"): f.unlink()
for f in S.glob("models/turbo-transport*"): f.unlink()
