#!/usr/bin/env python3
"""Линия 17 • Original score and prop sound for a 35-second vertical short.
Python 3 + NumPy + SciPy; no recordings, speech services or network access.
Run: python line17_sound.py [music|foley]. Writes 24-bit PCM next to script.
"""
from pathlib import Path
import math
import sys
import wave
import numpy as np
from scipy import signal

OUT = Path(__file__).resolve().parent
SR = 48000
N = 35 * SR
TAU = 2 * np.pi
R = None

def db(g): return 10**(g/20)
def level(x): return 20*np.log10(max(1.e-12, abs(x)))
def time(duration): return np.arange(round(duration * SR)) / SR
def unit(y): return y / max(1e-10, np.max(np.abs(y)))
def rms(y): return np.sqrt(np.mean(np.square(y)))
def pitch(n): return 440 * 2**((n-69)/12)
def wavef(freq, t, offset=0): return np.sin(TAU*freq*t+offset)
def runphase(hz): return np.cumsum(hz)*(TAU/SR)
def smooth(t,a,b):
    v=np.clip((t-a)/(b-a),0,1)
    return v*v*(3-2*v)
def fade(t,left=.002,right=.01):
    return smooth(t,0,left) * (1-smooth(t,t[-1]-right,t[-1]))
def curve(t, nodes):
    # C1 ramps: quiet changes without flutter or hard elbows.
    xp,yp=map(np.array,zip(*nodes))
    j=np.clip(np.searchsorted(xp,t)-1,0,len(xp)-2)
    s=smooth(t,xp[j],xp[j+1])
    return yp[j]+(yp[j+1]-yp[j])*s
def filt(y,cutoff,kind='bandpass',n=2):
    return signal.sosfilt(signal.butter(n,cutoff,btype=kind,fs=SR,output='sos'),y,axis=0)
def noise(t,lo,hi):
    y=filt(R.standard_normal(len(t)),[lo,hi])
    return y/rms(y)
def pan(b,x,y,g,p=0):
    """Amplitude pan preserves energy; centered samples have gain one in L & R."""
    j=round(x*SR)
    n=min(len(y),len(b)-j)
    if n<=0: return
    a=max(0,-j)
    gg=db(g)*y[a:n]
    th=(np.pi/4)*(p+1)
    if np.ndim(p): th=th[a:n]
    b[j+a:j+n,0]+=gg*np.cos(th)*np.sqrt(2)
    b[j+a:j+n,1]+=gg*np.sin(th)*np.sqrt(2)

def hit(b,x,y,g,p=0):
    pan(b,x,unit(y),g,p)

def room(b,t60,pre,amount,lowpass):
    # Separate dark, gently decorrelated stereo reflections, not a phase widener.
    t=time(t60)
    dry=b.mean(axis=1)
    for k in range(2):
        h=noise(t,220,lowpass)*np.exp(-7.3*t/t60)*smooth(t,0,.026)
        h/=np.linalg.norm(h)
        for i,delay in enumerate((.0003,.0075,.0151,.0177,.0268,.0378,.043)):
            h[round((delay+R.uniform(0,.0027))*SR)]+=((-1)**i)*.47*np.exp(-25*delay)
        h/=np.linalg.norm(h)
        echo=signal.oaconvolve(dry,h)
        impulse=round(pre*SR)
        b[impulse:,k]+=echo[:len(b)-impulse]*(.15*amount*rms(dry)/rms(echo))

def impact(b,x,base,sec,g,depth=.9):
    # Soft kick made from a stressed membrane, with harmonics audible on a phone.
    t=time(sec)
    v=runphase(base*(1+depth*np.exp(-28*t)-.071*t/sec))
    k=.9*np.sin(v)+.43*np.sin(2.02*v+.14)*np.exp(-5*t)+.18*np.sin(3.018*v)
    y=k*np.exp(-4.3*t/sec)+.21*noise(t,120,940)*np.exp(-39*t)
    hit(b,x,np.tanh(1.34*y)*fade(t,.002,.042),g)

