"""Split only on observed silences from one continuous Fish take (no synthesis)."""
from pathlib import Path
from scipy.io import wavfile
p=Path(__file__).resolve().parent
src=p/'voice'
rate,s=wavfile.read(src/'continuous.wav');assert len(s)/rate>25
regions=[(.10,5.91),(6.25,10.15),(10.40,16.79),(17.015,21.46),(21.70,23.96),(24.15,25.83)]
backup=src/'per-segment';backup.mkdir(exist_ok=True)
for i,(a,b) in enumerate(regions):
 t=src/f'{i}.wav'
 if not (backup/t.name).exists(): t.replace(backup/t.name)
 wavfile.write(t,rate,s[round(a*rate):round(b*rate)])
 print(i,a,b)
