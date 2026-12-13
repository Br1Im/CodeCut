"""Pack the 60p Cycles plates for fast local editing without Blender."""
import os,time,sys,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
def pack():
    args=['ffmpeg','-hide_banner','-v','error','-xerror','-y','-threads','1','-f','image2pipe','-c:v','png','-framerate','60','-i','-','-an','-c:v','libx264','-threads','1','-preset','veryfast','-crf','15','-maxrate','5500k','-bufsize','3600k','-pix_fmt','yuv420p','-g','30','-movflags','+faststart','assets/cycles60.mp4']
    child=subprocess.Popen(args,stdin=subprocess.PIPE)
    for i in range(480):
        plate=Path('clean')/f'{i:03}.png'
        if '--wait' in sys.argv and not plate.exists():
            for n in range(240):
                time.sleep(.10)
                if plate.exists():
                    time.sleep(.12)
                    break
        child.stdin.write(plate.read_bytes())
    child.stdin.close()
    if child.wait():raise RuntimeError('cache encode failed')
def unpack():
    dst=Path('cache');dst.mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-hide_banner','-v','error','-y','-i','assets/cycles60.mp4','-vsync','0','-start_number','0','-compression_level','1','cache/%03d.png'],check=True)
    assert all((dst/f'{i:03}.png').is_file() for i in range(480))
if __name__=='__main__':
    if '--unpack' in sys.argv:unpack()
    else:pack()
