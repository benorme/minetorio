import sys, math
sys.argv=['x']; sys.path.insert(0,'art/explore/fp-rocket-silo/tools')
from look import *
from PIL import ImageStat
qs=lib.mesh('rocket-silo-rocket')
for q in qs:
    p,u,v,w,h,ref,uv,glow,ao=q
    if h==78 and w==18:
        n=R.cross(u,v); L=math.sqrt(R.dot(n,n)); n=[-c/L for c in n]
        im=lib.texture(ref)[0].crop(uv).convert('L')
        print("%5.0f"%math.degrees(math.atan2(n[0],n[2])), round(ImageStat.Stat(im).mean[0]), R.shade(n), round(ImageStat.Stat(im).mean[0]*R.shade(n)), ao and round(sum(ao[2])/len(ao[2])))
