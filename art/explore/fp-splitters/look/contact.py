import sys
from PIL import Image
D="local/art-directions/fp-splitters/sheets/"
a=[Image.open(D+"model-%s.png"%k).convert("RGB") for k in ("splitter","fast-splitter","express-splitter","turbo-splitter")]
print(a[0].size)
w,h=a[0].size
im=Image.new("RGB",(w*2,h*2))
for i,x in enumerate(a): im.paste(x,(i%2*w,i//2*h))
im.save(D+"../contact.png")
