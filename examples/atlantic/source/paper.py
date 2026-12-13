"""Generate the Atlantic board and paper overlays from the public-domain land data & lithographs."""
from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import cv2 as cv,numpy as np, json, os, math
os.chdir(Path(__file__).resolve().parents[1]);cv.setNumThreads(2)
W,H=1920,1080;R=np.random.default_rng(16)
def font(size,f="oswald/Oswald_400Regular.ttf"):
    return ImageFont.truetype("assets/fonts/"+f,size)
def artmap():
    h,w=(1490,2500);x,y=np.arange(w)[None,:]-290,np.arange(h)[:,None]-205
    land=np.zeros((h,w),np.uint8)
    for p in json.load(open("assets/land.json")):cv.fillPoly(land,[np.array(p,np.int32)+[580,410]],255,cv.LINE_AA,shift=1)
    ocean=cv.distanceTransform(255-land,cv.DIST_L2,5);inland=cv.distanceTransform(land,cv.DIST_L2,5)
    z=np.clip(np.minimum(ocean,125)/125,0,1)
    contour=(np.cos(ocean**.72*3.2)>0.88)*(ocean>3)*np.exp(-ocean/80)
    grain=R.normal(size=(h,w)).astype(np.float32)*4
    for s,k in ((4,10),(24,7),(89,5),(370,3.8)):
        grain+=k*cv.resize(R.normal(size=(s,round(s*w/h))).astype(np.float32),(w,h),interpolation=cv.INTER_CUBIC)
    grain-=5*((x+1)%125==0)+5*((y+2)%194==0)
    grain-=14.5*(((x%125)==0)|((y%194)==0))
    grain-=7*np.exp(-((x%550)/6)**2)
    grain+=6*np.exp(-((549-(x%550))/6)**2)
    hatching=8*np.exp(-inland/24)*(np.sin((x+y)*1.5)>.15)*(inland>0)
    coastline=cv.morphologyEx(land,cv.MORPH_GRADIENT,np.ones((3,3),np.uint8))/255
    raster=np.empty((h,w,3),np.uint8)
    for k in range(3):
        value=np.where(land>100,[64,80,74][k]+hatching+7*np.sin(inland**.65*1.6)*np.exp(-inland/26),[196,188,168][k]-z*[34,26,23][k]-34*contour)
        raster[:,:,k]=np.clip(value+grain*(1-.35*(land/255))-52*coastline,0,255)
    ret=Image.fromarray(raster);d=ImageDraw.Draw(ret)
    titlefont=font(24,"inter/Inter_700Bold.ttf");ff=font(13,"inter/Inter_400Regular.ttf")
    for n in range(-80,21,5):
        cx=290+960+(n+32.7)*25
        for yy in (144,1180):d.text((cx-8,yy),str(abs(n))+'°',font=ff,fill='#867e69',anchor='rm')
    for lat in range(30,75,5):
        cy=205+523-(lat-50)*38.8
        for xx in (410,2060):d.text((xx,cy-7),str(lat)+'° N',font=ff,fill='#786d5b',anchor='lb')
    for lon,lat,name in [(-40,58,'Л А Б Р А Д О Р С К О Е    М О Р Е'),(-30.5,42.6,'А Т Л А Н Т И Ч Е С К И Й   О К Е А Н')]:
        d.text((290+960+(lon+32.7)*25,205+523-(lat-50)*38.8),name,font=font(18,'inter/Inter_400Regular.ttf'),fill='#736c5c',anchor='mm')
    for r in [52,54,67]:d.ellipse((1850-r,1015-r,1850+r,1015+r),outline='#847968',width=1)
    for i in range(32):
        a=i*math.pi/16
        cx=math.cos(a);sy=math.sin(a)
        d.line((1850+cx*67,1015+sy*67,1850+cx*(56 if i%4==0 else 62),1015+sy*(56 if i%4==0 else 62)),fill='#6b604d')
        if i%4==0:
            s=93 if i==24 else 79 if i%8==0 else 46
            d.polygon([(1850,1015),(1850+cx*s,1015+sy*s),(1850-sy*10,1015+cx*10)],fill='#675b4b')
            d.polygon([(1850,1015),(1850+cx*s,1015+sy*s),(1850+sy*10,1015-cx*10)],outline='#675b4b')
    d.text((1850,901),'N',font=font(18),fill='#675b4b',anchor='mm')
    ret.save('assets/atlas.jpg',quality=95,subsampling=0)
if __name__=='__main__':artmap()
