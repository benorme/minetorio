# The three inserters together: at an angle, from a player's eyes, from above.
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=art/explore/_shared2 nice python3 -c "
import present as P
from PIL import Image
lib=P.load('fp-burner-inserter')
K=('burner-inserter','inserter','fast-inserter')
it=[(k,(1+i*2,2),0,0,{'arm_rot':.18}) for i,k in enumerate(K)]
it+=[('burner-inserter',(9+i,2),0,0,{'arm_rot':r}) for i,r in enumerate((0,.5,.1))]
it+=[('transport-belt',(x,1),2,0,None) for x in range(8,13)]
pl=P.Place(lib,'fam',(14,5),lambda x,z:'grass',it,[(0,3)])
a=pl.iso(2).convert('RGB')
es=[pl.eye(dict(pos=(x*16,12.8,z*16),yaw=y,pitch=2,fov=70),1200,675).convert('RGB') for x,z,y in ((3.5,5.8,0),(10.5,5.2,-12))]
t=[Image.open(d+'model-%s.png'%k).convert('RGB').crop((60,1100,1010,2150)).resize((600,663)) for d,k in (('local/art-directions/fp-burner-inserter/sheets/',K[0]),('local/art-directions/bw-field/sheets/',K[1]),('local/art-directions/bw-field/sheets/',K[2]))]
im=Image.new('RGB',(2400,675+663+a.height),(181,185,187))
im.paste(es[0],(0,0)); im.paste(es[1],(1200,0))
for i,x in enumerate(t): im.paste(x,(i*700+100,675))
im.paste(a,(300,1338)); im.save('local/art-directions/fp-burner-inserter/sheets/family.png')
"
