// Self-contained smoke: 2 scenes, in/out, local captions, voice, QC, rollback.
// All media and edits live only under a fresh temporary MIDAS_WORKSPACE.
import fs from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {spawn,execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import os from 'node:os';
import path from 'node:path';
import readline from 'node:readline';
import assert from 'node:assert/strict';
import {setTimeout as delay} from 'node:timers/promises';
const app=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const bundled=path.join(app,'engine',process.platform==='win32'?'ffmpeg.exe':'ffmpeg');
const ff=existsSync(bundled)?bundled:'ffmpeg';
const temp=await fs.mkdtemp(path.join(os.tmpdir(),'CodeCut QA '));
const inbox=path.join(temp,'Inbox');
let proc,stderr='',seq=0;
const waiting=new Map();
try{
  await fs.mkdir(inbox);
  const generate=(...args)=>promisify(execFile)(ff,['-nostdin','-v','error','-n','-f','lavfi','-i',...args],{windowsHide:true,timeout:30000});
  await generate('color=c=teal:size=384x216:rate=30:duration=1.6','-pix_fmt','yuv420p','-threads','2','-c:v','libx264',path.join(inbox,'scene.mp4'));
  await generate('sine=frequency=370:sample_rate=48000:duration=0.8','-c:a','pcm_s16le',path.join(inbox,'take.wav'));
  proc=spawn(process.execPath,[path.join(app,'station.mjs'),'stdio'],{cwd:app,windowsHide:true,env:{...process.env,MIDAS_WORKSPACE:temp}});
  proc.stderr.on('data',x=>stderr=(stderr+x.toString()).slice(-1800));
  proc.on('exit',()=>{for(const x of waiting.values()){clearTimeout(x.timer);x.fail(Error('Server closed: '+stderr));}waiting.clear()});
  readline.createInterface({input:proc.stdout}).on('line',line=>{
    const j=JSON.parse(line),x=waiting.get(j.id);
    if(x){clearTimeout(x.timer);waiting.delete(j.id);x.ok(j.result);}
  });
  const rpc=(method,params={})=>new Promise((ok,fail)=>{
    const id=++seq,timer=setTimeout(()=>{waiting.delete(id);fail(Error('MCP timeout: '+method))},45000);
    waiting.set(id,{ok,fail,timer});
    proc.stdin.write(JSON.stringify({id,jsonrpc:'2.0',method,params})+'\n');
  });
  async function call(name,args={},bad=false){
    const r=await rpc('tools/call',{name,arguments:args});
    assert.equal(!!r?.isError,bad,name+': '+r?.content?.[0]?.text?.slice(0,500));
    if(!bad)return JSON.parse(r.content[0].text);
  }
  const init=await rpc('initialize',{protocolVersion:'2025-11-25',capabilities:{},clientInfo:{name:'CodeCut smoke',version:'1'}});
  assert.equal(init.serverInfo.name,'codecut');
  assert.match(init.serverInfo.version,/^0\.9\./);
  proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n');
  const names=(await rpc('tools/list')).tools.map(x=>x.name);
  for(const name of ['studio_render','ae_prepare','render_video','codecut_compose_story','codecut_delivery_report'])assert.ok(names.includes(name),name);
  const media=(await call('list_media')).media;
  const assetId=media.find(x=>x.name==='scene.mp4').assetId;
  const voice={assetId:media.find(x=>x.name==='take.wav').assetId,atMs:100};
  const compose='codecut_compose_story',qc='codecut_delivery_report';
  const base={expectedRevision:0,scenes:[{assetId,inMs:300,outMs:1300,voice,title:'Голос'},{assetId,outMs:1100,voice,captions:[{startMs:150,endMs:950,text:'После стыка'}]}]};
  await call(compose,{expectedRevision:0,scenes:[]},true);
  await call(compose,{expectedRevision:0,scenes:[{assetId:'../Export'}]},true);
  await call(compose,{expectedRevision:0,scenes:[{assetId,command:'test'}]},true);
  await call(compose,{expectedRevision:0,scenes:[{assetId,outMs:600,voice}]},true);
  await call(compose,{expectedRevision:0,scenes:[{assetId,outMs:800,captions:[{startMs:0,endMs:900,text:'Overflow'}]}]},true);
  await call(qc,{jobId:'../external.mp4'},true);
  const plan=await call(compose,{...base,dryRun:true});
  assert.equal(plan.applied,false);assert.equal((await call('get_timeline')).revision,0);
  assert.equal(plan.captions[0].startMs,100);assert.equal(plan.captions[0].endMs,900);
  assert.equal(plan.captions[1].startMs,1150);assert.equal(plan.soundEffects[1].atMs,1100);
  const edit=await call(compose,base);assert.equal(edit.applied,true);assert.equal(edit.durationMs,2100);
  await call(compose,base,true);
  let job=await call('render_video',{expectedRevision:edit.revision,quality:'preview',name:'CodeCut-smoke'});
  const {jobId}=job;
  for(let n=0;n<200&&job.status==='running';n++){await delay(200);job=await call('render_status',{jobId})}
  assert.equal(job.status,'complete',job.error);
  const report=await call(qc,{jobId});
  assert.ok(report.pass&&report.decoded,JSON.stringify(report));
  assert.equal(report.sha256,createHash('sha256').update(await fs.readFile(job.path)).digest('hex'));
  assert.ok(Number.isFinite(report.lufs)&&Number.isFinite(report.truePeakDb));
  assert.equal((await call(qc,{jobId,maxBytes:1})).pass,false);
  const undone=await call('undo_edit',{expectedRevision:edit.revision});
  assert.equal(undone.clips.length,0);
  console.log(JSON.stringify({pass:true,version:init.serverInfo.version,tools:names.length,durationMs:report.durationMs,shaVerified:true,decoded:true,integratedLufs:report.lufs,peakDbTP:report.truePeakDb,editGuards:true,undo:true}));
}finally{
  if(proc&&proc.exitCode===null){
    const closed=new Promise(resolve=>proc.once('close',resolve));
    proc.stdin.end();await Promise.race([closed,delay(1200,undefined,{ref:false})]);
    if(proc.exitCode===null)proc.kill();
  }
  await fs.rm(temp,{recursive:true,force:true,maxRetries:4,retryDelay:120});
}