def breath(b,x,sec,g,col,p1,p2,center=.69):
    # Travelling air edge. Filter opening/closing follows perspective.
    t=time(sec)
    z=t/sec
    a=1-np.abs(z-center)/np.where(z<center,center,1-center)
    shape=np.sin(np.clip(a,0,1)*np.pi/2)**2
    airy=.67*noise(t,*col[:2])+.31*shape*noise(t,*col[2:])
    y=airy*shape**1.65*(1+.07*wavef(11,t))
    hit(b,x,y,g,p1+(p2-p1)*smooth(z,.04,.96))

# ---- Score: interval of a second resolving onto D, in three rooms. ----
def piano(b,x,note,g,p=0,sec=2.8,reverse=False):
    """Felt, slightly detuned piano with split strings, soundboard and felt noise."""
    t=time(sec)
    f=pitch(note)
    s=0
    for i,weight in enumerate([1,.60,.25,.19,.085,.045,.02],1):
        sf=f*i*(1+.0002*i*i)
        phi=R.uniform(-.6,.6)
        u=TAU*sf*t
        s+=(np.sin(u+phi)+.54*np.sin(1.00175*u+phi+.07)+.25*np.sin(.9977*u+phi))*weight*           np.exp(-(2.5+.78*i)*t/sec)
    hammer=noise(t,530,3200)*np.exp(-68*t)+.35*noise(t,108,540)*np.exp(-21*t)
    s=(s+.21*hammer)*fade(t,.0035,.19)
    if reverse: s=s[::-1].copy()
    hit(b,x,s,g,p)

def sustain(b,x,sec,note,g,p,sw,flav):
    # Slowly shifting bow pressure and offsets on each bowed string.
    t=time(sec)
    f=pitch(note)
    y=0
    for j,diff in enumerate((-.0039,.0006,.0023)):
        rate=R.uniform(.11,.29)
        nu=f*(1+diff+.0011*wavef(rate,t,R.uniform(0,6))+.00072*wavef(4.5+.18*j,t))
        ph=runphase(nu)+R.uniform(0,6)
        strn=0
        for i,coeff in enumerate([1,.5,.37,.31,.155,.145,.092,.04][:flav],1):
            strn+=coeff*np.sin(i*ph+R.uniform(-.4,.4))
        y+=strn*(1+.15*wavef(.29+.03*j,t,j))
    y=np.tanh(.37*y)+noise(t,260,1340)*.021
    env=np.sin(np.pi*t/sec)**sw
    hit(b,x,y*env*fade(t,.1,.2),g,p)

def bass(b,x,sec,note,g):
    t=time(sec)
    v=runphase(pitch(note)*(1+.003*wavef(.48,t)))
    upper=.27*np.sin(2*v)+.25*np.sin(3*v+.7)+.094*np.sin(4*v)
    s=.71*np.sin(v)+upper*(.94+.37*wavef(.64,t,1))
    env=fade(t,.22,min(1.2,sec*.35))*(.9+.077*wavef(.65,t,1.9))
    hit(b,x,np.tanh(s*1.16)*env,g)

