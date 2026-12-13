"""Frame-aligned mix. Two authored stems plus six narration lines, no cloud output."""
import math,sys,subprocess,json
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
p=Path(__file__).resolve().parent
sr=48000; total=35; n=sr*total
settings=json.loads((p/'cue.json').read_text('utf-8'))
def read(f,channels,filter='anull'):
 cmd=['ffmpeg','-nostdin','-v','error','-i',str(f),'-af',filter,'-ar',str(sr),'-ac',str(channels),'-f','f32le','-']
 a=np.frombuffer(subprocess.check_output(cmd),np.float32)
 return a.reshape(-1,channels).copy()
def trim_len(x,l):
 y=np.zeros((l,x.shape[1]),np.float32);k=min(l,len(x));y[:k]=x[:k];return y
def export(f,x):
 wavfile.write(f,sr,np.asarray(np.clip(x,-1,1)*32767,dtype=np.int16))
def tstep(x,start,end):
 return np.clip((x-start)/(end-start),0,1)
a=np.zeros(n,np.float32)
for i,q in enumerate(settings['voices']):
 f=p/'voice'/f'{i}.wav'
 fs,wav=wavfile.read(f)
 dur=len(wav)/fs
 maxd=q['end']-q['start']-.06
 rate=max(1,dur/maxd)
 if rate>1.17:raise ValueError(f'Voice {i} too long for natural treatment: {dur}s / {maxd}s')
 fx='highpass=f=73,lowpass=f=11500,equalizer=f=290:t=q:w=1:g=-1.8,equalizer=f=2450:t=q:w=1.1:g=1,acompressor=threshold=0.11:ratio=2.2:attack=6:release=100'
 if rate>1.001:fx+=f',atempo={rate:.7f}'
 x=read(f,1,fx).ravel()
 voice_mask=np.abs(x)>max(np.abs(x).max()*.065,.003)
 hz=signal.fftconvolve(voice_mask.astype(float),np.ones(961)/961,mode='same')>.18
 rms=np.sqrt(np.mean(np.square(x[hz])))
 x*=min(4.0,.102/max(.001,rms))
 k=int(.016*sr);x[:k]*=np.linspace(0,1,k);x[-k:]*=np.linspace(1,0,k)
 at=round(q['start']*sr)
 assert not np.any(a[at:at+len(x)])
 a[at:at+len(x)]=x
 print(i,q['start'],round(q['start']+len(x)/sr,3),round(rate,3))
# Envelope defined by real voiced syllables, eased to avoid audible pumping.
e0=np.abs(a)
env=signal.fftconvolve(e0,np.hanning(5300).astype(np.float32)/2649.5,mode='same')
env=signal.fftconvolve(np.clip((env-.009)/.062,0,1),np.hanning(13200).astype(np.float32)/6599.5,mode='same')
t=np.arange(n)/sr
duck=1-.45*env
duckfx=1-.24*env
# Keep the telephone and archive cues intelligible, not louder than narration.
for center in (.60,1.50,11.50,16.70,17.45,20.60,26.40,33.65):
  mask=np.exp(-.5*((t-center)/.11)**2)
  duckfx=np.maximum(duckfx,.91*mask)
music=trim_len(read(p/'audio/music.wav',2,'highpass=f=38'),n)*duck[:,None]
foley=trim_len(read(p/'audio/foley.wav',2,'highpass=f=37'),n)*duckfx[:,None]
# Audio agent's premix retains the negative space and silence. Relative emphasis is intentionally restrained.
voice=np.stack([a,a],axis=1)
pre=voice+music*.81+foley*.85
master=.94*np.tanh(pre*1.14)
# Final reference level: raise at most 4.2 dB, preserving >=1.6 dB peak headroom.
master*=min(10**(4.2/20),10**(-1.65/20)/max(.001,np.max(np.abs(master))))
peak=np.max(np.abs(master))
print('sample peak',round(peak,5),'dBFS',round(20*np.log10(peak),2))
export(p/'delivery'/'Narration.wav',voice);export(p/'delivery'/'Music-ducked.wav',music*.81);export(p/'delivery'/'Foley-ducked.wav',foley*.85)
export(p/'delivery'/'master.wav',master)
