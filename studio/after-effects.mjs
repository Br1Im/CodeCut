// MIDAS Cut 0.8 • local, data-only motion design -> Adobe ExtendScript + real FFmpeg proxy.
// No arbitrary code, process names, paths, render templates or expressions in the MCP schema.
import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {randomBytes,createHash} from 'node:crypto';
import {spawn} from 'node:child_process';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {setTimeout as delay} from 'node:timers/promises';
import {soundtrack} from './sound.mjs';

const tmpl=fileURLToPath(new URL('./ae-template.jsx',import.meta.url));
const win=process.platform==='win32';
const absKey=s=>win?s.toLowerCase():s;
const same=(a,b)=>absKey(a)===absKey(b);
const fail=x=>{throw Error(x)};
const expect=(x,msg)=>x||fail(msg);
const token=()=>randomBytes(10).toString('hex');
const digest=b=>createHash('sha256').update(b).digest('hex');
const txt=(x,n)=>typeof x==='string'&&x.trim()&&x.length<=n&&!/[\x00-\x1f\x7f\u2028\u2029]/.test(x)?x.trim():fail('Expected plain text, 1–'+n+' characters');
const bounded=(v,a,b,k)=>Number.isSafeInteger(v)&&v>=a&&v<=b?v:fail(k+' must be '+a+'–'+b);
const slug=x=>typeof x==='string'&&/^[a-z][a-z0-9-]{0,35}$/.test(x)?x:fail('Invalid project slug or shot identifier');
const hex=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)?x:fail('Invalid local ID');
const frame=(n,f)=>Math.round(n*f/1000);
const sec=n=>(n/1000).toFixed(3);
const time=(f,fps)=>Math.round(1000*f/fps);
const sep=n=>String(n+1).padStart(2,'0');
const S=description=>({type:'string',description}),I=description=>({type:'integer',description}),E=(...v)=>({type:'string',enum:v});
const O=(properties={},required=[])=>({type:'object',properties,required,additionalProperties:false});
const packageId=S('packageId from ae_prepare in this running station');
const aspectTable={'16:9':[1920,1080],'9:16':[1080,1920],'1:1':[1080,1080]};
const palettes={
 noir:{ink:'101319',light:'F8F1DF',accent:'F2B864',haze:'53412D',serif:true},
 indigo:{ink:'090C21',light:'EEF2FE',accent:'78E9E1',haze:'2B4887',serif:false},
 signal:{ink:'181511',light:'FFF3DE',accent:'FC663E',haze:'62302D',serif:false}
};
const schema=O({
 source:E('title','still','timeline','studio'),
 title:S('Optional text, 1–52 characters; required on source title. No layout or scripting markup.'),
 subtitle:S('Optional second line, 1–84 characters, requires title.'),
 previewQuality:E('half','full'),framing:E('fit','fill'),
 treatment:E('noir','indigo','signal'),placement:E('center','lower-third'),
 aspect:E('16:9','9:16','1:1'),transition:E('cut','ink'),
 titleStartMs:I('Title start in milliseconds, default zero'),titleEndMs:I('Exclusive end; default full title/still or up to 3 seconds'),
 durationMs:I('Only title/still, 1200–30000, default 4200'),motion:E('push','pull','locked'),
 score:E('original','silent'),imageId:S('Only still: ID from ae_assets for a PNG or JPEG in Inbox'),
 expectedRevision:I('Required on studio and timeline. Reject stale versions.'),
 slug:S('Only studio: existing project slug'),jobId:S('Only studio: completed studio_render film ID'),
 cards:{type:'array',maxItems:12,items:O({title:S('1–52 characters'),subtitle:S('Optional, up to 84 characters'),startMs:I('Start in ms'),endMs:I('Exclusive end in ms'),placement:E('center','lower-third')},['title','startMs','endMs'])}
},['source']);
const fileArgs=['-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm,avi,mpegts,mp3,wav,flac,ogg,aac'];
const base=['-hide_banner','-nostdin','-v','error','-n','-filter_threads','2','-filter_complex_threads','2'];
const vcodec=['-threads','3','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p'];
const soundCodec=['-ar','48000','-ac','2','-c:a','pcm_s16le'];
async function file(p,limit=8*1024**3){
 const s=await fs.lstat(p);
 expect(s.isFile()&&!s.isSymbolicLink()&&s.nlink===1&&s.size>0&&s.size<=limit&&same(p,await fs.realpath(p)),'Missing, linked or unexpected file in MIDAS workspace');
 return s;
}
async function sum(p){
 await file(p);
 const h=createHash('sha256');
 for await(const b of createReadStream(p))h.update(b);
 return h.digest('hex');
}
async function read(p){await file(p,2000000);return JSON.parse(await fs.readFile(p,'utf8'));}
async function exists(p){return fs.lstat(p).then(()=>true,e=>e.code==='ENOENT'?false:Promise.reject(e));}
async function executables(){
 if(!win)return {};
 const base=path.join(process.env.ProgramW6432||process.env.ProgramFiles||'C:\\Program Files','Adobe');
 const items=await fs.readdir(base,{withFileTypes:true}).catch(()=>[]);
 let fallback={};
 for(const item of items.filter(x=>x.isDirectory()&&/^Adobe After Effects (?:CC )?20[0-9]{2}(?:\.\d+)?$/i.test(x.name)).sort((a,b)=>b.name.localeCompare(a.name))){
  const folder=path.join(base,item.name,'Support Files');
  const app=path.join(folder,'AfterFX.exe'),renderer=path.join(folder,'aerender.exe');
  const ok=async p=>{try{const s=await fs.lstat(p);return s.isFile()&&s.size>0&&same(p,await fs.realpath(p))}catch{return false}};
  if(await ok(app)){
   if(await ok(renderer))return {app,renderer,label:item.name};
   if(!fallback.app)fallback={app,label:item.name};
  }
 }
 return fallback;
}
export async function adobeStatus(){
 const x=await executables();
 return {platform:process.platform,adapter:'MIDAS / After Effects 0.8',available:!!x.app,product:x.label??null,
   aerender:!!x.renderer,licenseChecked:false,canPrepare:true,localProof:'FFmpeg MP4, not Adobe output',
   inputs:['title','still','timeline','studio'],treatments:Object.keys(palettes),next:x.app?
   'Save work and leave an empty AE project. Prepare, review and launch from this session.':
   'Prepare packages and previews locally. For native output install licensed After Effects in its default Windows folder or run MIDAS.jsx manually on an AE workstation.'};
}
async function stills(inbox){
 const rows=(await fs.readdir(inbox,{withFileTypes:true})).filter(x=>x.isFile()&&/\.(png|jpe?g)$/i.test(x.name)).sort((a,b)=>a.name.localeCompare(b.name)).slice(0,500);
 const a=[];
 for(const x of rows){
  const p=path.join(inbox,x.name),s=await file(p,55000000).catch(()=>null);
  if(s)a.push({name:x.name,imageId:digest([absKey(x.name),s.size,s.mtimeMs].join('|')).slice(0,20),bytes:s.size});
 }
 return a;
}
async function film(root,a){
 const job=hex(a.jobId,16),name=slug(a.slug);
 const dir=path.join(root,'Studio',name);
 const j=await read(path.join(dir,'Jobs',job+'.json'));
 expect(j.jobId===job&&j.slug===name&&j.status==='complete'&&j.kind!=='character'&&j.revision===a.expectedRevision,'Choose a completed studio film at the stated revision');
 const current=await read(path.join(dir,'storyboard.json'));
 expect(current.slug===name&&current.revision===a.expectedRevision,'Studio project changed; render the latest revision');
 const r=path.join(dir,'Renders',job),m=await read(path.join(r,'render.json'));
 expect(m.jobId===job&&m.project===name&&m.revision===a.expectedRevision&&Array.isArray(m.shots)&&m.shots.length>0&&m.shots.length<=7&&m.shots.length===j.snapshot.shots.length,'Studio manifest mismatch');
 const clips=[];
 for(const [i,s] of m.shots.entries()){
  const snap=j.snapshot.shots[i];
  expect(s.id===snap.id,'Shot identifier mismatch');
  const p=path.join(dir,'Shots',slug(s.id),hex(s.cacheKey,20),'shot.mp4');
  await file(p);
  clips.push({file:p,ms:1000*bounded(snap.seconds,2,10,'Shot duration'),id:s.id});
 }
 const duration=clips.reduce((n,c)=>n+c.ms,0);
 expect(duration===m.durationSeconds*1000&&duration<=40000,'Invalid film timing');
 const width={boards:432,draft:432,final:720,cinema:1080}[m.kind],height=Math.round(width*16/9);
 expect([24,30].includes(m.outputFps)&&m.resolution===width+'x'+height,'Unexpected Studio format');
 return {clips,stage:r,duration,fps:m.outputFps,width,height,quality:m.kind};
}
function options(a){
 const use={title:['motion','durationMs','score'],still:['motion','durationMs','score','imageId','framing'],studio:['expectedRevision','slug','jobId'],timeline:['expectedRevision']}[a.source];
 for(const k of ['motion','durationMs','score','imageId','expectedRevision','slug','jobId','framing'])if(a[k]!==undefined&&!use.includes(k))fail(k+' is not valid for source '+a.source);
 if(a.source==='title'&&!a.title)fail('A title is required');
 if(!a.title&&[a.subtitle,a.titleStartMs,a.titleEndMs,a.placement].some(x=>x!==undefined))fail('Title fields require title');
 if(a.source==='studio'&&a.aspect&&a.aspect!=='9:16')fail('Studio preserves the original 9:16 frame');
 if(use.includes('expectedRevision'))bounded(a.expectedRevision,0,Number.MAX_SAFE_INTEGER-1,'expectedRevision');
}
function cards(a,D){
 const {fps,frames}=D;
 const rows=[...(a.cards??[])];
 if(a.title)rows.push({title:a.title,subtitle:a.subtitle,startMs:a.titleStartMs??0,endMs:a.titleEndMs??(['title','still'].includes(a.source)?D.durationMs:Math.min(D.durationMs,(a.titleStartMs??0)+3000)),placement:a.placement});
 let until=-1;
 return rows.sort((a,b)=>a.startMs-b.startMs).map(x=>{
  const f=frame(bounded(x.startMs,0,D.durationMs-1,'Card start'),fps),t=Math.min(frames,frame(bounded(x.endMs,x.startMs+1,D.durationMs,'Card end'),fps));
  expect(f>=until&&t-f>=Math.ceil(.55*fps),'Cards may not overlap and must last ≥ 0.55 s');until=t;
  return {title:txt(x.title,52),subtitle:x.subtitle===undefined?'':txt(x.subtitle,84),start:f,end:t,placement:x.placement??(a.source==='title'?'center':'lower-third')};
 });
}
async function setup(ctx,a){
 options(a);
 const stationary=a.source==='title'||a.source==='still';
 let durationMs,filmInfo,edit,picture;
 let [width,height]=aspectTable[a.aspect??(a.source==='studio'?'9:16':'16:9')],fps=30;
 if(stationary){
  durationMs=bounded(a.durationMs??4200,1200,30000,'durationMs');
  if(a.source==='still'){
   const found=(await stills(ctx.inbox)).find(x=>x.imageId===hex(a.imageId,20));
   expect(found,'Image not found or changed; refresh ae_assets');
   picture=path.join(ctx.inbox,found.name);
   const item=JSON.parse((await ctx.execute(ctx.fp,['-v','error','-protocol_whitelist','file,pipe','-f','image2','-pattern_type','none','-show_entries','stream=codec_name,width,height','-of','json','-i',picture])).data);
   const v=item.streams[0];
   expect(v&&['mjpeg','png'].includes(v.codec_name)&&v.width>=16&&v.height>=16&&v.width*v.height<=36000000,'Use a valid PNG or JPEG up to 36 MP');
  }
 }else if(a.source==='studio'){
  filmInfo=await film(ctx.root,a);durationMs=filmInfo.duration;
  ({width,height,fps}=filmInfo);
 }else{
  const cur=await ctx.project();expect(cur.revision===a.expectedRevision,'Timeline changed. Read get_timeline and retry.');
  edit=await ctx.validate(cur);expect(edit.clips.length,'Timeline is empty');
  durationMs=edit.clips.reduce((n,c)=>n+c.outMs-c.inMs,0);
  expect(durationMs<=180000,'For AE interchange select up to three minutes; native MIDAS editing still supports 15 minutes');
 }
 const D={format:'MIDAS-AE/1',source:a.source,revision:a.expectedRevision,width,height,fps,durationMs,frames:frame(durationMs,fps),treatment:a.treatment??'noir',motion:a.motion??(stationary?'push':'locked'),transition:a.transition??'cut',visuals:[],audio:[],layers:[]};
 D.palette=palettes[D.treatment]; D.cards=cards(a,D);
 D.previewQuality=a.previewQuality??'half';
 if(picture)D.framing=a.framing??'fill';
 if(filmInfo)D.studio={slug:a.slug,jobId:a.jobId,quality:filmInfo.quality};
 return {D,filmInfo,picture,edit};
}