def make_music():
    b=np.zeros((N,2))
    # Dispatch: a heartbeat below the dial, then a short bell-shaped phrase.
    for a in [(0,6.6,38,-24),(5.4,6.25,34,-24.4),(10.7,4.7,38,-26),
              (14.3,4.4,39,-26),(17.65,3.55,33,-24.5),(22.9,3.4,33,-25.5),
              (25.1,5.63,38,-26),(30.0,3.97,39,-28)]:
        bass(b,*a)
    for a in [(0,6,50,-31,-.23,1.16,6),(1.85,5.33,57,-31,.19,1.1,5),
              (3.3,4.8,65,-33,.41,.92,3),(4.95,6.6,53,-28,-.38,1.7,7),
              (6.6,4.8,62,-33,.25,.87,3),(8.5,3.55,63,-29,.48,1.15,5),
              (9.67,2.1,50,-28,-.16,2.2,7),(11.3,6.5,45,-29,.17,1.1,7),
              (12.45,5.1,53,-31,-.52,1,6),(14.55,6.6,51,-29,.37,1.7,5),
              (16.2,5.05,57,-33,-.30,1,5),(18.2,3.0,58,-32,.17,.7,3),
              (22.55,2.7,45,-27,-.23,.9,6),(23.78,2.2,63,-32,.43,.85,4),
              (24.96,5.0,50,-32,.25,1.28,5),(26.42,4.8,57,-31,-.29,1.12,5),
              (28.5,2.45,65,-33,.29,1,4),(30.17,3.9,51,-33,-.32,1,5),
              (31.7,2.3,57,-32,.25,1,4)]:
        sustain(b,*a)
    for a in [(0,46,.99,-18.5),(3.10,72,.72,-23),(3.31,93,.36,-30),
              (6.2,58,1.15,-20),(8.23,76,.6,-27),(8.46,88,.43,-32),
              (11.48,48,1.39,-18.6),(14.55,69,.70,-25),(15.85,63,.97,-22),
              (16.68,73,.65,-26),(17.43,66,.66,-25.5),(20.58,53,.54,-20),
              (24.99,48,1.17,-19),(26.42,72,.65,-26),(28.41,74,.8,-26),
              (28.64,85,.36,-31),(30.14,54,.96,-21.5),(33.64,49,.69,-19.8)]:
        impact(b,*a)
    for a in [(1.85,50,-25.8,-.25,3.2),(3.1,65,-28,-.21,2.7),
              (4.65,63,-29,.23,2.7),(6.20,62,-27,0,3.35),(7.7,45,-26,-.1,3.25),
              (8.5,58,-32,.35,1.8),(9.05,57,-26,.33,2.37,True),
              (11.5,38,-24,-.05,3.6),(12.3,57,-30,-.3,2.65),
              (13.45,53,-28,.24,2.7),(14.34,50,-30,.06,2.3),(15.85,51,-26,-.24,2.97),
              (16.7,53,-28,.28,2.2),(17.45,51,-27,-.2,2.2),(20.60,50,-26,.23,.7),
              (22.82,62,-28,.29,2.12,True),(23.5,57,-27,-.28,1.47,True),
              (25,50,-25,-.28,3.6),(25.08,57,-32,.29,3.5),(27.28,65,-31,.24,2.75),
              (28.71,63,-31,-.19,2.7),(30.1,62,-30,.15,2.42),(32.11,51,-31,.30,1.52,True),
              (33.645,38,-23,0,.65)]:
        piano(b,*a)
    # Muted mechanical pattern in the cutting room: 3+3+2, interrupted before its last hit.
    for j,n in enumerate([50,57,62,53,57,65,57,62,51,58,63,53,57,62,51,57]):
        x=14.40+j*.3875
        p=.19*(-1)**j
        piano(b,x,n,(-33.8 if j%8 in (0,3,6) else -37.4),p,.65)
    breath(b,8.78,2.95,-30,(72,223,450,1700),-.4,.26,.88)
    breath(b,22.58,2.49,-28,(71,255,930,2560),.31,-.27,.91)
    room(b,1.65,.029,1.42,3300)
    # The missing name creates a literal hole, not a continuous bed under the VO.
    t=time(35)
    b*=curve(t,[(0,.91),(.44,.67),(2.03,.69),(2.66,.97),(5.8,1),(6.68,.74),
        (10.62,1),(11.45,.82),(13,.93),(16.28,.88),(19.84,.93),(20.65,1),
        (20.915,0),(22.47,0),(23.9,1.08),(25,.97),(26.28,.64),(28.06,.92),
        (30.18,1),(31.10,.33),(32.9,.38),(33.47,.74),(33.63,.88),(33.71,1),
        (34.13,.37),(34.40,0)])[:,None]
    return b

