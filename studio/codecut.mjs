import fs from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';

// Higher-level tools lower into exactly the same project schema and lock as
// the existing editor. No path, script, command or filter is model supplied.
export function attachCodeCut(ctx) {
  const {tool,objSchema,arr,I,N,S,clip,caption,music,soundEffect,revision,jobId,
    source,project,validate,mutate,int,jobs,dims,same,execute,fp,ff,fileArgs}=ctx;
  const fail=msg=>{throw Error(msg)};
  const voice=objSchema({...soundEffect.properties,
    atMs:I('Time within this scene, default zero'),
    durationMs:I('Default whole remaining take; must fit scene and be <= 15000 ms'),
    gain:N('Narration volume 0–2, default 1')},['assetId']);
  const scene=objSchema({...clip.properties,
    title:S('One subtitle for this scene. With a voice, follows that take. Do not mix with captions.'),
    captions:arr({...caption,description:'Local offsets relative to this scene after trimming.'},160),
    voice},['assetId']);
  const story=objSchema({expectedRevision:revision,
    scenes:{...arr(scene,24),minItems:1},
    music,soundEffects:arr(soundEffect,12),
    dryRun:{type:'boolean',description:'True only validates and plans; default false commits one undoable edit.'}
  },['expectedRevision','scenes']);
  tool('codecut_compose_story','Assemble 1–24 trimmed scenes in order. Scene title, local captions and optional Inbox narration become timed tracks. Voice mutes original clip unless gain is set. Top-level soundEffects use global times. Voices and effects share 12 slots. Replaces the full edit; dryRun previews without writing.',story,async a=>{
    const rev=int(a.expectedRevision,0,Number.MAX_SAFE_INTEGER-1,'expectedRevision');
    if((await project()).revision!==rev)fail('Timeline changed; read get_timeline');
    if(!a.scenes.length)fail('Supply at least one scene');
    const soundEffects=[...(a.soundEffects??[])];
    if(a.scenes.filter(s=>s.voice).length+soundEffects.length>12)fail('Use at most 12 narration takes and effects combined');
    if(a.scenes.reduce((n,s)=>n+(s.captions?.length??0)+(s.title!==undefined?1:0),0)>160)fail('Use up to 160 captions in the full story');
    const {clips}=await validate({clips:a.scenes.map(({title,captions,voice,...c})=>({...c,gain:c.gain??(voice?0:1)})),captions:[]});
    const captions=[],cueSheet=[];
    let time=0;
    for(const [i,s] of a.scenes.entries()){
      const c=clips[i],len=c.outMs-c.inMs,tag='Scene '+(i+1);
      const cue={scene:i+1,name:c.name,startMs:time,endMs:time+len};
      let start=0,end=len;
      if(s.voice){
        const q=s.voice,m=await source(q.assetId);
        if(!m.audio)fail(tag+': voice needs an audio track');
        start=int(q.atMs??0,0,len-1,tag+' voice.atMs');
        const src=int(q.inMs??0,0,m.durationMs-1,tag+' voice.inMs');
        const durationMs=int(q.durationMs??m.durationMs-src,1,Math.min(15000,m.durationMs-src,len-start),tag+' voice.durationMs');
        end=start+durationMs;
        cue.voice={name:m.name,startMs:time+start,endMs:time+end};
        soundEffects.push({assetId:m.assetId,fingerprint:m.fingerprint,atMs:time+start,inMs:src,durationMs,gain:q.gain??1});
      }
      if(s.title!==undefined && s.captions?.length)fail(tag+': use title or captions, not both');
      if(s.title!==undefined)captions.push({text:s.title,startMs:time+start,endMs:time+end});
      for(const q of s.captions??[]){
        const begin=int(q.startMs,0,len-1,tag+' caption.startMs');
        captions.push({text:q.text,startMs:time+begin,endMs:time+int(q.endMs,begin+1,len,tag+' caption.endMs')});
      }
      cueSheet.push(cue);time+=len;
    }
    const plan={clips,captions,music:a.music??null,soundEffects};
    if(a.dryRun){
      const clean=await validate(plan);
      if((await project()).revision!==rev)fail('Timeline changed; read get_timeline');
      return {applied:false,revision:rev,durationMs:time,...clean,cueSheet};
    }
    return {applied:true,...await mutate(rev,()=>plan),cueSheet};
  });

  // Inspect the output, not merely the planned settings. Decode every stream
  // and collect EBU R128, true peak, black runs and quiet intervals in one pass.
  let checking=false;
  tool('codecut_delivery_report','Verify a finished render_video job in this server session. Full decode, H.264/AAC stream checks, duration, SHA-256, EBU R128 integrated loudness, true peak, silence and black-frame warnings. Never publishes the file.',objSchema({
    jobId,maxBytes:I('Optional byte budget, default 20 MiB'),targetLufs:N('Target for a warning outside ±2 LU; default -14')
  },['jobId']),async a=>{
    const j=jobs.get(a.jobId);
    if(!j||j.status!=='complete')fail('A completed render_video jobId from this session is required');
    const budget=int(a.maxBytes??20971520,1,Number.MAX_SAFE_INTEGER,'maxBytes');
    const target=a.targetLufs??-14;
    if(target< -60||target>0)fail('targetLufs must be -60 to 0');
    if(checking)fail('Another delivery check is in progress');
    checking=true;
    try{
      async function stat(){
        const st=await fs.lstat(j.path);
        if(!st.isFile()||st.isSymbolicLink()||!same(await fs.realpath(j.path),j.path)||st.size!==j.bytes)fail('Export was moved or changed');
        return st;
      }
      const before=await stat();
      const p=await execute(fp,['-v','error',...fileArgs,'-show_entries','stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,duration,sample_rate,channels,pix_fmt:format=duration','-of','json','-i',j.path]);
      const meta=JSON.parse(p.data.toString()),v=meta.streams?.find(s=>s.codec_type==='video'),u=meta.streams?.find(s=>s.codec_type==='audio');
      if(!v||!u)fail('Missing audio or video stream');
      const durationMs=Math.round(1000*Number(meta.format?.duration));
      if(!Number.isSafeInteger(durationMs))fail('Unknown duration');
      const {stderr}=await execute(ff,['-nostdin','-hide_banner','-nostats','-loglevel','info','-xerror','-threads','2',...fileArgs,'-i',j.path,
        '-map','0:v:0','-map','0:a:0','-vf','blackdetect=d=0.45:pix_th=0.02','-af','silencedetect=n=-50dB:d=1.5,ebur128=peak=true:framelog=verbose','-f','null','-'],{ms:360000});
      const summary=stderr.slice(stderr.lastIndexOf('Summary:'));
      const measured=rx=>{const x=Number(summary.match(rx)?.[1]);return Number.isFinite(x)?x:null};
      const lufs=measured(/\bI:\s*([-\d.]+)\s+LUFS/),truePeakDb=measured(/Peak:\s*([-\d.]+)\s+dBFS/);
      const intervals=(rx)=>Array.from(stderr.matchAll(rx),m=>Math.round(Number(m[1])*1000)).slice(0,20);
      const blackStartsMs=intervals(/black_start:([.\d]+)/g),silenceStartsMs=intervals(/silence_start:\s*([.\d]+)/g);
      const hash=createHash('sha256');for await(const b of createReadStream(j.path))hash.update(b);
      const after=await stat();
      if(before.mtimeMs!==after.mtimeMs||before.ino!==after.ino||before.dev!==after.dev)fail('Export changed during verification');
      const [w,h]=dims[j.quality][j.aspect],errors=[],warnings=[];
      if(v.codec_name!=='h264'||v.width!==w||v.height!==h||v.pix_fmt!=='yuv420p')errors.push('Unexpected video format');
      if(u.codec_name!=='aac'||u.channels!==2||Number(u.sample_rate)!==48000)errors.push('Expected AAC stereo 48 kHz');
      if(Math.abs(durationMs-j.durationMs)>120||Math.abs(Number(v.duration)-Number(u.duration))>.12)errors.push('Duration or A/V mismatch > 120 ms');
      if(after.size>budget)errors.push('Byte budget exceeded');
      if(lufs===null||truePeakDb===null||lufs<=-69)warnings.push('No measurable programme audio');
      else{
        if(Math.abs(lufs-target)>2)warnings.push('Loudness outside target ±2 LU');
        if(truePeakDb> -1)warnings.push('True peak above -1 dBTP');
      }
      if(blackStartsMs.length)warnings.push('Review black runs ≥ 450 ms');
      if(silenceStartsMs.length)warnings.push('Review silence ≥ 1.5 s');
      return {jobId:j.jobId,revision:j.revision,filename:j.filename,pass:!errors.length,decoded:true,errors,warnings,bytes:after.size,maxBytes:budget,sha256:hash.digest('hex'),durationMs,video:v,audio:u,lufs,targetLufs:target,truePeakDb,blackStartsMs,silenceStartsMs};
    }finally{checking=false}
  },{read:true});
}