// The same declarative layer list is interpreted by both render paths.
// No expression names, JSX fragments or filesystem locations come from a client.
function lighting(w,h,p){
 const buf=Buffer.allocUnsafe(w*h*3),a=rgb(p.ink),b=rgb(p.haze);
 let seed=341209;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const u=x/w,v=y/h,i=(y*w+x)*3;
  const band=Math.exp(-((u-.17)**2*2.7+(v-.15)**2*4.3))*.94+Math.exp(-((u-.90)**2*7+(v-.84)**2*9))*.54;
  const l=.76+.24*Math.cos((u-.36)*1.8+(v-.68)*1.5);
  seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  let noise=(seed/4294967296-.5)*8;
  for(let k=0;k<3;k++)buf[i+k]=Math.max(0,Math.min(255,Math.round((a[k]+(b[k]-a[k])*band)*l+noise)));
 }
 return Buffer.concat([Buffer.from('P6\n'+w+' '+h+'\n255\n','ascii'),buf]);
}
const rgb=h=>[0,2,4].map(i=>parseInt(h.slice(i,i+2),16));
function layout(D){
 const w=D.width,h=D.height,fps=D.fps,unit=Math.min(w,h),p=D.palette;
 const n=Math.round,add=l=>D.layers.push(l);
 if(D.transition==='ink')for(const [i,s] of D.visuals.entries()){
  if(!i)continue;
  const d=Math.min(n(.18*fps),Math.floor(D.visuals[i-1].frames/2),Math.floor(s.frames/2));
  if(d>0)add({kind:'solid',name:'Ink transition '+sep(i-1),x:n(w/2),y:n(h/2),w,h,colour:p.ink,opacity:92,fade:d,exit:d,start:s.start-d,end:s.start+d,move:0});
 }
 for(const [i,c] of D.cards.entries()){
  const below=c.placement==='lower-third';
  const center=n(h*(below?(D.source==='timeline'?.68:.777):.49)),x=n(w*.5),cw=below?.80:.86;
  const start=c.start,end=c.end;
  const enter=Math.min(n(.44*fps),Math.floor((end-start)*.34)),exit=Math.min(n(.24*fps),Math.floor((end-start)*.25));
  const size=Math.max(10,n(Math.min(unit*(below?.084:.143),w*cw/Math.max(1,c.title.length*.72))));
  const sub=Math.max(8,n(Math.min(unit*.033,w*cw/Math.max(1,c.subtitle.length*.68))));
  const shimmer={x,start,end,exit,fade:enter,move:0};
  const pad=n(unit*.034),ruleY=center+n(size*.69);
  const xw=Math.min(Math.round(w*.90),Math.max(Math.round(w*.32),Math.round(c.title.length*size*.7+pad*2),Math.round(c.subtitle.length*sub*.64+pad*2)));
  if(D.source!=='title')add({...shimmer,kind:'solid',name:'Matte '+sep(i),y:center+n(size*.16),w:xw,h:n(size*1.72+(c.subtitle?sub*2:0)+pad),colour:p.ink,opacity:82});
  const metric={...shimmer,kind:'text',name:'Title '+sep(i),y:center,move:n(unit*.038),size,maxWidth:n(w*cw),colour:p.light,serif:p.serif,weight:true,opacity:100,text:c.title};
  add(metric);
  add({...shimmer,kind:'solid',name:'Rule '+sep(i),w:n(Math.min(w*.18,unit*.22)),h:Math.max(2,n(unit*.0036)),colour:p.accent,opacity:95,y:ruleY,extend:true});
  if(c.subtitle)add({...metric,name:'Byline '+sep(i),text:c.subtitle,move:n(unit*.018),size:sub,weight:false,serif:false,y:ruleY+n(sub*1.18),start:start+Math.min(n(.17*fps),Math.floor(enter/2)),colour:D.source==='title'?p.accent:p.light});
 }
}
function captions(D,edit){
 for(const [i,c] of edit.captions.entries()){
  const start=Math.min(D.frames-1,frame(c.startMs,D.fps)),end=Math.min(D.frames,Math.max(start+1,frame(c.endMs,D.fps)));
  const text=txt(c.text,200),w=D.width,h=D.height,unit=Math.min(w,h);
  const lines=[];let s='';
  const len=Math.max(22,Math.round(w*.84/(unit*.042*.62)));
  for(const word of text.split(/\s+/)){
   if(s&&(s+' '+word).length>len){lines.push(s);s='';}
   s+=(s?' ':'')+word;
   while(s.length>len){lines.push(s.slice(0,len));s=s.slice(len);}
  }
  if(s)lines.push(s);
  const size=Math.round(Math.min(unit*.042,unit*.18/Math.max(1,lines.length)));
  D.layers.push({kind:'text',name:'Caption '+String(i+1).padStart(3,'0'),text:lines.join('\r'),x:Math.round(w*.5),y:Math.round(h*.91-size*(lines.length-1)*.52),start,end,fade:0,exit:0,move:0,size,maxWidth:Math.round(w*.88),weight:true,serif:false,outline:true,opacity:100,colour:'FFFFFF'});
 }
}
async function media(ctx,j,plan,ff){
 const {D,filmInfo,picture,edit}=plan,{frames:total,fps,width:w,height:h}=D,dir=j.dir;
 const write=(name,data)=>fs.writeFile(path.join(dir,name),data,{flag:'wx'});
 const copy=(p,n)=>fs.copyFile(p,path.join(dir,n),1);
 const addAudio=(file,name,start,frames)=>D.audio.push({file,name,start,frames});
 const addVisual=(file,name,start,frames,still=false)=>D.visuals.push({file,name,start,frames,still});
 const startAt=n=>frame(n,fps);
 const get=async c=>{
  const m=await ctx.source(c.assetId);expect(m.fingerprint===c.fingerprint,'Source changed on disk');await file(m.file);return m.file;
 };
 const scale=fill=>'scale='+w+':'+h+':force_original_aspect_ratio='+(fill?'increase':'decrease')+':force_divisible_by=2,'+(fill?'crop='+w+':'+h:'pad='+w+':'+h+':(ow-iw)/2:(oh-ih)/2')+',setsar=1';
 if(D.source==='still'||D.source==='title'){
  const bg='plate-01.png',tmp='texture.ppm';
  if(picture){
   await file(picture,55000000);
   const id=(await stills(ctx.inbox)).find(x=>x.imageId===j.imageId);
   expect(id,'Still changed; refresh ae_assets');
   await ff(['-protocol_whitelist','file,pipe','-f','image2','-pattern_type','none','-i',picture,'-vf',scale(D.framing==='fill')+',format=rgb24','-an','-frames:v','1','-threads','2','-update','1',bg]);
  }else{
   await write(tmp,lighting(w,h,D.palette));
   await ff(['-i',tmp,'-frames:v','1','-threads','2','-update','1',bg]);await fs.unlink(path.join(dir,tmp));
  }
  addVisual(bg,picture?'Image':'Light field',0,total,true);
  if(j.score!=='silent'){
   await soundtrack(dir,{shots:[{kind:'title',seconds:total/fps}]});
   addAudio('score.wav','Score',0,total);addAudio('foley.wav','Foley',0,total);
  }
  j.progress=51;
 }else if(filmInfo){
  let start=0;
  for(const [i,c] of filmInfo.clips.entries()){
   const name='plate-'+sep(i)+'.mp4';await file(c.file);await copy(c.file,name);
   addVisual(name,'Studio '+c.id,start,startAt(c.ms));start+=startAt(c.ms);
  }
  for(const f of ['score','foley']){
   const p=path.join(filmInfo.stage,f+'.wav');await file(p,100000000);
   await copy(p,f+'.wav');addAudio(f+'.wav',f==='score'?'Score':'Foley',0,total);
  }
  j.progress=51;
 }else{
  let elapsed=0;
  for(const [i,c] of edit.clips.entries()){
   const p=await get(c),m=await ctx.source(c.assetId),d=c.outMs-c.inMs,first=startAt(elapsed),count=startAt(elapsed+d)-first;
   const name='plate-'+sep(i)+'.mp4';
   const fade=(prefix)=>(c.fadeInMs?','+prefix+'fade=t=in:st=0:d='+sec(c.fadeInMs):'')+(c.fadeOutMs?','+prefix+'fade=t=out:st='+sec(d-c.fadeOutMs)+':d='+sec(c.fadeOutMs):'');
   const args=['-ss',sec(c.inMs),'-t',sec(d),'-threads','2',...fileArgs,'-i',p,'-map','0:'+m.video.index,'-an','-vf','setpts=PTS-STARTPTS,'+scale(c.framing==='fill')+',fps='+fps+','+ctx.color[c.grade]+fade('')+',tpad=stop_mode=clone:stop_duration=0.20','-frames:v',String(count),...vcodec,name];
   if(m.audio&&c.gain>0){
    const wav='direct-'+sep(i)+'.wav';
    args.push('-map','0:'+m.audio.index,'-vn','-af','asetpts=PTS-STARTPTS,volume='+c.gain+fade('a')+',apad','-t',String(count/fps),...soundCodec,wav);
    addAudio(wav,'Direct '+sep(i),first,count);
   }
   await ff(args);
   addVisual(name,'Cut '+sep(i),first,count);
   elapsed+=d;j.progress=Math.round(44*(i+1)/edit.clips.length);
  }
  if(edit.music){
   const c=edit.music,m=await ctx.source(c.assetId),p=await get(c);
   await ff(['-stream_loop','-1',...fileArgs,'-i',p,'-map','0:'+m.audio.index,'-vn','-af','volume='+c.gain+',afade=t=out:st='+Math.max(0,total/fps-.35)+':d='+Math.min(.35,total/fps),'-t',String(total/fps),...soundCodec,'score.wav']);
   addAudio('score.wav','Score',0,total);
  }
  for(const [i,c] of edit.soundEffects.entries()){
   const p=await get(c),m=await ctx.source(c.assetId),wav='sfx-'+sep(i)+'.wav';
   const start=Math.min(total-1,startAt(c.atMs)),count=Math.min(total-start,Math.max(1,startAt(c.durationMs)));
   await ff(['-ss',sec(c.inMs),'-t',sec(c.durationMs),...fileArgs,'-i',p,'-map','0:'+m.audio.index,'-vn','-af','volume='+c.gain+',apad','-t',String(count/fps),...soundCodec,wav]);
   addAudio(wav,'SFX '+sep(i),start,count);
  }
  j.progress=51;
 }
 layout(D);if(edit)captions(D,edit);
}