# ---- Props: tuned brass, Bakelite, noisy circuit, tape and paper. ----
def mech(b,x,f,g,p=0,hard=.53,length=.147):
    t=time(length)
    z=TAU*f*t
    body=.91*np.sin(z)*np.exp(-49*t)+.63*np.sin(z*1.77)*np.exp(-73*t)
    body+=.35*np.sin(z*3.153)*np.exp(-101*t)+.17*np.sin(z*4.663)*np.exp(-125*t)
    attack=.64*noise(t,1180,3570+hard*5940)*np.exp(-178*t)
    low=noise(t,135,800)*np.exp(-47*t)
    hit(b,x,(body+hard*attack+.47*low)*fade(t,.00022,.01),g,p)

def twin_bell(b,x,g,p):
    # 16 Hz clapper, alternating uneven brass cups; two closely split modes per cup.
    duration=1.18
    pair=np.zeros((round(SR*duration),2))
    t=time(duration)
    params=(
      [(863,1,.160),(878,.63,.151),(1685,.20,.094),(2304,.31,.142),
       (3362,.18,.091),(4931,.089,.073),(6148,.054,.047)],
      [(1105,.96,.196),(1109,.49,.190),(1888,.31,.097),(2730,.24,.14),
       (4092,.19,.082),(5480,.092,.053),(6912,.036,.038)])
    for i in range(15):
        j=i%2
        at=.008+i*.03048+R.uniform(-.0014,.0014)
        w=time(.695)
        snd=np.zeros(len(w))
        for f,a,decay in params[j]:
            snd+=a*np.exp(-w/decay)*wavef(f+R.uniform(-1.3,1.3),w,R.uniform(-.20,.20))
        snd+=noise(w,1650,8800)*.49*np.exp(-207*w)
        snd+=noise(w,230,570)*.39*np.exp(-63*w)
        snd+=.27*wavef(266+j*14,w)*np.exp(-58*w)
        amp=R.uniform(.80,1.0)*(.62 if i==0 else .72 if i==14 else 1)
        pan(pair,at,snd*amp*fade(w,.00013,.067),0,p+.06*(j-.5))
    # Ringing solenoid and the hollow telephone housing sympathetic to each strike.
    hum=(wavef(98,t)+.58*wavef(199,t)+.24*noise(t,240,863))*(.5+.27*wavef(32.7,t))
    pan(pair,0,hum*(1-smooth(t,.424,.482))*fade(t,.009,.02),-1,p)
    pair=np.tanh(pair*.40)
    mech(b,x,326,g-3.1,p)
    part=round(SR*x)
    b[part:part+len(pair)]+=unit(pair)*db(g)
    mech(b,x+.447,417,g-5,p,.31)

def ambience(b,x,sec,amp):
    t=time(sec)
    window=fade(t,.15,.25)
    field=noise(t,92,510)*.81+noise(t,710,2400)*.15
    field*=.83+.14*wavef(.317,t)+.056*wavef(3.9,t)
    pan(b,x,field*window,amp)
    for pos in (-.67,.67):
        drift=noise(t,179,650)+.23*noise(t,1000,4300)
        pan(b,x,drift*window,amp-7.5,pos)
    ph=TAU*50*t+.18*wavef(.238,t)
    hum=np.sin(ph)+.62*np.sin(ph*2+.1)+.17*np.sin(ph*4)+.09*np.sin(ph*12)
    pan(b,x,hum*window,amp-.97,-.12)
    # Flickering ballast rasp above the room.
    flicker=(np.maximum(0,np.sin(2*ph))**6)
    elec=(.25+flicker)*noise(t,1370,3320)
    elec*=.6+.21*wavef(.54,t)+.22*wavef(.157,t)
    pan(b,x,elec*window,amp-9,.31)

