"""Small shot check renders for continuity, composition and typography."""
from picture import *
items=[]
for i,ts in [(0,[.4,1.3,4.2]),(1,[.5,2.1,4.88]),(2,[.8,2.6,4.4]),(3,[.9,1.9,2.8]),(4,[1.11,2.15,2.69]),(6,[.45,.99,3.0])]:
    for t in ts:
        a=frame(i,round(t*fps))
        items.append(cv.resize(a,(512,288),interpolation=cv.INTER_AREA))
cv.imwrite('output/shots.jpg',np.vstack([np.hstack(items[i:i+3]) for i in range(0,len(items),3)]),[cv.IMWRITE_JPEG_QUALITY,96])
