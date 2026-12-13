import fs from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {createHash,randomBytes} from 'node:crypto';
import {spawn} from 'node:child_process';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {cards} from './flat.mjs';
import {finishes, defaultWheatFinish, makeFinish} from './finish.mjs';
import {soundtrack} from './sound.mjs';
import {pilot,wheat,cinematicWheat,atelierWheat,moneyRain,moneyRainNoir} from './pilot.mjs';
import {makeCharacter,framings,lightModes} from './character.mjs';
const lib=path.dirname(fileURLToPath(import.meta.url)), fsApp=path.dirname(lib);
const win=process.platform==='win32';
const diff=(a,b)=>win?a.toLowerCase()!==b.toLowerCase():a!==b;
const uid=()=>randomBytes(8).toString('hex');
const problem=x=>{throw Error(x);};
const ASCII=/^[a-z][a-z0-9-]{0,35}$/;
const HEX=/^[a-f0-9]{16}$/;
const KINDS=['macro','hero','paper','title','wheat','cash'];
const PALETTES=['amber','ice','lime'];
const CINEMATIC=['wide','touch','reaction'];
const CASH_CAMERAS=['push','locked','portrait'];
const CASH_STYLES=['studio','vault'];
const VAULT_CAMERAS=[...CASH_CAMERAS,'detail'];
const cashFiles=s=>s.cashStyle==='vault'?['cash-noir.py','mascot-noir.py']:['cash-rain.py','mascot.py'];
const CAMERAS=['push','orbit','locked','portrait','detail',...CINEMATIC];
const HEROINE=['solstice','atelier'];
const profiles={draft:{width:432,height:768,fps:12,samples:6},final:{width:720,height:1280,fps:24,samples:12},cinema:{width:1080,height:1920,fps:24,samples:14,outputFps:24},boards:{width:432,height:768,fps:12,samples:6}};
const id=(s,n)=>typeof s==='string'&&ASCII.test(s)?s:problem('Invalid '+n+': use lowercase ASCII, numbers, dashes');
async function directory(parent,n){
 const p=path.join(parent,n);await fs.mkdir(p).catch(e=>{if(e.code!=='EEXIST')throw e});
 const st=await fs.lstat(p);
 if(!st.isDirectory()||st.isSymbolicLink()||diff(await fs.realpath(p),p))problem('Not an ordinary studio directory');
 return p;
}
async function read(p){
 const st=await fs.lstat(p);if(!st.isFile()||st.isSymbolicLink()||st.size>2000000)problem('Unrecognized studio request/state file');
 return JSON.parse(await fs.readFile(p,'utf8'));
}
async function put(p,o,replace=true){
 const stage=p+'.'+uid()+'.tmp';
 try{await fs.writeFile(stage,JSON.stringify(o,null,2),{flag:'wx'});if(replace)await fs.rename(stage,p);else await fs.copyFile(stage,p,1);}
 finally{await fs.unlink(stage).catch(()=>{});}
}
async function store(root,slug){
 const s=await directory(root,'Studio'), folder=await directory(s,id(slug,'project slug'));
 return {folder,cache:await directory(folder,'Shots'),jobs:await directory(folder,'Jobs'),project:path.join(folder,'storyboard.json')};
}
function envBinary(n,app){
 if(n==='blender'){
  const exe=path.join(app,'engine','blender-5.2.5',win?'blender.exe':'blender');
  return existsSync(exe)?exe:'blender';
 }
 const exe=path.join(app,'engine',n+(win?'.exe':''));return existsSync(exe)?exe:n;
}
const is3d=k=>k==='macro'||k==='hero'||k==='wheat'||k==='cash';
const route=k=>is3d(k)?'Blender / true 3D':'FFmpeg + ASS / editable 2D layers';
function one(t,max,val){
 if(typeof t!=='string'||t.length>max||!t.trim()||/[\u0000-\u001f\u007f]/.test(t))problem(val+' must be 1–'+max+' characters');
 return t.trim();
}
function shot(s){
 const kind=KINDS.includes(s.kind)?s.kind:problem('Unknown shot kind');
 if(!Number.isInteger(s.seconds)||s.seconds<2||s.seconds>10)problem('Shot must be 2–10 seconds');
 const camera=s.camera??'push',palette=s.palette??'amber';
 const defaults=kind==='wheat'?defaultWheatFinish:{finish:'natural',texture:35};
 const finish=s.finish??defaults.finish, texture=s.texture??defaults.texture;
 const heroine=s.heroine??'solstice';
 if(!HEROINE.includes(heroine)||(heroine!=='solstice'&&kind!=='wheat'))problem('The atelier heroine belongs to the wheat scene family');
 const density=s.density??(kind==='wheat'?1.25:1);
 if(typeof density!=='number'||!Number.isFinite(density)||density<.5||density>1.6)problem('Density must be between 0.5 and 1.6');
 if(!finishes.includes(finish)||!Number.isInteger(texture)||texture<0||texture>100)problem('Use natural or indigo-print, and texture 0–100');
 if(!CAMERAS.includes(camera)||!PALETTES.includes(palette))problem('Unknown camera or palette');
 if(CINEMATIC.includes(camera)&&kind!=='wheat')problem('Wide, touch and reaction are wheat-specific 3D staging modes');
 const drift={};
 if(kind==='cash'){
  const cashStyle=s.cashStyle??'studio';
  if(!CASH_STYLES.includes(cashStyle))problem('Cash style must be studio or vault');
  if(!(cashStyle==='vault'?VAULT_CAMERAS:CASH_CAMERAS).includes(camera)||!['amber','ice'].includes(palette))problem('Cash uses push, locked or portrait with amber or ice. Detail requires cashStyle vault.');
  const wind=s.wind??1, seed=s.seed??721633;
  if(typeof wind!=='number'||!Number.isFinite(wind)||wind<.2||wind>2.2)problem('Cash wind must be 0.2–2.2');
  if(!Number.isSafeInteger(seed)||seed<1||seed>1e9)problem('Cash seed must be an integer from 1 to 1000000000');
  Object.assign(drift,{wind,seed,cashStyle});
 }else if(camera==='portrait'||camera==='detail'||s.wind!==undefined||s.seed!==undefined||s.cashStyle!==undefined)problem('Portrait/detail cameras, wind, seed and cashStyle are cash-only');
 const text=one(s.text,kind==='title'?14:kind==='paper'?20:24,'text');
 if(is3d(kind)&&kind!=='wheat'&&!/^[A-Za-z0-9 /:._-]+$/.test(text))problem('Use ASCII for the 3D receipt field; longer or Cyrillic copy belongs in a 2D card');
 return {id:id(s.id,'shot id'),kind,seconds:s.seconds,camera,palette,text,finish,texture,density,heroine,...drift,secondary:s.secondary===undefined||s.secondary===''?'':one(s.secondary,32,'secondary')};
}
function plan(p){
 if(!Array.isArray(p.shots)||!p.shots.length||p.shots.length>7)problem('Use 1–7 shots');
 const shots=p.shots.map(shot);
 if(new Set(shots.map(x=>x.id)).size!==shots.length)problem('Shot IDs must be unique');
 const duration=shots.reduce((a,x)=>a+x.seconds,0);if(duration>40)problem('First version supports up to 40 seconds per project');
 return {slug:id(p.slug,'project slug'),title:one(p.title,60,'title'),brief:one(p.brief,500,'brief'),shots};
}
const projectInfo=p=>({...p,shots:p.shots.map(s=>({...s,engine:route(s.kind)}))});
async function lock(p,fn){
 const pathLock=p+'.lock';let l;
 try{l=await fs.open(pathLock,'wx');}catch(e){if(e.code==='EEXIST')problem('Project is being updated; retry after reading it');throw e;}
 try{return await fn();}finally{await l.close();await fs.unlink(pathLock).catch(()=>{});}
}
function exec(exe,args,{cwd,signal,onText,timeout=1200000}={}){
 return new Promise((ok,fail)=>{
   const p=spawn(exe,args,{cwd,windowsHide:true,stdio:['ignore','pipe','pipe'],signal});
   let out='',captured;
   const deadline=setTimeout(()=>{captured=Error('Worker timeout');p.kill()},timeout);
   for(const k of ['stdout','stderr'])p[k].on('data',b=>{out=(out+b.toString()).slice(-9000);onText?.(b.toString());});
   p.on('error',e=>{captured=e;});
   p.on('close',code=>{clearTimeout(deadline);if(captured||code!==0){fail(captured||Error(out.trim().split(/\r?\n/).slice(-9).join('\n')||'Process failed: '+code));return;}ok(out);});
 });
}
// Keep compact native PNGs byte-identical. Large beauty frames are often 6–12 MB,
// so provide a bounded review JPEG over the same read-only MCP route. FFmpeg reads
// verified bytes from a pipe; it never receives an image filename or writes a file.
const REVIEW_LIMIT=1700000;
function jpegFromPng(ff,bytes,w,h,q){
 return new Promise((ok,fail)=>{
  const args=['-hide_banner','-loglevel','error','-nostdin','-threads','2','-f','image2pipe','-c:v','png','-protocol_whitelist','pipe','-i','pipe:0',
   '-an','-filter_threads','2','-vf','scale='+w+':'+h+':force_original_aspect_ratio=decrease:flags=lanczos,setsar=1',
   '-frames:v','1','-c:v','mjpeg','-pix_fmt','yuvj420p','-q:v',String(q),'-threads','2','-f','image2pipe','pipe:1'];
  const proc=spawn(ff,args,{windowsHide:true,stdio:['pipe','pipe','ignore']});
  let n=0,large=false,expired=false;const buf=[];
  const timer=setTimeout(()=>{expired=true;proc.kill();},18000);
  proc.stdin.on('error',()=>{}); // exit status below reports invalid PNGs
  proc.stdout.on('data',b=>{n+=b.length;if(n>REVIEW_LIMIT){large=true;proc.kill();}else buf.push(b);});
  proc.once('error',e=>{clearTimeout(timer);fail(e);});
  proc.once('close',code=>{
   clearTimeout(timer);
   if(large)return ok(null);
   if(expired||code!==0||n<4)return fail(Error('Could not generate the review JPEG'));
   const jpeg=Buffer.concat(buf);
   if(jpeg.readUInt16BE(0)!==0xffd8||jpeg.readUInt16BE(n-2)!==0xffd9)return fail(Error('Invalid review JPEG'));
   ok(jpeg);
  });
  proc.stdin.end(bytes);
 });
}
async function shotReview(loc,s,app){
 if(typeof s.cacheKey!=='string'||!/^[a-f0-9]{20}$/.test(s.cacheKey))problem('Unrecognized local preview key');
 const file=path.join(loc.cache,id(s.id,'shot'),s.cacheKey,'preview.png');
 const st=await fs.lstat(file);
 if(!st.isFile()||st.isSymbolicLink()||st.size<24||st.size>33554432||diff(await fs.realpath(file),file))problem('Unrecognized local preview');
 const png=await fs.readFile(file);
 if(png.length!==st.size||!png.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex'))||png.toString('ascii',12,16)!=='IHDR')problem('Invalid preview image');
 const w=png.readUInt32BE(16),h=png.readUInt32BE(20);
 if(w<1||h<1||w>4096||h>4096||w*h>8500000)problem('Unrecognized preview dimensions');
 if(png.length<=REVIEW_LIMIT)return {type:'image',mimeType:'image/png',data:png.toString('base64')};
 for(const [width,height,q] of [[900,1600,4],[576,1024,7]]){
  const jpeg=await jpegFromPng(envBinary('ffmpeg',app),png,Math.min(w,width),Math.min(h,height),q);
  if(jpeg)return {type:'image',mimeType:'image/jpeg',data:jpeg.toString('base64')};
 }
 problem('Review JPEG exceeded the size limit');
}
const peeker=async (app,n)=>{try{return (await exec(envBinary(n,app),[n==='blender'?'--version':'-version'],{timeout:10000})).split(/\r?\n/)[0];}catch{return null;}};
const sha=(x)=>createHash('sha256').update(x).digest('hex');
const cacheKey=(p,cfg,hash)=>sha(JSON.stringify([p.kind,p.text,p.secondary,p.seconds,p.palette,p.finish,p.texture,is3d(p.kind)?p.camera:null,p.kind==='wheat'?p.density:p.kind==='cash'?[p.density,p.wind,p.seed]:null,cfg,hash])).slice(0,20);
function ms(x){return (x).toFixed(3);}
function encode(q){return ['-an','-c:v','libx264','-threads','3','-preset',(q==='final'||q==='cinema')?'fast':'ultrafast','-crf',(q==='final'||q==='cinema')?'18':'21','-pix_fmt','yuv420p'];}
const ffBase=['-hide_banner','-loglevel','error','-nostdin','-n'];
const engineFiles=['scene.py','wheat.py','wheat-cinematic.py','flat.mjs','finish.mjs'];
async function hashFiles(){const b=await Promise.all(engineFiles.map(f=>fs.readFile(path.join(lib,f))));return sha(Buffer.concat(b));}
async function checkedOutput(ffprobe,file,cfg,duration){
 const raw=await exec(ffprobe,['-v','error','-show_entries','format=duration:stream=codec_type,width,height','-of','json',file],{timeout:15000});
 const data=JSON.parse(raw);
 if(!data.streams.some(x=>x.codec_type==='video'&&x.width===cfg.width&&x.height===cfg.height)||Math.abs(Number(data.format.duration)-duration)>.17)problem('Render output dimensions or duration did not pass verification');
 return data;
}
async function clip({app,spec,q,loc,stage,signal,notify,sourceHash,look}){
 const cfg=profiles[q],heroSha=spec.heroine==='atelier'?sha(await fs.readFile(path.join(lib,'heroine.py'))):'';
 const cashSha=spec.kind==='cash'?(await Promise.all(cashFiles(spec).map(async f=>sha(await fs.readFile(path.join(lib,f)))))).join(''):'';
 const cashLook=spec.kind==='cash'?(look??(win&&q!=='boards'?'realtime':'pathtrace')):null;
 const cashSettings=cashLook?{fastEngine:cashLook==='realtime',cyclesGPU:cashLook==='pathtrace'&&win}:{}; 
 // The standard variant intentionally serializes exactly the 0.6 cache input.
 if(spec.kind==='cash'&&spec.cashStyle==='vault')cashSettings.cashStyle='vault';
 const key=cacheKey(spec,{...cfg,...cashSettings,still:is3d(spec.kind)&&q==='boards'},sourceHash+heroSha+cashSha);
 const base=await directory(loc.cache,spec.id);
 const dest=path.join(base,key);
 const old=await fs.lstat(dest).catch(e=>e.code==='ENOENT'?null:Promise.reject(e));
 if(old?.isDirectory()&&!old.isSymbolicLink()&&!diff(await fs.realpath(dest),dest)&&existsSync(path.join(dest,'shot.mp4'))&&(!is3d(spec.kind)||existsSync(path.join(dest,'scene.blend')))){
   return {id:spec.id,engine:route(spec.kind),file:path.join(dest,'shot.mp4'),source:path.join(dest,is3d(spec.kind)?'scene.blend':'graphic.ass'),preview:path.join(dest,'preview.png'),cached:true,cacheKey:key};
 }
 if(old)problem('An incomplete cache folder exists for '+spec.id);
 const work=await directory(stage,'shot-'+spec.id);
 const ff=envBinary('ffmpeg',app),fp=envBinary('ffprobe',app),bl=envBinary('blender',app);
 const o=path.join(work,'shot.mp4');
 if(is3d(spec.kind)){
  const frames=Math.round(cfg.fps*spec.seconds);
  const c={...cfg,...cashSettings,kind:spec.kind,dir:work,fps:cfg.fps,frames,receipt:spec.text,camera:spec.camera,palette:spec.palette,finish:spec.finish,texture:spec.texture,density:spec.density,wind:spec.wind,seed:spec.seed,still:q==='boards'};
  await put(path.join(work,'shot.json'),c);
  let frame=0;
  await exec(bl,['-b','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1','--python',path.join(lib,spec.kind==='cash'?cashFiles(spec)[0]:spec.kind==='wheat'?(spec.heroine==='atelier'?'heroine.py':CINEMATIC.includes(spec.camera)?'wheat-cinematic.py':'wheat.py'):'scene.py'),'--',path.join(work,'shot.json')],{cwd:work,signal,timeout:1500000,onText:t=>{
    const f=[...t.matchAll(/Fra:(\d+)/g)].at(-1);if(f&&+f[1]>frame){frame=+f[1];notify(Math.min(.96,frame/frames));}
  }});
  if(q==='boards'){
   const f=await makeFinish(work,{...cfg,...spec},'fade=t=in:st=0:d=0.25');
   await exec(ff,[...ffBase,'-loop','1','-framerate','30','-i','preview.png',...f.inputs,...f.filters,'-t',ms(spec.seconds),...encode(q),o],{cwd:work,signal});
   if(spec.finish==='indigo-print'){
    await fs.rename(path.join(work,'preview.png'),path.join(work,'source-frame.png'));
    await exec(ff,[...ffBase,'-ss',ms(spec.seconds*.50),'-i',o,'-frames:v','1','-threads','1','preview.png'],{cwd:work,signal});
    await fs.unlink(path.join(work,'source-frame.png')).catch(()=>{});
   }
  }else{
   const f=await makeFinish(work,{...cfg,...spec},'fps='+String(cfg.outputFps??30)+(spec.kind==='macro'?',fade=t=in:st=0.13:d=0.26':''));
   await exec(ff,[...ffBase,'-framerate',String(cfg.fps),'-start_number','1','-i','frames/shot_%04d.png',...f.inputs,...f.filters,'-t',ms(spec.seconds),...encode(q),o],{cwd:work,signal});
   await exec(ff,[...ffBase,'-ss',ms(spec.seconds*.50),'-i',o,'-frames:v','1','-threads','1','preview.png'],{cwd:work,signal});
   await fs.rm(path.join(work,'frames'),{recursive:true,force:true});
  }
 }else{
  const c=await cards({...cfg,...spec},work);
  const f=await makeFinish(work,{...cfg,...spec},'ass=graphic.ass'+(spec.kind==='paper'?',fade=t=in:d=0.13':''));
  await exec(ff,[...ffBase,'-f','lavfi','-i','color=c=0x'+c.background+':size='+cfg.width+'x'+cfg.height+':rate='+(cfg.outputFps??30),...f.inputs,...f.filters,'-t',ms(spec.seconds),...encode(q),o],{cwd:work,signal});
  await exec(ff,[...ffBase,'-ss',ms(spec.seconds*.59),'-i',o,'-frames:v','1','-threads','1','preview.png'],{cwd:work,signal});
 }
 await fs.unlink(path.join(work,'print.pam')).catch(()=>{});
 await checkedOutput(fp,o,cfg,spec.seconds);
 await fs.rename(work,dest);
 return {id:spec.id,engine:route(spec.kind),file:path.join(dest,'shot.mp4'),source:path.join(dest,is3d(spec.kind)?'scene.blend':'graphic.ass'),preview:path.join(dest,'preview.png'),cached:false,cacheKey:key};
}
function jobFile(loc,jid){
 if(typeof jid!=='string'||!HEX.test(jid))problem('Invalid job ID');
 return path.join(loc.jobs,jid+'.json');
}
function pub(j){const {snapshot,...x}=j;return x;}
function htmlEscape(s){return String(s).replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));}
function linkFrom(from,p){return path.relative(from,p).split(path.sep).map(encodeURIComponent).join('/');}
// Sample the delivered cut (not thumbnails or the raw Blender frames). Times are
// relative to the rendered file, including for single-shot rehearsal jobs.
async function motionSheet(ff,stage,shots,signal,fps=30){
 const w=216,h=384,gap=4,margin=8,bg='0x111719';
 let frames=0;
 const cuts=shots.map(s=>({id:s.id,end:(frames+=s.seconds*fps)}));
 const samples=[.07,.27,.5,.73,.93].map(t=>{
  const frame=Math.floor(frames*t),atMs=Math.round(frame*1000/fps);
  const timecode=new Date(atMs).toISOString().slice(14,23);
  return {frame,atMs,timecode,shotId:cuts.find(x=>frame<x.end).id};
 });
 const width=2*margin+samples.length*(w+gap)-gap,height=h+2*margin+36;
 const lines=samples.map((s,i)=>'Dialogue: 0,0:00:00.00,0:00:02.00,Time,,0,0,0,,{\\pos('+(margin+w/2+i*(w+gap))+','+(h+margin+20)+')}'+s.timecode);
 const ass=['[Script Info]','ScriptType: v4.00+','PlayResX: '+width,'PlayResY: '+height,
  '[V4+ Styles]',
  'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
  'Style: Time,Arial,22,&H009DDCFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,1,0,0,5,0,0,0,1',
  '[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',...lines,''].join('\n');
 const labels=path.join(stage,'timeline.ass'), reviewTmp='review-'+uid()+'.jpg';
 await fs.writeFile(labels,ass,{flag:'wx'});
 try{
  const filter=["select='"+samples.map(s=>'eq(n,'+s.frame+')').join('+')+"'",
   'scale='+w+':'+h+':flags=lanczos','setsar=1','tile='+samples.length+'x1:margin='+margin+':padding='+gap+':color='+bg,
   'pad='+width+':'+height+':0:0:'+bg,'setpts=PTS-STARTPTS','ass=timeline.ass'].join(',');
  await exec(ff,[...ffBase,'-filter_threads','2','-i','film.mp4','-an','-vf',filter,'-frames:v','1','-threads','1','-q:v','2','-update','1',reviewTmp],{cwd:stage,signal});
  const bytes=(await fs.stat(path.join(stage,reviewTmp))).size;
  if(!bytes||bytes>1700000)problem('Unexpected contact sheet size');
  await fs.rename(path.join(stage,reviewTmp),path.join(stage,'review.jpg'));
  return {sheet:'review.jpg',fps,width,height,samples};
 }finally{await fs.unlink(labels).catch(()=>{}); await fs.unlink(path.join(stage,reviewTmp)).catch(()=>{});}
}
async function board(loc,p,j,shots,manifest,stage){
 const parts=shots.map((s,i)=>'<article><img src="'+linkFrom(stage,s.preview)+'" alt="Шот '+(i+1)+'"><b>'+htmlEscape(s.id)+'</b><small>'+htmlEscape(s.engine)+'</small><a href="'+linkFrom(stage,s.source)+'">Исходник</a></article>').join('');
 const title=htmlEscape(p.title)+(j.shotId?' · Проба: '+htmlEscape(j.shotId):'');
 const seek=manifest.review.samples.map(s=>'<button type="button" data-frame="'+s.frame+'" title="'+htmlEscape(s.shotId)+'">'+s.timecode+'</button>').join('');
 const info=j.quality==='boards'?'Сториборд: 3D-кадры без движения.':manifest.resolution+' · MP4 '+manifest.outputFps+' fps';
 const page=`<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${title}</title><style>
*{box-sizing:border-box}
body{margin:0 auto;max-width:1280px;padding:24px;color:#f8eedc;background:#111719;font:15px system-ui}
h1{font-size:clamp(35px,8vw,82px);letter-spacing:-.07em;margin:.2em 0;overflow-wrap:anywhere}
.eyebrow,small{color:#c6a575}a{color:#ffdc9d}
main{display:grid;grid-template-columns:minmax(200px,360px) 1fr;gap:26px}main>div{min-width:0}
video{width:100%;max-height:76vh;border-radius:10px;background:#000}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px}
article{display:flex;flex-direction:column;gap:6px;border:1px solid #444038;padding:8px;border-radius:7px;min-width:0;overflow-wrap:anywhere}
img{width:100%;height:auto}.links{display:flex;gap:12px;flex-wrap:wrap}
.seek{display:flex;gap:6px;flex-wrap:wrap}
.seek button{cursor:pointer;background:#20282b;border:1px solid #444038;padding:6px;border-radius:4px;color:#ffdc9d;font:13px monospace}
.seek button:hover,.seek button:focus{border-color:currentColor}
@media(max-width:680px){main{grid-template-columns:1fr}}
</style>
<div class="eyebrow">M I D A S &nbsp; / &nbsp; S T U D I O</div>
<h1>${title}</h1><p>${htmlEscape(p.brief)}</p>
<main><video src="film.mp4" controls preload="metadata"></video>
<div>
<h2>Проверка движения</h2>
<a href="review.jpg"><img src="review.jpg" alt="Пять кадров из готового видео с таймкодами"></a>
<div class="seek">${seek}</div>
<h2>Шоты</h2><section class="cards">${parts}</section>
<h2>Мастер</h2>
<p class="links"><a href="film.mp4">MP4</a><a href="score.wav">Музыка</a><a href="foley.wav">Звуковые эффекты</a><a href="render.json">План рендера</a></p>
<p><small>${htmlEscape(info)}</small></p></div></main>
<script>
const v=document.querySelector("video");
for(const b of document.querySelectorAll("[data-frame]"))b.onclick=()=>{
 v.pause();v.currentTime=(Number(b.dataset.frame)+.5)/${manifest.outputFps};
};
</script></html>`;
 await fs.writeFile(path.join(stage,'index.html'),page);
}
async function work(app,root,slug,jid){
 const loc=await store(root,slug);
 const jp=jobFile(loc,jid),j=await read(jp), snapshot=j.snapshot;
 const active=path.join(loc.folder,'worker.lock');let f;
 try{f=await fs.open(active,'wx');}catch(e){j.status='failed';j.error='Another render is running for this project';await put(jp,j);return;}
 const controller=new AbortController();
 const st=await directory(loc.folder,'Renders'),stage=await directory(st,jid),tmp=await directory(stage,'Work');
 const q=j.quality,cfg=profiles[q],ff=envBinary('ffmpeg',app),fp=envBinary('ffprobe',app);
 let last=0, queue=Promise.resolve();
 const update=(patch={})=>{Object.assign(j,patch,{updatedAt:new Date().toISOString()});const d=JSON.parse(JSON.stringify(j));queue=queue.catch(()=>{}).then(()=>put(jp,d));return queue;};
 const timer=setInterval(()=>{if(existsSync(path.join(loc.jobs,jid+'.cancel')))controller.abort();},500);
 try{
  await update({status:'running',pid:process.pid,progress:0});
  if(j.kind==='character'){
   const source=j.sourceJobId===undefined?null:await characterSource(loc,slug,j);
   const out=await makeCharacter({app,stage,tmp,j,source,lib,ff,bl:envBinary('blender',app),exec,ffBase,signal:controller.signal,read,put,update});
   if(controller.signal.aborted)problem('Cancelled');
   await update({status:'complete',progress:100,currentShot:null,...out});
   return;
  }
  const sourceHash=await hashFiles();
  const shots=[];
  for(const [i,spec] of snapshot.shots.entries()){
   if(controller.signal.aborted)problem('Cancelled');
   await update({progress:Math.round((i/snapshot.shots.length)*92),currentShot:spec.id});
   const r=await clip({app,spec,q,loc,stage:tmp,signal:controller.signal,sourceHash,look:j.look,notify:f=>{
    if(Date.now()-last<1400)return;last=Date.now();void update({progress:Math.min(91,Math.round((i+f)/snapshot.shots.length*92))}).catch(()=>{});
   }});
   if(spec.kind==='cash')Object.assign(r,{cash:{cashStyle:spec.cashStyle??'studio',look:j.look??(win&&q!=='boards'?'realtime':'pathtrace'),camera:spec.camera,wind:spec.wind,density:spec.density,seed:spec.seed,palette:spec.palette}});
   shots.push(r);
  }
  await update({progress:93,currentShot:'assembly'});
  const cues=await soundtrack(stage,snapshot);
  const total=snapshot.shots.reduce((a,x)=>a+x.seconds,0);
  const args=[...ffBase,'-filter_complex_threads','2'];
  for(const s of shots)args.push('-i',s.file);
  const n=shots.length, g=shots.map((_,i)=>'['+i+':v]').join('')+'concat=n='+n+':v=1:a=0[v];['+n+':a]['+(n+1)+':a]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.88:level=0[a]';
  const file=path.join(stage,'film.mp4');
  args.push('-i',path.join(stage,'score.wav'),'-i',path.join(stage,'foley.wav'),'-filter_complex',g,'-map','[v]','-map','[a]','-t',String(total),'-c:v','libx264','-threads','3','-preset',(q==='final'||q==='cinema')?'fast':'veryfast','-crf',(q==='final'||q==='cinema')?'18':'20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',file);
  await exec(ff,args,{cwd:stage,signal:controller.signal});
  const checked=await checkedOutput(fp,file,cfg,total);
  if(!checked.streams.some(x=>x.codec_type==='audio'))problem('No audio in final output');
  await update({progress:98,currentShot:'review'});
  const review=await motionSheet(ff,stage,snapshot.shots,controller.signal,cfg.outputFps??30);
  const manifest={project:snapshot.slug,revision:snapshot.revision,jobId:jid,shotId:j.shotId,review,kind:q,resolution:cfg.width+'x'+cfg.height,outputFps:cfg.outputFps??30,source3dFps:q==='boards'?0:cfg.fps,durationSeconds:total,shots,cues,bytes:(await fs.stat(file)).size};
  await put(path.join(stage,'render.json'),manifest);
  await board(loc,snapshot,j,shots,manifest,stage);
  await update({status:'complete',progress:100,currentShot:null,file,sources:shots.map(s=>({id:s.id,source:s.source,cash:s.cash})),board:path.join(stage,'index.html'),contactSheet:path.join(stage,review.sheet),manifest:path.join(stage,'render.json'),cachedShots:shots.filter(x=>x.cached).map(x=>x.id),renderedShots:shots.filter(x=>!x.cached).map(x=>x.id),resolution:manifest.resolution,durationSeconds:total});
 }catch(e){await update({status:controller.signal.aborted?'cancelled':'failed',error:String(e.message).slice(-4000)});}
 finally{clearInterval(timer);await f.close();await fs.unlink(active).catch(()=>{});await fs.rmdir(tmp).catch(()=>{});}
}
async function request(app,root,slug,quality,expectedRevision,shotId,look){
 if(!Object.hasOwn(profiles,quality))problem('Use boards, draft, final or cinema');
 const loc=await store(root,slug);
 const p=await read(loc.project);
 if(p.revision!==expectedRevision)problem('Expected revision '+p.revision);
 if(shotId!==undefined){
  id(shotId,'shot id');
  const selected=p.shots.find(s=>s.id===shotId);
  if(!selected)problem('Shot not found');
  p.shots=[selected]; // Only the private job snapshot; storyboard.json is unchanged.
 }
 if(look!==undefined&&(!['realtime','pathtrace'].includes(look)||!p.shots.some(s=>s.kind==='cash')))problem('Select a cash shot to specify realtime or pathtrace');
 for(const s of p.shots)if(s.kind==='cash'&&cashFiles(s).some(name=>!existsSync(path.join(lib,name))))problem('Money Rain renderer and mascot source both required for '+(s.cashStyle??'studio'));
 if(p.shots.some(s=>is3d(s.kind))&&!await peeker(app,'blender'))problem('This project needs Blender. No 2D substitution was made.');
 if(!await peeker(app,'ffmpeg'))problem('FFmpeg is missing');
 return launch(app,root,loc,slug,p,{quality,shotId,look});
}
async function characterSource(loc,slug,{sourceJobId,sourceFrame=1,shotId,revision}){
 const src=await read(jobFile(loc,sourceJobId));
 if(src.slug!==slug||src.jobId!==sourceJobId||src.status!=='complete'||src.revision!==revision||src.kind==='character')problem('Use a completed film job for this project and revision');
 const stage=path.join(loc.folder,'Renders',sourceJobId);
 if(diff(await fs.realpath(stage),stage))problem('Unrecognized render folder');
 const manifest=await read(path.join(stage,'render.json'));
 if(manifest.project!==slug||manifest.jobId!==sourceJobId||manifest.revision!==revision)problem('Mismatched film manifest');
 const shot=manifest.shots?.find(s=>s.id===shotId);
 if(!shot||typeof shot.cacheKey!=='string'||!/^[a-f0-9]{20}$/.test(shot.cacheKey))problem('Shot not in this render');
 // Ignore paths from the manifest. Use only a validated cache key under the selected project.
 const p=path.join(loc.cache,id(shotId,'shot id'),shot.cacheKey,'scene.blend');
 if(!(await fs.lstat(p)).isFile()||diff(await fs.realpath(p),p))problem('Unrecognized Blender source');
 const meta=await read(path.join(path.dirname(p),'shot.json'));
 if(!Number.isInteger(meta.fps)||meta.fps<1||meta.fps>120||!Number.isInteger(meta.frames)||meta.frames<1||meta.frames>1200)problem('Unrecognized shot timing');
 if(!Number.isInteger(sourceFrame)||sourceFrame<1||sourceFrame>meta.frames)problem('sourceFrame must be 1–'+meta.frames+' (Blender source frames)');
 return {file:p,fps:meta.fps,frames:meta.frames};
}
async function characterRequest(app,root,{slug,shotId,sourceJobId,sourceFrame,expectedRevision,framing='bust',lighting='studio',turntable=false}){
 const loc=await store(root,slug),p=await read(loc.project);
 if(p.revision!==expectedRevision)problem('Expected revision '+p.revision);
 id(shotId,'shot id');
 const selected=p.shots.find(s=>s.id===shotId);
 if(!['wheat','cash'].includes(selected?.kind))problem('Select a wheat or cash character shot from studio_get');
 if(selected.kind==='wheat'&&sourceJobId===undefined&&selected.heroine!=='atelier')problem('Select an Atelier shot or set heroine to atelier with studio_edit');
 if(!framings.includes(framing)||!lightModes.includes(lighting)||typeof turntable!=='boolean')problem('Unknown character sheet options');
 p.shots=[selected];
 if(sourceFrame!==undefined&&sourceJobId===undefined)problem('sourceFrame requires a completed sourceJobId');
 if(sourceJobId!==undefined)await characterSource(loc,slug,{sourceJobId,sourceFrame,shotId,revision:p.revision});
 else if(!existsSync(path.join(lib,selected.kind==='cash'?cashFiles(selected)[1]:'heroine.py')))problem('The studio character generator is not installed');
 if(!await peeker(app,'blender')||!await peeker(app,'ffmpeg'))problem('A character sheet requires Blender and FFmpeg');
 return launch(app,root,loc,slug,p,{kind:'character',shotId,sourceJobId,sourceFrame:sourceJobId?(sourceFrame??1):undefined,framing,lighting,turntable});
}
async function launch(app,root,loc,slug,p,options){
 const jobId=uid(), jp=jobFile(loc,jobId);
 const j={jobId,slug,...options,revision:p.revision,status:'queued',progress:0,snapshot:p,updatedAt:new Date().toISOString()};
 await put(jp,j,false);
 const child=spawn(process.execPath,[fileURLToPath(import.meta.url),'worker',app,root,slug,jobId],{stdio:'ignore',windowsHide:true,detached:true});
 child.on('error',e=>{void put(jp,{...j,status:'failed',error:e.message}).catch(()=>{});});
 child.unref();
 return pub(j);
}
async function jobState(root,slug,jid){
 const loc=await store(root,slug);
 const j=await read(jobFile(loc,jid));
 if(j.status==='running'&&j.pid&&Date.now()-Date.parse(j.updatedAt)>30000){
  try{process.kill(j.pid,0);}catch{return pub({...j,status:'interrupted',error:'Worker stopped. Start a new render; ready shot caches are kept.'});}
 }
 if(j.status==='queued'&&Date.now()-Date.parse(j.updatedAt)>60000)return pub({...j,status:'interrupted',error:'Worker did not start.'});
 return pub(j);
}
const S=description=>({type:'string',description}),I=description=>({type:'integer',description}),E=(...v)=>({type:'string',enum:v});
const O=(properties={},required=[])=>({type:'object',properties,required,additionalProperties:false});
const motionSettings={
 cashStyle:{...E(...CASH_STYLES),description:'Cash only: studio = original model, vault = Noir model and detail camera'},
 density:{type:'number',minimum:.5,maximum:1.6,description:'Wheat or paper density 0.5–1.6'},
 wind:{type:'number',minimum:.2,maximum:2.2,description:'Cash only: paper drift strength 0.2–2.2'},
 seed:{type:'integer',minimum:1,maximum:1000000000,description:'Cash only: deterministic note layout, 1–1000000000'}
};
const shotSchema=O({id:S('Unique shot id, e.g. s01'),kind:E(...KINDS),seconds:I('2–10 seconds'),camera:E(...CAMERAS),palette:E(...PALETTES),finish:E(...finishes),texture:I('Halftone intensity 0–100'),...motionSettings,heroine:E(...HEROINE),text:S('Editable title/receipt value. 3D receipt field is ASCII.'),secondary:S('Optional subtitle for a title')},['id','kind','seconds','text']);
const slug=S('Project slug, e.g. receipt-tomorrow');
const expectedRevision=I('Revision from studio_get');
const jobId=S('Output of studio_render or studio_character_sheet');
export function attachStudio({app,root,tool,json,adobeStatus}){
 tool('studio_character_sheet','Create an isolated editable 3D character and four labeled orthographic views. Use a cash or Atelier wheat shot. Optional sourceJobId extracts the exact MASCOT or HEROINE collection from a completed shot instead. Poll studio_status; studio_review returns the JPEG.',O({slug,expectedRevision,shotId:S('Wheat or cash shot ID from studio_get'),sourceJobId:S('Optional completed film job with a tagged character, same project and revision'),sourceFrame:I('Optional original Blender frame starting at 1. Only with sourceJobId; defaults to 1.'),framing:E(...framings),lighting:E(...lightModes),turntable:{type:'boolean',description:'Include fifth rear three-quarter view and a five-view GIF proof'}},['slug','expectedRevision','shotId']),async a=>characterRequest(app,root,a));
 tool('studio_engines','List installed creation engines and supported shot routes. Blender runs without a window. No cloud API.',O(),async()=>({ffmpeg:await peeker(app,'ffmpeg'),blender:await peeker(app,'blender'),afterEffects:adobeStatus?await adobeStatus():null,supported:{macro:route('macro'),hero:route('hero'),paper:route('paper'),title:route('title'),wheat:route('wheat'),cash:route('cash')},cash:{preset:'money-rain',presets:['money-rain','money-rain-noir'],styles:CASH_STYLES,vaultCameras:VAULT_CAMERAS,looks:['realtime','pathtrace'],cameras:CASH_CAMERAS,palettes:['amber','ice'],controls:motionSettings,isolatedCharacter:true},profiles:Object.keys(profiles),finishes,wheatStaging:CINEMATIC,heroineDesigns:HEROINE,scope:'Configurable Receipt from Tomorrow, Wheat Field, cinematic Wheat Field, Atelier, Money Rain and Noir. No arbitrary 3D generation.'}),{read:true});
 tool('studio_create','Create a fresh editable MIDAS production. Pass preset receipt, wheat, cinematic-wheat, atelier-wheat, money-rain or money-rain-noir; optionally pass your own title, brief and structured shots using the supported templates. Does not overwrite a project.',O({slug,preset:E('receipt','wheat','cinematic-wheat','atelier-wheat','money-rain','money-rain-noir'),title:S('Optional title'),brief:S('Optional short brief'),shots:{type:'array',items:shotSchema,maxItems:7}},['slug']),async a=>{
  const loc=await store(root,a.slug);
  const next={revision:1,...plan({...(a.preset==='money-rain-noir'?moneyRainNoir:a.preset==='money-rain'?moneyRain:a.preset==='atelier-wheat'?atelierWheat:a.preset==='cinematic-wheat'?cinematicWheat:a.preset==='wheat'?wheat:pilot),...a}),createdAt:new Date().toISOString()};
  await put(loc.project,next,false);return projectInfo(next);
 });
 tool('studio_get','Read the production storyboard, revision, and per-shot renderer.',O({slug},['slug']),async a=>projectInfo(await read((await store(root,a.slug)).project)),{read:true});
 tool('studio_edit','Change one shot: camera, palette, timing or text. Cash supports density, wind, seed and cashStyle. Use camera detail only with vault. Cache for other shots stays valid.',O({slug,expectedRevision,id:S('Shot ID'),camera:E(...CAMERAS),palette:E(...PALETTES),finish:E(...finishes),texture:I('Halftone intensity 0–100'),...motionSettings,heroine:E(...HEROINE),seconds:I('Seconds'),text:S('Title or receipt field'),secondary:S('Subtitle')},['slug','expectedRevision','id']),async a=>{
  const loc=await store(root,a.slug);
  return lock(loc.project,async()=>{
   const p=await read(loc.project);if(p.revision!==a.expectedRevision)problem('Expected revision '+p.revision);
   if(!p.shots.some(s=>s.id===a.id))problem('Shot not found');
   const fields=Object.fromEntries(['camera','palette','seconds','text','secondary','finish','texture','density','heroine','wind','seed','cashStyle'].filter(k=>a[k]!==undefined).map(k=>[k,a[k]]));
   const next={...p,...plan({...p,shots:p.shots.map(s=>s.id===a.id?{...s,...fields}:s)}),revision:p.revision+1};
   await put(loc.project,next);return projectInfo(next);
  });
 });
 tool('studio_render','Render a local mixed 3D/2D film. boards = draft stills, draft = real animated 3D, final = 720x1280 and cinema = 1080x1920. Poll studio_status for MP4, WAV, sources and contact sheet. Optional shotId rehearses one shot. Cash only: look realtime = Eevee; pathtrace = Cycles. Omit look to choose by platform and quality.',O({slug,expectedRevision,quality:E('boards','draft','final','cinema'),look:E('realtime','pathtrace'),shotId:S('Optional: render only this shot, without editing the storyboard. Omit for the full film.')},['slug','expectedRevision']),async a=>request(app,root,a.slug,a.quality??'draft',a.expectedRevision,a.shotId,a.look));
 tool('studio_status','Read a durable render or character job. Report results only when complete. For character jobs use blend, contactSheet, board and optional turntableFile.',O({slug,jobId},['slug','jobId']),async a=>jobState(root,a.slug,a.jobId),{read:true});
 tool('studio_cancel','Cancel a production render without altering completed shot caches.',O({slug,jobId},['slug','jobId']),async a=>{
  const j=await jobState(root,a.slug,a.jobId);if(!['running','queued'].includes(j.status))problem('Not a running job');
  const where=await store(root,a.slug);await fs.writeFile(path.join(where.jobs,a.jobId+'.cancel'),'cancel');return {cancelling:true,jobId:a.jobId};
 });
 tool('studio_review','Inspect a completed film or character job. Character jobs return the 4-view JPEG. Film jobs return exact shot PNGs or size-limited JPEGs by default; motion returns five timestamped real frames in one JPEG.',O({slug,jobId,mode:E('shots','motion')},['slug','jobId']),async a=>{
  const j=await jobState(root,a.slug,a.jobId);if(j.status!=='complete')problem('Job not complete');
  const loc=await store(root,a.slug);
  const stage=path.join(loc.folder,'Renders',a.jobId);
  if(diff(await fs.realpath(stage),stage))problem('Unrecognized render folder');
  const manifest=await read(path.join(stage,'render.json'));
  if(j.kind==='character'){
   if(a.mode==='motion')problem('Use the default character sheet review. Optional five-angle GIF is in studio_status.turntableFile.');
   const p=path.join(stage,'character.jpg'),st=await fs.lstat(p);
   if(manifest.kind!=='character'||!st.isFile()||st.size>1700000||diff(await fs.realpath(p),p))problem('Unrecognized character sheet');
   return {content:[json({file:p,board:j.board,blend:j.blend,shotId:j.shotId,turntableFile:j.turntableFile,model:manifest.model,review:manifest.review}),
    {type:'image',mimeType:'image/jpeg',data:(await fs.readFile(p)).toString('base64')}]};
  }
  const content=[json({file:j.file,board:j.board,shotId:j.shotId,review:manifest.review,shots:manifest.shots.map(s=>({id:s.id,engine:s.engine,cached:s.cached,source:s.source,cash:s.cash}))})];
  if(a.mode==='motion'){
   if(manifest.review?.sheet!=='review.jpg')problem('This older job has no motion sheet. Render again or use mode shots.');
   const p=path.join(stage,'review.jpg'),st=await fs.lstat(p);
   if(!st.isFile()||st.size>1700000||diff(await fs.realpath(p),p))problem('Unrecognized contact sheet');
   content.push({type:'image',mimeType:'image/jpeg',data:(await fs.readFile(p)).toString('base64')});
   return {content};
  }
  if(a.mode!==undefined&&a.mode!=='shots')problem('Use shots or motion');
  for(const s of manifest.shots)content.push(await shotReview(loc,s,app));
  return {content};
 },{read:true});
}
if(process.argv[2]==='repair-review'&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const root=await fs.realpath(process.argv[3]??fsApp),slug=id(process.argv[4],'slug'),loc=await store(root,slug),jid=process.argv[5];
 const j=await read(jobFile(loc,jid));
 if(j.status!=='complete'||j.kind==='character'||j.slug!==slug)problem('Expected a completed film job');
 const stage=path.join(loc.folder,'Renders',jid), mpath=path.join(stage,'render.json');
 if(diff(await fs.realpath(stage),stage))problem('Unrecognized render folder');
 const m=await read(mpath),fps=m.outputFps;
 if(m.project!==slug||m.jobId!==jid||m.revision!==j.revision||![24,30].includes(fps))problem('Mismatched film manifest');
 m.review=await motionSheet(envBinary('ffmpeg',fsApp),stage,j.snapshot.shots,undefined,fps);
 await put(mpath,m);
 await board(loc,j.snapshot,j,m.shots,m,stage);
 console.log(JSON.stringify(m.review));
}
if(process.argv[2]==='worker'&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url))await work(process.argv[3],process.argv[4],process.argv[5],process.argv[6]);
if(process.argv[2]==='demo'&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const root=await fs.realpath(process.argv[4]??fsApp),quality=process.argv[3]??'draft',slug=process.argv[5]??pilot.slug;
 const loc=await store(root,slug);
 const mode=process.argv[6];
 const base=mode==='money-rain-noir'||slug==='money-rain-noir'?moneyRainNoir:mode==='money-rain'||slug==='money-rain'?moneyRain:mode==='atelier-wheat'||slug==='wheat-atelier'?atelierWheat:mode==='cinematic-wheat'||slug==='wheat-cinematic'?cinematicWheat:mode==='wheat'||slug==='wheat-field'?wheat:pilot;
 if(!existsSync(loc.project))await put(loc.project,{revision:1,...plan({...base,slug})},false);
 const p=await read(loc.project), j=await request(fsApp,root,slug,quality,p.revision,undefined,process.argv[7]);
 console.log(JSON.stringify(j));
 if(process.env.MIDAS_DEMO_WAIT==='1')for(;;){
   const cur=await jobState(root,slug,j.jobId);
   if(['complete','failed','cancelled','interrupted'].includes(cur.status)){console.log(JSON.stringify(cur));process.exitCode=cur.status==='complete'?0:1;break;}
   await new Promise(r=>setTimeout(r,1500));
 }
}
