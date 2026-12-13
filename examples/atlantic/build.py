"""Atlantic Motion 60. Local, offline rebuild. The AAC mix is never re-encoded."""
import argparse,os,subprocess,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
O=Path('output')
MASTER=O/'CodeCut-Atlantic-Motion60.mp4'
def run(*cmd):
    subprocess.run(cmd,check=True)
def script(name,*args):
    run(sys.executable,'source/'+name+'.py',*args)
def probe(path):
    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=nb_frames,avg_frame_rate,duration,width,height','-of','json',str(path)],text=True))
    return stream['streams'][0]
def finalize():
    sys.path.insert(0,str(ROOT/'source'))
    import picture
    for i,scene in enumerate(picture.scenes):
        f=O/f"{i:02}-{scene['id']}.mp4"
        v=probe(f)
        end=picture.scenes[i+1]['in'] if i<len(picture.scenes)-1 else picture.J['duration']
        assert v['avg_frame_rate']=='60/1' and int(v['nb_frames'])==round((end-scene['in'])*60),f
        assert (v['width'],v['height'])==(1920,1080),f
    picture.concat()
    run('ffmpeg','-hide_banner','-v','error','-y','-i','output/picture.mp4','-i','assets/mix.m4a','-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',str(MASTER))
    v=probe(MASTER)
    assert v['avg_frame_rate']=='60/1' and int(v['nb_frames'])==2310 and float(v['duration'])==38.5,v
    print(MASTER,MASTER.stat().st_size,v,flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=2)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--cycles',action='store_true',help='Recreate 480 plates from source/cable.py (Blender 4.3)')
    mode.add_argument('--blend',action='store_true',help='Recreate 480 plates from assets/cable.blend (Blender 4.3)')
    mode.add_argument('--native',action='store_true',help='Recompose from existing clean PNGs')
    mode.add_argument('--preview',action='store_true',help='Make an 18-image contact sheet from the portable plates')
    mode.add_argument('--finalize',action='store_true',help='Mux existing scene MP4s and original AAC')
    args=parser.parse_args()
    if args.finalize:return finalize()
    if args.cycles or args.blend:
        frames=Path('frames');clean=Path('clean')
        if any(frames.glob('*.jpg')) or any(clean.glob('*.png')):
            raise SystemExit('Move the previous frames and clean folders before a new 3D render. Nothing overwritten.')
        frames.mkdir(exist_ok=True)
        if args.cycles:run('blender','-b','--factory-startup','--python-exit-code','1','--python','source/cable.py','--','frames','480')
        else:run('blender','-b','assets/cable.blend','--python-exit-code','1','--python','source/render_blend.py')
        script('clean')
    if not(args.cycles or args.native or args.blend):
        os.environ['CODECUT_OPTIC_DIR']='cache'
        script('cache','--unpack')
    else:os.environ['CODECUT_OPTIC_DIR']='clean'
    if args.preview:return script('picture','--preview')
    script('picture','--jobs',str(max(1,min(4,args.jobs))))
    finalize()
if __name__=='__main__':main()
