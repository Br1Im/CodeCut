"""Parametric optic field. Position and tangent evaluated in continuous coordinates."""
import numpy as np, cv2 as cv
from math import sin,cos,pi
from functools import lru_cache

@lru_cache(maxsize=1)
def tracks():
    rng=np.random.default_rng(128)
    return [(rng.uniform(-1,1),rng.uniform(0,2*pi),rng.uniform(-1,1),rng.uniform(0,1),rng.uniform(.24,.43)) for _ in range(58)]

def draw(a,t,u,flare,glow,smooth,ice,warm):
    # Low-frequency depth drift only. No temporal jitter or coordinate snapping.
    h,w=a.shape[:2];U=smooth(u)
    x=np.arange(-380,w+390,10,dtype=float);q=x/w
    path1=477+225*(q-.33)+146*np.sin(q*4.86+4.41)
    path2=505-312*(q-.5)+118*np.sin(q*5.29-.38)
    middle=path1*(1-U)+path2*U+63*np.sin(2.49*q-.97*t)
    spread=.53+.57*np.sin(3.38*q+1.93*u+.5)**2
    pts=[];flares=[]
    def stroke(dst,coords,color,width):
        cv.polylines(dst,[coords],False,color,width,cv.LINE_AA,8)
    def rgb(vec,scale):
        return tuple(max(0,min(255,round(k*scale))) for k in vec)
    for k,(ny,phi,tilt,z,v) in enumerate(tracks()):
        y=middle+(ny*258+114*np.sin((q+.055*t)*4.18+phi)+tilt*175*(q-.5))*spread
        # Depth groups: diffuse backlighting, sharp body and soft foreground rim.
        depth=0 if k<22 else (1 if k<53 else 2)
        gold=(k in [8,17,28,30,44,55])
        main=k in [24,30,36,47,51]
        c=np.rint(np.column_stack((x,y))*256).astype('int32')
        pts.append((depth,main,gold,z,c,phi,v,y,k))
    for depth in range(3):
        layer=np.zeros_like(a) if depth!=1 else a
        for d,main,gold,z,c,phi,v,y,k in pts:
            if depth!=d:continue
            base=(132,168,242) if gold else (255,171,87)
            fac=(.32+.54*z)*(.68+.20*cos(.87*t+phi))
            if depth==0:fac*=.61
            if depth==2:fac*=.48
            wide=9 if main else (5 if depth==2 else (3 if z>.53 else 1))
            if main:
                stroke(layer,c,rgb(base,fac*.27),wide+2)
                stroke(layer,c+np.int32([0,-3*256]),rgb(base,fac*1.14),1)
                stroke(layer,c+np.int32([0,2*256]),rgb(base,fac*.97),1)
                stroke(layer,c,rgb(base,fac*.54),2)
            else:
                stroke(layer,c,rgb(base,fac),wide)
            # Every pulse enters above overscan and exits below it. The tip is
            # never rounded to the source polyline's 10-pixel control spacing.
            rate=v if depth!=2 else .48
            at=((t*rate+phi/(2*pi))%1.54)-.23
            L=at*w
            if L < -240 or L > w+318:continue
            eta=np.linspace(0,1,39)
            xa=L-(115+z*168)*eta
            ya=np.interp(xa,x,y)
            p=np.rint(np.column_stack((xa,ya))*256).astype('int32')
            tint=(148,211,255) if gold else (255,220,146)
            rest=np.array(rgb(base,fac if not main else .44*fac))
            peak=np.array(tint)*(.78+.18*z)
            for n in range(19):
                a0=n/18
                color=tuple((rest+(peak-rest)*a0**1.45).astype(int).tolist())
                stroke(layer,p[(18-n)*2:(19-n)*2+1],color,wide+int(n>12))
            if depth==1 and (main or k%4==0):
                flares.append((L,ya[0],(.7+.4*z) if main else .41+.28*z,warm if gold else ice))
            if depth==0:
                glow(layer,(L,ya[0]),26+19*z,tint,.34,.82)
        if depth!=1:
            low=cv.resize(layer,(w//3,h//3),interpolation=cv.INTER_AREA)
            sigma=1.6 if depth==0 else 3.2
            low=cv.GaussianBlur(low,(0,0),sigma)
            cv.addWeighted(a,1,cv.resize(low,(w,h)),1.18,0,dst=a)
    reduced=cv.resize(a,(480,270),interpolation=cv.INTER_AREA)
    glow1=cv.GaussianBlur(reduced,(19,19),3.3)
    glow2=cv.GaussianBlur(cv.resize(reduced,(160,90)),(25,25),5)
    cv.addWeighted(a,1,cv.resize(glow1,(w,h)),.83,0,dst=a)
    cv.addWeighted(a,1,cv.resize(glow2,(w,h)),.67,0,dst=a)
    for x0,y0,j,c in flares:
        flare(a,x0,y0,j,c)
        glow(a,(x0,y0),206,c,j*.089,.86)
    return a