def tape_motor(b):
    x=11.595
    t=time(13.45)
    # Nonlinear start, media wow and guide jitter; accelerate on rewind at 22.75.
    speed=(.29+.71*smooth(t,0,.24))*(1+.022*wavef(2.17,t)+.004*wavef(14,t))
    speed*=1+curve(t,[(0,0),(10.77,0),(11.04,-.85),(11.14,-.84),(11.47,2.75),(12.81,3.6),(13.37,.86),(13.45,-1)])
    phase=runphase(speed*79)
    motion=.60*np.sin(phase)+.29*np.sin(phase*2)+.32*np.sin(phase*3.1)+.14*np.sin(phase*7.7)
    motion+=.035*np.sin(phase*13.9)+.024*np.sin(phase*17.4)
    wear=(1+.35*np.sin(phase*.029)+.17*np.sin(phase*.075))
    friction=(.61*noise(t,144,779)+.35*noise(t,1000,5200))*wear
    y=(motion+.64*friction)*fade(t,.03,.067)
    hit(b,x,y,-29.4,-.14+.24*smooth(t,11,13))
    # Paper leader, fine granular shush and occasional sprocket-like spindle ticks.
    roller_t=11.76
    while roller_t<24.95:
        dt=roller_t-x
        mech(b,roller_t,R.uniform(400,756),R.uniform(-47,-39),R.uniform(-.25,.25),.26,.087)
        roller_t+=R.uniform(.127,.151)/max(1,speed[round(dt*SR)])
    h=noise(t,2600,10600)*.51+noise(t,620,2870)*.26
    h*=fade(t,.155,.084)*(.87+.09*wavef(1.3,t)+.14*wavef(5.3,t))
    pan(b,x,h,-42.9,.1)
    # Direction change, with slowing capstan belt and a very short head squeal.
    for j,(at,sec,f,delta,gain) in enumerate([(11.652,.27,377,182,-35),(13.47,.18,478,-113,-33),
                                             (22.72,.23,515,492,-30),(24.68,.269,1261,-795,-31)]):
        u=time(sec)
        ph=runphase(f+delta*smooth(u,0,sec)+wavef(19,u)*8)
        y=np.sin(ph)*.69+.19*np.sin(ph*2.013)+.25*noise(u,900,4530)
        hit(b,at,y*fade(u,sec*.42,sec*.55),gain,.31*(-1)**j)

def mark(b,x,p,n):
    # Signals 1, 2 and 3 share the same source. The third is cold-gated.
    sec=.43 if n<2 else .21
    t=time(sec)
    phase=TAU*(975*t-1.6*np.exp(-121*t))*1.001**n
    tone=np.sin(phase)+.30*np.sin(phase*.66)+.074*np.sin(2*phase)
    tone+=.062*noise(t,830,2970)
    tone*=fade(t,.003,.075 if n<2 else .015)*np.exp(-t*7.3)
    hit(b,x,tone,-21.75,p)
    mech(b,x-.002,582,-18.7,p,.68)
    mech(b,x+.038,347,-26.5,p,.51)
    for j in range(8):
        u=time(.086)
        grain=noise(u,660,5220)*fade(u,.002,.048)
        hit(b,x-.061+j*.012+R.uniform(0,.006),grain,R.uniform(-38,-31),p+.10*R.uniform(-1,1))

