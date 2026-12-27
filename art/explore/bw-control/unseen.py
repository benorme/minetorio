"""Which faces does nobody see? Casts rays from every quad of an exported model
to the open air above the ground and writes the least visible to unseen.json;
`prune` in shapes.py leaves those out when the model is next built.

    python3 art/explore/bw-control/unseen.py <model> <quads to keep>

Build the model without its entry in unseen.json first."""
import json,sys,math,random
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE.parent/"_shared2")]
from kit.model import spin,DIRS
from PIL import Image
n,keep=sys.argv[1],int(sys.argv[2])
D="local/art-directions/%s/models/"%HERE.name
m=json.load(open(D+n+".json")); im=Image.open(D+n+".png").convert("RGBA"); px=im.load()
Q=[]
for p in m["parts"]:
  for bi,b in enumerate(p["boxes"]):
    lo,hi=b["from"],b["to"]; r=b.get("rotation")
    rot=(tuple(r["axis"]),r["angle"],tuple(r["origin"])) if r else None
    for d,uv in b["faces"].items():
      nn,ua,us,va,vs=DIRS[d]; ax=3-ua-va
      o=[0,0,0]; o[ax]=hi[ax] if nn[ax]>0 else lo[ax]; o[ua]=lo[ua] if us>0 else hi[ua]; o[va]=lo[va] if vs>0 else hi[va]
      a=o[:]; a[ua]=hi[ua] if us>0 else lo[ua]; c=o[:]; c[va]=hi[va] if vs>0 else lo[va]
      if rot: o,a,c=(spin(v,rot) for v in (o,a,c))
      W,H=uv[2]-uv[0],uv[3]-uv[1]
      U=[(a[k]-o[k])/W for k in range(3)];V=[(c[k]-o[k])/H for k in range(3)]
      N=(U[1]*V[2]-U[2]*V[1],U[2]*V[0]-U[0]*V[2],U[0]*V[1]-U[1]*V[0]); N=tuple(-x for x in N)
      # opacity map
      op=[[px[uv[0]+i,uv[1]+j][3]>0 for i in range(W)] for j in range(H)]
      Q.append((o,U,V,N,W,H,op,p["name"],bi,d,lo,hi,rot))
random.seed(1)
def hit(P,R,me):
  for k,(o,U,V,N,W,H,op,*_) in enumerate(Q):
    if k==me: continue
    dn=R[0]*N[0]+R[1]*N[1]+R[2]*N[2]
    if abs(dn)<1e-9: continue
    t=((o[0]-P[0])*N[0]+(o[1]-P[1])*N[1]+(o[2]-P[2])*N[2])/dn
    if t<=.02: continue
    q=(P[0]+R[0]*t-o[0],P[1]+R[1]*t-o[1],P[2]+R[2]*t-o[2])
    u=q[0]*U[0]+q[1]*U[1]+q[2]*U[2]
    if not 0<=u<W: continue
    v=q[0]*V[0]+q[1]*V[1]+q[2]*V[2]
    if not 0<=v<H: continue
    if op[int(v)][int(u)]: return True
  return False
bad=[]
for k,(o,U,V,N,W,H,op,pn,bi,d,lo,hi,rot) in enumerate(Q):
  cells=[(i,j) for j in range(H) for i in range(W) if op[j][i]]
  seen=0
  for s in range(400):
    i,j=random.choice(cells); u,v=i+random.random(),j+random.random()
    P=[o[c]+U[c]*u+V[c]*v+N[c]*.02 for c in range(3)]
    while 1:
      R=[random.gauss(0,1) for _ in range(3)]; L=math.sqrt(sum(x*x for x in R)); R=[x/L for x in R]
      if R[0]*N[0]+R[1]*N[1]+R[2]*N[2]<0: R=[-x for x in R]
      if R[1]>-.45: break           # eye is above the ground, so only shallow rays go down
      if N[1]<-.95: R=None;break
    if R is None or (R[1]<0 and P[1]/-R[1]<20): continue
    if not hit(P,R,k): seen+=1
  bad.append((round(seen*len(cells)/400,2),pn,lo,hi,[round(x,3) for x in (*rot[0],rot[1],*rot[2])] if rot else None,d,seen/400))
bad.sort(key=lambda b:b[0])
drop=bad[:max(0,len(Q)-keep)]
print(n,len(Q),"->",len(Q)-len(drop),"; the last one dropped shows %.1f texels, mean over all directions"%drop[-1][0])
for b in drop[-12:]: print(*b)
f=HERE/"unseen.json"; j=json.loads(f.read_text()) if f.exists() else {}
j[n]=[list(b[1:6]) for b in drop]
f.write_text("{\n"+",\n".join(json.dumps(k)+": [\n"+",\n".join(" "+json.dumps(r) for r in v)+"]" for k,v in sorted(j.items()))+"\n}\n")