function ass(D){
 const colour=s=>s.slice(4,6)+s.slice(2,4)+s.slice(0,2);
 const stamp=n=>new Date(Math.round(n*100/D.fps)*10).toISOString().slice(12,22);
 const m=[];
 for(const [i,l] of D.layers.entries()){
  const x=l.x,y=l.y,ms=n=>time(n,D.fps);
  const alpha=(Math.round(255*(100-l.opacity)/100)).toString(16).padStart(2,'0');
  const join=(...args)=>args.join(',');
  const base='\\shad0\\1c&H'+colour(l.colour)+'&\\1a&H'+alpha+'&\\fad('+join(ms(l.fade),ms(l.exit))+')';
  let text;
  if(l.kind==='text'){
   const pos=l.move?'\\move('+join(x,y+l.move,x,y,0,ms(l.fade))+')':'\\pos('+join(x,y)+')';
   text='{\\an5'+pos+base+'\\fn'+(l.serif?'Times New Roman':'Arial')+'\\fs'+l.size+'\\b'+(l.weight?1:0)+'\\bord'+(l.outline?Math.max(1,Math.round(D.width/565)):0)+'}'+l.text.replace(/[\\{}]/g,' ').replace(/\r/g,'\\N');
  }else{
   const w=l.w,h=l.h;
   text='{\\an5\\pos('+join(x,y)+')'+base+'\\bord0'+(l.extend?'\\fscx1\\t(0,'+ms(l.fade)+',\\fscx100)':'')+'\\p1}m 0 0 l '+w+' 0 '+w+' '+h+' 0 '+h+'{\\p0}';
  }
  m.push('Dialogue: '+i+','+stamp(l.start)+','+stamp(l.end)+',MIDAS,,0,0,0,,'+text);
 }
 return ['[Script Info]','ScriptType: v4.00+','PlayResX: '+D.width,'PlayResY: '+D.height,'WrapStyle: 2','ScaledBorderAndShadow: yes','[V4+ Styles]',
 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
 'Style: MIDAS,Arial,40,&H00FFFFFF,&H000000FF,&H00101115,&H00101115,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',...m,''].join('\n');
}
async function proof(j,D,ff){
 const dir=j.dir,f=D.fps,d=D.frames/f;
 const write=(n,v)=>fs.writeFile(path.join(dir,n),v,{flag:'wx'});
 const w=D.previewQuality==='full'?D.width:2*Math.round(D.width/4),h=D.previewQuality==='full'?D.height:2*Math.round(D.height/4);
 const args=[],filters=[];
 let photo='';
 if(D.visuals[0].still){
  const u='on/'+Math.max(1,D.frames-1),curve='(1-cos('+u+'*PI))/2';
  const zoom=D.motion==='locked'?'1':D.motion==='push'?'1+0.075*'+curve:'1.075-0.075*'+curve;
  args.push('-i',D.visuals[0].file);
  photo="zoompan=z='"+zoom+"':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d="+D.frames+':fps='+f+':s='+w+'x'+h+',';
 }else{
  await write('plates.txt',D.visuals.map(v=>"file '"+v.file+"'\nduration "+(v.frames/f).toFixed(8)+'\n').join(''));
  args.push('-protocol_whitelist','file,pipe','-f','concat','-safe','1','-i','plates.txt');
 }
 await write('proof.ass',ass(D));
 filters.push('[0:v]'+photo+'fps='+f+',scale='+w+':'+h+':flags=lanczos,setsar=1'+(D.layers.length?',ass=proof.ass':'')+',tpad=stop_mode=clone:stop_duration=0.1[v]');
 for(const [i,a] of D.audio.entries()){
  args.push('-i',a.file);
  filters.push('['+(i+1)+':a]aresample=48000,adelay='+time(a.start,f)+':all=1,apad,atrim=duration='+d+'[a'+i+']');
 }
 if(D.audio.length)filters.push(D.audio.map((_,i)=>'[a'+i+']').join('')+'amix=inputs='+D.audio.length+':duration=longest:normalize=0,alimiter=limit=0.91:level=0[a]');
 args.push('-filter_complex',filters.join(';'),'-map','[v]');
 if(D.audio.length)args.push('-map','[a]','-c:a','aac','-b:a','192k');else args.push('-an');
 args.push('-t',String(d),...vcodec,'-movflags','+faststart','preview.mp4');
 await ff(args);
 return [w,h];
}
async function probe(ctx,p,w,h,D,signal,audioRequired=true){
 await file(p);
 const r=JSON.parse((await ctx.execute(ctx.fp,['-v','error',...fileArgs,'-show_entries','stream=codec_type,width,height,codec_name,avg_frame_rate:format=duration','-of','json','-i',p],{signal})).data);
 const v=r.streams.find(x=>x.codec_type==='video'),a=r.streams.find(x=>x.codec_type==='audio');
 expect(v&&v.width===w&&v.height===h&&v.codec_name==='h264'&&Math.abs(Number(r.format.duration)-D.frames/D.fps)<.12&&(!D.audio.length||!audioRequired||a?.codec_name==='aac'),'Output failed duration, frame size or A/V verification');
 return {width:v.width,height:v.height,durationMs:Math.round(1000*Number(r.format.duration)),codec:v.codec_name,audio:a?.codec_name??null};
}
function literal(D){
 return JSON.stringify(D).replace(/[^\x20-\x7e]|[#<>]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
}
async function packageWork(ctx,j,plan){
 const {D}=plan,signal=j.controller.signal;
 const ff=args=>ctx.execute(ctx.ff,[...base,...args],{cwd:j.dir,ms:600000,signal});
 j.status='preparing';
 await media(ctx,j,plan,ff);signal.throwIfAborted();j.progress=55;
 const master=await fs.readFile(tmpl,'utf8');
 expect(master.split('/*__MIDAS_DATA__*/').length===2,'Invalid JSX template');
 const jsx=master.replace('/*__MIDAS_DATA__*/',()=>literal(D));
 const write=(n,data)=>fs.writeFile(path.join(j.dir,n),data,{flag:'wx'});
 await write('MIDAS.jsx',jsx);
 await write('manifest.json',JSON.stringify(D,null,2));
 await write('HOW-TO.txt',[
   'MIDAS · AFTER EFFECTS / 0.8','',
   'preview.mp4 — локальная проверка монтажа FFmpeg, не рендер Adobe.',
   'Переноси всю папку. В After Effects открой пустой проект и выбери File > Scripts > Run Script File > MIDAS.jsx.',
   'Скрипт не закрывает непустые проекты и не перезаписывает MIDAS.aep. Для повторной сборки используй новую папку.',
   'Если Adobe запретит сохранение, сохрани появившуюся композицию через File > Save As. Не меняй глобальные разрешения для непроверенных скриптов.',
   'Сохраняются отдельные видео, WAV, текст и ключи. Кадрирование, исходные цветокоррекция и огибающие клипов уже запечены в пластины.',
   'Отдельные WAV могут содержать музыку, прямой звук и эффекты. В превью стоит защитный лимитер; сведение в Adobe может немного отличаться.',
   'Если рендерер отсутствует, проект можно отрендерить вручную через Composition > Add to Render Queue.'
 ].join('\r\n'));
 j.progress=62;
 const [w,h]=await proof(j,D,ff);
 j.progress=92;
 j.preview=await probe(ctx,path.join(j.dir,'preview.mp4'),w,h,D,signal);
 const names=['MIDAS.jsx','manifest.json','preview.mp4',...D.visuals.map(x=>x.file),...D.audio.map(x=>x.file)];
 for(const name of names){signal.throwIfAborted();j.hashes.set(name,await sum(path.join(j.dir,name)));}
 j.preview.path=path.join(j.dir,'preview.mp4');
 j.status='ready';j.progress=100;
}
async function checkPackage(j){
 for(const [name,sha] of j.hashes){
  j.controller.signal.throwIfAborted();
  expect(await sum(path.join(j.dir,name))===sha,'Package changed on disk; prepare another package');
 }
}
function view(j){
 const out={packageId:j.id,status:j.status,progress:j.progress,source:j.D.source,revision:j.D.revision,studio:j.D.studio,
   canvas:j.D.width+'x'+j.D.height,fps:j.D.fps,durationMs:time(j.D.frames,j.D.fps),directory:j.dir,
   nativeStatus:j.nativeStatus,nativeError:j.nativeError,project:j.aep,nativeVideo:j.nativeVideo,preview:j.preview,previewQuality:j.D.previewQuality,error:j.error};
 if(j.status==='ready')Object.assign(out,{script:path.join(j.dir,'MIDAS.jsx'),manifest:path.join(j.dir,'manifest.json'),
  layers:{visual:j.D.visuals.length,audio:j.D.audio.length,graphics:j.D.layers.length},proofEngine:'FFmpeg, not After Effects'});
 return out;
}

async function launch(ctx,j,engine,mode){
 const signal=j.controller.signal;
 await checkPackage(j);
 const project=path.join(j.dir,'MIDAS.aep');
 for(const f of ['MIDAS.aep','native.avi','native.mp4','MIDAS-error.txt'])expect(!await exists(path.join(j.dir,f)),'This package already has a native run. Prepare a new package.');
 j.nativeStatus='opening';
 await new Promise((ok,no)=>{
  const child=spawn(engine.app,['-r',path.join(j.dir,'MIDAS.jsx')],{cwd:path.dirname(engine.app),stdio:'ignore',windowsHide:false,detached:true,shell:false});
  child.once('error',no);
  child.once('spawn',()=>{child.unref();ok()});
 });
 let last=-1,ready=false;
 for(let i=0;i<180;i++){
  await delay(1000,undefined,{signal});
  const err=path.join(j.dir,'MIDAS-error.txt');
  if(await exists(err)){
   await file(err,8192);fail('After Effects: '+(await fs.readFile(err,'utf8')).slice(0,600));
  }
  if(!await exists(project))continue;
  const s=await file(project,1024**3);
  if(s.size===last&&s.size>40){ready=true;break;}
  last=s.size;
 }
 expect(ready,'No native project observed in 180 s. Check the AE license, open project and scripting permissions. Existing projects are never closed.');
 j.aep=project;j.nativeStatus='project-saved';
 if(mode==='open')return;
 await checkPackage(j);signal.throwIfAborted();j.nativeStatus='rendering';
 const raw=path.join(j.dir,'native.avi');
 await ctx.execute(engine.renderer,['-project',project,'-comp','MIDAS_Master','-OMtemplate','Lossless','-output',raw],{cwd:j.dir,ms:3600000,signal,max:8388608});
 await file(raw,64*1024**3);
 j.nativeStatus='encoding';
 const dest=path.join(j.dir,'native.mp4');
 const args=[...base,...fileArgs,'-i',raw,'-map','0:v:0','-map','0:a?',...vcodec,'-c:a','aac','-b:a','192k','-movflags','+faststart',dest];
 await ctx.execute(ctx.ff,args,{cwd:j.dir,ms:1200000,signal});
 j.nativeVideo=await probe(ctx,dest,j.D.width,j.D.height,j.D,signal);j.nativeVideo.path=dest;
 j.hashes.set('native.mp4',await sum(dest));j.nativeStatus='complete';
}
export function attachAfterEffects(ctx){
 const {tool,json}=ctx,pool=new Map();
 const get=id=>pool.get(hex(id,20))??fail('Unknown packageId. Prepare a package in this station session.');
 const running=j=>j.status==='preparing'||['validating','opening','rendering','encoding'].includes(j.nativeStatus);
 const busy=()=>[...pool.values()].some(running);
 const err=e=>String(e?.message||e).slice(-1800);
 const cancel=signal=>signal.aborted?'cancelled':'failed';
 tool('ae_status','Check native Adobe discovery or poll an ae_prepare/ae_launch package. ready means JSX and a non-Adobe proxy; nativeStatus distinguishes actual Adobe output.',O({packageId}),async a=>a.packageId===undefined?adobeStatus():view(get(a.packageId)),{read:true});
 tool('ae_assets','List only PNG/JPEG files from MIDAS Inbox. Use imageId with ae_prepare for local animated stills. No user paths.',O(),async()=>({images:await stills(ctx.inbox)}),{read:true});
 tool('ae_prepare','Create an independent editable After Effects package plus a verified FFmpeg preview. Source title or still: 1.2–30 seconds; timeline up to three minutes; studio preserves separate rendered Blender shots and WAV tracks. Poll ae_status until ready.',schema,async a=>{
  expect(!busy(),'An After Effects job is already active');
  const plan=await setup(ctx,a);
  const base=await ctx.fixedDir(ctx.output,'After Effects'),id=token(),dir=path.join(base,id);
  expect(!busy(),'An After Effects job is already active');
  const j={id,dir,status:'preparing',nativeStatus:'not-started',progress:0,D:plan.D,imageId:a.imageId,score:a.score,hashes:new Map(),controller:new AbortController()};
  while(pool.size>=60)pool.delete(pool.keys().next().value);
  pool.set(id,j);
  void fs.mkdir(dir).then(()=>packageWork(ctx,j,plan)).catch(e=>{j.status=cancel(j.controller.signal);j.error=err(e)});
  return view(j);
 });
 tool('ae_launch','Open a verified prepared package in licensed Windows After Effects. Only use when requested. An empty AE project is required. Optional render also calls Adobe aerender with the Lossless preset, then verifies a native MP4. Never accepts arbitrary scripts or paths.',
 O({packageId,mode:E('open','render')},['packageId']),async a=>{
  const j=get(a.packageId),mode=a.mode??'open',engine=await executables();
  expect(engine.app,'After Effects was not detected. Use preview.mp4 or open MIDAS.jsx on a licensed AE workstation.');
  expect(mode==='open'||engine.renderer,'aerender.exe not detected; choose open instead.');
  expect(j.status==='ready'&&j.nativeStatus==='not-started'&&!busy(),'Prepare a fresh ready package; no rerunning existing native jobs');
  j.nativeStatus='validating';
  void launch(ctx,j,engine,mode).catch(e=>{j.nativeStatus=cancel(j.controller.signal);j.nativeError=err(e)});
  return view(j);
 });
 tool('ae_review','Inspect real frames from the local proxy or verified native Adobe MP4. Specify up to six times in milliseconds.',O({packageId,version:E('preview','native'),timesMs:{type:'array',items:I('Time within output in milliseconds'),maxItems:6}},['packageId']),async a=>{
  const j=get(a.packageId),native=a.version==='native',p=native?j.nativeVideo:j.preview;
  expect(j.status==='ready'&&p?.path&&(!native||j.nativeStatus==='complete'),'Output not ready');
  const expected=j.hashes.get(native?'native.mp4':'preview.mp4');
  expect(expected&&await sum(p.path)===expected,'Output changed on disk; cannot review');
  const n=j.D.frames,times=a.timesMs??[.14,.42,.76].map(x=>time(Math.floor(n*x),j.D.fps));
  expect(times.length,'At least one timestamp is required');
  const content=[json({engine:native?'After Effects + FFmpeg encode':'FFmpeg proxy',...p})];
  for(const t of times){bounded(t,0,time(n,j.D.fps)-1,'time');const at=Math.min(t,time(n-1,j.D.fps));content.push(json({atMs:at}),await ctx.still(p.path,at));}
  return {content};
 },{read:true});
 tool('ae_cancel','Stop active preparation or native render monitoring. Never closes a desktop AE project or removes completed files.',O({packageId},['packageId']),async a=>{
  const j=get(a.packageId);expect(running(j),'Job is not active');j.controller.abort();
  return {packageId:j.id,cancelling:true,closesAdobe:false};
 });
}