def circuit(b):
    t=time(7.36)
    crackles=noise(t,400,3100)*(.65+.16*wavef(.7,t)+.14*wavef(3.5,t))
    slight=noise(t,100,660)
    # Transient contact noise, then the narrow band of a live receiver.
    phase=runphase(425+.25*wavef(1.61,t))
    dial=.23*np.sin(phase)+.026*np.sin(3*phase)
    flutter=.74+.075*wavef(7.35,t)+.052*wavef(13,t)
    dial*=curve(t,[(0,.2),(.12,1),(.41,.84),(.5,.12),(1.6,.04),(2.3,.19),
                   (3.75,.28),(4.76,.08),(6.8,.12),(7.18,.79),(7.25,0)])
    y=np.tanh(crackles*.080+slight*.031+dial*flutter)
    pan(b,26.398,y*fade(t,.007,.13),-20.95,-.04)
    for at in [26.425,26.53,27.15,28.10,28.24,30.125,30.23,30.26,32.85,33.42]:
        u=time(R.uniform(.02,.06))
        hit(b,at,noise(u,365,3930)*np.exp(-u*121)*fade(u,.00025,.01),R.uniform(-35,-29),-.1)
    # Echo of the three archive pulses on the line. Third one runs on too long.
    for j,at in enumerate([27.32,28.73,30.14]):
        u=time(.29 if j!=2 else .71)
        fr=975*(1.001**j)
        shape=fade(u,.004,.087)*(np.exp(-u*(8 if j!=2 else 4)))
        ph=runphase(fr+2.9*wavef(6,u)-24*smooth(u,.1,.68))
        y=(np.sin(ph)+.35*np.sin(.66*ph)+.112*noise(u,399,3174))*shape
        hit(b,at,y,[-33,-30,-24][j],.033)
    # Line severed: relay releases, membrane drops in pitch, cut into darkness.
    u=time(.136)
    drop=np.sin(runphase(642-504*smooth(u,0,.118)))+.6*noise(u,315,4300)
    hit(b,33.65,drop*fade(u,.0004,.044)*np.exp(-20*u),-17.35)
    mech(b,33.65,552,-17.35,-.054,.76)
    mech(b,33.676,237,-22,0,.43)
    breath(b,33.67,.647,-32,(120,455,650,2180),-.1,.18,.31)

def make_foley():
    b=np.zeros((N,2))
    ambience(b,0,11.67,-40.5)
    twin_bell(b,.6,-15.65,-.10)
    twin_bell(b,1.5,-15.15,-.037)
    breath(b,2.53,1.75,-29.7,(72,340,668,2520),.54,-.27)
    # Panning past a switchboard: a pair of dry latches across the room.
    for x,f,g,p in [(4.68,423,-28,.42),(4.728,740,-33,.39),
                     (6.22,347,-25,-.36),(6.293,587,-31,-.26),
                     (8.27,232,-28,.13),(8.32,749,-36,.19)]:
        mech(b,x,f,g,p,.36)
    breath(b,5.58,1.03,-30,(89,477,762,1760),-.34,.22,.59)
    breath(b,9.82,1.75,-24.5,(82,443,602,2332),-.53,.26,.83)
    for x,f,g,p,h in [(11.50,285,-16,-.05,.51),(11.548,651,-21.5,.1,.75),
                      (11.614,399,-20,.025,.5),(11.733,821,-24,.06,.65),
                      (13.45,291,-18.2,.03,.6),(13.496,725,-23,.1,.55),
                      (13.558,362,-26,-.12,.46),(15.852,620,-24,.1,.62),
                      (22.614,421,-22,-.1,.69),(22.686,721,-19,.09,.63),
                      (24.924,483,-18,.12,.43),(24.98,237,-17,-.05,.39)]:
        mech(b,x,f,g,p,h)
    tape_motor(b)
    breath(b,14.4,1.52,-25,(154,773,880,6400),-.62,.55,.69)
    # Scope warms, followed by a quiet quadrature trace.
    t=time(.633)
    ph=runphase(270+507*smooth(t,.015,.47)+8*wavef(22,t))
    y=(.74*np.sin(ph)+.19*np.sin(2.001*ph)+.21*noise(t,437,3250))*fade(t,.015,.45)
    hit(b,15.85,y,-28,.15)
    for j in range(24):
        t=time(.12)
        x=16.09+.1875*j
        u=noise(t,631,2611)*np.exp(-t*60)+wavef(662+(j%5)*79,t)*np.exp(-t*49)
        hit(b,x,u*fade(t,.0005,.023),R.uniform(-44,-36),-.39+.78*(j%8)/7)
    for j,(at,p) in enumerate([(16.7,-.17),(17.45,.17),(20.6,0)]):
        mark(b,at,p,j)
    breath(b,23.855,1.206,-21.8,(84,440,700,4600),.44,-.13,.88)
    ambience(b,24.89,8.99,-40.4)
    # The handset lifts; release of two compliant plungers and a flexing lead.
    breath(b,25.89,.7,-31,(130,672,920,4430),-.33,-.04,.63)
    for x,f,g,p,h in [(26.334,371,-24,-.1,.38),(26.397,301,-15.7,-.1,.53),
                    (26.418,772,-21,.02,.72),(26.476,497,-19,.01,.46),
                    (26.517,309,-26,.02,.23),(26.716,218,-32,.14,.29)]:
        mech(b,x,f,g,p,h)
    breath(b,26.397,.64,-27,(138,464,965,4230),-.22,.35,.40)
    for j in range(9):
        x=26.663+j*.032+R.uniform(0,.009)
        mech(b,x,731-35*j,-32.8-1.08*j,.22,.26,.073)
    circuit(b)
    room(b,.435,.008,.94,5100)
    t=time(35)
    b*=curve(t,[(0,1),(20.768,1),(20.91,0),(22.48,0),(22.61,1),
                (30.56,1),(31.13,.52),(33.25,.54),(33.6,.97),(33.74,.90),
                (34.13,.48),(34.4,0)])[:,None]
    return b

def lufs(b):
    # BS.1770 K-weights for 48 kHz, stereo, 400 ms windows at a 100 ms hop.
    z=signal.lfilter([1.53512485958697,-2.69169618940638,1.19839281085285],
                     [1,-1.69065929318241,.73248077421585],b,axis=0)
    z=signal.lfilter([1,-2,1],[1,-1.99004745483398,.99007225036621],z,axis=0)
    e=(z*z).sum(axis=1).reshape(-1,4800).mean(axis=1)
    e=np.convolve(e,[.25]*4,'valid')
    use=e[e>10**((-70+.691)/10)]
    use=use[use>use.mean()/10]
    return -.691+10*np.log10(use.mean())

def save(stem,b,target,ceiling):
    # Sub/low bass mono. No limiter, loudness offset only; leave transients intact.
    b=filt(b,30,'highpass',2)
    m=b.mean(axis=1)
    side=filt((b[:,0]-b[:,1])*.5,149,'highpass',2)
    b=np.column_stack([m+side,m-side])
    b*=db(min(target-lufs(b),ceiling-level(np.max(abs(b)))))
    t=time(35)
    mask=fade(t,.001,.025)*(1-smooth(t,20.915,20.94)+smooth(t,22.46,22.48))*(1-smooth(t,34.38,34.4))
    b*=mask[:,None]
    assert np.isfinite(b).all() and np.max(np.abs(b)) < .99
    print('%s • %.1f LUFS-I, %.2f dBFS peak, stereo correlation %.3f' %
          (stem,lufs(b), level(np.max(np.abs(b))), np.corrcoef(b.T)[0,1]))
    # TPDF dither fades to digital black in the two deliberate pauses.
    d=(R.random(b.shape)-R.random(b.shape))*mask[:,None]
    pcm=np.rint(b*(2**23-1)+d).astype('<i4').view(np.uint8).reshape(-1,4)[:,:3].tobytes()
    with wave.open(str(OUT/(stem+'.wav')),'wb') as wr:
        wr.setparams((2,3,SR,0,'NONE','not compressed'))
        wr.writeframes(pcm)

if __name__=='__main__':
    for name,fn,seed,target,ceiling in [('music',make_music,31717,-26.0,-10.0),('foley',make_foley,17031,-28.0,-9.6)]:
        if len(sys.argv)==1 or name in sys.argv[1:]:
            R=np.random.default_rng(seed)
            save(name,fn(),target,ceiling)
